# Evidence format

Use JSON with `schema_version: 1`. One entry in `cycles` represents one observable behavior.

```json
{
  "schema_version": 1,
  "change": "Normalize usernames to lowercase",
  "cycles": [
    {
      "behavior": "Mixed-case usernames become lowercase",
      "red": {
        "command": "python -m unittest test_usernames.py",
        "exit_code": 1,
        "duration_seconds": 0.08,
        "tests_run": 2,
        "failure_matches_intent": true
      },
      "green": {
        "command": "python -m unittest test_usernames.py",
        "exit_code": 0,
        "duration_seconds": 0.06,
        "tests_run": 2
      },
      "refactor": {
        "action": "changed",
        "command": "python -m unittest test_usernames.py",
        "exit_code": 0,
        "duration_seconds": 0.06,
        "tests_run": 2
      }
    }
  ],
  "full_suite": {
    "command": "python -m unittest",
    "exit_code": 0,
    "tests_run": 18,
    "duration_seconds": 0.31
  },
  "mutation_checks": {"killed": 1, "total": 1},
  "diff": {
    "production_lines_added": 1,
    "production_lines_removed": 2,
    "test_lines_added": 4,
    "test_lines_removed": 0
  },
  "notes": []
}
```

## Required fields

- Top level: `schema_version`, `change`, and a non-empty `cycles` array.
- Every cycle: non-empty `behavior`; `red`, `green`, and `refactor` objects.
- Every phase: non-empty `command`, integer `exit_code`, non-negative `duration_seconds`, and non-negative integer `tests_run`.
- RED also requires boolean `failure_matches_intent`.
- REFACTOR requires `action` equal to `changed` or `not-needed`.
- `full_suite` is optional. When omitted, its ten score points are not awarded.

Optional `mutation_checks` and `diff` values must be non-negative integers. `killed` cannot exceed `total`.

## Score

Each cycle contributes 90 points:

| Evidence | Points |
| --- | ---: |
| RED command exits non-zero | 25 |
| RED failure matches the intended behavior | 20 |
| GREEN command exits zero | 25 |
| REFACTOR verification exits zero | 15 |
| RED and GREEN use the same targeted command | 5 |

A passing full suite contributes the remaining 10 points. The final score is the average cycle score plus the full-suite score, capped at 100. A cycle is compliant only when it earns all 90 cycle points. The report keeps process compliance, mutation effectiveness, diff size, and timings separate so one metric cannot conceal another.
