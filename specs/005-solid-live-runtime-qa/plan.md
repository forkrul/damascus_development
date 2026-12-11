# Implementation Plan: Undeniably Solid Non-UX Live Runtime QA (`[LIVE]` + `damascus live-check`)

**Branch**: `feat/solid-live-runtime-qa` | **Date**: 2026-12-11 | **Spec**: `specs/005-solid-live-runtime-qa/spec.md`

## REASONS Canvas

### Requirements
Implement FR-001–FR-008 and safeguard invariants INV-001–INV-004: stdlib `scripts/damascus-live-check` wired into `install.sh`, `[LIVE]` contract across `anvil`/`quench`/`hone`/`hone-critic.md`, tests, security tests, smoke/dogfood, `evals/run_eval.py`, and docs/examples/changelog.

### Entities
`LiveCheckManifest`, `LiveProbe`, `LiveQAReport` serialized as UTF-8 JSON with SI `duration_ms`.

### Approach
Mirror `scripts/damascus-revert-proof` and `scripts/damascus-agent-run` security primitives (`parse_cmd` with `shell=False` default, `validate_repo_path`, `validate_loopback_url`), add `subprocess.Popen(..., start_new_session=True)` + `os.killpg` teardown in `finally:`, enforce positive+negative polarity per surface, and keep skill/agent edits terse within line budgets.

### Structure
```
scripts/damascus-live-check        (new stdlib CLI)
install.sh                         (wire live-check)
skills/anvil/SKILL.md              ([LIVE] tag)
skills/quench/SKILL.md             (Live QA Triggers: [UX] + [LIVE])
skills/hone/SKILL.md               (critic-a [LIVE] audit)
agents/hone-critic.md              (critic-a [LIVE] BLOCKING rule)
tests/test_live_check.py           (new unit + lifecycle tests)
tests/test_scripts_security.py     (TestLiveCheckSecurity)
tests/smoke.sh                     (live-check smoke assertion)
tests/dogfood_e2e.sh               (live-check dogfood checks)
evals/run_eval.py                  (harness + protocol checks)
README.md, docs/{architecture,reference}.md, examples/cart-discounts/, CHANGELOG.md
```

### Operations
1. Manifest / CLI parsing & validation (paths inside `--repo`, bounded timeout `0 < t <= 600` s, loopback HTTP/TCP, `shell=False` by default, non-stub negative probe rule).
2. Per-surface ephemeral lifecycle (`setup_cmd` -> `start_cmd` with `start_new_session=True` -> readiness poll -> probe execution -> `finally:` `killpg` + `teardown_cmd`).
3. Polarity & report emission (`positive` >= 1 and `negative` >= 1 per surface, JSON report with `duration_ms` and excerpts).

### Norms
- `bash -n` and `shellcheck` clean on `install.sh`, `tests/smoke.sh`, `tests/dogfood_e2e.sh`, `.woodpecker/run-ci.sh`.
- `py_compile` and `unittest` 100% green.
- Prompt budgets `<= 260` (skills) and `<= 150` (agents).
- Formal verification: none (verified empirically via real subprocess/socket/security tests).

### Safeguards
- INV-001: Missing positive or negative probe on any surface fails exit `1`.
- INV-002: `os.killpg` in `finally:` guarantees zero orphan processes on success, probe failure, or timeout.
- INV-003: Unquoted shell operators, non-loopback hosts, `file://` URLs, out-of-repo paths, and invalid timeouts fail exit `1` before execution.
- INV-004: All skill/agent line counts stay within budget; `install.sh` stays bash 3.2 compatible.

## Phases
| Phase | Tasks | Delivers |
|-------|-------|----------|
| 1 Tests (Red/Amber) | T001, T002 | `tests/test_live_check.py` + `TestLiveCheckSecurity` in `tests/test_scripts_security.py` |
| 2 Mechanized Gate | T003 [LIVE] | `scripts/damascus-live-check` + `install.sh` `live-check` wiring |
| 3 Skill & Agent Contracts | T004 | `anvil`, `quench`, `hone`, `hone-critic.md` `[LIVE]` updates within budgets |
| 4 Eval, Smoke, Dogfood & Docs | T005, T006, T007 | `smoke.sh`, `dogfood_e2e.sh`, `evals/run_eval.py`, docs, examples, changelog, `live-qa-report.json` |
