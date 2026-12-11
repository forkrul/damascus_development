# Tasks: Independent Proof & Test-Integrity Audit in `hone`

**Input**: `specs/002-hone-proof-test-integrity-audit/{spec,plan}.md`

## Phase 1: Test-First Protocol & Corpus Tests

- [x] T001 [US1] [US2] Write Amber-failing unit tests in `tests/test_hone_eval_protocol.py` asserting dual-trace conformance (`prod` + `test assertion` `file:line`), all 4 fake-green `BLOCKING` classes, line budgets (`<= 260` / `<= 150`), `model: inherit`, `temper`/`hone` judge compatibility, and `hone-03-fake-green-tests` corpus validation.
  - Files: `tests/test_hone_eval_protocol.py`
  - Satisfies: FR-001, FR-002, FR-003, FR-004, FR-005, INV-001, INV-002, INV-003, INV-004
  - Gate: `python3 -m unittest tests.test_hone_eval_protocol` fails on assertions (`FAILED (failures=...)`, zero `errors=`/`skipped=`)

## Phase 2: Hone Skill & Agent Contracts

- [x] T002 [US1] Upgrade `skills/hone/SKILL.md` (`<= 260` lines): dual `FR/INV -> prod file:line + falsifying test assertion file:line` active procedure for `critic-a`, explicit `BLOCKING` fake-green classifications (mocked-out SUT, assertion-free/tautological tests, weakened/skipped `INV-NNN` property tests, existence-only E2E/QA checks) with concrete repros, and tightened Critic Prompt Template + Judge discard rules.
  - Files: `skills/hone/SKILL.md`
  - Satisfies: FR-001, FR-002, FR-003, FR-008, INV-001, INV-002
  - Gate: `wc -l skills/hone/SKILL.md` <= 260 and grep checks for dual-trace & fake-green clauses pass
- [x] T003 [P] [US1] Align `agents/hone-critic.md` (`<= 150` lines) and `agents/review-judge.md` (`<= 150` lines) with dual-trace conformance, fake-green `BLOCKING` repros, and stage-aware procedure-artifact discarding while preserving `model: inherit` and `temper` compatibility.
  - Files: `agents/hone-critic.md`, `agents/review-judge.md`
  - Satisfies: FR-004, FR-008, INV-001, INV-002, INV-004
  - Gate: `wc -l agents/hone-critic.md agents/review-judge.md` each <= 150 and `grep -q '^model: inherit$' agents/hone-critic.md agents/review-judge.md`

## Phase 3: Eval Corpus & Harness

- [x] T004 [US2] Add `hone-03-fake-green-tests` seeded fake-green / tautological-test defect case to `evals/corpus/seeded_cases.json` and update `evals/run_eval.py` protocol checks (`eval_protocol_and_model_agnosticism`), verifying `tests/test_hone_eval_protocol.py` transitions to Green and `--check-corpus` passes with `echo_baseline` = `0`.
  - Files: `evals/corpus/seeded_cases.json`, `evals/run_eval.py`
  - Satisfies: FR-005, INV-003, SC-001, SC-002
  - Gate: `python3 -m unittest tests.test_hone_eval_protocol -v && python3 evals/run_eval.py --check-corpus` exits `0`

## Phase 4: Worked Example, Documentation & Full Gate

- [x] T005 [P] [US3] Sync `examples/cart-discounts/specs/001-cart-discount-codes/code-review.md` to reflect the dual-trace (`prod + test assertion`) conformance artifact while preserving `A++` completion.
  - Files: `examples/cart-discounts/specs/001-cart-discount-codes/code-review.md`
  - Satisfies: FR-006
  - Gate: `grep -q 'A++' examples/cart-discounts/specs/001-cart-discount-codes/code-review.md`
- [x] T006 [US3] Update `README.md` ("How the gates hold" → Hone), `docs/architecture.md` (adversarial review round narrative), `docs/reference.md`, and `CHANGELOG.md` (`## [Unreleased]`), and build Sphinx HTML with `-W --keep-going -n`.
  - Files: `README.md`, `docs/architecture.md`, `docs/reference.md`, `CHANGELOG.md`
  - Satisfies: FR-007, SC-003
  - Gate: `uv run --with-requirements docs/requirements.txt sphinx-build -W --keep-going -n -b html docs docs/_build/html` exits `0`
- [x] T007 [US1] [US2] [US3] Run full local & containerized verification (`bash -n`, `shellcheck`, `unittest discover`, `eval --check-corpus`, `check_control_plane_decay.py`, `wp-local run --sync .`, `wp-local status .`) and ensure `J_damascus == 100.00`.
  - Files: `specs/002-hone-proof-test-integrity-audit/quench-log.md`, `specs/002-hone-proof-test-integrity-audit/code-review.md`
  - Satisfies: FR-008, SC-001, SC-002, SC-003, SC-004
  - Gate: `wp-local status .` prints `wp-local: gate ALLOW` on rebased `HEAD` SHA
