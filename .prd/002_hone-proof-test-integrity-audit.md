# PRD 002: Independent Proof & Test-Integrity Audit in `hone`

**Status:** Confirmed (ready for anvil)
**Sequence:** 002
**Author:** Damascus Maintainers
**Created:** 2026-12-11

> **Raw Idea:**
> Wave 1: Smithy Upgrade #1 — Independent Proof & Test-Integrity Audit in `hone` (+ Documentation):
> Upgrade `critic-a` (Conformance) active procedure in `skills/hone/SKILL.md` (<= 260 lines) so every `FR-NNN` and `INV-NNN` trace cites BOTH the implementing production `file:line` AND the falsifying test assertion `file:line` (auditing test integrity itself); explicitly classify fake-green test defects as `BLOCKING` (mocked-out system-under-test, assertion-free/tautological tests, weakened/skipped `INV-NNN` property tests, E2E/QA checks asserting existence without verifying state/behavior mutation); tighten Critic Prompt Template and Judge rules so opinions without the dual-trace artifact are discarded; align `agents/hone-critic.md` and `agents/review-judge.md` (<= 150 lines, `model: inherit`); add a seeded fake-green / tautological-test defect case to `evals/corpus/seeded_cases.json` & `evals/run_eval.py` (`J_damascus` >= 95/100, target 100/100, `--check-corpus` passes); sync `examples/cart-discounts/specs/001-cart-discount-codes/code-review.md`; update `README.md`, `docs/architecture.md`, `docs/reference.md`, and `CHANGELOG.md`; and rebuild Sphinx docs with zero warnings.

---

## Requirements

### Scope In (User Outcomes & Concrete Examples)
- **Outcome 1 (Dual-Trace Conformance & Test-Integrity Audit in `hone`):** When `hone` dispatches its adversarial review panel, `critic-a` (Conformance) must execute a mandatory dual-trace active procedure for every `FR-NNN` and `INV-NNN` claimed by the review unit: citing **both** the implementing production `file:line` **and** the falsifying test assertion `file:line`. Auditing test integrity itself catches cases where production code is green only because tests mock out the system under test, assert `True`/tautologies, weaken or skip `INV-NNN` property assertions, or verify DOM/object existence without asserting state or behavior mutation.
- **Outcome 2 (Explicit `BLOCKING` Classification & Judge Enforcement):** Any fake-green test defect (mocked-out SUT, assertion-free/tautological test, weakened/skipped `INV-NNN` property test, or existence-only E2E/QA check) is classified `BLOCKING` with a concrete repro showing how broken behavior passes green. `skills/hone/SKILL.md`, `agents/hone-critic.md`, and `agents/review-judge.md` enforce discarding conformance opinions lacking the dual-trace (`prod + test assertion`) artifact.
- **Outcome 3 (Eval Corpus & Protocol Verification):** `evals/corpus/seeded_cases.json` includes a seeded fake-green / tautological-test defect case under `hone_cases` verified by `python3 evals/run_eval.py --check-corpus` (every diagnosis term absent from the prompt; echo baseline = 0), and `evals/run_eval.py` verifies the dual-trace & fake-green protocol invariants without regressing `J_damascus` (100.00 / 100.00).
- **Outcome 4 (Worked Example & Documentation Sync):** `examples/cart-discounts/specs/001-cart-discount-codes/code-review.md`, `README.md` ("How the gates hold" → Hone), `docs/architecture.md` (adversarial review round narrative), `docs/reference.md`, and `CHANGELOG.md` (`## [Unreleased]`) reflect the dual-trace conformance artifact and fake-green test-integrity audit, and Sphinx builds cleanly with `-W --keep-going -n`.

### Non-Goals (Scope Out)
- Do not modify `vendor/` submodules (`vendor/superpowers`, `vendor/spec-kit`).
- Do not add external network calls, API keys, or non-stdlib Python dependencies to `hone`, `temper`, or `evals/run_eval.py`.
- Do not alter `temper`'s spec-triplet contract beyond keeping shared `review-judge.md` compatible with both `temper` and `hone`.
- Do not fabricate or extrapolate empirical benchmark scores or synthetic repo outputs.

### Non-Functional
- **NFR-1 (Prompt line budgets & KV-cache compactness):** `skills/hone/SKILL.md` <= 260 lines; `agents/hone-critic.md` <= 150 lines; `agents/review-judge.md` <= 150 lines.
- **NFR-2 (Local-only & model-agnostic):** `hone` and `temper` remain 100% local-only (`model: inherit` across all `agents/*.md`, zero hardcoded model IDs or single-vendor paths).
- **NFR-3 (Evaluation & CI integrity):** `./install.sh eval` scores >= 95/100 (target 100/100), `python3 evals/run_eval.py --check-corpus` passes with 0 echo credit and 0 clean false positives, `sphinx-build -W --keep-going -n -b html docs ...` exits 0 with zero warnings, and `wp-local run --sync .` reports `gate ALLOW`.
- **NFR-4 (SI units & zero synthetic data):** Use SI units (`s`, `ms`, lines) exclusively and zero synthetic/mocked empirical claims.

---

## Entities

| Name | Description | Key fields |
|------|-------------|------------|
| `DualTraceEntry` | Conformance trace binding one `FR-NNN` or `INV-NNN` to production and test proof | `req_id`, `prod_file_line`, `test_assertion_file_line`, `integrity_status` |
| `FakeGreenDefect` | Test-integrity defect class classified `BLOCKING` in `hone` | `category` (`mocked_sut` \| `tautological` \| `weakened_inv` \| `existence_only_e2e`), `file_line`, `repro` |
| `SeededHoneCase` | Corpus entry in `evals/corpus/seeded_cases.json` testing fake-green detection | `id`, `title`, `expected_rating_max`, `seeded_blocking_defects`, `diff` |

---

## Approach

Strengthen `hone`'s Conformance lens (`critic-a`) and blind Judge adjudication from a single-sided `FR/INV → prod file:line` check into a **dual-trace proof & test-integrity audit** (`FR/INV → prod file:line + falsifying test assertion file:line`), explicitly categorizing fake-green test suites as `BLOCKING` defects. Align `agents/hone-critic.md` and `agents/review-judge.md` to enforce the dual-trace artifact contract while keeping `review-judge.md` cleanly applicable to both `temper` and `hone`, add a self-checked fake-green `hone` benchmark case in `evals/corpus/seeded_cases.json` + protocol check in `evals/run_eval.py` (with regression tests in `tests/`), sync the `examples/cart-discounts` `code-review.md` trail, and update `README.md`, `docs/architecture.md`, `docs/reference.md`, and `CHANGELOG.md`.

---

## Structure

```text
skills/hone/SKILL.md                                              # Dual-trace critic-a, fake-green BLOCKING rules, prompt & judge rules (<= 260 lines)
agents/hone-critic.md                                             # Aligned conformance dual-trace & fake-green repro rules (<= 150 lines, model: inherit)
agents/review-judge.md                                            # Aligned judge artifact enforcement for dual-trace conformance (<= 150 lines, model: inherit)
evals/corpus/seeded_cases.json                                    # New seeded fake-green / tautological-test hone case
evals/run_eval.py                                                 # Protocol check for dual-trace conformance & fake-green blocking rule
tests/test_hone_eval_protocol.py                                  # Unit tests verifying line budgets, dual-trace protocol, and corpus self-check
examples/cart-discounts/specs/001-cart-discount-codes/code-review.md # Synced worked example trail showing dual-trace artifact
README.md                                                         # Updated "How the gates hold" -> Hone summary
docs/architecture.md                                              # Updated adversarial review round narrative
docs/reference.md                                                 # Updated evaluation / hone reference notes
CHANGELOG.md                                                      # Entry under ## [Unreleased]
```

---

## Operations

| Operation | Input | Output | Notes |
|-----------|-------|--------|-------|
| `critic-a` conformance heat | `diff-bundle.md` (spec triplet + unit diff) | `FR/INV → prod file:line + test assertion file:line` trace + `[BLOCKING]` fake-green findings | Opinions missing dual-trace are discarded by `review-judge` |
| `review-judge` adjudication | Anonymized critic findings + `diff-bundle.md` | Surviving findings, `D_B`, `m_B`, round rating | Enforces procedure-artifact presence per stage |
| `evals/run_eval.py --check-corpus` | `evals/corpus/seeded_cases.json` | Exit 0 (`echo baseline == 0`, unique defect match) | Validates new fake-green hone case |
| `./install.sh eval` | Skills, agents, scripts, corpus | `J_damascus >= 95.0` (target `100.0`) | Checks line budgets and protocol invariants |
| `sphinx-build -W --keep-going -n` | `docs/` + `_generated/` | Static HTML with 0 warnings | Verified locally and in `wp-local` |

---

## Norms

- Prompt budgets: `skills/hone/SKILL.md` <= 260 lines; `agents/hone-critic.md` <= 150 lines; `agents/review-judge.md` <= 150 lines.
- CI/lint gates: `bash -n`, `shellcheck`, `python3 -m unittest discover -s tests -p 'test_*.py' -v`, `python3 evals/run_eval.py --check-corpus`, `sphinx-build -W --keep-going -n -b html docs ...`, `check_control_plane_decay.py check --repo .`, and `wp-local run --sync .`.
- Branch & commit discipline: work on `feat/hone-proof-test-integrity-audit` from `origin/master`, include `Model: Gemini 4 Hydrogen (High)` on all commits, update `CHANGELOG.md` under `## [Unreleased]`.
- SI units only across all docs and tests.

---

## Safeguards

- **Must-not:**
  - Never exceed 260 lines in `skills/hone/SKILL.md` or 150 lines in `agents/hone-critic.md` / `agents/review-judge.md`.
  - Never edit `vendor/` or break `review-judge.md` compatibility with `temper`.
  - Never allow any diagnosis term of the new `seeded_cases.json` defect to appear in `HONE_PROMPT + diff` (echo baseline must remain 0).
  - Never hardcode model names, API keys, or single-vendor paths in skills or agents.
- **Failure modes considered:**
  - *Judge discarding valid `temper` findings if judge wording becomes `hone`-only:* Keep `agents/review-judge.md` explicitly stage-aware (`temper` vs. `hone` procedure artifacts).
  - *Corpus scorer leakage (`echo_baseline > 0` or cross-defect collision):* Choose novel `diagnosis` terms absent from `HONE_PROMPT` and the seeded `diff` and verified by `--check-corpus`.
  - *Unreferenced or broken Sphinx links:* Run `sphinx-build -W --keep-going -n` after all doc edits.

---

## Open Questions

- None (requirements and acceptance criteria are fully specified in Wave 1 scope).

## Assumptions (mark each as confirmed before anvil)

- `[CONFIRMED]` Sequential SPDD ID for this feature is `002` (following `001` in `.prd/001_costing-estimate.md` and `specs/001-costing-estimate/`).
- `[CONFIRMED]` `review-judge.md` serves both `temper` and `hone`, so its dual-trace rule must be scoped cleanly to `hone` conformance while preserving `temper` artifact rules.
