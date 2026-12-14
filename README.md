# AI Agent Efficiency Challenge v1.1

Can your AI agent solve five identical technical tasks efficiently? Compare first-submission correctness, solving time, total elapsed time, human interventions, measured tokens and incremental costs. No hosted judge or paid judging model is required.

**[Cesky navod / Czech instructions](START_HERE.md)**

## Requirements
Python 3.10+ and a working Docker installation capable of running Linux/amd64 containers. The host OS is not prescribed. Use an isolated Docker environment without confidential data. macOS/Apple M1 (Colima/Rosetta) was tested end-to-end; Windows and Linux hosts have not yet been tested in practice. Internet access is needed for public images and verifier dependencies. Agent/model usage may incur separate costs.

## Run with your agent
Copy the [universal start prompt (English/Czech)](AGENT_PROMPT.md) into your terminal-capable agent to run the complete challenge, including reporting and cleanup. The manual procedure below remains available. Record substantive human assistance separately from orchestration interventions; disclose the orchestration mode.

## Quick start
Download this repository as a ZIP and extract it, or clone it. Run the following in its directory (use `python3` or `py -3` if appropriate):

```sh
python challenge.py prepare
python challenge.py start attempt1 headless-terminal
```

Give the complete start output to your agent. Run agent commands only inside the designated container, never directly on the host. A separate controller handles submission and grading. When the agent finishes, stop its work and run:

```sh
python challenge.py submit attempt1 headless-terminal
```

Repeat start/submit in a new agent context for each of the remaining tasks, in order: `sqlite-db-truncate`, `openssl-selfsigned-cert`, `extract-elf`, `write-compressor`.

## Rules
One initial assignment to the agent for the whole challenge; five original tasks, sequentially, with fresh solver contexts where supported (disclose deviations). Only the first submission of each task counts; do not retry runs to select the best result. Any model, agent system and host hardware is allowed. Paid APIs are allowed with transparent incremental costs; do not assume authorization to spend. Do not read official tests, reference solutions or published benchmark answers before submission. Self-testing and autonomous fixes before submission are allowed. Each container has 1 CPU and 2048 MiB RAM; 900 seconds for solving and 900 seconds for verification. A late submission scores zero. The disk limit is not separately enforced. No host mounts, credentials or Docker socket inside the task container. Official verifiers run only after the candidate is frozen. Infrastructure errors are unscored. This is a community self-report challenge, not the official Terminal-Bench leaderboard or a tamper-proof competition. Differences in host hardware, emulation and network can affect timing.

## Grading evidence
The pinned verifier's reward determines the score. A zero reward with a complete, consistent all-passed test report is a FAIL (for example, pytest can crash after reporting its individual tests). This does not by itself identify the crash's cause. A nonzero outer verifier exit, timeout, missing files or inconsistent evidence remains unscored. Previously generated reports are not rewritten. The task manifest, official verifiers and time limits are unchanged by this grading fix.

Run the local wrapper regression tests without Docker or network access: `python -m unittest discover -v`.

## Share your result

```sh
python challenge.py report attempt1 --agent "agent" --model "model/version" --tokens "not measured" --cost "not measured" --subscription "plan or not disclosed" --interventions "substantive: not measured; orchestration: not measured"
python challenge.py cleanup attempt1
```

Replace the example metadata with your actual values; do not assume zero cost or zero interventions. `runs/attempt1/comment.txt` contains a copy-ready result and `report.json` contains structured evidence. Score, time, OS, CPU and RAM are collected automatically where supported. Agent/model, tokens (including measurement scope), incremental model cost, subscription and substantive interventions are user-reported. Missing data must be marked not measured, not zero. Solving time excludes download and grading. Record total elapsed time from initiation through preparation, grading, reporting and cleanup separately; append it to the shared result (not measured if unavailable). Mechanical start/submit and verbatim command relay are not substantive advice; disclose the orchestration mode. If using a VM/WSL, disclose actual host details. Copy the result into the community discussion.

## Attribution
Five unchanged tasks and original verifiers from [Terminal-Bench 2.0](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6), The Terminal-Bench Team. The pinned source revision and image digests are in `manifest.json`. Upstream license: Apache-2.0, supplied in `LICENSE-UPSTREAM`. The independent wrapper is also licensed under Apache-2.0 (see `LICENSE`). This independent wrapper is not an official Terminal-Bench release. No task answers or private agent workflow are included.
