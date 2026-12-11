# Plan 002: Independent Proof & Test-Integrity Audit in `hone`

**Branch:** `feat/hone-proof-test-integrity-audit` | **Date:** 2026-12-11 | **Spec:** [spec.md](spec.md)

## REASONS Canvas

- **Requirements:** `FR-001`..`FR-008`, `INV-001`..`INV-004`, `SC-001`..`SC-004`.
- **Entities:** `DualTraceEntry`, `FakeGreenDefect` (`mocked_sut` | `tautological` | `weakened_inv` | `existence_only_e2e`), `SeededHoneCase` (`hone-03-fake-green-tests`).
- **Approach:** Tighten `hone`'s Conformance procedure (`skills/hone/SKILL.md`, `agents/hone-critic.md`, `agents/review-judge.md`) to require dual `FR/INV -> prod file:line + falsifying test assertion file:line` traces, explicitly classify fake-green tests as `BLOCKING` with repros, add a self-checked fake-green `hone` case and protocol check to `evals/`, write stdlib unit tests in `tests/test_hone_eval_protocol.py`, sync `examples/cart-discounts/specs/001-cart-discount-codes/code-review.md`, and update `README.md`, `docs/architecture.md`, `docs/reference.md`, and `CHANGELOG.md`.
- **Structure:**
  - `skills/hone/SKILL.md` (<= 260 lines)
  - `agents/hone-critic.md` (<= 150 lines)
  - `agents/review-judge.md` (<= 150 lines)
  - `evals/corpus/seeded_cases.json` & `evals/run_eval.py`
  - `tests/test_hone_eval_protocol.py`
  - `examples/cart-discounts/specs/001-cart-discount-codes/code-review.md`
  - `README.md`, `docs/architecture.md`, `docs/reference.md`, `CHANGELOG.md`
- **Operations:**
  - `critic-a` conformance heat -> dual `FR/INV -> prod file:line + test assertion file:line` trace + `[BLOCKING]` fake-green findings
  - `review-judge` adjudication -> discards findings/opinions missing stage procedure artifacts
  - `python3 evals/run_eval.py --check-corpus`, `./install.sh eval`, `python3 -m unittest discover -s tests -p 'test_*.py' -v`, `sphinx-build -W --keep-going -n -b html docs docs/_build/html`, `wp-local run --sync .`
- **Norms:** Stdlib Python 3.9+ only; prompt budgets `<= 260` / `<= 150` lines; zero Sphinx warnings; SI units only; `Model:` commit trailer; Common Changelog under `## [Unreleased]`.
- **Safeguards:** `INV-001`..`INV-004` (line budgets, `model: inherit` + local-only execution, `echo_baseline == 0`, dual `temper`/`hone` judge compatibility).

## Baseline Measurements (from `origin/master @ abe5b56`)

- `skills/hone/SKILL.md`: `210` lines (budget `<= 260`)
- `agents/hone-critic.md`: `49` lines (budget `<= 150`)
- `agents/review-judge.md`: `45` lines (budget `<= 150`)
- `python3 -m unittest discover -s tests -p 'test_*.py' -v`: `39` tests OK (`1.814 s`)
- `python3 evals/run_eval.py --check-corpus`: `[PASS] live-eval corpus is scoreable: echo baseline 0 / 12 defects, 0 clean false positives`
- `check_control_plane_decay.py check --repo .`: `OK: Control-plane fresh [AGENTS.md(Δn=0), CLAUDE.md(Δn=10)] — 0 broken refs, 0 conflicts`

## Phases

- **Phase 1 (Test-First Protocol & Corpus Guard — `T001`):** Author `tests/test_hone_eval_protocol.py` asserting dual-trace conformance rules, fake-green `BLOCKING` classifications, line budgets, `model: inherit`, `temper`/`hone` judge compatibility, and `hone-03-fake-green-tests` corpus self-check; verify Red/Amber failure against `HEAD`.
- **Phase 2 (Hone Skill & Dispatch Agents — `T002`, `T003`):** Upgrade `skills/hone/SKILL.md`, `agents/hone-critic.md`, and `agents/review-judge.md` cleanly within line budgets.
- **Phase 3 (Eval Corpus & Harness — `T004`):** Add `hone-03-fake-green-tests` to `evals/corpus/seeded_cases.json` and dual-trace/fake-green protocol checks to `evals/run_eval.py`.
- **Phase 4 (Worked Example, Docs & Verification — `T005`, `T006`):** Sync `examples/cart-discounts/specs/001-cart-discount-codes/code-review.md`, `README.md`, `docs/architecture.md`, `docs/reference.md`, and `CHANGELOG.md`; rebuild Sphinx with zero warnings and pass all unit, eval, freshness, and `wp-local` gates.
