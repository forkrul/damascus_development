"""Unit tests for skills/assay/scripts/estimator.py."""

import socket
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

try:
    import _assay_path  # noqa: F401
except ImportError:
    from tests import _assay_path  # noqa: F401

import db
import estimator


def _seed_pr(conn, repo, num, merged_at, wc_h, active_h, files_changed=4, spec=None, tokens=None, synced_at="2026-12-06T00:00:00Z"):
    conn.execute(
        "INSERT OR IGNORE INTO repositories (repo_full_name, default_branch, is_private, last_synced_at) VALUES (?, ?, ?, ?)",
        (repo, "master", 1, synced_at),
    )
    conn.execute(
        """
        INSERT INTO pull_requests (repo_full_name, pr_number, title, branch, author, created_at, merged_at, wall_clock_h, active_span_h, files_changed)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (repo, num, f"PR {num}", f"b-{num}", "alice", "2026-11-01T00:00:00Z", merged_at, wc_h, active_h, files_changed),
    )
    if spec:
        for slug, fr, nfr, ent, op, tc, ptc, uxc, ftc, sw, ht in spec:
            conn.execute(
                """
                INSERT INTO spec_artifacts (repo_full_name, pr_number, spec_slug, fr_count, nfr_count, entity_count, operation_count, task_count, parallel_task_count, ux_task_count, file_touch_count, spec_words, has_triplet)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (repo, num, slug, fr, nfr, ent, op, tc, ptc, uxc, ftc, sw, ht),
            )
    if tokens:
        for idx, (inp, cached, out, reas, conf) in enumerate(tokens):
            conn.execute(
                """
                INSERT INTO harness_sessions (session_hash, harness, provider, model_id, repo_full_name, branch, pr_number, join_confidence, started_at, duration_s, input_tokens, cached_input_tokens, output_tokens, reasoning_tokens, source_file)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (f"{repo}-{num}-{idx}", "claude", "anthropic", "claude-sonnet-4-5", repo, f"b-{num}", num, conf, merged_at, 60.0, inp, cached, out, reas, "s.jsonl"),
            )


class AssayEstimatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.target_dir = self.root / "001-target"
        self.target_dir.mkdir()
        (self.target_dir / "spec.md").write_text(
            "# Spec\n- **FR-001**: a\n- **FR-002**: b\n- **NFR-001**: c\n### Key Entities\n- **E1**: x\n",
            encoding="utf-8",
        )
        (self.target_dir / "plan.md").write_text(
            "# Plan\n## Operations\n| Op | I |\n|---|---|\n| run | x |\n",
            encoding="utf-8",
        )
        (self.target_dir / "tasks.md").write_text(
            "# Tasks\n- [ ] T001 One `a/b.py`\n- [ ] T002 [P] Two `a/c.py`\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_inclusive_quantiles_and_missing_db_uncalibrated(self) -> None:
        self.assertAlmostEqual(estimator.inclusive_quantile([10.0], 0.5), 10.0)
        self.assertAlmostEqual(estimator.inclusive_quantile([10.0, 20.0, 30.0, 40.0, 50.0], 0.25), 20.0)
        self.assertAlmostEqual(estimator.inclusive_quantile([10.0, 20.0, 30.0, 40.0, 50.0], 0.80), 42.0)

        res = estimator.estimate_target(self.target_dir, db_path=self.root / "missing.db")
        self.assertEqual(res["status"], "uncalibrated")
        self.assertEqual(res["n_timeline"], 0)
        self.assertEqual(res["n_tokens"], 0)
        self.assertIsNone(res["token_bands"])

    def test_degradation_n_tokens_0_and_2_and_stale_warning(self) -> None:
        db_file = self.root / "sparse.db"
        conn = db.init_db(db_file)
        _seed_pr(conn, "example-org/a", 1, "2026-11-20T00:00:00Z", 10.0, 5.0, files_changed=2, synced_at="2026-11-25T00:00:00Z")
        _seed_pr(conn, "example-org/a", 2, "2026-11-21T00:00:00Z", 20.0, 10.0, files_changed=3, synced_at="2026-11-25T00:00:00Z")
        db.set_sync_meta(conn, "last_gh_sync_at", "2026-11-25T00:00:00Z")
        conn.commit()
        conn.close()

        # n_tokens == 0, n < K (2 < 5), stale > 7 d
        res0 = estimator.estimate_target(self.target_dir, db_path=db_file, k=5, as_of="2026-12-07T00:00:00Z")
        self.assertEqual(res0["status"], "timeline-only")
        self.assertEqual(res0["n_timeline"], 2)
        self.assertEqual(res0["n_tokens"], 0)
        self.assertIsNone(res0["token_bands"])
        self.assertEqual(len(res0["analogs"]["timeline"]), 2)
        self.assertGreater(res0["cache_age_d"], 7.0)
        self.assertTrue(any("stale" in w.lower() for w in res0["warnings"]))

        # Add 2 token-verified PRs -> still < 3 -> timeline-only
        conn = db.init_db(db_file)
        _seed_pr(conn, "example-org/a", 3, "2026-11-22T00:00:00Z", 30.0, 15.0, tokens=[(1000, 200, 300, 0, "exact_branch")])
        _seed_pr(conn, "example-org/a", 4, "2026-11-23T00:00:00Z", 40.0, 20.0, tokens=[(2000, 400, 600, 50, "repo_window")])
        conn.commit()
        conn.close()
        res2 = estimator.estimate_target(self.target_dir, db_path=db_file, k=5, as_of="2026-12-07T00:00:00Z")
        self.assertEqual(res2["status"], "timeline-only")
        self.assertEqual(res2["n_tokens"], 2)
        self.assertIsNone(res2["token_bands"])

    def test_multi_artifact_aggregation_tie_break_m0_and_std0_guard(self) -> None:
        db_file = self.root / "agg.db"
        conn = db.init_db(db_file)
        # PR 1 has two spec_artifacts rows + two harness_sessions rows
        _seed_pr(
            conn,
            "example-org/b",
            1,
            "2026-12-01T00:00:00Z",
            12.0,
            6.0,
            spec=[("s1", 1, 1, 1, 1, 2, 1, 0, 2, 50, 1), ("s2", 1, 0, 0, 0, None, None, None, 1, 30, 0)],
            tokens=[(1000, 100, 200, 50, "exact_branch"), (500, 50, 100, 0, "repo_window")],
        )
        # PR 2 has zero spec_artifacts (files_changed fallback) + identical fr_count variance test
        _seed_pr(
            conn,
            "example-org/b",
            2,
            "2026-12-02T00:00:00Z",
            24.0,
            12.0,
            files_changed=2,
            tokens=[(3000, 300, 600, 100, "exact_branch")],
        )
        _seed_pr(
            conn,
            "example-org/b",
            3,
            "2026-12-03T00:00:00Z",
            36.0,
            18.0,
            spec=[("s3", 2, 1, 1, 1, 2, 1, 0, 2, 60, 1)],
            tokens=[(4000, 400, 800, 200, "exact_branch")],
        )
        db.set_sync_meta(conn, "last_gh_sync_at", "2026-12-06T00:00:00Z")
        conn.commit()
        conn.close()

        res = estimator.estimate_target(self.target_dir, db_path=db_file, k=2, as_of="2026-12-07T00:00:00Z")
        self.assertEqual(res["status"], "calibrated")
        self.assertEqual(res["n_tokens"], 3)
        # PR 1 aggregated tokens = 1000+200+50 + 500+100+0 = 1850
        tok_by_pr = {a["pr_number"]: a["total_tokens"] for a in res["analogs"]["tokens"]}
        if 1 in tok_by_pr:
            self.assertEqual(tok_by_pr[1], 1850)
        # Larger shared_features m breaks ties when distance == 0 or equal
        self.assertEqual(res["analogs"]["timeline"][0]["pr_number"], 3)

        # m == 0 low_feature_overlap fallback on minimal PRD with zero shared valid features
        prd_min = self.root / "001_min.md"
        prd_min.write_text("# PRD\nMinimal heading only\n", encoding="utf-8")
        # Seed DB where only 1 candidate has fr_count (std==0 / <2 excluded) -> m==0
        db_m0 = self.root / "m0.db"
        cm0 = db.init_db(db_m0)
        _seed_pr(cm0, "example-org/m", 1, "2026-12-01T00:00:00Z", 5.0, 2.0, files_changed=0)
        cm0.commit()
        cm0.close()
        # Use standard PRD with 0 words? Instead verify deterministic result when all features excluded (n=1 -> <2 values)
        res_m0 = estimator.estimate_target(prd_min, db_path=db_m0, k=5, as_of="2026-12-07T00:00:00Z")
        self.assertIn("low_feature_overlap", res_m0["warnings"])
        self.assertEqual(res_m0["analogs"]["timeline"][0]["shared_features"], 0)

    def test_1000_pr_5000_session_benchmark_under_2s_zero_socket(self) -> None:
        db_file = self.root / "bench.db"
        conn = db.init_db(db_file)
        conn.execute(
            "INSERT INTO repositories (repo_full_name, default_branch, is_private, last_synced_at) VALUES (?, ?, ?, ?)",
            ("example-org/bench", "master", 1, "2026-12-06T00:00:00Z"),
        )
        prs = [
            ("example-org/bench", i, f"PR {i}", f"b-{i}", "alice", "2026-11-01T00:00:00Z", "2026-12-01T00:00:00Z", float(i % 48 + 1), float(i % 24 + 1), i % 10 + 1)
            for i in range(1, 1001)
        ]
        conn.executemany(
            "INSERT INTO pull_requests (repo_full_name, pr_number, title, branch, author, created_at, merged_at, wall_clock_h, active_span_h, files_changed) VALUES (?,?,?,?,?,?,?,?,?,?)",
            prs,
        )
        sess = [
            (f"h-{j}", "claude", "anthropic", "claude-sonnet-4-5", "example-org/bench", f"b-{(j % 200) + 1}", (j % 200) + 1, "exact_branch", "2026-12-01T00:00:00Z", 30.0, 1000, 100, 200, 0, "s.jsonl")
            for j in range(5000)
        ]
        conn.executemany(
            "INSERT INTO harness_sessions (session_hash, harness, provider, model_id, repo_full_name, branch, pr_number, join_confidence, started_at, duration_s, input_tokens, cached_input_tokens, output_tokens, reasoning_tokens, source_file) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            sess,
        )
        db.set_sync_meta(conn, "last_gh_sync_at", "2026-12-06T00:00:00Z")
        conn.commit()
        conn.close()

        def deny_socket(*_a, **_kw):
            raise AssertionError("Network socket access is forbidden during offline estimate")

        with mock.patch.object(socket, "socket", side_effect=deny_socket):
            t0 = time.perf_counter()
            r1 = estimator.estimate_target(self.target_dir, db_path=db_file, as_of="2026-12-07T00:00:00Z")
            elapsed = time.perf_counter() - t0
            r2 = estimator.estimate_target(self.target_dir, db_path=db_file, as_of="2026-12-07T00:00:00Z")

        self.assertLess(elapsed, 2.0)
        self.assertEqual(r1, r2)  # byte-deterministic identical dict
        self.assertEqual(r1["n_timeline"], 1000)
        self.assertEqual(r1["n_tokens"], 200)


if __name__ == "__main__":
    unittest.main()
