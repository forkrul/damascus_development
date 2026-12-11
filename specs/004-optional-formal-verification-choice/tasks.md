# Tasks: Opt-In Formal Verification with Explicit User Choice

**Input**: `specs/004-optional-formal-verification-choice/{spec,plan}.md`

## Phase 1: Test-First Contract & Line Budget Tests

- [x] T001 [US1] [US2] [US3] Write Amber-failing unit tests in `tests/test_formal_verification_contract.py` asserting opt-in formal verification rules across `forge`, `anvil`, `temper`, `quench`, and `smithy`, `<= 260`-line prompt budgets for all `skills/*/SKILL.md`, `<= 150`-line budgets for `agents/*.md`, and preserved `eval_protocol_and_model_agnosticism()` / `eval_simplicity_regularizer()`.
  - Files: `tests/test_formal_verification_contract.py`
  - Satisfies: FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, INV-001, INV-002, INV-003, INV-004
  - Gate: `python3 -m unittest tests.test_formal_verification_contract -v` fails on assertions (`FAILED (failures=...)`, zero `errors=`/`skipped=`)

## Phase 2: Pipeline Skill Contracts

- [x] T002 [US1] Update `skills/forge/SKILL.md` (`<= 260` lines) and `skills/anvil/SKILL.md` (`<= 260` lines): present `none (default) | TLA+/TLC | Lean 4 | Z3/Alloy` for state machines/concurrency/distributed protocols/retries/idempotency/algebraic invariants, record `Formal verification: none | <tool> — <target invariants>` in `## Safeguards`, and propagate to `plan.md` (`Norms`/`Safeguards`) + `[HARD]` tasks in `tasks.md`.
  - Files: `skills/forge/SKILL.md`, `skills/anvil/SKILL.md`
  - Satisfies: FR-001, FR-002, FR-008, INV-001, INV-002
  - Gate: `wc -l skills/forge/SKILL.md skills/anvil/SKILL.md` each <= 260
- [x] T003 [US1] Update `skills/temper/SKILL.md` (`<= 260` lines): verify opted-in state-transition / formal model check criteria via `critic-b` / `temper` before coding, and surface unrecorded concurrency/protocol invariants under `Needs your call` rather than silently skipping, preserving all existing `temper` invariants.
  - Files: `skills/temper/SKILL.md`
  - Satisfies: FR-003, FR-008, INV-001, INV-002, INV-003
  - Gate: `wc -l skills/temper/SKILL.md` <= 260
- [x] T004 [US2] Update `skills/quench/SKILL.md` (`<= 260` lines) and `skills/smithy/SKILL.md` (`<= 260` lines): add concise 3rd opt-in `[HARD]` mode (Bounded Formal Model Check: TLA+/TLC, Lean 4, Alloy, Z3) + `quench-log.md` `formal:` logging (`ok (<states/theorems>)`, `skipped (user opted out)`, `tool not installed`), and surface pending formal choice or `formal: tool not installed` waiver under `smithy` `Needs your call`.
  - Files: `skills/quench/SKILL.md`, `skills/smithy/SKILL.md`
  - Satisfies: FR-004, FR-005, FR-008, INV-001, INV-002
  - Gate: `wc -l skills/quench/SKILL.md skills/smithy/SKILL.md` each <= 260

## Phase 3: Eval Harness Verification

- [x] T005 [US3] Update `evals/run_eval.py` (`eval_protocol_and_model_agnosticism`) to check the opt-in formal verification contract across `forge`, `anvil`, `temper`, `quench`, and `smithy`, and verify `tests/test_formal_verification_contract.py` and all existing unit tests pass cleanly.
  - Files: `evals/run_eval.py`
  - Satisfies: FR-006, INV-004, SC-001, SC-002
  - Gate: `python3 -m unittest discover -s tests -p 'test_*.py' -v` exits `0`

## Phase 4: Documentation & Full Gate

- [x] T006 [US3] Add opt-in formal verification recipe (with `.damascus/addenda/{temper,quench}.md` example for TLA+ / Lean 4) in `docs/reference.md`, update `docs/architecture.md`, `README.md`, and `CHANGELOG.md` (`## [Unreleased]`), and verify zero-warning Sphinx HTML build.
  - Files: `docs/reference.md`, `docs/architecture.md`, `README.md`, `CHANGELOG.md`
  - Satisfies: FR-007, SC-003
  - Gate: `uv run --with-requirements docs/requirements.txt sphinx-build -W --keep-going -n -b html docs docs/_build/html` exits `0`
- [x] T007 [US1] [US2] [US3] Run full local & containerized verification (`bash -n`, `shellcheck`, `unittest discover`, `tests/smoke.sh` + `tests/dogfood_e2e.sh` + `./install.sh eval` in clean worktree, `evals/run_eval.py --check-corpus`, `check_control_plane_decay.py check --repo .`, `wp-local run --sync .`, `wp-local status .`) and ensure `J_damascus == 100.00`.
  - Files: `specs/004-optional-formal-verification-choice/quench-log.md`, `specs/004-optional-formal-verification-choice/code-review.md`, `specs/004-optional-formal-verification-choice/smithy-log.md`
  - Satisfies: FR-008, SC-001, SC-002, SC-003, SC-004
  - Gate: `wp-local status .` prints `wp-local: gate ALLOW` on `HEAD` SHA
