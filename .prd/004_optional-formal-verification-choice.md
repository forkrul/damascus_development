# PRD 004: Opt-In Formal Verification (`TLA+` / `Lean 4` / Model Checking) with Explicit User Choice

**Status:** Confirmed (ready for anvil)
**Sequence:** 004
**Author:** Damascus Maintainers
**Created:** 2026-12-11

> **Raw Idea:**
> Wave 3: Smithy Upgrade #4 — Opt-In Formal Verification (`TLA+` / `Lean 4` / Model Checking) with Explicit User Choice:
> 1. `skills/forge/SKILL.md`: Under Safeguards / Elicitation, when a feature involves state machines, concurrency, distributed protocols, retries/idempotency, or algebraic/financial invariants, explicitly present the optional formal verification choice to the user (`none (default) | TLA+/TLC | Lean 4 | Z3/Alloy`) and record the explicit choice (`Formal verification: none | <tool> — <target invariants>`) in `## Safeguards`.
> 2. `skills/anvil/SKILL.md`: Carry the user's formal verification choice into `plan.md` (`Norms`/`Safeguards`) and `tasks.md` (`[HARD]` tasks naming the bounded formal model check when opted in).
> 3. `skills/temper/SKILL.md` (<= 260 lines): If formal verification was opted in, `critic-b` / `temper` verifies the state-transition / formal model check criteria before coding; if concurrency/protocol invariants exist with no recorded choice, surface the option under `Needs your call` so the user consciously decides rather than silently skipping.
> 4. `skills/quench/SKILL.md` (<= 260 lines): Add a concise 3rd opt-in `[HARD]` mode: Bounded Formal Model Check (e.g., TLA+/TLC, Lean 4, Alloy, Z3) for opted-in state-transition/algebraic `INV-NNN` invariants; log tool + result in `quench-log.md` (`formal: <tool> ok (<states/theorems>)` or `formal: skipped (user opted out)` / `tool not installed` — never silently dropped, never mandatory when opted out).
> 5. `skills/smithy/SKILL.md` (<= 260 lines): Surface any pending formal-verification opt-in choice or `formal: tool not installed` waiver under `Needs your call` at the relevant stage gate.
> 6. Tests & Docs: Add unit/eval coverage checking the optional formal-check contract and prompt line budgets (`./install.sh eval` >= 95/100, target 100.00/100.00); add an opt-in formal verification recipe (including `.damascus/addenda/{temper,quench}.md` example for TLA+ / Lean 4) in `docs/reference.md`; update `README.md`, `docs/architecture.md`, and `CHANGELOG.md` (`## [Unreleased]`); verify Sphinx zero-warning build.

---

## Requirements

### Scope In (User Outcomes & Concrete Examples)
- **Outcome 1 (Explicit Opt-In Choice in `forge`):** When a feature involves state machines, concurrency, distributed protocols, retries/idempotency, or algebraic/financial invariants, `forge` explicitly presents the optional formal verification choice (`none (default) | TLA+/TLC | Lean 4 | Z3/Alloy`) under Elicitation / Safeguards and records `Formal verification: none | <tool> — <target invariants>` in `## Safeguards`.
- **Outcome 2 (Propagation Through `anvil` and `temper`):** `anvil` carries the recorded choice into `plan.md` (`Norms`/`Safeguards`) and, when opted in, emits `[HARD]` tasks naming the bounded formal model check in `tasks.md`. `temper` (`critic-b` / Feasibility + Gate) verifies state-transition / formal model check criteria before coding when opted in, and surfaces an unrecorded choice on concurrency/protocol invariants under `Needs your call` rather than silently skipping.
- **Outcome 3 (Opt-In 3rd `[HARD]` Mode & Audit Trail in `quench` + `smithy`):** `quench` adds a 3rd opt-in `[HARD]` mode (`Bounded Formal Model Check` using TLA+/TLC, Lean 4, Alloy, or Z3) for opted-in state-transition/algebraic `INV-NNN` invariants and records the explicit outcome in `quench-log.md` (`formal: <tool> ok (<states/theorems>)`, `formal: skipped (user opted out)`, or `formal: tool not installed`). `smithy` surfaces any pending formal-verification choice or `formal: tool not installed` waiver under `Needs your call` at the relevant stage gate.
- **Outcome 4 (Automated Verification & Documentation):** Unit tests in `tests/` and protocol checks in `evals/run_eval.py` verify the opt-in formal-verification contract and strict `<= 260`-line budgets without regressing `J_damascus` (`100.00 / 100.00`); `docs/reference.md` documents the `.damascus/addenda/{temper,quench}.md` TLA+ / Lean 4 recipe, and `README.md`, `docs/architecture.md`, and `CHANGELOG.md` (`## [Unreleased]`) stay synchronized with zero Sphinx warnings.

### Non-Goals (Scope Out)
- Do not make formal verification mandatory when the user selects `none` or when a feature has no state-machine/concurrency/algebraic invariants.
- Do not install heavy external proof-assistant binaries (`tlc`, `lean`, `z3`, `alloy`) into Damascus itself or add required network/API calls to `temper` or `hone`.
- Do not modify `vendor/` submodules or break any existing `evals/run_eval.py` component checks or `tests/smoke.sh` / `tests/dogfood_e2e.sh` contracts.

### Non-Functional
- **NFR-1 (Prompt line budgets & KV-cache compactness):** Every `skills/<stage>/SKILL.md` (`forge`, `anvil`, `temper`, `quench`, `hone`, `smithy`) MUST stay strictly `<= 260` lines (especially `temper` and `quench`); every `agents/*.md` MUST stay `<= 150` lines with `model: inherit`.
- **NFR-2 (Local-only & model-agnostic):** `temper` and `hone` remain 100% local-only with zero required API keys or vendor-specific model names.
- **NFR-3 (Evaluation & CI integrity):** `./install.sh eval` scores `>= 95.00` (target `100.00 / 100.00`), `python3 evals/run_eval.py --check-corpus` exits `0`, `sphinx-build -W --keep-going -n -b html docs ...` exits `0` with zero warnings, and `wp-local run --sync .` reports `gate ALLOW`.
- **NFR-4 (SI units & empirical honesty):** Use SI units (`s`, `ms`, lines) exclusively and zero synthetic/simulated/mocked empirical claims.

---

## Entities

| Name | Description | Key fields |
|------|-------------|------------|
| `FormalVerificationChoice` | Explicit user decision recorded in PRD `## Safeguards` and carried into `plan.md` | `tool` (`none` \| `TLA+/TLC` \| `Lean 4` \| `Z3/Alloy`), `target_invariants` |
| `BoundedFormalCheck` | 3rd `[HARD]` mode in `quench` verifying opted-in `INV-NNN` properties | `task_id`, `tool`, `bound`, `status` (`ok (<states/theorems>)` \| `skipped (user opted out)` \| `tool not installed`) |
| `PendingFormalDecision` | Unrecorded formal choice or `tool not installed` waiver surfaced at stage gates | `stage` (`temper` \| `quench`), `reason`, `needs_your_call_entry` |

---

## Approach

Thread explicit user-governed opt-in formal verification cleanly across the five pipeline skills without inflating prompt size past 260 lines or breaking any existing tested invariant:
1. `forge` introduces the choice menu (`none (default) | TLA+/TLC | Lean 4 | Z3/Alloy`) when concurrency/state-machine/protocol/retry/algebraic invariants are present and records `Formal verification: none | <tool> — <target invariants>` in `## Safeguards`.
2. `anvil` copies the choice into `plan.md` (`Norms`/`Safeguards`) and tags opted-in bounded formal model check tasks `[HARD]` in `tasks.md`.
3. `temper` checks opted-in state-transition/formal model criteria via `critic-b` before coding, and raises unrecorded concurrency/protocol choices under `Needs your call`.
4. `quench` adds a concise 3rd `[HARD]` mode for Bounded Formal Model Check and logs explicit `formal: ...` lines in `quench-log.md` (never silently dropped, never mandatory when opted out).
5. `smithy` surfaces pending opt-in choices and `formal: tool not installed` waivers under `Needs your call`.
6. Unit tests, `evals/run_eval.py`, `docs/reference.md` (`.damascus/addenda/{temper,quench}.md` recipe), `README.md`, `docs/architecture.md`, and `CHANGELOG.md` keep docs, evals, and Sphinx synchronized.

---

## Structure

```text
skills/forge/SKILL.md                 # Safeguards template + elicitation choice (<= 260 lines)
skills/anvil/SKILL.md                 # Carry choice to plan.md & [HARD] tasks in tasks.md (<= 260 lines)
skills/temper/SKILL.md                # Opted-in critic-b check + Needs your call gate (<= 260 lines)
skills/quench/SKILL.md                # 3rd [HARD] Bounded Formal Model Check + quench-log line (<= 260 lines)
skills/smithy/SKILL.md                # Surface pending formal choice / waiver in Needs your call (<= 260 lines)
evals/run_eval.py                     # Optional formal-check protocol invariant verification
tests/test_formal_verification_contract.py  # Unit tests for opt-in formal verification & <= 260 line budgets
docs/reference.md                     # Opt-in formal verification recipe (.damascus/addenda/{temper,quench}.md)
docs/architecture.md                  # Pipeline & quench [HARD] / gate summary update
README.md                             # Optional host-repo / gate summary update
CHANGELOG.md                          # Entry under ## [Unreleased]
```

---

## Operations

| Operation | Input | Output | Notes |
|-----------|-------|--------|-------|
| `forge` Safeguards elicitation | Feature idea with state/concurrency/algebraic risk | `Formal verification: none \| <tool> — <target invariants>` | Default `none` when user opts out |
| `anvil` decomposition | PRD `## Safeguards` choice | `plan.md` `Norms`/`Safeguards` + `[HARD]` tasks in `tasks.md` | `[HARD]` formal tasks emitted only when opted in |
| `temper` `critic-b` + gate | Triplet + `Formal verification` field | Model-check criteria verification or `Needs your call` prompt | Tightened prose to stay `<= 260` lines |
| `quench` `[HARD]` mode 3 | Opted-in `[HARD]` formal task | `formal: <tool> ok (<states/theorems>)` \| `skipped (user opted out)` \| `tool not installed` | Logged in `quench-log.md` |
| `smithy` gate handoff | `review.md` / `quench-log.md` / `plan.md` | `Needs your call` entry for pending choice or waiver | Never blocks when opted out |

---

## Norms

- Prompt budgets: every `skills/*/SKILL.md` `<= 260` lines; every `agents/*.md` `<= 150` lines (`model: inherit`).
- Preserve all existing `evals/run_eval.py` checks (`D_B`/`m_B`, `Vacuity Check`, `M0 Micro-Temper`, `[DELTA]`/`[INVARIANT]`, `.damascus/addenda/<stage>.md`, `damascus agent-run`, `autoresearch`) and `tests/test_assay_bdd.py` assertions (`--if-configured`, `--write-report`, `--append-review`, `uncalibrated`, `cost-estimate.md`).
- Commit discipline: `feat/optional-formal-verification-choice` from `origin/master`, `Model: Gemini 4 Hydrogen (High)` trailer on all commits, `CHANGELOG.md` updated under `## [Unreleased]`, SI units only.

---

## Safeguards

- **Formal verification:** none — documentation/skill-contract change with no runtime concurrency, distributed protocol, or financial arithmetic (verified deterministically by `unittest`, `evals/run_eval.py`, and `sphinx-build`).
- **Must-not:**
  - Never exceed `260` lines in any `skills/*/SKILL.md` (especially `skills/temper/SKILL.md` and `skills/quench/SKILL.md`).
  - Never break existing `evals/run_eval.py`, `tests/test_assay_bdd.py`, `tests/test_hone_eval_protocol.py`, `tests/smoke.sh`, or `tests/dogfood_e2e.sh` assertions when tightening skill prose.
  - Never make formal verification mandatory when the user selects `none`, and never drop an opted-in check silently without logging `formal: tool not installed` or `formal: skipped (user opted out)`.
- **Failure modes considered:**
  - *Line-budget overrun in `temper` or `quench`:* Tighten non-essential wordiness while preserving every existing tested phrase (`Vacuity Check`, `M0 Micro-Temper`, `D_B`, `m_B`, `damascus agent-run`, `.damascus/addenda/*.md`, `autoresearch`, `--if-configured`, `uncalibrated`).
  - *Sphinx cross-reference warnings:* Verify `sphinx-build -W --keep-going -n -b html docs ...` exits `0` with zero warnings.

---

## Open Questions

- None (all requirements and file targets are specified in Wave 3 scope).

## Assumptions (mark each as confirmed before anvil)

- `[CONFIRMED]` Sequential SPDD ID for this feature is `004` (following `003` in `.prd/003_assay-verification-churn-telemetry.md`).
- `[CONFIRMED]` `Formal verification: none` is the default when a user opts out or a feature has no state-machine/concurrency/protocol/retry/algebraic invariants.
