# Cluster 04 — Local Woodpecker CI, Sphinx Docs & Worked Example

Damascus validates every commit locally in NixOS containers via `wp-local`, publishes a zero-warning Sphinx site generated directly from the shipped skills and agents, and ships a worked five-gate feature trail under `examples/cart-discounts/`.

## 18 — Local Woodpecker CI (`.woodpecker/` & `.gitleaks.toml`)
**Status:** Shipped (verified in `.woodpecker/{ci.yml,security.yml,run-ci.sh}` and `.gitleaks.toml`) · **Persona:** Damascus maintainer · **Supersedes/Duplicates:** —

**What it is.** `.woodpecker/ci.yml` runs a consolidated `ci-gate` container on digest-pinned `nixos/nix` hydrating `vendor/superpowers` and `vendor/spec-kit` offline from `:ro` `WP_LOCAL_GITDIR` and executing bash syntax, `shellcheck`, `py_compile`, `unittest`, symlink/parity/policy checks, example completeness, `smoke.sh`, `dogfood_e2e.sh`, `install.sh eval`, `--check-corpus`, and `sphinx-build -W --keep-going -n`. `.woodpecker/security.yml` runs `gitleaks` (with `.gitleaks.toml` excluding `vendor/`) and `shellcheck -S warning` in parallel.

**Design surface: none — listed for completeness.** Executed end-to-end via `wp-local run --sync` (`wp-local: green` / `wp-local: gate ALLOW`).

---

## 19 — Sphinx Documentation & Visual Assets (`docs/`)
**Status:** Shipped (verified in `docs/` and `docs/_ext/damascus_sources.py`) · **Persona:** Evaluators & contributors · **Supersedes/Duplicates:** —

**What it is.** A MyST Markdown + Mermaid Sphinx site (`furo` theme) whose `damascus_sources.py` extension generates pages directly from `README.md`, `AGENTS.md`, `SECURITY.md`, `CHANGELOG.md`, all 6 `SKILL.md` files, all 8 `agents/*.md` files, and the worked example so docs cannot drift from agent contracts. Visual assets under `docs/assets/` ship the transparent 5-implement `hero.png` and the `1600 × 900` matte watered-steel `pipeline-map.png`.

**Design surface: none — listed for completeness.** Built with `sphinx-build -W --keep-going -n -b html docs ...` with `0` warnings.

---

## 20 — Worked Example & Optional Host Integrations
**Status:** Shipped (verified in `examples/cart-discounts/` and `README.md`) · **Persona:** Adopters & consumer repos · **Supersedes/Duplicates:** —

**What it is.** `examples/cart-discounts/` demonstrates one feature carried through every gate (`.prd/001_cart-discount-codes.md`, `spec/plan/tasks.md`, `review.md`, `quench-log.md`, `code-review.md`, `smithy-log.md`, and `.damascus/experience.md`). Optional host integrations — `.damascus/addenda/<stage>.md`, `.damascus/experience.md`, `.damascus/models.conf`, `damascus hook-guard`, board sync scripts, tmux phase signalling, external stall monitors, and drift pre-commit hooks — are used when present and skipped silently when absent.

**Design surface: none — listed for completeness.** Example artifact trail completeness is verified automatically in `.woodpecker/run-ci.sh`.
