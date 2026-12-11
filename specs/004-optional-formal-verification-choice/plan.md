# Plan 004: Opt-In Formal Verification with Explicit User Choice

**Branch:** `feat/optional-formal-verification-choice` | **Date:** 2026-12-11 | **Spec:** [spec.md](spec.md)

## REASONS Canvas

- **Requirements:** `FR-001`..`FR-008`, `INV-001`..`INV-004`, `SC-001`..`SC-004`.
- **Entities:** `FormalVerificationChoice` (`none` | `TLA+/TLC` | `Lean 4` | `Z3/Alloy`), `BoundedFormalCheck` (3rd `[HARD]` mode in `quench`), `PendingFormalDecision` (`Needs your call` entry in `temper`/`smithy`).
- **Approach:** Thread explicit opt-in formal verification through the five SPDD stage skills (`forge` -> `anvil` -> `temper` -> `quench` -> `smithy`) within strict `<= 260`-line budgets (tightening minor verbosity in `temper`/`quench` while keeping every tested phrase intact), add unit + eval verification (`tests/test_formal_verification_contract.py` + `evals/run_eval.py`), and document the `.damascus/addenda/{temper,quench}.md` recipe in `docs/reference.md`, `docs/architecture.md`, `README.md`, and `CHANGELOG.md`.
- **Structure:**
  - `skills/forge/SKILL.md` (`<= 260` lines)
  - `skills/anvil/SKILL.md` (`<= 260` lines)
  - `skills/temper/SKILL.md` (`<= 260` lines)
  - `skills/quench/SKILL.md` (`<= 260` lines)
  - `skills/smithy/SKILL.md` (`<= 260` lines)
  - `tests/test_formal_verification_contract.py`, `evals/run_eval.py`
  - `docs/reference.md`, `docs/architecture.md`, `README.md`, `CHANGELOG.md`
- **Operations:**
  - `forge`: elicit formal choice (`none (default) | TLA+/TLC | Lean 4 | Z3/Alloy`) when state/concurrency/protocol/retry/algebraic invariants exist; record `Formal verification: none | <tool> — <target invariants>` in `## Safeguards`.
  - `anvil`: carry formal choice to `plan.md` (`Norms`/`Safeguards`) and emit `[HARD]` tasks in `tasks.md` when opted in.
  - `temper`: `critic-b` checks opted-in state-transition/formal model criteria; unrecorded concurrency/protocol choice surfaces in `Needs your call`.
  - `quench`: 3rd `[HARD]` mode (Bounded Formal Model Check) + `quench-log.md` `formal:` line (`ok` / `skipped (user opted out)` / `tool not installed`).
  - `smithy`: surface pending formal choice or `formal: tool not installed` waiver in `Needs your call`.
- **Norms:** Stdlib Python 3.9+ only; prompt budgets `<= 260` / `<= 150` lines; zero Sphinx warnings; SI units only; `Model: Gemini 4 Hydrogen (High)` commit trailer; Common Changelog under `## [Unreleased]`.
- **Safeguards:** `Formal verification: none` (skill/doc/eval change verified deterministically by unit tests, `evals/run_eval.py`, Sphinx, and `wp-local`); `INV-001`..`INV-004`.

## Baseline Measurements (from `origin/master @ 0d369a9`)

- `skills/forge/SKILL.md`: `170` lines (budget `<= 260`)
- `skills/anvil/SKILL.md`: `153` lines (budget `<= 260`)
- `skills/temper/SKILL.md`: `221` lines (budget `<= 260`)
- `skills/quench/SKILL.md`: `205` lines (budget `<= 260`)
- `skills/smithy/SKILL.md`: `182` lines (budget `<= 260`)
- `skills/hone/SKILL.md`: `218` lines (budget `<= 260`)
- `python3 -m unittest discover -s tests -p 'test_*.py' -v`: `53` tests OK (`2.159 s`)
- `evals/run_eval.py --check-corpus`: `[PASS] live-eval corpus is scoreable: echo baseline 0 / 14 defects, 0 clean false positives`
- `evals/run_eval.py`: `mechanized_harnesses = 35.0/35.0`, `protocol_and_model_agnosticism = 25.0/25.0`, `simplicity_regularizer = 15.0/15.0` (`1768` total prompt lines; `smoke.sh` requires submodule hydration in a clean worktree or `wp-local`).

## Phases

- **Phase 1 (Test-First Contract & Budget Guard — `T001`):** Author `tests/test_formal_verification_contract.py` asserting explicit choice elicitation in `forge`, propagation in `anvil`, `critic-b`/`Needs your call` in `temper`, 3rd `[HARD]` mode + `formal:` log lines in `quench`, `Needs your call` surfacing in `smithy`, and `<= 260`-line budgets across all skills; verify Amber failures against `HEAD`.
- **Phase 2 (Skill Contracts — `T002`–`T004`):** Upgrade `skills/forge/SKILL.md`, `skills/anvil/SKILL.md`, `skills/temper/SKILL.md`, `skills/quench/SKILL.md`, and `skills/smithy/SKILL.md` strictly `<= 260` lines while preserving all existing tested invariants.
- **Phase 3 (Eval Harness Verification — `T005`):** Update `evals/run_eval.py` (`eval_protocol_and_model_agnosticism`) to check the opt-in formal verification contract and confirm `tests/test_formal_verification_contract.py` + all existing tests pass.
- **Phase 4 (Documentation & Full Gate — `T006`–`T007`):** Add the `.damascus/addenda/{temper,quench}.md` TLA+ / Lean 4 recipe to `docs/reference.md`, update `README.md`, `docs/architecture.md`, and `CHANGELOG.md`, verify zero-warning Sphinx build, control-plane freshness, and green `wp-local run --sync .` (`wp-local: gate ALLOW`).
