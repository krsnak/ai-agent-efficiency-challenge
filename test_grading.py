"""Regression tests for official grading evidence. No Docker or network."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch, Mock

import challenge as c


class Evidence(unittest.TestCase):
    def evidence(self, reward, statuses, **summary_overrides):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "reward.txt").write_text(str(reward))
            summary = {"tests": len(statuses), "passed": statuses.count("passed"),
                       "failed": statuses.count("failed")}
            summary.update(summary_overrides)
            (d / "ctrf.json").write_text(json.dumps({"results": {
                "summary": summary, "tests": [{"status": x} for x in statuses]}}))
            return c.read_grading_evidence(d / "reward.txt", d / "ctrf.json")

    def test_post_test_crash_official_zero(self):
        self.assertEqual(self.evidence(0, ["passed"] * 7),
                         {"reward": 0, "test_counts": {"total": 7, "passed": 7, "failed": 0}})

    def test_normal_pass(self):
        self.assertEqual(self.evidence(1, ["passed"])["reward"], 1)

    def test_normal_failure(self):
        self.assertEqual(self.evidence(0, ["passed", "failed"])["reward"], 0)

    def test_failure_with_skip(self):
        self.assertEqual(self.evidence(0, ["failed", "skipped"])["reward"], 0)

    def test_inconsistent_positive(self):
        with self.assertRaises(RuntimeError):
            self.evidence(1, ["passed", "failed"])

    def test_skip_only_zero_is_not_complete(self):
        with self.assertRaises(RuntimeError):
            self.evidence(0, ["skipped"])

    def test_summary_record_disagreement(self):
        with self.assertRaises(RuntimeError):
            self.evidence(0, ["passed", "failed"], passed=2, failed=0)

    def test_invalid_record_status(self):
        with self.assertRaises(RuntimeError):
            self.evidence(0, ["passed", "invented"], failed=1)

    def test_invalid_evidence(self):
        for reward, statuses, summary in [
            ("nan", ["passed"], {}), (2, ["passed"], {}),
            (0, [], {}), (0, ["passed"], {"tests": 2}),
            (1, ["passed"], {"passed": True}),
            (0, ["failed"], {"failed": -1}),
        ]:
            with self.subTest(reward=reward, statuses=statuses, summary=summary):
                with self.assertRaises(RuntimeError):
                    self.evidence(reward, statuses, **summary)

    def test_missing_and_malformed_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            reward, ctrf = d / "reward.txt", d / "ctrf.json"
            with self.assertRaises(RuntimeError):
                c.read_grading_evidence(reward, ctrf)
            reward.write_text("0")
            for bad in ["not JSON", "{}", '{"results":null}']:
                ctrf.write_text(bad)
                with self.assertRaises(RuntimeError):
                    c.read_grading_evidence(reward, ctrf)


class Grade(unittest.TestCase):
    def grade(self, verifier_exit=0, reward=0, statuses=("passed",) * 7,
              copy_exit=0, timeout=False):
        with tempfile.TemporaryDirectory() as tmp:
            evidence = Path(tmp) / "evidence"
            def docker(*args, **kwargs):
                if args[0] == "cp" and ":/logs/verifier/" in str(args[1]):
                    dest = Path(args[2])
                    if dest.name == "reward.txt":
                        dest.write_text(str(reward))
                    else:
                        dest.write_text(json.dumps({"results": {"summary": {
                            "tests": len(statuses), "passed": statuses.count("passed"),
                            "failed": statuses.count("failed")},
                            "tests": [{"status": s} for s in statuses]}}))
                        return Mock(returncode=copy_exit)
                return Mock(returncode=0)
            verifier = Mock(returncode=verifier_exit)
            run = {"run_id": "test-run"}
            with patch.object(c, "fetch"), patch.object(c, "docker", side_effect=docker),                  patch.object(c, "owned_container"), patch.object(c, "remove_container") as cleanup,                  patch.object(c, "container_args", return_value=["run"]),                  patch.object(c.subprocess, "run", return_value=verifier,
                              side_effect=subprocess.TimeoutExpired("verifier", 900) if timeout else None):
                try:
                    return c.grade(run, "headless-terminal", "candidate", evidence)
                finally:
                    cleanup.assert_called_once()

    def test_zero_after_complete_tests_is_graded(self):
        row = self.grade()
        self.assertEqual(row["status"], "graded")
        self.assertEqual(row["reward"], 0)
        self.assertEqual(row["test_counts"]["passed"], 7)
        self.assertEqual(row["verifier_exit"], 0)

    def test_nonzero_verifier_transport_not_graded(self):
        with self.assertRaises(RuntimeError):
            self.grade(verifier_exit=125, reward=1, statuses=("passed",))

    def test_failed_report_copy_not_graded(self):
        with self.assertRaises(RuntimeError):
            self.grade(reward=1, statuses=("passed",), copy_exit=1)

    def test_verifier_timeout_not_graded(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            self.grade(timeout=True)


if __name__ == "__main__":
    unittest.main()
