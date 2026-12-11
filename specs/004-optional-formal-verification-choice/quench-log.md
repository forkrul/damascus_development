# Quench Execution Log — `004-optional-formal-verification-choice`

- **Phase 1 (`T001`)**:
  - `T001`: Authored `tests/test_formal_verification_contract.py` (`8` test methods covering opt-in formal choice elicitation in `forge`, propagation in `anvil`, `critic-b`/`Needs your call` in `temper`, 3rd `[HARD]` mode + `formal:` log lines in `quench`, `Needs your call` in `smithy`, `docs/reference.md` recipe, `evals/run_eval.py`, and `<= 260` / `<= 150` line budgets).
  - `amber`: `python3 -m unittest tests.test_formal_verification_contract -v` → `Ran 8 tests`, `FAILED (failures=7)` (zero errors, zero skips).
  - `formal: skipped (user opted out)` (`Formal verification: none` recorded in PRD/Plan).
- **Phase 2 (`T002`–`T004`)**:
  - `T002`: Updated `skills/forge/SKILL.md` (`171` lines <= `260`) and `skills/anvil/SKILL.md` (`153` lines <= `260`) with `none (default) | TLA+/TLC | Lean 4 | Z3/Alloy` elicitation, `Formal verification:` recording in `## Safeguards`, and propagation into `plan.md` (`Norms`/`Safeguards`) + `[HARD]` tasks in `tasks.md`.
  - `T003`: Updated `skills/temper/SKILL.md` (`222` lines <= `260`) so `critic-b` / `temper` verifies opted-in state-transition / formal model check criteria before coding and surfaces unrecorded concurrency/protocol choices under `Needs your call`.
  - `T004`: Updated `skills/quench/SKILL.md` (`206` lines <= `260`) with 3rd opt-in `[HARD]` mode (`Bounded Formal Model Check`: `TLA+/TLC`, `Lean 4`, `Alloy`, `Z3`) + explicit `formal:` logging in `quench-log.md`, and updated `skills/smithy/SKILL.md` (`182` lines <= `260`) to surface pending formal choices and `formal: tool not installed` waivers under `Needs your call`.
- **Phase 3 (`T005`)**:
  - `T005`: Updated `evals/run_eval.py` (`eval_protocol_and_model_agnosticism`) to verify the opt-in formal verification contract (`25.0 / 25.0` pts); `tests/test_formal_verification_contract.py` transitioned to Green (`8/8` OK) and full `unittest discover` passed (`61` tests OK, `0` skipped).
- **Phase 4 (`T006`–`T007`)**:
  - `T006`: Added opt-in formal verification recipe (`.damascus/addenda/{temper,quench}.md` for TLA+ / Lean 4) in `docs/reference.md`, synced `docs/architecture.md`, `README.md`, and `CHANGELOG.md` (`## [Unreleased]`), and verified Sphinx `-W --keep-going -n` builds with `0` warnings.
  - `T007`: Verified `bash -n`, `shellcheck`, `evals/run_eval.py --check-corpus`, `check_control_plane_decay.py check --repo .` (`0` broken refs, `0` conflicts), clean-worktree `tests/smoke.sh`, `tests/dogfood_e2e.sh`, `./install.sh eval` (`100.00 / 100.00`), and `wp-local run --sync .` (`wp-local: gate ALLOW`).
