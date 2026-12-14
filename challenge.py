#!/usr/bin/env python3
"""Local community challenge runner; Python 3.10+ and Docker required."""
import argparse
import hashlib
import json
import os
import platform
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parent
M = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
TASKS = {t["id"]: t for t in M["tasks"]}
BASE = "https://raw.githubusercontent.com/harbor-framework/terminal-bench-2/" + M["source_commit"] + "/"
LABEL = "ai-efficiency-challenge-v1"

def docker(*args, capture=True, timeout=None, check=True):
    return subprocess.run(["docker", *map(str, args)], check=check, timeout=timeout,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None, text=True, encoding="utf-8", errors="replace")

def write_json(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)

def fetch(spec, dest):
    with urllib.request.urlopen(BASE + urllib.parse.quote(spec["path"], safe="/"), timeout=60) as r:
        data = r.read(spec["bytes"] + 1)
    if len(data) != spec["bytes"] or hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() != spec["git_sha1"]:
        raise RuntimeError("Upstream file integrity mismatch: " + spec["path"])
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)

def validate_image(t):
    info = json.loads(docker("image", "inspect", t["image"]).stdout)[0]
    if (info["Os"], info["Architecture"]) != ("linux", "amd64"):
        raise RuntimeError("Wrong image platform")
    if t["image"] not in info.get("RepoDigests", []):
        raise RuntimeError("Pinned repository digest not confirmed")

def prepare(task=None):
    for t in ([TASKS[task]] if task else M["tasks"]):
        print("Preparing", t["id"], flush=True)
        docker("pull", "--platform", M["platform"], t["image"], capture=False, timeout=900)
        validate_image(t)
        fetch(t["instruction"], ROOT / "inputs" / t["id"] / "instruction.md")
        fetch(t["task_metadata"], ROOT / "inputs" / t["id"] / "task.toml")
        print("Verified", t["id"], flush=True)

def get_run(label, create=False):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,40}", label):
        raise ValueError("Invalid run name")
    path = ROOT / "runs" / label
    file = path / "state.json"
    if not file.exists():
        if not create:
            raise RuntimeError("Run does not exist")
        path.mkdir(parents=True, exist_ok=False)
        write_json(file, {"run_id": uuid.uuid4().hex[:16], "tasks": {},
            "manifest_sha256": hashlib.sha256((ROOT / "manifest.json").read_bytes()).hexdigest()})
    obj = json.loads(file.read_text(encoding="utf-8"))
    if obj["manifest_sha256"] != hashlib.sha256((ROOT / "manifest.json").read_bytes()).hexdigest():
        raise RuntimeError("Manifest changed")
    return path, obj

def name_for(run, task, phase):
    return "aiec-" + run["run_id"] + "-" + task + "-" + phase

def container_args(run, task, phase, image):
    return ["run", "-d", "--pull", "never", "--platform", M["platform"],
        "--cpus", str(M["cpus"]), "--memory", str(M["memory_mib"]) + "m",
        "--memory-swap", str(M["memory_mib"]) + "m", "--security-opt", "no-new-privileges",
        "--label", LABEL + "=" + run["run_id"], "--name", name_for(run, task, phase),
        "--entrypoint", "/bin/sh", image, "-c", "while :; do sleep 3600; done"]

def owned_container(name, run):
    info = json.loads(docker("container", "inspect", name).stdout)[0]
    if info["Config"].get("Labels", {}).get(LABEL) != run["run_id"]:
        raise RuntimeError("Container ownership mismatch")

def remove_container(name, run):
    p = docker("container", "inspect", name, check=False)
    if p.returncode:
        # Distinguish an absent container from a dead/unreachable Docker daemon.
        docker("info")
        if "No such" not in p.stderr:
            raise RuntimeError(p.stderr)
        return
    owned_container(name, run)
    docker("rm", "-f", name, timeout=60)

def start(run_name, task):
    t = TASKS[task]
    validate_image(t)
    input_path = ROOT / "inputs" / task / "instruction.md"
    fetch(t["instruction"], input_path)
    path, run = get_run(run_name, create=True)
    if task in run["tasks"] or any(x["status"] in ("starting", "running", "grading") for x in run["tasks"].values()):
        raise RuntimeError("One attempt per task and only one active task per run")
    c = name_for(run, task, "solve")
    row = {"status": "starting", "container": c}
    run["tasks"][task] = row
    write_json(path / "state.json", run)
    docker(*container_args(run, task, "solve", t["image"]), timeout=60)
    owned_container(c, run)
    docker("exec", c, "true", timeout=30)
    row.update(status="running", started_at=time.time())
    write_json(path / "state.json", run)
    print("Agent has", M["agent_timeout_s"], "seconds. Work only in this container:")
    print("docker exec -i", c, "sh")
    print("Use 'docker exec -i " + c + " sh -lc <command>' for tool calls.")
    print("Do not read benchmark tests, references, or published solutions.")
    print("Submit when finished: python challenge.py submit", run_name, task)
    print("\n" + input_path.read_text(encoding="utf-8"))

def read_grading_evidence(reward_file, ctrf_file):
    try:
        reward = float(reward_file.read_text(encoding="utf-8").strip())
        results = json.loads(ctrf_file.read_text(encoding="utf-8"))["results"]
        counts = results["summary"]
        records = results["tests"]
        total = counts["tests"]
        passed = counts["passed"]
        failed = counts["failed"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise RuntimeError("Missing or invalid official grading evidence") from e
    if reward not in (0.0, 1.0) or not all(type(x) is int for x in (total, passed, failed)):
        raise RuntimeError("Unexpected grading evidence")
    if not isinstance(records, list) or total < 1 or len(records) != total or min(passed, failed) < 0 or passed + failed > total:
        raise RuntimeError("No complete test execution evidence")
    allowed_statuses = ("passed", "failed", "skipped", "pending", "other")
    if any(not isinstance(record, dict) or record.get("status") not in allowed_statuses for record in records):
        raise RuntimeError("Invalid official test record")
    statuses = [record["status"] for record in records]
    if statuses.count("passed") != passed or statuses.count("failed") != failed:
        raise RuntimeError("Test summary and records disagree")
    for status in ("skipped", "pending", "other"):
        if status in counts and (type(counts[status]) is not int or counts[status] != statuses.count(status)):
            raise RuntimeError("Test summary and records disagree")
    # The pinned verifier derives its reward from the pytest process exit,
    # which can be nonzero even after all individual tests have passed.
    if (reward == 1 and (passed != total or failed != 0)) or (reward == 0 and failed < 1 and passed != total):
        raise RuntimeError("Reward and test evidence disagree")
    return {"reward": int(reward), "test_counts": {"total": total, "passed": passed, "failed": failed}}

def grade(run, task, candidate, evidence):
    t = TASKS[task]
    c = name_for(run, task, "grade")
    evidence.mkdir(parents=True, exist_ok=False)
    tests = evidence / "tests"
    for spec in t["tests"]:
        rel = spec["path"].split("/tests/", 1)[1]
        fetch(spec, tests / rel)
    docker(*container_args(run, task, "grade", candidate), timeout=60)
    try:
        owned_container(c, run)
        # Discard any old solver-side files at the official verifier locations.
        docker("exec", "--user", "0", c, "sh", "-c",
            "rm -rf -- /tests /logs/verifier && mkdir -p /tests /logs/verifier", timeout=30)
        docker("cp", str(tests) + os.sep + ".", c + ":/tests", timeout=60)
        # Grader output is stored, not fed back to the solving agent.
        verifier_started = time.monotonic()
        with (evidence / "verifier.log").open("wb") as out:
            p = subprocess.run(["docker", "exec", "--user", "0", "--workdir", "/app",
                c, "bash", "/tests/test.sh"], stdout=out, stderr=subprocess.STDOUT,
                timeout=M["verifier_timeout_s"], check=False)
        exit_code = p.returncode
        if exit_code != 0:
            raise RuntimeError("Official verifier did not complete successfully; exit=" + str(exit_code))
        reward_file = evidence / "reward.txt"
        cp = docker("cp", c + ":/logs/verifier/reward.txt", reward_file, check=False, timeout=30)
        if cp.returncode or not reward_file.is_file():
            raise RuntimeError("Missing official reward; verifier exit=" + str(exit_code))
        ctrf_file = evidence / "ctrf.json"
        cp = docker("cp", c + ":/logs/verifier/ctrf.json", ctrf_file, check=False, timeout=30)
        if cp.returncode or not ctrf_file.is_file():
            raise RuntimeError("Missing or incomplete official test report")
        return {**read_grading_evidence(reward_file, ctrf_file), "verifier_exit": exit_code, "status": "graded",
            "verifier_seconds": round(time.monotonic() - verifier_started, 3)}
    finally:
        remove_container(c, run)

def submit(run_name, task):
    path, run = get_run(run_name)
    row = run["tasks"].get(task)
    if not row or row["status"] != "running":
        raise RuntimeError("No running attempt; no retries allowed")
    c = row["container"]
    owned_container(c, run)
    elapsed = time.time() - row["started_at"]
    if elapsed < 0:
        raise RuntimeError("Invalid elapsed time")
    row["solve_seconds"] = round(elapsed, 3)
    if elapsed > M["agent_timeout_s"]:
        row.update(status="timeout", reward=0)
        write_json(path / "state.json", run)
        remove_container(c, run)
        print(task, "TIMEOUT, reward 0")
        return
    row["status"] = "grading"
    write_json(path / "state.json", run)
    tag = name_for(run, task, "snapshot") + ":frozen"
    try:
        snapshot = docker("commit", "--pause=true", "--change", "LABEL " + LABEL + "=" + run["run_id"], c, tag, timeout=120).stdout.strip()
        row["snapshot"] = snapshot
        row["snapshot_tag"] = tag
        write_json(path / "state.json", run)
        remove_container(c, run)
        row.update(grade(run, task, tag, path / task))
    except Exception as e:
        row.update(status="infrastructure_error", error=str(e))
        raise
    finally:
        write_json(path / "state.json", run)
    print(task, "reward", row["reward"], "solve seconds", row["solve_seconds"])

def detect_hardware():
    cpu = platform.processor() or os.environ.get("PROCESSOR_IDENTIFIER", "") or platform.machine()
    ram = None
    try:
        if sys.platform == "darwin":
            cpu = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True, timeout=5).strip() or cpu
            ram = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True, timeout=5))
        elif sys.platform == "win32":
            import ctypes
            class MemoryStatus(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("total_phys", "avail_phys", "total_page", "avail_page", "total_virtual", "avail_virtual", "avail_extended")]
            m = MemoryStatus()
            m.length = ctypes.sizeof(m)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                ram = m.total_phys
        else:
            p = Path("/proc/cpuinfo")
            if p.exists():
                for line in p.read_text(errors="replace").splitlines():
                    if line.startswith("model name"):
                        cpu = line.split(":", 1)[1].strip()
                        break
            ram = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (OSError, ValueError, subprocess.SubprocessError, AttributeError):
        pass
    return {"os": platform.platform(), "architecture": platform.machine(), "cpu": cpu,
        "logical_cpus": os.cpu_count(), "ram_gib": round(ram / 2**30, 1) if ram is not None and ram > 0 else None}

def comment_text(out):
    def clean(value):
        return " ".join(str(value).splitlines()).strip() or "neměřeno"
    score = out["score_out_of_5"]
    elapsed = out["solve_seconds"]
    hardware = out["hardware_detected"]
    cpu = clean(hardware["cpu"])
    mem = hardware["ram_gib"]
    system = clean(out["hardware_os"]) if out["hardware_os"] != "auto" else clean(hardware["os"])
    marks = []
    for t, r in out["tasks"].items():
        mark = "PASS" if r.get("reward") == 1 else ("TIMEOUT" if r.get("status") == "timeout" else "FAIL" if r.get("status") == "graded" else "N/A")
        marks.append(t + ": " + mark)
    return "\n".join([
        out["challenge"],
        "Agent: " + clean(out["agent"]),
        "Model: " + clean(out["model"]),
        "Skóre: " + (str(score) + "/5" if score is not None else "neúplné / nevyhodnoceno"),
        "Čas řešení: " + (f"{elapsed / 60:.2f} min" if elapsed is not None else "neúplný"),
        "Tokeny (zdroj / rozsah): " + clean(out["tokens"]),
        "Dodatečné náklady agenta: " + clean(out["incremental_agent_cost"]),
        "Předplatné: " + clean(out["subscription"]),
        "Lidské zásahy: " + clean(out["human_interventions"]),
        "Systém: " + system,
        "Hardware: " + cpu + ", " + clean(hardware["architecture"]) + ", " + (str(mem) + " GiB RAM" if mem is not None else "RAM nezjištěna"),
        "Úlohy: " + "; ".join(marks),
        "Manifest: " + out["manifest_sha256"],
        "Komunitní self-report; nejde o oficiální leaderboard."
    ]) + "\n"

def report(run_name, args):
    path, run = get_run(run_name)
    rows = run["tasks"]
    complete = all(t in rows and rows[t]["status"] in ("graded", "timeout") for t in TASKS)
    out = {"challenge": M["challenge"], "run": run_name, "manifest_sha256": run["manifest_sha256"],
        "agent": args.agent, "model": args.model, "hardware_os": args.hardware,
        "hardware_detected": detect_hardware(), "subscription": args.subscription,
        "score_out_of_5": sum(rows[t]["reward"] for t in TASKS) if complete else None,
        "solve_seconds": round(sum(rows[t]["solve_seconds"] for t in TASKS), 3) if complete else None,
        "tokens": args.tokens, "incremental_agent_cost": args.cost, "human_interventions": args.interventions,
        "tasks": {t: {k: v for k,v in rows.get(t, {}).items() if k in
            ("status", "reward", "solve_seconds", "verifier_exit", "verifier_seconds", "test_counts")} for t in TASKS}}
    write_json(path / "report.json", out)
    comment = comment_text(out)
    (path / "comment.txt").write_text(comment, encoding="utf-8")
    print(comment)
    print("JSON:", path / "report.json")
    print("Text:", path / "comment.txt")

def cleanup(run_name):
    path, run = get_run(run_name)
    for task, row in run["tasks"].items():
        for phase in ("solve", "grade"):
            remove_container(name_for(run, task, phase), run)
        if row.get("snapshot_tag"):
            p = docker("image", "inspect", row["snapshot_tag"], check=False)
            if p.returncode == 0:
                info = json.loads(p.stdout)[0]
                if info["Config"].get("Labels", {}).get(LABEL) != run["run_id"]:
                    raise RuntimeError("Snapshot ownership mismatch")
                docker("image", "rm", row["snapshot_tag"])
        if row["status"] in ("starting", "running", "grading"):
            row["status"] = "aborted"
    write_json(path / "state.json", run)
    print("Run containers and snapshots removed; evidence retained.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare"); p.add_argument("--task", choices=TASKS)
    for command in ("start", "submit"):
        p = sub.add_parser(command); p.add_argument("run"); p.add_argument("task", choices=TASKS)
    p = sub.add_parser("report"); p.add_argument("run")
    for field in ("agent", "model", "hardware", "tokens", "cost", "interventions", "subscription"):
        p.add_argument("--" + field, default="auto" if field == "hardware" else "neměřeno" if field in ("tokens","cost","interventions") else "neuvedeno")
    p = sub.add_parser("cleanup"); p.add_argument("run")
    a = parser.parse_args()
    if a.command == "prepare": prepare(a.task)
    elif a.command == "start": start(a.run, a.task)
    elif a.command == "submit": submit(a.run, a.task)
    elif a.command == "report": report(a.run, a)
    elif a.command == "cleanup": cleanup(a.run)

if __name__ == "__main__":
    try: main()
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as e:
        print("ERROR:", e, file=sys.stderr)
        sys.exit(1)
