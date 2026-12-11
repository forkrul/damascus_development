# Tasks: Undeniably Solid Non-UX Live Runtime QA (`[LIVE]` + `damascus live-check`)

**Input**: `specs/005-solid-live-runtime-qa/{spec,plan}.md`

## Phase 1: Tests (Red / Amber)

- [x] T001 [US1][US3] Author stdlib unit & lifecycle tests in `tests/test_live_check.py`
  - Files: `tests/test_live_check.py`
  - Satisfies: FR-002, FR-003, FR-004, FR-006, INV-001, INV-002, INV-004
  - Gate: Fails before `scripts/damascus-live-check` exists (Amber); covers positive+negative pass, missing negative fail, assertion fail, start/readiness/teardown with zero orphan PIDs, timeout enforcement, and skill/agent line budgets.

- [x] T002 [US2] Add `TestLiveCheckSecurity` to `tests/test_scripts_security.py`
  - Files: `tests/test_scripts_security.py`
  - Satisfies: FR-005, INV-003
  - Gate: Fails before `scripts/damascus-live-check` exists; covers `shell=False` default, non-loopback URL/TCP rejection, and `--repo` path traversal rejection.

## Phase 2: Mechanized CLI Gate

- [x] T003 [US1][US2] [LIVE] Implement `scripts/damascus-live-check` and wire `live-check` in `install.sh`
  - Files: `scripts/damascus-live-check`, `install.sh`
  - Satisfies: FR-001, FR-002, FR-003, FR-004, FR-005, INV-001, INV-002, INV-003
  - Gate: `tests/test_live_check.py` and `tests/test_scripts_security.py` pass; `bash -n` and `shellcheck` pass on `install.sh`; live-probe execution of `./install.sh live-check --manifest specs/005-solid-live-runtime-qa/live-checks.json --report-out specs/005-solid-live-runtime-qa/live-qa-report.json` passes with both positive and negative CLI probes.

## Phase 3: Skill & Agent Contracts

- [x] T004 [US3] Update `skills/anvil/SKILL.md`, `skills/quench/SKILL.md`, `skills/hone/SKILL.md`, and `agents/hone-critic.md` for `[LIVE]`
  - Files: `skills/anvil/SKILL.md`, `skills/quench/SKILL.md`, `skills/hone/SKILL.md`, `agents/hone-critic.md`
  - Satisfies: FR-006, INV-004
  - Gate: Each `SKILL.md <= 260` lines, `agents/hone-critic.md <= 150` lines with `model: inherit`; `tests/test_live_check.py` contract assertions pass.

## Phase 4: Smoke, Dogfood, Eval & Docs

- [x] T005 [US1][US3] Exercise `install.sh live-check` in `tests/smoke.sh` and `tests/dogfood_e2e.sh`
  - Files: `tests/smoke.sh`, `tests/dogfood_e2e.sh`
  - Satisfies: FR-007
  - Gate: `tests/smoke.sh` and `tests/dogfood_e2e.sh` pass end-to-end.

- [x] T006 [US1][US3] Add `damascus-live-check` and `[LIVE]` contract checks to `evals/run_eval.py`
  - Files: `evals/run_eval.py`
  - Satisfies: FR-007, INV-004
  - Gate: `./install.sh eval` scores `100.00 / 100.00` (`>= 95.00`) and `python3 evals/run_eval.py --check-corpus` exits `0`.

- [x] T007 [US3] Update docs, worked example, changelog, and run self-dogfood live-check + Sphinx build
  - Files: `README.md`, `docs/architecture.md`, `docs/reference.md`, `examples/cart-discounts/specs/001-cart-discount-codes/{tasks,quench-log,code-review}.md`, `CHANGELOG.md`, `specs/005-solid-live-runtime-qa/live-checks.json`, `specs/005-solid-live-runtime-qa/live-qa-report.json`
  - Satisfies: FR-008, SC-004, SC-005
  - Gate: `sphinx-build -W --keep-going -n -b html docs ...` exits `0` with zero warnings; `check_control_plane_decay.py check --repo .` passes; `wp-local run --sync .` returns `wp-local: gate ALLOW`.
