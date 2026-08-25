# Agent benchmark

This benchmark compares the same coding agent on paired isolated tasks:

- `control`: normal workflow, explicitly without `red-green-refactor-policy`;
- `treatment`: explicitly uses `$red-green-refactor-policy`.

Three small Python repositories cover whitespace normalization, strict input validation, and inventory guard clauses. Agents see the task and baseline tests, but not the acceptance tests used for scoring.

## Metrics

- **Task success:** visible and hidden acceptance tests pass.
- **Process score (0-100):** tests changed (10), valid RED with unchanged production code (40), GREEN after RED (30), full-suite verification after GREEN (20).
- **Overall score:** 60% task success plus 40% process score.
- **Diff metrics:** production churn and test lines added.
- **Measured test time:** duration of test commands recorded by the workspace runner; this is not total agent latency.

The instrumented `run_tests.py` stores command arguments, exit code, code/test hashes, duration, and bounded output. A failing run counts as RED only when tests changed, production is still at baseline, the output contains a test failure, and it is not a syntax or import error.

## Reproduce

Prepare fresh paired workspaces:

```text
python benchmarks/benchmark.py prepare --output benchmarks/.runs/local
```

Run one fresh agent in every generated workspace with the same model and reasoning settings. For Codex CLI:

```text
codex exec --ephemeral --sandbox workspace-write "Read AGENTS.md and TASK.md, complete the task, run the prescribed tests, and do not commit."
```

Then score all six workspaces:

```text
python benchmarks/benchmark.py score --output benchmarks/.runs/local
```

Use several repetitions and rotate run order before drawing broad conclusions. The bundled six-run benchmark is a smoke benchmark, not a statistically powered study.

## Recorded results

- [Codex paired-agent smoke benchmark — 2026-08-25](results/codex-2026-08-25.md)
