---
name: red-green-refactor-policy
description: Enforce evidence-based Red-Green-Refactor development for bug fixes, features, and behavior-preserving code changes. Use when a coding agent must implement or refactor production code with observable test-first proof; do not use for documentation-only edits, generated files, or explicitly disposable spikes.
---

# Red-Green-Refactor Policy

Apply one small, observable cycle at a time. Preserve the user's scope and the repository's existing test tools; do not introduce a framework when the current runner can express the behavior.

## Establish the contract

Before editing production code:

1. Read the relevant implementation, callers, nearby tests, and repository instructions.
2. State the next externally observable behavior in one sentence.
3. Find the narrowest existing test command that can prove it.
4. Record the starting test count and suite status when practical. Existing unrelated failures are baseline evidence, not permission to hide new failures.

If the requested change has no observable behavior, explain why a test is inappropriate and mark the work `not-applicable`. Do not claim Red-Green-Refactor compliance for that change.

## RED - prove the gap

- Add or change the smallest test that expresses the requested behavior.
- Run that test before changing production code.
- Accept RED only when the test fails for the intended missing behavior. A syntax error, broken fixture, environment failure, or unrelated assertion is not valid RED.
- If the test passes, determine whether the behavior already exists or the test is ineffective. Do not edit production merely to manufacture a cycle.
- Capture the command, exit code, relevant failure, test counts, and duration when available.

Production edits before valid RED are prohibited except for the smallest test-enabling seam when the behavior cannot otherwise be observed. Identify that exception explicitly and keep it behavior-preserving.

## GREEN - make only RED pass

- Make the smallest production change that satisfies the failing test.
- Avoid unrelated cleanup, speculative abstractions, and new dependencies.
- Re-run the same targeted command. GREEN requires exit code zero and the new test passing.
- Then run the nearest affected suite. Run the full suite when its cost and environment make that practical.

Do not weaken, skip, or delete the new test to obtain GREEN. Never update an expected value unless the requested contract actually changed.

## REFACTOR - improve under green

- Refactor only while tests are green. Remove duplication or clarify names and structure without changing behavior.
- It is valid to record `not-needed` when the green implementation is already the clearest minimal design.
- Re-run the targeted and affected suites after any refactor. A refactor is complete only with a passing verification command.
- If verification fails, revert or repair the refactor before continuing.

Start another RED for the next behavior. Do not batch several unproven behaviors into one large cycle.

## Evidence and metrics

At handoff, report facts rather than merely saying "TDD followed":

- cycles completed and compliant;
- RED failures matching intent;
- GREEN and post-refactor pass rates;
- targeted and full-suite test counts/results;
- mutation checks, coverage delta, durations, and code/test diff when available;
- exclusions, baseline failures, and skipped full-suite runs with reasons.

For a machine-checkable report, read [references/evidence-format.md](references/evidence-format.md), create the evidence JSON, then run:

```text
python scripts/rgr_metrics.py evidence.json --output rgr-report.json --min-score 100
```

The score measures process evidence, not code quality. Never invent unavailable counts, coverage, timings, or phase results. Omit optional metrics and explain the omission.

## Completion gate

Do not present the coding change as complete unless each applicable behavior has valid RED, GREEN, and verified REFACTOR evidence; affected tests pass; and any unresolved baseline failure is disclosed. If the user directs a different workflow, follow their direction but report the policy deviation instead of claiming compliance.
