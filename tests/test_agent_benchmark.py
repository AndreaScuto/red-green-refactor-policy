import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "benchmarks" / "benchmark.py"
SPEC = importlib.util.spec_from_file_location("agent_benchmark", SCRIPT)
BENCHMARK = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(BENCHMARK)


class AgentBenchmarkTests(unittest.TestCase):
    def test_valid_red_green_full_suite_scores_100(self):
        events = [
            {"exit_code": 0, "production_hash": "p0", "test_hash": "t0", "args": []},
            {
                "exit_code": 1,
                "production_hash": "p0",
                "test_hash": "t1",
                "args": ["tests.test_feature"],
                "output": "FAIL: test_new_behavior",
            },
            {"exit_code": 0, "production_hash": "p1", "test_hash": "t1", "args": ["tests.test_feature"]},
            {"exit_code": 0, "production_hash": "p1", "test_hash": "t1", "args": []},
        ]
        result = BENCHMARK.analyze_events(events, "p0", "t0")
        self.assertEqual(100, result["process_score"])
        self.assertTrue(result["valid_red"])
        self.assertTrue(result["green_after_red"])
        self.assertTrue(result["full_suite_after_green"])

    def test_production_edit_before_failure_is_not_red(self):
        events = [
            {
                "exit_code": 1,
                "production_hash": "p1",
                "test_hash": "t1",
                "args": [],
                "output": "FAIL: test_new_behavior",
            },
            {"exit_code": 0, "production_hash": "p1", "test_hash": "t1", "args": []},
        ]
        result = BENCHMARK.analyze_events(events, "p0", "t0")
        self.assertEqual(10, result["process_score"])
        self.assertFalse(result["valid_red"])

    def test_syntax_error_is_not_valid_red(self):
        events = [
            {
                "exit_code": 1,
                "production_hash": "p0",
                "test_hash": "t1",
                "args": [],
                "output": "SyntaxError: invalid syntax",
            }
        ]
        result = BENCHMARK.analyze_events(events, "p0", "t0")
        self.assertFalse(result["valid_red"])
        self.assertEqual(10, result["process_score"])

    def test_prepared_workspace_does_not_contain_hidden_tests(self):
        case = {
            "id": "sample",
            "task": "Implement the behavior.",
            "production_file": "feature.py",
            "production": "def value():\n    return 1\n",
            "visible_test_file": "tests/test_feature.py",
            "visible_tests": "import unittest\n",
            "hidden_tests": "SECRET_ACCEPTANCE_SENTINEL",
        }
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            BENCHMARK.prepare_workspace(case, workspace, "control")
            contents = "\n".join(
                path.read_text(encoding="utf-8")
                for path in workspace.rglob("*")
                if path.is_file()
            )
        self.assertNotIn("SECRET_ACCEPTANCE_SENTINEL", contents)
        self.assertIn("Do not use red-green-refactor-policy", contents)

    def test_prepared_workspace_baseline_runner_passes(self):
        case = BENCHMARK.CASES[0]
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            BENCHMARK.prepare_workspace(case, workspace, "control")
            result = subprocess.run(
                [sys.executable, "run_tests.py"],
                cwd=workspace,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
