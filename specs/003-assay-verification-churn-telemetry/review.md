# Adversarial Review Log — Verification vs. Rework Churn Telemetry in `assay`

## Round 1 — 2026-12-11 13:33
- Critics: completeness, feasibility, testability (re-derived Entities/Operations, traced `log/trail -> db/md_parser -> estimator -> assay churn`, drafted per-SC falsifiers)
- Blocking: 1  Unconfirmed: 0  Nits: 1 (killed — `churn` output column ordering is presentation-only)
- Blocking Overlap (m_B / D_B): 0/1 (D_B < 4 — signal not computed, no cap)
- Rating: B+
- Findings applied:
  1. spec.md FR-005 (feasibility#1) — `assay churn` opens `costing.db` read-only via `open_readonly_db()`; if a user runs `assay churn` against an un-migrated v1 `costing.db` before running `assay sync`, `SELECT stage FROM harness_sessions` would fail with `OperationalError: no such column: stage`. Updated FR-005 so `compute_churn_telemetry()` inspects `PRAGMA table_info` before querying v2 columns and degrades gracefully (`stage = "unknown"`, `status = "uncalibrated"`) on read-only v1 DBs.

## Round 2 — 2026-12-11 13:34
- Critics: completeness, feasibility, testability (verified v1 read-only guard, `f0..f5` GraphQL blob ordering preservation, deduplicated `SCR-\d+`, and zero prompt storage `INV-001`)
- Blocking: 0  Unconfirmed: 0  Nits: 0
- Blocking Overlap (m_B / D_B): 0/0 (N/A — D_B = 0)
- Rating: A+  (clean pass 1 of 2)

## Round 3 — 2026-12-11 13:35
- Critics: completeness, feasibility, testability (red-team confirmation pass; verified `tests/test_assay_db.py` schema version update, `examples/cart-discounts/` real-trail parsing, and `--if-configured` zero-output contract)
- Blocking: 0  Unconfirmed: 0  Nits: 0
- Blocking Overlap (m_B / D_B): 0/0 (N/A — D_B = 0)
- Rating: A++  ← exit (clean pass 2 of 2)
