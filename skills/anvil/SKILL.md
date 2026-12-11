---
name: anvil
description: Use after a PRD exists and before any code. Hammers a PRD into a structured spec/plan/tasks triplet, using GitHub spec-kit slash commands when available, or the vendored spec-kit templates as fallback. Stage 2 of the SPDD pipeline (forge → anvil → temper → quench → hone, orchestrated by smithy).
effort: medium
---

# Anvil — Stage 2: Speckit Decomposition

## Overview

Hammers the PRD produced by `forge` into a structured `spec.md` + `plan.md` + `tasks.md` triplet under `specs/NNN-<slug>/`. This is the second stage of the SPDD pipeline; nothing downstream starts until the triplet exists and is internally consistent.

**Announce at start:** "I'm using the anvil skill to decompose the PRD into spec/plan/tasks."

**Save artifacts to:** `specs/NNN-<feature-slug>/{spec,plan,tasks}.md`

## When to use

- A PRD exists at `.prd/NNN_<feature-slug>.md` with all 7 REASONS sections populated
- The user invokes `/anvil`, `/speckit-decomposition` (alias), or asks to "turn this PRD into a plan"
- Any time `forge` exits and the user wants to keep going

## When NOT to use

- No PRD exists → run `forge` first (refuse with that exact message)
- PRD has empty REASONS sections → return to `forge` (refuse)
- The user already has spec/plan/tasks → skip to `temper`

## Upstream Superpowers Policy (DENY redirect)

The upstream `superpowers:writing-plans` skill is **DENY** under this pipeline.

**If you would have invoked `superpowers:writing-plans`, invoke `anvil` instead.** Anvil produces a 3-file artifact set (spec/plan/tasks) instead of a single plan, mirrors GitHub spec-kit's structure, and gates the temper stage.

## Entry Preconditions

Anvil **MUST refuse to start** if any of the following fail:

1. `.prd/NNN_<feature-slug>.md` exists
2. The PRD contains all 7 REASONS sections (Requirements, Entities, Approach, Structure, Operations, Norms, Safeguards)
3. No section is empty
4. No `[ASSUMED]` markers remain unconfirmed

If any check fails: print the failure, point at `forge`, and stop.
If the host repository defines `.damascus/addenda/anvil.md`, read it before drafting and apply its domain-specific decomposition constraints. Separately, if `.damascus/experience.md` exists, read its entries whose Stage is `anvil`, and apply the Lesson of each one whose Cue matches this PRD.

## Output Contract

A directory `specs/NNN-<feature-slug>/` containing:

- `spec.md` — user stories, functional requirements (`FR-NNN`, each tagged `[DELTA]` for changed/new behavior that must fail against `HEAD` at Amber, or `[INVARIANT]` for preserved existing behavior verified via characterization tests), invariant safeguards (`INV-NNN` carried over from PRD `Must-not` items), success criteria (`SC-NNN` with concrete falsification conditions), assumptions, dependencies
- `plan.md` — REASONS-Canvas-structured: one section per REASONS letter (carrying any PRD `Formal verification:` choice into `Norms`/`Safeguards`), plus a "Phases" section that lists ordered phases of work
- `tasks.md` — task list with format `[ID] [P?] [Story] [Tag?] Description` (P = parallel-safe: touches no file another task in its phase touches, touches no shared hub — barrel/index files, router/command registries, shared schemas/types, migrations, config/lockfiles, `conftest.py`, `install.sh`, `CHANGELOG.md` — and needs no other unchecked task in that phase; Story = which user story it belongs to; optional tags: `[UX]` browser-facing → Playwright in quench, `[LIVE]` introduces/modifies an executable runtime boundary (CLI entrypoint, HTTP/RPC server, daemon/worker, DB migration, container/process wiring) → real-process/ephemeral-stack smoke probe (`damascus live-check`) in `Gate:`, `[REFACTOR]` changes existing behavior-bearing code and `[INVARIANT]` must leave it unchanged → characterization tests first, `[HARD]` genuinely tricky → quench's sample-and-select, bounded autoresearch ratchet, or opted-in bounded formal model check). Each task declares **all** files to touch, `Satisfies: FR-NNN[, INV-NNN]` linkage, and `Gate:` criteria; isolate shared-hub wiring into a sequential prep or join task.

**Task sizing budget:** cut every task so its implementation diff stays under **~400 changed lines** — the largest unit `hone`'s reviewers (or any reviewer, especially local models) can inspect reliably. A task you can't describe in one sentence, or that touches more than a handful of files, gets split. Quench logs actual diff sizes per task; oversized tasks come back as anvil feedback.

NNN is the next available sequence number under `specs/`.

## Recon & Baseline (before drafting)

Before writing `spec.md` or `plan.md`, inspect the real target files, interfaces, and module boundaries in `HEAD` so file paths, shared hubs, and `[DELTA]`/`[INVARIANT]` boundaries reflect actual code rather than guesswork. Whenever the PRD states measurable `NFR` performance, size, or parity targets, run and record the baseline measurement and exact command in `plan.md` so `quench` and `hone` can verify parity or improvement.

## Invocation Order

The three artifacts MUST be produced in this order:

1. `spec.md` — translates PRD into formal user stories + FRs + SCs
2. `plan.md` — translates `spec.md` into REASONS Canvas + ordered phases
3. `tasks.md` — translates `plan.md` phases into discrete tasks

Reverse order leaks information; later artifacts derive from earlier ones.

## Slash-Command Path (preferred)

If GitHub spec-kit slash commands are available in this session, use them:

```
/speckit.specify  — generates spec.md from the PRD
/speckit.plan     — generates plan.md from spec.md
/speckit.tasks    — generates tasks.md from plan.md
```

**To check availability:** look for `.claude/commands/speckit.*` or `.agents/commands/speckit.*` files in the host repo or check the active plugins. If `/speckit.specify` does not autocomplete, use the fallback below.

## Fallback Path (vendored spec-kit templates)

When the slash commands are not registered, generate the artifacts from the **vendored spec-kit templates** that ship with this repo:

```
vendor/spec-kit/templates/spec-template.md   → basis for spec.md
vendor/spec-kit/templates/plan-template.md   → basis for plan.md
vendor/spec-kit/templates/tasks-template.md  → basis for tasks.md
```

The templates live in the damascus checkout. If the skill is installed as a symlink, resolve the real path first (portable — no `readlink -f`, which stock macOS lacks), from whichever harness directory it is installed in:

```bash
for h in .claude .agents .gemini; do
  [ -d "$h/skills/anvil" ] && DAMASCUS="$(cd "$(cd "$h/skills/anvil" && pwd -P)/../.." && pwd)" && break
done
ls "$DAMASCUS/vendor/spec-kit/templates/"
```

If `vendor/spec-kit/` is empty, the submodule is not initialized — run `git submodule update --init --recursive` inside the damascus checkout.

**Adaptation rules when filling the templates:**

- `spec.md`: keep user stories, `FR-NNN` functional requirements (tagged `[DELTA]` or `[INVARIANT]`), `INV-NNN` safeguard invariants, and `SC-NNN` success criteria. Every FR must trace to a user story; every SC must name how it is verified and what single-line mutation or stub would falsify it (non-vacuity).
- `plan.md`: replace the template's technical-context body with the 7-section REASONS Canvas (Requirements, Entities, Approach, Structure, Operations, Norms, Safeguards — carrying the PRD's `Formal verification:` choice into `Norms`/`Safeguards`) followed by ordered Phases.
- `tasks.md`: keep spec-kit's `T001`-style IDs and `[P]` parallel markers; add `[Story]` linkage, the optional `[UX]`/`[LIVE]`/`[REFACTOR]`/`[INVARIANT]`/`[HARD]` tags (tagging runtime boundaries `[LIVE]` with a real-process/ephemeral-stack smoke probe in `Gate:`, and emitting `[HARD]` tasks naming the bounded formal model check and target `INV-NNN` when opted in), and a `Satisfies: FR-NNN[, INV-NNN]` + `Gate:` line per task.

## Refusal Behavior

If the user pushes you to skip the PRD ("just make me a spec"), explain: forging is a 5-minute step that prevents 50 minutes of rework. Then offer: forge → anvil in one go.

## Don't do this

- **Don't write code or pseudocode in any of the three artifacts.** Tasks reference file paths and describe steps; they do not contain implementation. Code belongs to `quench`.
- **Don't skip the FR ↔ task mapping check.** Every FR and `INV-NNN` safeguard must map to ≥1 task; every task must declare which FR(s)/INV(s) it satisfies. An unmapped FR will be invisible during temper.
- **Don't invent your own task ID scheme.** Use `T001, T002, …`; downstream stages (temper, smithy) parse this format.
- **Don't proceed to temper without committing the artifacts.** Uncommitted artifacts mean temper might iterate on stale state.

## Gate to Next Stage

Anvil is **complete** when:

- [ ] `spec.md`, `plan.md`, `tasks.md` all exist under `specs/NNN-<slug>/`
- [ ] Each FR and `INV-NNN` safeguard in `spec.md` maps to at least one task in `tasks.md`, and brownfield FRs are tagged `[DELTA]` or `[INVARIANT]`
- [ ] Each task in `tasks.md` declares its full file list (no `[P]` on tasks touching shared hubs or overlapping files) and `Satisfies:` + `Gate:` linkage
- [ ] Tasks are sized for a ≤400-changed-line diff; runtime-boundary tasks tagged `[LIVE]` with a real-process/ephemeral-stack `Gate:`, behavior-changing tasks `[REFACTOR]`, preserved-behavior tasks `[INVARIANT]`, genuinely tricky ones `[HARD]`
- [ ] `plan.md` REASONS Canvas is complete (all 7 sections non-empty, carrying `Formal verification:` into `Norms`/`Safeguards` and opted-in bounded formal model checks as `[HARD]` tasks)
- [ ] All artifacts are committed (or at least staged)
- [ ] If the host repo ships a board/state projection (e.g. a kanban sync script), run its sync once here. Skip silently if absent.

When complete, lead with **Needs your call** — PRD edits made while decomposing (Golden Rule), entries in spec.md's Assumptions — or "nothing", then say:

> "Spec/plan/tasks complete under `specs/NNN-<slug>/`. Next stage: **temper** (adversarial review until A++ rating). Run it now? (y/N)"

## Golden Rule (SPDD)

> When reality diverges from the prompt, fix the prompt before the code.

Spec/plan/tasks are downstream of the PRD. If anvil reveals that the PRD is incomplete (a question only emerges when you try to write FRs), **stop and edit the PRD first**, then resume anvil. Do not paper over PRD gaps with assumptions in spec.md.

## Composition

- Reads the PRD produced by `forge` (entry contract)
- Hands off to `temper` (the spec/plan/tasks become temper's input)
- References upstream `superpowers:writing-plans` for *style* (bite-sized tasks, exact file paths) but NEVER invokes it (DENY)

## References

- GitHub spec-kit: https://github.com/github/spec-kit (vendored at `vendor/spec-kit`, templates under `templates/`)
