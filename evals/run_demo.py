#!/usr/bin/env python3
"""Run a real, isolated Red-Green-Refactor cycle and emit its evidence."""

from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path


INITIAL = """def normalize_username(username):
    normalized = username.strip()
    return normalized
"""
GREEN = """def normalize_username(username):
    normalized = username.strip()
    normalized = normalized.lower()
    return normalized
"""
REFACTORED = """def normalize_username(username):
    return username.strip().lower()
"""
TESTS = """import unittest
from usernames import normalize_username


class UsernameTests(unittest.TestCase):
    def test_strips_whitespace(self):
        self.assertEqual("alice", normalize_username("  alice "))

    def test_normalizes_case(self):
        self.assertEqual("alice", normalize_username("Alice"))


if __name__ == "__main__":
    unittest.main()
"""
OLD_TESTS = """import unittest
from usernames import normalize_username


class UsernameTests(unittest.TestCase):
    def test_strips_whitespace(self):
        self.assertEqual("alice", normalize_username("  alice "))


if __name__ == "__main__":
    unittest.main()
"""


def run(directory: Path, selector: str) -> tuple[dict, str]:
    command = [sys.executable, "-m", "unittest", selector]
    started = time.perf_counter()
    result = subprocess.run(command, cwd=directory, capture_output=True, text=True, check=False)
    duration = time.perf_counter() - started
    output = result.stdout + result.stderr
    match = re.search(r"Ran (\d+) tests?", output)
    return {
        "command": "python -m unittest " + selector,
        "exit_code": result.returncode,
        "duration_seconds": round(duration, 3),
        "tests_run": int(match.group(1)) if match else 0,
    }, output


def changed_lines(before: str, after: str) -> tuple[int, int]:
    diff = list(difflib.ndiff(before.splitlines(), after.splitlines()))
    return sum(line.startswith("+ ") for line in diff), sum(line.startswith("- ") for line in diff)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="rgr-demo-") as temporary:
        directory = Path(temporary)
        source = directory / "usernames.py"
        tests = directory / "test_usernames.py"
        source.write_text(INITIAL, encoding="utf-8")
        tests.write_text(TESTS, encoding="utf-8")

        red, red_output = run(directory, "test_usernames.UsernameTests.test_normalizes_case")
        if red["exit_code"] == 0 or "'alice' != 'Alice'" not in red_output:
            raise RuntimeError("demo did not reach RED for the intended assertion")
        red["failure_matches_intent"] = True

        source.write_text(GREEN, encoding="utf-8")
        green, _ = run(directory, "test_usernames.UsernameTests.test_normalizes_case")
        if green["exit_code"] != 0:
            raise RuntimeError("demo did not reach GREEN")

        source.write_text(REFACTORED, encoding="utf-8")
        refactor, _ = run(directory, "test_usernames.UsernameTests.test_normalizes_case")
        refactor["action"] = "changed"
        full_suite, _ = run(directory, "discover")
        if refactor["exit_code"] != 0 or full_suite["exit_code"] != 0:
            raise RuntimeError("post-refactor verification failed")

        source.write_text(INITIAL, encoding="utf-8")
        mutation, _ = run(directory, "test_usernames.UsernameTests.test_normalizes_case")
        production_added, production_removed = changed_lines(INITIAL, REFACTORED)
        test_added, test_removed = changed_lines(OLD_TESTS, TESTS)
        evidence = {
            "schema_version": 1,
            "change": "Normalize mixed-case usernames to lowercase",
            "cycles": [
                {
                    "behavior": "Mixed-case usernames become lowercase",
                    "red": red,
                    "green": green,
                    "refactor": refactor,
                }
            ],
            "full_suite": full_suite,
            "mutation_checks": {"killed": int(mutation["exit_code"] != 0), "total": 1},
            "diff": {
                "production_lines_added": production_added,
                "production_lines_removed": production_removed,
                "test_lines_added": test_added,
                "test_lines_removed": test_removed,
            },
            "notes": ["Evaluation ran in an isolated temporary Python project."],
        }
        args.evidence.parent.mkdir(parents=True, exist_ok=True)
        args.evidence.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(args.evidence)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
