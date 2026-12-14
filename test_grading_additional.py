"""Additional independent negative cases from mutation analysis."""
import json
from pathlib import Path
import tempfile
import unittest
import challenge as c

class AdditionalEvidence(unittest.TestCase):
    def check_rejected(self, statuses, counts):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "reward.txt").write_text("0")
            (d / "ctrf.json").write_text(json.dumps({"results": {
                "summary": counts, "tests": [{"status": x} for x in statuses]}}))
            with self.assertRaises(RuntimeError):
                c.read_grading_evidence(d / "reward.txt", d / "ctrf.json")

    def test_unknown_status_with_consistent_pass_fail_counts(self):
        self.check_rejected(["failed", "invented"], {"tests": 2, "passed": 0, "failed": 1})

    def test_optional_summary_contradiction(self):
        self.check_rejected(["failed", "skipped"], {"tests": 2, "passed": 0, "failed": 1, "skipped": 0})

    def test_optional_summary_wrong_type(self):
        self.check_rejected(["failed"], {"tests": 1, "passed": 0, "failed": 1, "skipped": False})
