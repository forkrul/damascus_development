# Feature Specification: Independent Proof & Test-Integrity Audit in `hone`

**Feature Branch**: `feat/hone-proof-test-integrity-audit`
**Created**: 2026-12-11
**Status**: Tempered (A++ — Round 2)
**Input**: `.prd/002_hone-proof-test-integrity-audit.md`

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Dual-Trace Conformance & Fake-Green Test-Integrity Audit in `hone` (Priority: P1)

As a maintainer running `hone` on a green implementation diff, I want `critic-a` (Conformance) and `review-judge` to verify both the production implementation and the test assertions that claim to prove each `FR-NNN` and `INV-NNN`, so fake-green tests cannot pass adversarial review.

**Why this priority**: Tests written under pressure or mocked overly broadly can leave production bugs passing green; requiring `critic-a` to audit test integrity closes the gap between "tests pass" and "requirements are falsifiably proven."

**Independent Test**: Verify `skills/hone/SKILL.md`, `agents/hone-critic.md`, and `agents/review-judge.md` enforce dual-trace conformance (`prod file:line + falsifying test assertion file:line`), classify all four fake-green defect classes as `BLOCKING` with concrete repros, and stay within line/model-agnosticism budgets.

**Acceptance Scenarios**:

1. **Given** `skills/hone/SKILL.md`, **When** `critic-a` runs its active procedure, **Then** every `FR-NNN` and `INV-NNN` trace cites both implementing production `file:line` and falsifying test assertion `file:line`, and missing either half or any fake-green defect (mocked-out SUT, assertion-free/tautological test, weakened/skipped `INV-NNN` property test, or existence-only E2E/QA check) is classified `BLOCKING` with a repro.
2. **Given** `agents/hone-critic.md` and `agents/review-judge.md`, **When** a critic omits its mandatory procedure artifact (for `hone` conformance, the dual `prod + test assertion` trace), **Then** `review-judge` discards the opinion while preserving `temper` artifact rules and `model: inherit`.

---

### User Story 2 - Seeded Fake-Green Eval Case & Protocol Gate Verification (Priority: P1)

As a Damascus maintainer, I want `evals/corpus/seeded_cases.json` and `evals/run_eval.py` to include a seeded fake-green / tautological-test `hone` defect case and verify the dual-trace & test-integrity protocol invariants without regressing `J_damascus` or leaking prompt terms into `diagnosis`.

**Why this priority**: Automated evals prevent future prompt edits from silently dropping the dual-trace contract or breaking `--check-corpus` echo-baseline guarantees.

**Independent Test**: Run `python3 evals/run_eval.py --check-corpus`, `python3 -m unittest discover -s tests -p 'test_*.py' -v`, and `./install.sh eval` (and `wp-local run --sync .`).

**Acceptance Scenarios**:

1. **Given** `evals/corpus/seeded_cases.json` with a new `hone-03-fake-green-tests` case, **When** `python3 evals/run_eval.py --check-corpus` runs, **Then** every diagnosis term is absent from `case_prompt(case)`, `echo_baseline()` scores `0` matches and `0` clean false positives, and each seeded defect matches only its own description.
2. **Given** `evals/run_eval.py` protocol checks, **When** `eval_protocol_and_model_agnosticism()` runs, **Then** it verifies dual-trace conformance and fake-green `BLOCKING` contracts alongside `hone-03-fake-green-tests`, scoring `25.0 / 25.0` protocol points and `15.0 / 15.0` simplicity points.

---

### User Story 3 - Worked Example & Documentation Sync (Priority: P2)

As a Damascus user reading the worked example and Sphinx docs, I want `examples/cart-discounts/specs/001-cart-discount-codes/code-review.md`, `README.md`, `docs/architecture.md`, `docs/reference.md`, and `CHANGELOG.md` to match the upgraded `hone` contract with zero Sphinx build warnings.

**Why this priority**: `AGENTS.md` requires keeping `examples/cart-discounts/`, `README.md`, `docs/`, and `CHANGELOG.md` synchronized with skill contracts and building Sphinx with `-W --keep-going -n`.

**Independent Test**: Run `uv run --with-requirements docs/requirements.txt sphinx-build -W --keep-going -n -b html docs docs/_build/html` and verify zero warnings.

**Acceptance Scenarios**:

1. **Given** updated example trail and docs, **When** `sphinx-build -W --keep-going -n -b html docs docs/_build/html` runs, **Then** HTML builds with exit code `0` and zero warnings, and `.woodpecker/run-ci.sh` example completeness checks pass.

---

## Functional Requirements

- **FR-001 [DELTA]:** Upgrade `critic-a` (Conformance) active procedure in `skills/hone/SKILL.md` so every `FR-NNN` and `INV-NNN` trace cites BOTH the implementing production `file:line` AND the falsifying test assertion `file:line`, auditing test integrity itself.
- **FR-002 [DELTA]:** Explicitly classify fake-green test defects in `skills/hone/SKILL.md` as `BLOCKING` (requiring a concrete repro): (1) mocked-out system-under-test (SUT), (2) assertion-free / tautological tests, (3) weakened/skipped `INV-NNN` property tests, and (4) E2E/QA checks asserting existence without verifying state/behavior mutation.
- **FR-003 [DELTA]:** Tighten the Critic Prompt Template and Judge adjudication rules in `skills/hone/SKILL.md` so conformance opinions without the dual-trace (`prod + test assertion`) artifact are discarded.
- **FR-004 [DELTA]:** Align `agents/hone-critic.md` and `agents/review-judge.md` with the dual-trace (`FR/INV -> prod file:line + falsifying test file:line`) conformance procedure, fake-green `BLOCKING` repro rules, and strict artifact discarding while preserving `temper` rules and `model: inherit`.
- **FR-005 [DELTA]:** Add a seeded fake-green / tautological-test defect case (`hone-03-fake-green-tests`) to `evals/corpus/seeded_cases.json` and update `evals/run_eval.py` protocol checks so `J_damascus` reaches target `100.00 / 100.00` (>= `95.00`) in CI and `--check-corpus` passes with `echo_baseline` = `0`.
- **FR-006 [DELTA]:** Sync `examples/cart-discounts/specs/001-cart-discount-codes/code-review.md` to reflect the dual-trace (`prod + test assertion`) conformance artifact across rounds while keeping `A++` completion intact.
- **FR-007 [DELTA]:** Update `README.md` ("How the gates hold" → Hone), `docs/architecture.md` (adversarial review round narrative), `docs/reference.md`, and `CHANGELOG.md` (`## [Unreleased]`), and build Sphinx docs cleanly with `-W --keep-going -n`.
- **FR-008 [INVARIANT]:** Preserve all existing `temper`, `quench`, `hone` (`D_B`/`m_B` overlap cap, `damascus revert-proof`, `damascus proof-coverage`, local-only zero-API execution), `install.sh` bash 3.2 compatibility, and `vendor/` immutability.

## Safeguard Invariants

- **INV-001:** `skills/hone/SKILL.md` line count MUST stay `<= 260` lines; `agents/hone-critic.md` and `agents/review-judge.md` MUST stay `<= 150` lines each.
- **INV-002:** Every `agents/*.md` file MUST retain `model: inherit` and zero hardcoded vendor model names or single-vendor paths; `hone` and `temper` MUST require zero external API keys or network calls.
- **INV-003:** Every seeded defect in `evals/corpus/seeded_cases.json` MUST have at least one `diagnosis` term absent from `case_prompt(case)` so `echo_baseline()` scores `0` matches and `0` clean false positives under `evals/run_eval.py --check-corpus`.
- **INV-004:** `agents/review-judge.md` MUST continue supporting both `temper` and `hone` procedure artifacts without breaking `temper` adjudication.

## Success Criteria

- **SC-001:** `python3 -m unittest discover -s tests -p 'test_*.py' -v` passes with `0` failures and `0` skips, verifying `FR-001`..`FR-004` and `INV-001`..`INV-004` (Falsifier: removing dual-trace wording from `skills/hone/SKILL.md` or exceeding 260/150 lines fails `tests/test_hone_eval_protocol.py` and `evals/run_eval.py`).
- **SC-002:** `python3 evals/run_eval.py --check-corpus` exits `0` with `echo baseline 0 / N` and `0` clean false positives (Falsifier: adding a prompt word to `diagnosis` in `hone-03-fake-green-tests` fails `--check-corpus`).
- **SC-003:** `uv run --with-requirements docs/requirements.txt sphinx-build -W --keep-going -n -b html docs docs/_build/html` exits `0` with zero warnings (Falsifier: introducing a broken relative link in `docs/architecture.md` fails `sphinx-build -W`).
- **SC-004:** `wp-local run --sync .` and `wp-local status .` report `wp-local: gate ALLOW` on the rebased `HEAD` SHA with `J_damascus >= 95.00` (target `100.00`) (Falsifier: failing frontmatter lint, shellcheck, eval score, or Sphinx build causes `wp-local` to fail).

## Assumptions

- None (all requirements confirmed from `.prd/002_hone-proof-test-integrity-audit.md`).
