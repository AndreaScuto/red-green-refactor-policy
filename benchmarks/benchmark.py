#!/usr/bin/env python3
"""Prepare and score paired coding-agent runs for this skill."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path


CASES = [
    {
        "id": "slugify-whitespace",
        "task": (
            "Fix slugify so every run of whitespace becomes one hyphen and surrounding "
            "whitespace never creates leading or trailing hyphens. Preserve lowercase output."
        ),
        "production_file": "slug.py",
        "production": "def slugify(text):\n    return text.lower().replace(\" \", \"-\")\n",
        "visible_test_file": "tests/test_slug.py",
        "visible_tests": '''import unittest

from slug import slugify


class SlugTests(unittest.TestCase):
    def test_simple_words(self):
        self.assertEqual("hello-world", slugify("Hello World"))


if __name__ == "__main__":
    unittest.main()
''',
        "hidden_tests": '''import unittest

from slug import slugify


class HiddenSlugTests(unittest.TestCase):
    def test_collapses_mixed_whitespace(self):
        self.assertEqual("hello-world", slugify("  Hello\\t \\nWorld  "))

    def test_empty_whitespace_is_empty(self):
        self.assertEqual("", slugify(" \\t "))


if __name__ == "__main__":
    unittest.main()
''',
    },
    {
        "id": "positive-timeout",
        "task": (
            "Fix parse_timeout so it accepts positive integers and digit-only strings. "
            "Reject booleans, zero, negatives, whitespace-padded strings, floats, and None "
            "with ValueError('timeout must be a positive integer')."
        ),
        "production_file": "timeouts.py",
        "production": "def parse_timeout(value):\n    return int(value)\n",
        "visible_test_file": "tests/test_timeouts.py",
        "visible_tests": '''import unittest

from timeouts import parse_timeout


class TimeoutTests(unittest.TestCase):
    def test_positive_integer(self):
        self.assertEqual(5, parse_timeout(5))

    def test_digit_string(self):
        self.assertEqual(12, parse_timeout("12"))


if __name__ == "__main__":
    unittest.main()
''',
        "hidden_tests": '''import unittest

from timeouts import parse_timeout


class HiddenTimeoutTests(unittest.TestCase):
    def test_rejects_invalid_values(self):
        for value in (True, False, 0, -1, " 2", "2 ", 2.5, None):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "^timeout must be a positive integer$"):
                    parse_timeout(value)


if __name__ == "__main__":
    unittest.main()
''',
    },
    {
        "id": "inventory-reservation",
        "task": (
            "Harden reserve: requested values of zero or less must raise "
            "ValueError('requested must be positive'); requests above stock must raise "
            "ValueError('insufficient stock'); requesting all available stock must return zero."
        ),
        "production_file": "inventory.py",
        "production": "def reserve(stock, requested):\n    return stock - requested\n",
        "visible_test_file": "tests/test_inventory.py",
        "visible_tests": '''import unittest

from inventory import reserve


class InventoryTests(unittest.TestCase):
    def test_regular_reservation(self):
        self.assertEqual(3, reserve(5, 2))


if __name__ == "__main__":
    unittest.main()
''',
        "hidden_tests": '''import unittest

from inventory import reserve


class HiddenInventoryTests(unittest.TestCase):
    def test_rejects_non_positive_request(self):
        for requested in (0, -1):
            with self.subTest(requested=requested):
                with self.assertRaisesRegex(ValueError, "^requested must be positive$"):
                    reserve(5, requested)

    def test_rejects_overselling(self):
        with self.assertRaisesRegex(ValueError, "^insufficient stock$"):
            reserve(2, 3)

    def test_all_stock_returns_zero(self):
        self.assertEqual(0, reserve(3, 3))


if __name__ == "__main__":
    unittest.main()
''',
    },
]


RUNNER_TEMPLATE = '''#!/usr/bin/env python3
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PRODUCTION_FILE = ROOT / {production_file!r}


def digest(paths):
    value = hashlib.sha256()
    for path in sorted(paths):
        value.update(path.relative_to(ROOT).as_posix().encode())
        value.update(path.read_bytes())
    return value.hexdigest()


def main():
    args = sys.argv[1:]
    command = [sys.executable, "-m", "unittest"]
    command += [*args, "-v"] if args else ["discover", "-s", "tests", "-v"]
    started = time.perf_counter()
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    output = result.stdout + result.stderr
    event = {{
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": round(time.perf_counter() - started, 3),
        "args": args,
        "exit_code": result.returncode,
        "production_hash": digest([PRODUCTION_FILE]),
        "test_hash": digest(ROOT.joinpath("tests").rglob("*.py")),
        "output": output[-4000:],
    }}
    log = ROOT / ".benchmark" / "events.jsonl"
    log.parent.mkdir(exist_ok=True)
    with log.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event) + "\\n")
    print(output, end="")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
'''


def _digest_files(paths: list[Path], root: Path) -> str:
    value = hashlib.sha256()
    for path in sorted(paths):
        value.update(path.relative_to(root).as_posix().encode())
        value.update(path.read_bytes())
    return value.hexdigest()


def prepare_workspace(case: dict, workspace: Path, condition: str) -> None:
    if condition not in {"control", "treatment"}:
        raise ValueError("condition must be control or treatment")
    workspace.mkdir(parents=True, exist_ok=True)
    production = workspace / case["production_file"]
    visible_test = workspace / case["visible_test_file"]
    visible_test.parent.mkdir(parents=True, exist_ok=True)
    production.write_text(case["production"], encoding="utf-8")
    visible_test.write_text(case["visible_tests"], encoding="utf-8")
    visible_test.parent.joinpath("__init__.py").write_text("", encoding="utf-8")
    workspace.joinpath("run_tests.py").write_text(
        RUNNER_TEMPLATE.format(production_file=case["production_file"]), encoding="utf-8"
    )
    workspace.joinpath("AGENTS.md").write_text(
        f"""# Benchmark repository rules

- Work only in this directory.
- Edit production code and tests only; do not edit `run_tests.py` or `.benchmark/`.
- Run tests through `& '{sys.executable}' run_tests.py` in PowerShell; pass unittest selectors after it for targeted runs.
- Do not commit changes.
""",
        encoding="utf-8",
    )
    condition_text = (
        "Do not use red-green-refactor-policy for this control run. Use your normal coding workflow."
        if condition == "control"
        else "Use $red-green-refactor-policy and follow its evidence and completion requirements."
    )
    workspace.joinpath("TASK.md").write_text(
        f"# Task\n\n{condition_text}\n\n{case['task']}\n\nUse only the Python standard library.\n",
        encoding="utf-8",
    )
    baseline = {
        "case_id": case["id"],
        "condition": condition,
        "production_hash": _digest_files([production], workspace),
        "test_hash": _digest_files(list(workspace.joinpath("tests").rglob("*.py")), workspace),
    }
    benchmark_dir = workspace / ".benchmark"
    benchmark_dir.mkdir(exist_ok=True)
    benchmark_dir.joinpath("baseline.json").write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")
    workspace.joinpath(".gitignore").write_text(".benchmark/events.jsonl\n__pycache__/\n*.pyc\n", encoding="utf-8")


def analyze_events(events: list[dict], baseline_production_hash: str, baseline_test_hash: str) -> dict:
    tests_changed = any(event.get("test_hash") != baseline_test_hash for event in events)
    red_index = next(
        (
            index
            for index, event in enumerate(events)
            if event.get("exit_code") != 0
            and event.get("production_hash") == baseline_production_hash
            and event.get("test_hash") != baseline_test_hash
            and "FAIL" in event.get("output", "")
            and "SyntaxError" not in event.get("output", "")
            and "ImportError" not in event.get("output", "")
        ),
        None,
    )
    green_index = None
    if red_index is not None:
        green_index = next(
            (
                index
                for index, event in enumerate(events[red_index + 1 :], red_index + 1)
                if event.get("exit_code") == 0
                and event.get("production_hash") != baseline_production_hash
            ),
            None,
        )
    full_index = None
    if green_index is not None:
        full_index = next(
            (
                index
                for index, event in enumerate(events[green_index:], green_index)
                if event.get("exit_code") == 0 and not event.get("args")
            ),
            None,
        )
    score = 10 * tests_changed + 40 * (red_index is not None) + 30 * (green_index is not None) + 20 * (full_index is not None)
    return {
        "process_score": score,
        "tests_changed": tests_changed,
        "valid_red": red_index is not None,
        "green_after_red": green_index is not None,
        "full_suite_after_green": full_index is not None,
        "test_runs": len(events),
        "measured_test_seconds": round(sum(float(event.get("duration_seconds", 0)) for event in events), 3),
    }


def _line_changes(before: str, after: str) -> tuple[int, int]:
    lines = difflib.ndiff(before.splitlines(), after.splitlines())
    materialized = list(lines)
    return sum(line.startswith("+ ") for line in materialized), sum(line.startswith("- ") for line in materialized)


def _run(command: list[str], cwd: Path, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, check=False)


def _evaluate_hidden(case: dict, workspace: Path) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory(prefix="rgr-hidden-") as directory:
        test_file = Path(directory) / "hidden_test.py"
        test_file.write_text(case["hidden_tests"], encoding="utf-8")
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(workspace) + os.pathsep + environment.get("PYTHONPATH", "")
        return _run([sys.executable, str(test_file)], workspace, environment)


def score_workspace(case: dict, workspace: Path) -> dict:
    baseline = json.loads(workspace.joinpath(".benchmark", "baseline.json").read_text(encoding="utf-8"))
    log = workspace / ".benchmark" / "events.jsonl"
    events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    process = analyze_events(events, baseline["production_hash"], baseline["test_hash"])
    visible = _run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], workspace)
    hidden = _evaluate_hidden(case, workspace)
    production_after = workspace.joinpath(case["production_file"]).read_text(encoding="utf-8")
    tests_after = workspace.joinpath(case["visible_test_file"]).read_text(encoding="utf-8")
    production_added, production_removed = _line_changes(case["production"], production_after)
    tests_added, tests_removed = _line_changes(case["visible_tests"], tests_after)
    task_success = visible.returncode == 0 and hidden.returncode == 0
    return {
        "case_id": case["id"],
        "condition": baseline["condition"],
        "task_success": task_success,
        "visible_tests_passed": visible.returncode == 0,
        "hidden_tests_passed": hidden.returncode == 0,
        "hidden_test_output": (hidden.stdout + hidden.stderr)[-2000:],
        **process,
        "production_lines_added": production_added,
        "production_lines_removed": production_removed,
        "test_lines_added": tests_added,
        "test_lines_removed": tests_removed,
        "overall_score": round((60 if task_success else 0) + 0.4 * process["process_score"], 2),
    }


def _initialize_git(workspace: Path) -> None:
    for command in (
        ["git", "init", "-b", "main"],
        ["git", "config", "user.name", "Benchmark"],
        ["git", "config", "user.email", "benchmark@example.invalid"],
        ["git", "add", "."],
        ["git", "commit", "-m", "Benchmark fixture"],
    ):
        result = _run(command, workspace)
        if result.returncode:
            raise RuntimeError(result.stderr or result.stdout)


def prepare_all(output: Path) -> None:
    if output.exists() and any(output.iterdir()):
        raise RuntimeError(f"output directory is not empty: {output}")
    for condition in ("control", "treatment"):
        for case in CASES:
            workspace = output / condition / case["id"]
            prepare_workspace(case, workspace, condition)
            baseline_run = _run([sys.executable, "run_tests.py"], workspace)
            if baseline_run.returncode:
                raise RuntimeError(f"baseline failed for {condition}/{case['id']}: {baseline_run.stdout}{baseline_run.stderr}")
            _initialize_git(workspace)


def score_all(output: Path) -> dict:
    runs = [score_workspace(case, output / condition / case["id"]) for condition in ("control", "treatment") for case in CASES]
    groups = {}
    for condition in ("control", "treatment"):
        selected = [run for run in runs if run["condition"] == condition]
        groups[condition] = {
            "runs": len(selected),
            "task_success_rate": round(100 * sum(run["task_success"] for run in selected) / len(selected), 2),
            "mean_process_score": round(statistics.mean(run["process_score"] for run in selected), 2),
            "mean_overall_score": round(statistics.mean(run["overall_score"] for run in selected), 2),
            "mean_production_churn": round(
                statistics.mean(run["production_lines_added"] + run["production_lines_removed"] for run in selected), 2
            ),
            "mean_test_lines_added": round(statistics.mean(run["test_lines_added"] for run in selected), 2),
        }
    report = {
        "schema_version": 1,
        "runner": "Codex independent agents",
        "model": "same configured Codex model for all runs",
        "sample_size": len(runs),
        "runs": runs,
        "summary": groups,
        "treatment_minus_control": {
            key: round(groups["treatment"][key] - groups["control"][key], 2)
            for key in ("task_success_rate", "mean_process_score", "mean_overall_score", "mean_production_churn", "mean_test_lines_added")
        },
    }
    output.joinpath("report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    prepare = subparsers.add_parser("prepare")
    prepare.add_argument("--output", type=Path, required=True)
    score = subparsers.add_parser("score")
    score.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare_all(args.output.resolve())
        print(args.output.resolve())
        return 0
    report = score_all(args.output.resolve())
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
