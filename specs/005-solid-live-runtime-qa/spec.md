# Feature Specification: Undeniably Solid Non-UX Live Runtime QA (`[LIVE]` + `damascus live-check`)

**Feature Branch**: `feat/solid-live-runtime-qa`
**Created**: 2026-12-11
**Status**: Draft (anvil)
**Input**: PRD `.prd/005_solid-live-runtime-qa.md`

## User Scenarios & Testing

### User Story 1 - Mechanized `damascus live-check` Runtime Gate (Priority: P1)
An engineer or `quench` run executes `./install.sh live-check` against a manifest or CLI probe flags to verify real runtime boundaries with both happy-path and error/refusal-path probes, clean ephemeral lifecycle teardown, and an auditable JSON report.

**Why this priority**: Without the mechanized gate, `[LIVE]` tasks have no deterministic enforcement.

**Independent Test**: Run `damascus live-check` on a temporary server/CLI with positive+negative probes and verify exit `0`, JSON evidence output (`duration_ms`, `polarity`), zero leaked child PIDs, and exit `1` when the negative probe is missing or a stub returns `200 OK` / exit `0`.

**Acceptance Scenarios**:
1. **Given** a manifest with an ephemeral `start_cmd`, loopback readiness (`ready_url`/`ready_tcp`/`ready_cmd`), and at least one `positive` and one `negative` probe per surface, **When** `damascus live-check` runs, **Then** it starts the process, waits for readiness, runs both probes, terminates the process group in `finally:`, writes `--report-out` with `duration_ms` and excerpts, and exits `0`.
2. **Given** a manifest or CLI invocation with only a `positive` probe (no `negative` probe on that surface), **When** `damascus live-check` runs, **Then** it fails with exit `1` and reports missing polarity coverage.
3. **Given** a probe whose command hangs past `--timeout`, **When** `damascus live-check` runs, **Then** it terminates the probe/lifecycle cleanly with zero orphan processes and exits `1`.

### User Story 2 - Security Hardening Against Untrusted Manifests & Flags (Priority: P1)
`damascus live-check` treats manifests, commands, URLs, and paths as untrusted inputs.

**Why this priority**: Matches Damascus security invariants (`tests/test_scripts_security.py`).

**Independent Test**: Pass shell metacharacters without `--allow-shell`, non-loopback URLs, and `../` paths to `damascus live-check` and verify exit `1` with zero side effects.

**Acceptance Scenarios**:
1. **Given** a `cmd` string containing `&& touch marker` without `--allow-shell`, **When** `damascus live-check` runs, **Then** it exits `1` without executing the shell operator or creating `marker`.
2. **Given** a non-loopback `ready_url`, `ready_tcp`, or HTTP probe URL (or `file://` scheme), **When** `damascus live-check` runs, **Then** it rejects the non-loopback endpoint and exits `1`.
3. **Given** a `--manifest`, `--report-out`, or manifest `cwd` escaping `--repo`, **When** `damascus live-check` runs, **Then** it rejects the path traversal and exits `1`.

### User Story 3 - `[LIVE]` Pipeline Contract Across `anvil`, `quench`, `hone`, and `hone-critic` (Priority: P1)
`anvil`, `quench`, `hone`, and `agents/hone-critic.md` require `[LIVE]` tagging on runtime boundaries, real `damascus live-check` execution in `quench`, and `BLOCKING` audit enforcement in `hone`.

**Why this priority**: Closes the loophole where mock-only tests green-light broken CLI/HTTP/daemon/DB wiring.

**Independent Test**: Run `tests/test_live_check.py`, `tests/smoke.sh`, `tests/dogfood_e2e.sh`, `./install.sh eval`, and Sphinx docs build.

**Acceptance Scenarios**:
1. **Given** a task touching a runtime boundary, **When** `anvil` decomposes it, **Then** the task carries `[LIVE]` and a real-process smoke probe in `Gate:`.
2. **Given** `[LIVE]` tasks in `quench`, **When** `quench` runs, **Then** it executes `damascus live-check` (no mock substitutes, both polarities) and logs `live-qa: ok (<N> probes, <report path>)` (or explicit skipped when none exist).
3. **Given** a runtime-boundary diff in `hone`, **When** `critic-a` audits it without a passing `live-qa-report.json`, **Then** `critic-a` raises `BLOCKING`.

## Requirements

### Functional Requirements
- **FR-001 [DELTA]**: Ship `scripts/damascus-live-check` (stdlib Python 3.9+) and wire `live-check` in `install.sh` (bash 3.2 compatible).
- **FR-002 [DELTA]**: Support declarative JSON manifests (`specs/NNN-<slug>/live-checks.json`) and CLI flags (`--id`, `--cmd`, `--expect-exit`, `--expect-stdout-regex`, `--forbid-stdout-regex`, `--timeout`, `--neg-cmd`, etc.), plus optional ephemeral lifecycle (`setup_cmd`, `start_cmd`, `ready_cmd` / loopback `ready_url` / `ready_tcp`, `teardown_cmd`) with `finally:` process-group termination.
- **FR-003 [DELTA]**: Require BOTH `positive` and `negative` probes per runtime surface; reject single-polarity runs or bare exit-0 / HTTP-200 negative probes with exit `1`.
- **FR-004 [DELTA]**: Write auditable JSON report (`--report-out`) containing command/URL, exit/HTTP code, `duration_ms` (SI `ms`), `polarity`, and truncated `stdout_excerpt`/`stderr_excerpt`.
- **FR-005 [DELTA]**: Enforce `shell=False` default (opt-in `--allow-shell`), loopback-only HTTP/TCP validation (`127.0.0.1`, `localhost`, `::1`), `--repo` path containment, and bounded `--timeout` (`0 < timeout <= 600` s).
- **FR-006 [DELTA]**: Update `skills/anvil/SKILL.md`, `skills/quench/SKILL.md`, `skills/hone/SKILL.md`, and `agents/hone-critic.md` with the `[LIVE]` contract while keeping every `SKILL.md <= 260` lines and every `agents/*.md <= 150` lines (`model: inherit`).
- **FR-007 [DELTA]**: Add unit & security tests (`tests/test_live_check.py`, `tests/test_scripts_security.py`), extend `tests/smoke.sh`, `tests/dogfood_e2e.sh`, and `evals/run_eval.py` (`J_damascus >= 95.00`).
- **FR-008 [DELTA]**: Update `README.md`, `docs/architecture.md`, `docs/reference.md`, `examples/cart-discounts/`, and `CHANGELOG.md` (`## [Unreleased]`), passing `sphinx-build -W --keep-going -n`.

### Invariant Safeguards
- **INV-001**: A stub unconditionally returning `200 OK` or exit `0` MUST fail `damascus live-check`.
- **INV-002**: Spawned `start_cmd` process groups MUST be terminated in `finally:` with zero orphan processes.
- **INV-003**: `shell=False` default, loopback-only URL/TCP checks, `--repo` path containment, and bounded timeouts MUST reject adversarial inputs before execution.
- **INV-004**: Prompt line budgets (`<= 260` skills, `<= 150` agents) and `install.sh` bash 3.2 compatibility MUST remain intact.

## Success Criteria
- **SC-001**: `python3 -m unittest discover -s tests -p 'test_*.py' -v` passes 100% including `test_live_check.py` and `TestLiveCheckSecurity`. Falsifier: removing `killpg` or polarity check fails `test_live_check.py`.
- **SC-002**: `tests/smoke.sh` and `tests/dogfood_e2e.sh` pass exercising `install.sh live-check`. Falsifier: breaking `install.sh` `live-check` dispatch fails both scripts.
- **SC-003**: `./install.sh eval` scores `>= 95.00` (target `100.00 / 100.00`) and `--check-corpus` exits `0`. Falsifier: exceeding 260 lines in a stage skill deducts simplicity points.
- **SC-004**: `sphinx-build -W --keep-going -n -b html docs docs/_build/html` and `wp-local run --sync .` pass (`wp-local: gate ALLOW`). Falsifier: broken link or missing doc section fails `-W`.
- **SC-005**: Self-dogfood `./install.sh live-check --manifest specs/005-solid-live-runtime-qa/live-checks.json --report-out specs/005-solid-live-runtime-qa/live-qa-report.json` passes with positive+negative probes against `install.sh live-check`. Falsifier: omitting negative probe in `live-checks.json` fails exit `1`.
