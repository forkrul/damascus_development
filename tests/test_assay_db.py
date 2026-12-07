"""Unit tests for skills/assay/scripts/db.py."""

import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    import _assay_path  # noqa: F401
except ImportError:
    from tests import _assay_path  # noqa: F401

import db


class AssayDBTests(unittest.TestCase):
    def test_xdg_cache_path_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": tmp}):
                resolved = db.resolve_cache_db_path()
                self.assertEqual(resolved, Path(tmp) / "damascus" / "costing.db")

    def test_init_db_schema_permissions_and_delete_journal_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "nested" / "costing.db"
            conn = db.init_db(db_file)
            self.assertIsNotNone(conn)
            try:
                mode_row = conn.execute("PRAGMA journal_mode").fetchone()
                self.assertEqual(mode_row[0].lower(), "delete")
                tables = {
                    r[0]
                    for r in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                self.assertTrue(
                    {"sync_meta", "repositories", "pull_requests", "spec_artifacts", "harness_sessions"}.issubset(tables)
                )
                self.assertEqual(stat.S_IMODE(db_file.parent.stat().st_mode), 0o700)
                self.assertEqual(stat.S_IMODE(db_file.stat().st_mode), 0o600)
                self.assertFalse(Path(str(db_file) + "-wal").exists())
                self.assertFalse(Path(str(db_file) + "-shm").exists())
            finally:
                conn.close()

    def test_idempotent_migration_and_sync_meta(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "costing.db"
            conn1 = db.init_db(db_file)
            self.assertIsNotNone(conn1)
            db.set_sync_meta(conn1, "last_gh_sync_at", "2026-12-07T10:00:00Z")
            conn1.commit()
            conn1.close()

            conn2 = db.init_db(db_file)
            self.assertIsNotNone(conn2)
            self.assertEqual(db.get_sync_meta(conn2, "last_gh_sync_at"), "2026-12-07T10:00:00Z")
            self.assertEqual(db.get_sync_meta(conn2, "schema_version"), "1")
            conn2.close()

    def test_permission_warning_on_0644_and_status_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "costing.db"
            conn = db.init_db(db_file)
            self.assertIsNotNone(conn)
            conn.execute(
                "INSERT INTO repositories (repo_full_name, default_branch, is_private, last_synced_at) VALUES (?, ?, ?, ?)",
                ("example-org/demo", "master", 1, "2026-12-05T12:00:00Z"),
            )
            conn.execute(
                "INSERT INTO pull_requests (repo_full_name, pr_number, title, branch, author, created_at, merged_at, wall_clock_h, active_span_h) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("example-org/demo", 1, "Feat 1", "feat-1", "alice", "2026-12-04T00:00:00Z", "2026-12-05T00:00:00Z", 24.0, 12.0),
            )
            conn.execute(
                "INSERT INTO harness_sessions (session_hash, harness, provider, model_id, repo_full_name, branch, pr_number, join_confidence, started_at, duration_s, input_tokens, cached_input_tokens, output_tokens, reasoning_tokens, source_file) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("abc123", "claude", "anthropic", "claude-sonnet-4-5", "example-org/demo", "feat-1", 1, "exact_branch", "2026-12-04T12:00:00Z", 120.0, 1000, 200, 300, 0, "sess.jsonl"),
            )
            conn.execute(
                "INSERT INTO harness_sessions (session_hash, harness, provider, model_id, repo_full_name, branch, pr_number, join_confidence, started_at, duration_s, input_tokens, cached_input_tokens, output_tokens, reasoning_tokens, source_file) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("def456", "agy", "google", "gemini-2.5-pro", "example-org/demo", None, None, "repo_only", "2026-12-04T13:00:00Z", 60.0, 500, 0, 100, 0, "transcript.jsonl"),
            )
            db.set_sync_meta(conn, "last_gh_sync_at", "2026-12-05T12:00:00Z")
            conn.commit()
            conn.close()

            os.chmod(db_file, 0o644)
            metrics = db.get_db_status_metrics(db_file, as_of="2026-12-07T12:00:00Z", stale_cache_days=7)
            self.assertTrue(metrics["db_exists"])
            self.assertGreater(metrics["db_size_kb"], 0.0)
            self.assertAlmostEqual(metrics["cache_age_d"], 2.0, places=3)
            self.assertFalse(metrics["stale_warning"])
            self.assertEqual(metrics["repo_count"], 1)
            self.assertEqual(metrics["n_timeline"], 1)
            self.assertEqual(metrics["n_tokens"], 1)
            self.assertEqual(metrics["n_tokens_by_harness"], {"agy": 1, "claude": 1})
            self.assertTrue(any("0600" in w for w in metrics["permission_warnings"]))


if __name__ == "__main__":
    unittest.main()
