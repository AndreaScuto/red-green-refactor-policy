# Red-Green-Refactor Policy

A Codex skill that turns Red-Green-Refactor from a claim into an evidence-based development policy for coding agents.

It requires an intentional failing test before production changes, the smallest implementation that makes it pass, and a verified behavior-preserving refactor. The included zero-dependency metrics tool validates phase evidence and reports process compliance separately from mutation effectiveness, diff size, timings, and suite results.

## Install

Copy or clone this directory into your Codex skills directory:

```text
~/.codex/skills/red-green-refactor-policy/
```

Then invoke it explicitly with `$red-green-refactor-policy`, or let Codex select it automatically for test-first coding work.

## Verify

Python 3.9+ is sufficient; no third-party packages are required.

```text
python -m unittest discover -s tests -v
python evals/run_demo.py --evidence evals/results/demo-evidence.json
python scripts/rgr_metrics.py evals/results/demo-evidence.json --output evals/results/demo-report.json --min-score 100
```

The demo creates an isolated temporary project and executes an actual RED failure, GREEN pass, refactor verification, full-suite run, and mutation check.

For paired real-agent evaluation with hidden acceptance tests, see [benchmarks/README.md](benchmarks/README.md).

## Metrics

- Process score: 0-100 from observable phase evidence.
- Cycle compliance: percentage of cycles satisfying every RED/GREEN/REFACTOR gate.
- Mutation kill rate: whether the new test detects reintroduced behavior.
- Full-suite status and test count.
- Measured phase duration and production/test diff size.

The score is deliberately not a quality score. Reviewability, correctness, test design, coverage, and maintainability still require engineering judgment.

## License

MIT
