# Feature Specification: Opt-In Formal Verification with Explicit User Choice

**Feature Branch**: `feat/optional-formal-verification-choice`
**Created**: 2026-12-11
**Status**: Tempered (A++ — Round 2)
**Input**: `.prd/004_optional-formal-verification-choice.md`

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Explicit Opt-In Choice in `forge` & Propagation Through `anvil` and `temper` (Priority: P1)

As a developer starting a feature with state machines, concurrency, distributed protocols, retries/idempotency, or algebraic/financial invariants, I want `forge` to present the optional formal verification choice explicitly (`none (default) | TLA+/TLC | Lean 4 | Z3/Alloy`), `anvil` to carry that choice into `plan.md` and `[HARD]` tasks in `tasks.md`, and `temper` (`critic-b` / gate) to verify opted-in criteria or surface unrecorded concurrency/protocol choices under `Needs your call`.

**Why this priority**: Formal verification only pays off when chosen deliberately up front for high-risk invariants; silent skipping hides concurrency/protocol assumptions, while forced formal proofs slow down ordinary CRUD features.

**Independent Test**: Verify `skills/forge/SKILL.md`, `skills/anvil/SKILL.md`, and `skills/temper/SKILL.md` contain the explicit choice menu, propagation rules, `critic-b` / `Needs your call` checks, and remain `<= 260` lines each.

**Acceptance Scenarios**:

1. **Given** `skills/forge/SKILL.md`, **When** a feature involves state machines, concurrency, distributed protocols, retries/idempotency, or algebraic/financial invariants, **Then** `forge` presents `none (default) | TLA+/TLC | Lean 4 | Z3/Alloy` and records `Formal verification: none | <tool> — <target invariants>` in `## Safeguards`.
2. **Given** `skills/anvil/SKILL.md`, **When** decomposing the PRD, **Then** `anvil` carries the formal verification choice into `plan.md` (`Norms`/`Safeguards`) and tags opted-in bounded formal model checks as `[HARD]` tasks in `tasks.md`.
3. **Given** `skills/temper/SKILL.md`, **When** formal verification is opted in, **Then** `critic-b` / `temper` verifies the state-transition / formal model check criteria before coding; **When** concurrency/protocol invariants exist with no recorded choice, **Then** `temper` surfaces the option under `Needs your call`.

---

### User Story 2 - Bounded Formal Model Check Mode in `quench` & `smithy` Gate Surfacing (Priority: P1)

As an engineer running `quench` and `smithy`, I want a 3rd opt-in `[HARD]` mode for Bounded Formal Model Checks (`TLA+/TLC`, `Lean 4`, `Alloy`, `Z3`) that logs explicit outcomes in `quench-log.md` and never becomes mandatory when opted out, plus `smithy` surfacing pending opt-in choices or `formal: tool not installed` waivers under `Needs your call`.

**Why this priority**: Keeping formal checks inside `quench`'s `[HARD]` dispatch and explicit `quench-log.md` flight-recorder lines ensures opted-in checks are never silently dropped while opted-out features run with zero friction.

**Independent Test**: Verify `skills/quench/SKILL.md` and `skills/smithy/SKILL.md` encode the 3rd `[HARD]` mode, `quench-log.md` `formal:` log formats, and `Needs your call` surfacing while staying `<= 260` lines each.

**Acceptance Scenarios**:

1. **Given** `skills/quench/SKILL.md`, **When** an opted-in `[HARD]` task targets state-transition or algebraic `INV-NNN` invariants, **Then** `quench` offers Bounded Formal Model Check as a 3rd `[HARD]` mode and logs `formal: <tool> ok (<states/theorems>)`, `formal: skipped (user opted out)`, or `formal: tool not installed` in `quench-log.md`.
2. **Given** `skills/smithy/SKILL.md`, **When** exiting `temper` or `quench`, **Then** `smithy` surfaces any pending formal-verification opt-in choice or `formal: tool not installed` waiver under `Needs your call`.

---

### User Story 3 - Eval/Unit Tests & Documentation Sync (Priority: P2)

As a Damascus maintainer or consumer, I want unit tests and `evals/run_eval.py` to enforce the opt-in formal verification contract and `<= 260`-line prompt budgets (`J_damascus >= 95`, target `100.00 / 100.00`), and I want `docs/reference.md`, `README.md`, `docs/architecture.md`, and `CHANGELOG.md` updated with a `.damascus/addenda/{temper,quench}.md` TLA+ / Lean 4 recipe and zero-warning Sphinx build.

**Why this priority**: Automated unit/eval coverage prevents future edits from breaking line budgets or dropping explicit opt-in rules, and `docs/reference.md` gives users a copy-pasteable host-repo addendum recipe.

**Independent Test**: Run `python3 -m unittest discover -s tests -p 'test_*.py' -v`, `./install.sh eval`, `python3 evals/run_eval.py --check-corpus`, and `sphinx-build -W --keep-going -n -b html docs docs/_build/html`.

**Acceptance Scenarios**:

1. **Given** `tests/test_formal_verification_contract.py` and `evals/run_eval.py`, **When** the test suite and `./install.sh eval` run, **Then** all tests pass (`0` failures/skips) and `J_damascus` reaches `100.00 / 100.00`.
2. **Given** updated `docs/reference.md`, `docs/architecture.md`, `README.md`, and `CHANGELOG.md`, **When** `sphinx-build -W --keep-going -n -b html docs docs/_build/html` runs, **Then** HTML builds with exit code `0` and zero warnings.

---

## Functional Requirements

- **FR-001 [DELTA]:** Update `skills/forge/SKILL.md` (`<= 260` lines) under Safeguards / Elicitation to present the optional formal verification choice (`none (default) | TLA+/TLC | Lean 4 | Z3/Alloy`) whenever a feature involves state machines, concurrency, distributed protocols, retries/idempotency, or algebraic/financial invariants, and record `Formal verification: none | <tool> — <target invariants>` in `## Safeguards`.
- **FR-002 [DELTA]:** Update `skills/anvil/SKILL.md` (`<= 260` lines) to carry the recorded formal verification choice into `plan.md` (`Norms`/`Safeguards`) and emit `[HARD]` tasks naming the bounded formal model check in `tasks.md` when opted in.
- **FR-003 [DELTA]:** Update `skills/temper/SKILL.md` (`<= 260` lines) so `critic-b` / `temper` verifies state-transition / formal model check criteria before coding when formal verification is opted in, and surfaces any concurrency/protocol invariants lacking a recorded choice under `Needs your call` rather than silently skipping.
- **FR-004 [DELTA]:** Update `skills/quench/SKILL.md` (`<= 260` lines) to add a concise 3rd opt-in `[HARD]` mode (`Bounded Formal Model Check` using `TLA+/TLC`, `Lean 4`, `Alloy`, or `Z3`) for opted-in state-transition/algebraic `INV-NNN` invariants and log the explicit outcome in `quench-log.md` (`formal: <tool> ok (<states/theorems>)`, `formal: skipped (user opted out)`, or `formal: tool not installed`).
- **FR-005 [DELTA]:** Update `skills/smithy/SKILL.md` (`<= 260` lines) to surface any pending formal-verification opt-in choice or `formal: tool not installed` waiver under `Needs your call` at the relevant stage gate.
- **FR-006 [DELTA]:** Add unit tests in `tests/test_formal_verification_contract.py` and extend `evals/run_eval.py` protocol checks to verify the opt-in formal-verification contract across the five skills and `<= 260`-line prompt budgets without regressing `J_damascus` (`100.00 / 100.00`).
- **FR-007 [DELTA]:** Add an opt-in formal verification recipe (including `.damascus/addenda/{temper,quench}.md` example for `TLA+` / `Lean 4`) in `docs/reference.md`, update `README.md`, `docs/architecture.md`, and `CHANGELOG.md` (`## [Unreleased]`), and verify zero-warning Sphinx HTML build.
- **FR-008 [INVARIANT]:** Preserve all existing `temper`/`hone` local-only rules, `evals/run_eval.py` assertions (`D_B`/`m_B`, `Vacuity Check`, `M0 Micro-Temper`, `[DELTA]`/`[INVARIANT]`, `.damascus/addenda/<stage>.md`, `damascus agent-run`, `autoresearch`), `tests/test_assay_bdd.py` `temper`/`smithy` assertions, `install.sh` bash 3.2 compatibility, and `vendor/` immutability.

## Safeguard Invariants

- **INV-001:** Every `skills/<stage>/SKILL.md` (`forge`, `anvil`, `temper`, `quench`, `hone`, `smithy`) MUST stay `<= 260` lines; every `agents/*.md` MUST stay `<= 150` lines with `model: inherit`.
- **INV-002:** Formal verification MUST remain opt-in (`none (default)`): features without opt-in or without state/concurrency/algebraic risk MUST NOT be blocked by mandatory formal proofs, while opted-in checks and unrecorded concurrency/protocol cases MUST NEVER be silently dropped.
- **INV-003:** `temper` and `hone` MUST remain 100% local-only with zero required API keys, network access, or vendor-specific paths/models.
- **INV-004:** All existing `evals/run_eval.py` checks (`--check-corpus`, `J_damascus == 100.00`) and `tests/test_*.py` suites MUST continue passing with zero regressions.

## Success Criteria

- **SC-001:** `python3 -m unittest discover -s tests -p 'test_*.py' -v` passes with `0` failures and `0` skips, including `tests/test_formal_verification_contract.py` (Falsifier: removing `Formal verification:` from `skills/forge/SKILL.md` or exceeding `260` lines in `skills/temper/SKILL.md` fails the suite).
- **SC-002:** `./install.sh eval` scores `>= 95.00` (target `100.00 / 100.00`) and `python3 evals/run_eval.py --check-corpus` exits `0` (Falsifier: exceeding `260` lines in any `SKILL.md` deducts simplicity points, or removing opt-in formal verification markers fails `eval_protocol_and_model_agnosticism()`).
- **SC-003:** `uv run --with-requirements docs/requirements.txt sphinx-build -W --keep-going -n -b html docs docs/_build/html` exits `0` with zero warnings (Falsifier: introducing a broken link or bad heading level in `docs/reference.md` or `docs/architecture.md` fails `sphinx-build -W`).
- **SC-004:** `bash -n`, `shellcheck`, `tests/smoke.sh`, `tests/dogfood_e2e.sh`, `check_control_plane_decay.py check --repo .`, and `wp-local run --sync .` (`wp-local: gate ALLOW` on exact `HEAD` SHA) all pass cleanly (Falsifier: any syntax/lint/freshness/CI failure blocks `gate ALLOW`).

## Assumptions

- None (all requirements confirmed from `.prd/004_optional-formal-verification-choice.md`).
