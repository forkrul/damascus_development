# Cluster 01 — Pipeline Stages & Orchestrator

Six markdown skills form the SPDD state machine: one stateless orchestrator (`smithy`) driving five gated stages (`forge → anvil → temper → quench → hone`). Every contract lives inside its `SKILL.md` file within a strict 260-line prompt budget, and all state persists on disk under `.prd/` and `specs/NNN-<slug>/`.

## 01 — Smithy Orchestrator
**Status:** Shipped (verified in `skills/smithy/SKILL.md`, `180` lines; alias `skills/spdd-pipeline`) · **Persona:** Coding agent / maintainer · **Supersedes/Duplicates:** `superpowers:using-superpowers` (DENY)

**What it is.** Smithy inspects disk artifacts (`.prd/`, `specs/NNN-<slug>/{spec,plan,tasks,review,quench-log,code-review,smithy-log}.md`) to decide which stage runs next without relying on session memory. By default it halts at all 6 gates (stage exit, round caps on temper/hone, mid-run scope changes, Golden Rule ambiguity, drift hooks, and the 3-strike stall circuit-breaker logging `STALL:`), while opt-in `--auto-after-temper` advances unattended across `quench → hone` after `temper` locks `A++`.

**BDD flows**
```gherkin
Feature: Stateless pipeline resumption and gated execution
  Scenario: Resume mid-feature from disk artifacts
    Given .prd/001_cart-discount-codes.md and specs/001-cart-discount-codes/review.md ending in A++
    When the user invokes smithy --resume
    Then smithy selects quench as the next stage without re-running temper

  Scenario: Opt-in unattended post-temper execution halts on stall
    Given smithy --auto-after-temper is enabled after temper A++ signoff
    When quench hits 3 consecutive identical failing attempts
    Then smithy halts, logs STALL in smithy-log.md, and escalates to the user
```

**CLI & artifacts.**
- Flags: `--skip <stage>`, `--start-from <stage>`, `--resume`, `--auto-after-temper`, `--dry-run`.
- Finish step: syncs `plan.md`, `README.md`, and `CHANGELOG.md`, runs `atlas` if installed, records at most one `.damascus/experience.md` entry, and appends `FINISH:` to `smithy-log.md`.

**Verification signal.** `skills/smithy/SKILL.md` (`180` lines ≤ `260` budget) and `examples/cart-discounts/specs/001-cart-discount-codes/smithy-log.md` verified by `evals/run_eval.py` (`100.00/100.00`).

---

## 02 — Forge (Stage 1: PRD Authoring)
**Status:** Shipped (verified in `skills/forge/SKILL.md`, `170` lines; alias `skills/prd-authoring`) · **Persona:** Product author + coding agent · **Supersedes/Duplicates:** `superpowers:brainstorming` (DENY)

**What it is.** Forge turns a raw idea into a structured Product Requirements Document at `.prd/NNN_<slug>.md` populated across Fowler's 7-section REASONS Canvas (`Requirements`, `Entities`, `Approach`, `Structure`, `Operations`, `Norms`, `Safeguards`) plus explicit `Non-Goals (Scope Out)`. On brownfield repos it scans existing modules and prior specs first, and refuses to proceed to `anvil` while any section is empty or `[ASSUMED]` markers remain unconfirmed.

**BDD flows**
```gherkin
Feature: REASONS Canvas PRD authoring
  Scenario: Incomplete PRD blocks transition to anvil
    Given a draft PRD with unresolved [ASSUMED] markers
    When forge evaluates its exit gate
    Then forge refuses handoff until the user confirms or replaces each assumption
```

**CLI & artifacts.** Writes `.prd/NNN_<slug>.md`; reads `.damascus/addenda/forge.md` and Stage=`forge` entries from `.damascus/experience.md` when present.

**Verification signal.** `skills/forge/SKILL.md` (`170` lines ≤ `260` budget) and `examples/cart-discounts/.prd/001_cart-discount-codes.md` verified in CI.

---

## 03 — Anvil (Stage 2: Spec-Kit Decomposition)
**Status:** Shipped (verified in `skills/anvil/SKILL.md`, `153` lines; alias `skills/speckit-decomposition`) · **Persona:** Coding agent · **Supersedes/Duplicates:** `superpowers:writing-plans` (DENY)

**What it is.** Anvil runs a pre-drafting `Recon & Baseline` pass against `HEAD` (grounding paths and capturing measurable `NFR` baselines) and decomposes the confirmed PRD sequentially into `spec.md`, `plan.md`, and `tasks.md` under `specs/NNN-<slug>/` using `/speckit.*` commands or vendored `vendor/spec-kit/templates/` (`v1.4.8`). Requirements carry `[DELTA]`/`[INVARIANT]` and `INV-NNN` tags; tasks are sized under ~400 changed lines, tagged (`[P]`, `[UX]`, `[REFACTOR]`, `[INVARIANT]`, `[HARD]`), declare full file lists, and forbid `[P]` on shared hubs.

**BDD flows**
```gherkin
Feature: Spec triplet decomposition and shared-hub exclusion
  Scenario: Shared-hub files cannot be marked parallel
    Given a task touching install.sh or a shared router registry
    When anvil writes tasks.md
    Then the task omits [P] and isolates shared-hub wiring sequentially
```

**CLI & artifacts.** Writes `specs/NNN-<slug>/{spec,plan,tasks}.md` sequentially; maps every `FR-NNN` and `INV-NNN` to at least one `TNNN` task.

**Verification signal.** `skills/anvil/SKILL.md` (`153` lines ≤ `260` budget) and `vendor/spec-kit/templates/{spec,plan,tasks}-template.md` verified in CI.

---

## 04 — Temper (Stage 3: Adversarial Spec Review)
**Status:** Shipped (verified in `skills/temper/SKILL.md`, `218` lines; alias `skills/adversarial-review-loop`) · **Persona:** Spec reviewer subagents + judge · **Supersedes/Duplicates:** —

**What it is.** Temper stress-tests the spec triplet locally with 3 parallel read-only `temper-critic` subagents (Completeness, Feasibility, Testability & Non-Vacuity) and 1 `review-judge` subagent, with optional multi-model routing via `damascus agent-run`. Critics attach procedure artifacts (re-derived sections, data flows, test skeletons, vacuity falsifiers), round bundles stay blind to prior ratings and empty-fix rounds, and `A++` requires two consecutive zero-blocking rounds (max 5 rounds, 25% overlap cap capping scattered defects at `B+`).

**BDD flows**
```gherkin
Feature: Adversarial spec convergence
  Scenario: Two consecutive clean rounds earn A++
    Given Round 2 had 0 blocking findings and earned A+
    When Round 3 completes with 0 blocking findings and no carried UNCONFIRMED items
    Then review.md records A++ and temper opens the gate to quench
```

**CLI & artifacts.** Appends rounds to `specs/NNN-<slug>/review.md`; invokes `damascus agent-run` optionally without requiring any external API key.

**Verification signal.** `skills/temper/SKILL.md` (`218` lines ≤ `260` budget) and capture-recapture/blind-bundle invariants verified by `evals/run_eval.py`.

---

## 05 — Quench (Stage 4: BDD/TDD Execution)
**Status:** Shipped (verified in `skills/quench/SKILL.md`, `205` lines; alias `skills/bdd-tdd-execution`) · **Persona:** Test & implementation subagents · **Supersedes/Duplicates:** `superpowers:executing-plans` (DENY), `superpowers:subagent-driven-development` (DENY); overrides `superpowers:test-driven-development` (CONDITIONAL)

**What it is.** Quench drives BDD-first Red → Amber (fails for the right assertion) → Green → Refactor execution, freezing Amber tests with `damascus test-lock lock` before implementation begins. Before spawning `[P]` git worktrees, step 0 runs a pre-flight disjointness check across declared files and shared hubs, strips `[P]` on overlap, merges one task at a time with 3× stable-green reruns, enforces `damascus bdd-check`, static/mutation/traceability gates, syncs refactors into `plan.md`, and logs every task in `quench-log.md`.

**BDD flows**
```gherkin
Feature: Pre-flight disjointness and Amber test freeze
  Scenario: Overlapping declared files serialize a parallel batch
    Given T004 and T005 are tagged [P] in tasks.md and both declare shared schema files
    When quench executes step 0 pre-flight disjointness check
    Then quench strips [P], logs anvil feedback, and runs them sequentially
```

**CLI & artifacts.** Uses `damascus test-lock` and `damascus bdd-check`; writes `specs/NNN-<slug>/quench-log.md`.

**Verification signal.** `skills/quench/SKILL.md` (`205` lines ≤ `260` budget) and mechanized gates verified end-to-end by `tests/dogfood_e2e.sh`.

---

## 06 — Hone (Stage 5: Adversarial Diff Review)
**Status:** Shipped (verified in `skills/hone/SKILL.md`, `210` lines; alias `skills/code-review-loop`) · **Persona:** Code reviewer subagents + judge · **Supersedes/Duplicates:** `superpowers:requesting-code-review` (DENY)

**What it is.** Hone packs committed changes into ≤400-line review units and runs local adversarial diff review with 3 read-only `hone-critic` lenses (Spec Conformance, Security & AI-coding checks, Simplicity) plus `review-judge`. Every blocking finding carries a repro, fixes cannot alter Amber-locked tests, and every fix must pass `damascus revert-proof` (reverting to `RED`) and `damascus proof-coverage` (100% changed production file coverage) until two consecutive clean rounds reach `A++` (max 3 rounds).

**BDD flows**
```gherkin
Feature: Mechanized revert-proof code review loop
  Scenario: Fix verified by isolated worktree revert
    Given a BLOCKING finding fixed in a committed patch
    When hone runs damascus revert-proof and damascus proof-coverage
    Then the reverted file fails its guarding test RED and proof coverage reports 100%
```

**CLI & artifacts.** Writes `specs/NNN-<slug>/diff-bundle.md`, `specs/NNN-<slug>/cases.json`, and `specs/NNN-<slug>/code-review.md`.

**Verification signal.** `skills/hone/SKILL.md` (`210` lines ≤ `260` budget) and `damascus revert-proof` / `proof-coverage` verified by `tests/dogfood_e2e.sh` and `tests/test_scripts_security.py`.
