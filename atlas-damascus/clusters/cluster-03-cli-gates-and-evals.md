# Cluster 03 — Mechanized CLI Gates & Evaluation Harness

Seven stdlib-only Python 3.9+ commands under `scripts/damascus-*` turn prompt rules into deterministic checks, backed by security unit tests (`tests/test_scripts_security.py`, `10` tests) and the `evals/run_eval.py` benchmark harness.

## 11 — Model-Agnostic Runner (`damascus-agent-run`)
**Status:** Shipped (verified in `scripts/damascus-agent-run` and `tests/test_scripts_security.py`) · **Persona:** Temper / hone / consumer CI · **Supersedes/Duplicates:** —

**What it is.** Routes a prompt to `local-openai`, `ollama`, agent CLIs (`claude`, `gemini`, `codex`, `opencode`, `llm`), `custom`, or deterministic `rule-auditor` fallback, with `--probe` discovery and role routing from `.damascus/models.conf` / `DAMASCUS_*` env vars. Strips model and provider self-identification headers so judges stay blind, enforces `http`/`https` schemes, blocks non-loopback repo `.damascus/models.conf` endpoints unless `--allow-remote` is passed, never forwards `OPENAI_API_KEY` to repo URLs, and runs `claude`/`codex` critic/judge invocations read-only.

**Design surface: none — listed for completeness.** Verified by `TestAgentRunSecurity` (`3` unit tests) and `evals/run_eval.py` (`7.0 / 7.0 pts`).

---

## 12 — Amber Test Freeze (`damascus-test-lock`)
**Status:** Shipped (verified in `scripts/damascus-test-lock`, `tests/dogfood_e2e.sh`, and `tests/test_scripts_security.py`) · **Persona:** Quench orchestrator & test agents · **Supersedes/Duplicates:** —

**What it is.** Computes a SHA-256 manifest of test files at Amber (`damascus test-lock lock --task <ID>`) and fails at Green (`damascus test-lock verify`) if any locked test was modified or removed without a Golden Rule spec update. Rejects path-traversal entries outside the repository root.

**Design surface: none — listed for completeness.** Verified by `TestBddAndTestLockSecurity`, `tests/dogfood_e2e.sh`, and `evals/run_eval.py` (`7.0 / 7.0 pts`).

---

## 13 — BDD Binding Gate (`damascus-bdd-check`)
**Status:** Shipped (verified in `scripts/damascus-bdd-check`, `tests/dogfood_e2e.sh`, and `tests/test_scripts_security.py`) · **Persona:** Quench orchestrator · **Supersedes/Duplicates:** —

**What it is.** Parses Gherkin `.feature` files to verify every feature contains at least one scenario and binds to a real test/step runner, explicitly rejecting bare strings or comments that merely mention a feature name.

**Design surface: none — listed for completeness.** Verified by `TestBddAndTestLockSecurity`, `tests/dogfood_e2e.sh`, and `evals/run_eval.py` (`7.0 / 7.0 pts`).

---

## 14 — Revert-Proof & Proof Coverage (`damascus-revert-proof`, `damascus-proof-coverage`)
**Status:** Shipped (verified in `scripts/damascus-revert-proof`, `scripts/damascus-proof-coverage`, and `tests/test_scripts_security.py`) · **Persona:** Hone & labcoat · **Supersedes/Duplicates:** —

**What it is.** `damascus revert-proof` creates an isolated git worktree, reverts target production files listed in `specs/NNN-<slug>/cases.json` to their base ref, runs the guarding test with `shell=False` by default (opt-in `--allow-shell`), disables repo-controlled git hooks/`fsmonitor`, validates paths stay inside the worktree, rejects dash-prefixed git refs, and classifies the result as `RED`, `GREEN`, or `INCONCLUSIVE`. `damascus proof-coverage` fails if any changed production file lacks a `RED` revert-proof.

**Design surface: none — listed for completeness.** Verified by `TestRevertProofSecurity` (`4` tests), `tests/dogfood_e2e.sh`, and `evals/run_eval.py` (`14.0 / 14.0 pts`).

---

## 15 — Deterministic `PreToolUse` Hook Guard (`damascus-hook-guard`)
**Status:** Shipped (verified in `scripts/damascus-hook-guard` and `tests/test_scripts_security.py`) · **Persona:** Agent harness user (opt-in) · **Supersedes/Duplicates:** —

**What it is.** Reads `PreToolUse` JSON on stdin and exits non-zero to block `Edit`/`Write`/`MultiEdit`/`NotebookEdit` calls targeting `vendor/damascus/` or Amber-locked test files recorded in `test-lock.json` manifests. Documented with setup templates in `docs/reference.md`.

**Design surface: none — listed for completeness.** Verified by `TestHookGuard` (`test_allows_normal_edits_and_blocks_vendor_and_locked_tests`).

---

## 16 — Fleet Consumer Upgrader (`damascus-upgrade-consumers`)
**Status:** Shipped (verified in `scripts/damascus-upgrade-consumers` and `tests/dogfood_e2e.sh`) · **Persona:** Maintainer across multiple consumer repos · **Supersedes/Duplicates:** —

**What it is.** Scans sibling repositories for `vendor/damascus/`, refreshes links via each consumer's installer, and reports verification health while skipping symlinked `vendor/damascus/install.sh` targets that resolve outside the consumer repository unless `--allow-external-installer` is passed.

**Design surface: none — listed for completeness.** Verified by `tests/dogfood_e2e.sh` (4 consumer-upgrade test assertions).

---

## 17 — Evaluation Harness & Seeded Defect Corpus (`evals/run_eval.py`)
**Status:** Shipped (verified at `J_damascus = 100.00 / 100.00` on `origin/master @ 53708da`) · **Persona:** Damascus maintainers · **Supersedes/Duplicates:** —

**What it is.** Computes the deterministic `J_damascus` score (smoke `25`, CLI gates `35`, protocol invariants `25`, prompt-size budget `15` — failing below `95`), records rows to `evals/results.tsv`, and provides `--live-llm` / `--check-corpus` against `evals/corpus/seeded_cases.json` where an echo baseline must score `0 / 12` defects.

**Design surface: none — listed for completeness.** Verified via `./install.sh eval` (`100.00 / 100.00`, `1743` lines across 6 skills + 8 agents) and `python3 evals/run_eval.py --check-corpus`.
