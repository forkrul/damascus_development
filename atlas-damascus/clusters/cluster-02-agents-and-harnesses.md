# Cluster 02 — Agents, Installer & Vendored Harnesses

Damascus distributes its skills, 8 subagents, and pinned upstream dependencies into consumer repositories through a portable POSIX/bash 3.2 symlink installer (`install.sh`). Every dispatch agent obeys a 150-line budget with `model: inherit`.

## 07 — Multi-Harness Installer (`install.sh`)
**Status:** Shipped (verified in `install.sh`, `tests/smoke.sh`, and `tests/dogfood_e2e.sh`) · **Persona:** Consumer repo maintainer · **Supersedes/Duplicates:** —

**What it is.** `install.sh` places relative symlinks for all 6 stage skills, 6 legacy aliases (`.claude/skills/` only), 8 dispatch agents, and 7 KEEP-class superpowers skills into `.claude/` plus `.agents/` and `.gemini/` when present or requested via `--all-harnesses`. It runs on stock macOS bash 3.2, skips non-damascus files, exits non-zero if any link cannot be placed, prunes stale damascus-owned links, and dispatches `damascus <cmd>` subcommands to `scripts/damascus-*` and `evals/run_eval.py`.

**Design surface: none — listed for completeness.** CLI installer verified by `tests/smoke.sh` (`--install`, `--verify`, `--dry-run`, `--uninstall`, `--all-harnesses`, ownership guarantee, stale-link pruning) and `shellcheck`.

---

## 08 — Quench Execution Agents
**Status:** Shipped (verified across 5 files in `agents/*.md`, `77`–`104` lines each) · **Persona:** Quench subagents · **Supersedes/Duplicates:** —

**What it is.** Five specialized execution agents compose with `quench`: `bdd-scenario-writer.md` (`99` lines, Gherkin scenarios), `tdd-test-generator.md` (`104` lines, Red/Amber pytest + Hypothesis PBT + `damascus test-lock lock`), `playwright-e2e-tester.md` (`77` lines, `[UX]` browser specs), `fastapi-implementer.md` (`99` lines, minimal Amber → Green implementation with Pydantic v2 / SQLAlchemy 2.0 / UTC idioms), and `labcoat.md` (`81` lines, mutation hardening, `cases.json` revert-proof manifests, and bounded Karpathy `autoresearch` ratchets for `[HARD]` tasks).

**Design surface: none — listed for completeness.** All 5 agents pass YAML frontmatter lint (`name` + `description`), use `model: inherit`, and stay well under the 150-line budget.

---

## 09 — Read-Only Adversarial Review Agents
**Status:** Shipped (verified across `agents/temper-critic.md` `53` lines, `agents/hone-critic.md` `49` lines, `agents/review-judge.md` `45` lines) · **Persona:** Temper and hone subagents · **Supersedes/Duplicates:** —

**What it is.** Three dedicated read-only agents separate authoring context from critique and adjudication: `temper-critic.md` (read-only spec refutation with untrusted-input guards), `hone-critic.md` (read-only diff refutation with local-only/no-network/no-secrets Bash repro limits), and `review-judge.md` (blind deduplication, theater pruning, and `D_B`/`m_B` overlap scoring over anonymized findings).

**Design surface: none — listed for completeness.** All 3 agents are linked by `install.sh` across active harnesses and verified under 150 lines by `evals/run_eval.py`.

---

## 10 — Vendored Submodules & Superpowers Policy
**Status:** Shipped (verified at `vendor/superpowers` `v7.0.2` / `22f0b46` and `vendor/spec-kit` `v1.4.8` / `4ffb98d9`) · **Persona:** Damascus maintainers & CI · **Supersedes/Duplicates:** —

**What it is.** `vendor/superpowers` (`v7.0.2`) provides 15 upstream skills partitioned strictly into 7 `KEEP` (`install.sh`'s `SUPERPOWERS_KEEP`), 7 `DENY` (replaced by Damascus stages in `README.md`), and 1 `CONDITIONAL` (`test-driven-development`, overridden by Red-Amber-Green). `vendor/spec-kit` (`v1.4.8`) supplies fallback `{spec,plan,tasks}-template.md` files for `anvil`.

**Design surface: none — listed for completeness.** `.woodpecker/run-ci.sh` fails if any upstream skill in `vendor/superpowers/skills/` lacks a `KEEP` or `DENY` classification or if any template/symlink breaks.
