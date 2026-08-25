import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "rgr_metrics.py"
SPEC = importlib.util.spec_from_file_location("rgr_metrics", SCRIPT)
METRICS = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(METRICS)


def evidence():
    phase = {"command": "python -m unittest test_x.py", "duration_seconds": 0.1, "tests_run": 2}
    return {
        "schema_version": 1,
        "change": "Handle x",
        "cycles": [
            {
                "behavior": "x is handled",
                "red": {**phase, "exit_code": 1, "failure_matches_intent": True},
                "green": {**phase, "exit_code": 0},
                "refactor": {**phase, "exit_code": 0, "action": "not-needed"},
            }
        ],
        "full_suite": {
            "command": "python -m unittest",
            "exit_code": 0,
            "duration_seconds": 0.2,
            "tests_run": 8,
        },
        "mutation_checks": {"killed": 1, "total": 1},
    }


class MetricsTests(unittest.TestCase):
    def test_complete_cycle_scores_100(self):
        report = METRICS.calculate(evidence())
        self.assertEqual(100, report["score"])
        self.assertEqual(100, report["cycle_compliance_rate"])
        self.assertEqual(100, report["mutation_kill_rate"])

    def test_unrelated_red_failure_is_not_compliant(self):
        data = evidence()
        data["cycles"][0]["red"]["failure_matches_intent"] = False
        report = METRICS.calculate(data)
        self.assertEqual(80, report["score"])
        self.assertEqual(0, report["cycles_compliant"])

    def test_missing_full_suite_costs_ten_points(self):
        data = evidence()
        del data["full_suite"]
        self.assertEqual(90, METRICS.calculate(data)["score"])

    def test_rejects_missing_phase(self):
        data = evidence()
        del data["cycles"][0]["green"]
        with self.assertRaisesRegex(ValueError, "green"):
            METRICS.calculate(data)

    def test_rejects_non_object_evidence(self):
        with self.assertRaisesRegex(ValueError, "JSON object"):
            METRICS.calculate([])

    def test_rejects_impossible_mutation_count(self):
        data = evidence()
        data["mutation_checks"] = {"killed": 2, "total": 1}
        with self.assertRaisesRegex(ValueError, "cannot exceed"):
            METRICS.calculate(data)

    def test_cli_threshold_returns_failure_for_partial_evidence(self):
        data = evidence()
        del data["full_suite"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "evidence.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(path), "--min-score", "100"],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(1, result.returncode)
        self.assertEqual(90, json.loads(result.stdout)["score"])


if __name__ == "__main__":
    unittest.main()
