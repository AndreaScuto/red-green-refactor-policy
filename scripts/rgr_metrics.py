#!/usr/bin/env python3
"""Validate Red-Green-Refactor evidence and calculate transparent metrics."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _integer(value: object, label: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"{label} must be a non-negative integer")
    return value


def _phase(cycle: dict, name: str, index: int) -> dict:
    phase = cycle.get(name)
    if not isinstance(phase, dict):
        raise ValueError(f"cycles[{index}].{name} must be an object")
    if not isinstance(phase.get("command"), str) or not phase["command"].strip():
        raise ValueError(f"cycles[{index}].{name}.command must be a non-empty string")
    if not isinstance(phase.get("exit_code"), int) or isinstance(phase["exit_code"], bool):
        raise ValueError(f"cycles[{index}].{name}.exit_code must be an integer")
    duration = phase.get("duration_seconds")
    if not isinstance(duration, (int, float)) or isinstance(duration, bool) or duration < 0:
        raise ValueError(f"cycles[{index}].{name}.duration_seconds must be non-negative")
    _integer(phase.get("tests_run"), f"cycles[{index}].{name}.tests_run")
    return phase


def calculate(data: dict) -> dict:
    if not isinstance(data, dict):
        raise ValueError("evidence must be a JSON object")
    if data.get("schema_version") != 1:
        raise ValueError("schema_version must be 1")
    if not isinstance(data.get("change"), str) or not data["change"].strip():
        raise ValueError("change must be a non-empty string")
    cycles = data.get("cycles")
    if not isinstance(cycles, list) or not cycles:
        raise ValueError("cycles must be a non-empty array")

    details = []
    total_seconds = 0.0
    for index, cycle in enumerate(cycles):
        if not isinstance(cycle, dict):
            raise ValueError(f"cycles[{index}] must be an object")
        behavior = cycle.get("behavior")
        if not isinstance(behavior, str) or not behavior.strip():
            raise ValueError(f"cycles[{index}].behavior must be a non-empty string")
        red = _phase(cycle, "red", index)
        green = _phase(cycle, "green", index)
        refactor = _phase(cycle, "refactor", index)
        if not isinstance(red.get("failure_matches_intent"), bool):
            raise ValueError(f"cycles[{index}].red.failure_matches_intent must be boolean")
        if refactor.get("action") not in {"changed", "not-needed"}:
            raise ValueError(f"cycles[{index}].refactor.action must be changed or not-needed")

        checks = {
            "red_failed": red["exit_code"] != 0,
            "red_matched_intent": red["failure_matches_intent"],
            "green_passed": green["exit_code"] == 0,
            "refactor_verified": refactor["exit_code"] == 0,
            "same_target_command": red["command"] == green["command"],
        }
        weights = (25, 20, 25, 15, 5)
        cycle_score = sum(weight for weight, passed in zip(weights, checks.values()) if passed)
        total_seconds += sum(float(phase["duration_seconds"]) for phase in (red, green, refactor))
        details.append(
            {
                "behavior": behavior,
                "score_out_of_90": cycle_score,
                "compliant": cycle_score == 90,
                "checks": checks,
            }
        )

    full_suite = data.get("full_suite")
    full_suite_passed = False
    full_suite_tests = None
    if full_suite is not None:
        if not isinstance(full_suite, dict):
            raise ValueError("full_suite must be an object")
        for key in ("command", "exit_code", "duration_seconds", "tests_run"):
            if key not in full_suite:
                raise ValueError(f"full_suite.{key} is required")
        if not isinstance(full_suite["command"], str) or not full_suite["command"].strip():
            raise ValueError("full_suite.command must be a non-empty string")
        if not isinstance(full_suite["exit_code"], int) or isinstance(full_suite["exit_code"], bool):
            raise ValueError("full_suite.exit_code must be an integer")
        duration = full_suite["duration_seconds"]
        if not isinstance(duration, (int, float)) or isinstance(duration, bool) or duration < 0:
            raise ValueError("full_suite.duration_seconds must be non-negative")
        full_suite_tests = _integer(full_suite["tests_run"], "full_suite.tests_run")
        full_suite_passed = full_suite["exit_code"] == 0
        total_seconds += float(duration)

    mutation = data.get("mutation_checks")
    mutation_kill_rate = None
    if mutation is not None:
        if not isinstance(mutation, dict):
            raise ValueError("mutation_checks must be an object")
        killed = _integer(mutation.get("killed"), "mutation_checks.killed")
        total = _integer(mutation.get("total"), "mutation_checks.total")
        if killed > total:
            raise ValueError("mutation_checks.killed cannot exceed total")
        mutation_kill_rate = round(100 * killed / total, 2) if total else None

    diff = data.get("diff")
    if diff is not None:
        if not isinstance(diff, dict):
            raise ValueError("diff must be an object")
        allowed = {
            "production_lines_added",
            "production_lines_removed",
            "test_lines_added",
            "test_lines_removed",
        }
        unknown = set(diff) - allowed
        if unknown:
            raise ValueError(f"unknown diff fields: {', '.join(sorted(unknown))}")
        for key, value in diff.items():
            _integer(value, f"diff.{key}")

    average_cycle_score = sum(item["score_out_of_90"] for item in details) / len(details)
    score = round(average_cycle_score + (10 if full_suite_passed else 0), 2)
    compliant = sum(item["compliant"] for item in details)
    return {
        "schema_version": 1,
        "change": data["change"],
        "score": score,
        "cycles_total": len(details),
        "cycles_compliant": compliant,
        "cycle_compliance_rate": round(100 * compliant / len(details), 2),
        "full_suite_passed": full_suite_passed,
        "full_suite_tests": full_suite_tests,
        "mutation_kill_rate": mutation_kill_rate,
        "measured_duration_seconds": round(total_seconds, 3),
        "diff": diff,
        "cycle_details": details,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--min-score", type=float, default=100)
    args = parser.parse_args(argv)
    if not 0 <= args.min_score <= 100:
        parser.error("--min-score must be between 0 and 100")
    try:
        report = calculate(json.loads(args.evidence.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"invalid evidence: {error}", file=sys.stderr)
        return 2
    rendered = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0 if report["score"] >= args.min_score else 1


if __name__ == "__main__":
    raise SystemExit(main())
