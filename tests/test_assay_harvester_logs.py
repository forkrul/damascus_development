"""Unit tests for skills/assay/scripts/harvester_logs.py."""

import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

try:
    import _assay_path  # noqa: F401
except ImportError:
    from tests import _assay_path  # noqa: F401

import db
import harvester_logs


class AssayHarvesterLogsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.conn = db.init_db(self.root / "costing.db")
        self.conn.execute(
            "INSERT INTO repositories (repo_full_name, default_branch, is_private, last_synced_at) VALUES (?, ?, ?, ?)",
            ("example-org/demo", "master", 1, "2026-12-06T00:00:00Z"),
        )
        # PR 1: feat-a merged Nov 10
        self.conn.execute(
            "INSERT INTO pull_requests (repo_full_name, pr_number, title, branch, author, created_at, merged_at, wall_clock_h, active_span_h) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("example-org/demo", 1, "PR 1", "feat-a", "alice", "2026-11-10T00:00:00Z", "2026-11-10T10:00:00Z", 10.0, 10.0),
        )
        # Overlapping PR 2 & PR 3 on Dec 1 for repo_only disambiguation test
        self.conn.execute(
            "INSERT INTO pull_requests (repo_full_name, pr_number, title, branch, author, created_at, merged_at, wall_clock_h, active_span_h) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("example-org/demo", 2, "PR 2", "feat-b", "alice", "2026-12-01T00:00:00Z", "2026-12-01T12:00:00Z", 12.0, 12.0),
        )
        self.conn.execute(
            "INSERT INTO pull_requests (repo_full_name, pr_number, title, branch, author, created_at, merged_at, wall_clock_h, active_span_h) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("example-org/demo", 3, "PR 3", "feat-c", "alice", "2026-12-01T01:00:00Z", "2026-12-01T14:00:00Z", 13.0, 13.0),
        )
        # Unique repo_window PR 4 on Dec 5
        self.conn.execute(
            "INSERT INTO pull_requests (repo_full_name, pr_number, title, branch, author, created_at, merged_at, wall_clock_h, active_span_h) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("example-org/demo", 4, "PR 4", "feat-d", "alice", "2026-12-05T00:00:00Z", "2026-12-05T08:00:00Z", 8.0, 8.0),
        )
        self.conn.commit()
        self.pricing_cfg = {"log_sources": {"claude": [], "agy": [], "opencode": [], "dgx": []}}

    def tearDown(self) -> None:
        self.conn.close()
        self.tmp.cleanup()

    def test_provider_mapping_and_session_hashing(self) -> None:
        self.assertEqual(harvester_logs.map_model_to_provider("anthropic/Claude-Sonnet-4-5"), "anthropic")
        self.assertEqual(harvester_logs.map_model_to_provider("google/Gemini-2.5-Pro"), "google")
        self.assertEqual(harvester_logs.map_model_to_provider("local-model"), "local_dgx")
        self.assertEqual(harvester_logs.map_model_to_provider("unknown-model"), "other")
        h1 = harvester_logs.hash_session_id("claude", "raw-secret-id", "claude-sonnet-4-5")
        self.assertEqual(len(h1), 16)
        self.assertNotIn("raw-secret-id", h1)

    def test_claude_agy_opencode_dgx_parsing_and_joins(self) -> None:
        # 1. Claude JSONL with requestId streaming chunk dedup, non-usage line, malformed line, prompt redaction
        c_dir = self.root / "claude_logs"
        c_dir.mkdir()
        c_file = c_dir / "s1.jsonl"
        c_file.write_text(
            "\n".join(
                [
                    json.dumps({"type": "user", "sessionId": "cs-1", "content": "SECRET PROMPT DO NOT STORE"}),
                    json.dumps(
                        {
                            "sessionId": "cs-1",
                            "requestId": "req-1",
                            "cwd": str(self.root / "demo"),
                            "gitBranch": "feat-a",
                            "timestamp": "2026-11-10T01:00:00Z",
                            "message": {
                                "model": "claude-sonnet-4-5",
                                "content": "SECRET CODE DO NOT STORE",
                                "usage": {
                                    "input_tokens": 100,
                                    "cache_read_input_tokens": 50,
                                    "cache_creation_input_tokens": 20,
                                    "output_tokens": 10,
                                },
                            },
                        }
                    ),
                    # Streaming final update for req-1 (replaces earlier chunk)
                    json.dumps(
                        {
                            "sessionId": "cs-1",
                            "requestId": "req-1",
                            "cwd": str(self.root / "demo"),
                            "gitBranch": "feat-a",
                            "timestamp": "2026-11-10T01:01:30Z",
                            "message": {
                                "model": "claude-sonnet-4-5",
                                "usage": {
                                    "input_tokens": 100,
                                    "cache_read_input_tokens": 50,
                                    "cache_creation_input_tokens": 20,
                                    "output_tokens": 40,
                                },
                            },
                        }
                    ),
                    "{malformed json line",
                ]
            )
            + "\n",
            encoding="utf-8",
        )

        # 2. AGY brain/<conv-id>/.system_generated/logs/transcript.jsonl (matches repo_window PR 4)
        agy_file = self.root / "brain" / "conv-xyz-999" / ".system_generated" / "logs" / "transcript.jsonl"
        agy_file.parent.mkdir(parents=True)
        agy_file.write_text(
            "\n".join(
                [
                    json.dumps({"type": "STEP", "source": "USER", "content": "PROMPT"}),
                    json.dumps(
                        {
                            "type": "PLANNER_RESPONSE",
                            "model": "gemini-2.5-pro",
                            "input_tokens": 1000,
                            "cache_read_tokens": 300,
                            "output_tokens": 250,
                            "reasoning_tokens": 50,
                            "created_at": "2026-12-05T02:00:00Z",
                            "repo": "example-org/demo",
                        }
                    ),
                    json.dumps(
                        {
                            "type": "PLANNER_RESPONSE",
                            "model": "gemini-2.5-pro",
                            "input_tokens": 500,
                            "cache_read_tokens": 100,
                            "output_tokens": 100,
                            "created_at": "2026-12-05T02:02:00Z",
                            "repo": "example-org/demo",
                        }
                    ),
                ]
            )
            + "\n",
            encoding="utf-8",
        )

        # 3. OpenCode SQLite (overlapping Dec 1 -> repo_only, pr_number=NULL)
        oc_db = self.root / "opencode.db"
        oc = sqlite3.connect(str(oc_db))
        oc.execute(
            "CREATE TABLE session (id TEXT, directory TEXT, model TEXT, tokens_input INTEGER, tokens_output INTEGER, tokens_reasoning INTEGER, tokens_cache_read INTEGER, tokens_cache_write INTEGER, time_created INTEGER, time_updated INTEGER)"
        )
        oc.execute(
            "INSERT INTO session VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("oc-1", "/tmp/demo", "anthropic/claude-opus-4-5", 200, 80, 20, 50, 10, 1796101200000, 1796101260000),
        )
        oc.commit()
        oc.close()

        # 4. DGX JSONL (unmatched repo, OpenAI prompt_tokens semantics)
        dgx_file = self.root / "dgx.jsonl"
        dgx_file.write_text(
            json.dumps(
                {
                    "timestamp": "2026-12-06T00:00:00Z",
                    "model": "local-model",
                    "prompt_tokens": 400,
                    "cached_tokens": 500,  # clamped <= prompt_tokens
                    "completion_tokens": 120,
                    "reasoning_tokens": 300,
                    "duration_s": 12.5,
                }
            )
            + "\n",
            encoding="utf-8",
        )

        # Incompatible opencode.db to verify OperationalError tolerance
        bad_oc = self.root / "bad_opencode.db"
        boc = sqlite3.connect(str(bad_oc))
        boc.execute("CREATE TABLE other (x TEXT)")
        boc.commit()
        boc.close()

        res = harvester_logs.sync_local_logs(
            self.conn,
            self.pricing_cfg,
            log_dirs=[
                f"claude={c_dir}",
                f"agy={self.root / 'brain'}",
                f"opencode={oc_db}",
                f"opencode={bad_oc}",
                f"dgx={dgx_file}",
                f"dgx={self.root / 'nonexistent.jsonl'}",
            ],
        )
        self.assertEqual(res["sessions_upserted"], 4)
        self.assertEqual(res["malformed_skipped"], 2)  # 1 bad jsonl + 1 bad opencode schema
        self.assertEqual(res["missing_paths_skipped"], 1)

        rows = {r["harness"]: dict(r) for r in self.conn.execute("SELECT * FROM harness_sessions").fetchall()}
        self.assertEqual(rows["claude"]["join_confidence"], "exact_branch")
        self.assertEqual(rows["claude"]["pr_number"], 1)
        self.assertEqual(rows["claude"]["input_tokens"], 170)  # 100 + 50 + 20
        self.assertEqual(rows["claude"]["cached_input_tokens"], 50)
        self.assertEqual(rows["claude"]["output_tokens"], 40)
        self.assertAlmostEqual(rows["claude"]["duration_s"], 90.0)

        self.assertEqual(rows["agy"]["join_confidence"], "repo_window")
        self.assertEqual(rows["agy"]["pr_number"], 4)
        self.assertEqual(rows["agy"]["input_tokens"], 1500)
        self.assertEqual(rows["agy"]["reasoning_tokens"], 50)
        self.assertAlmostEqual(rows["agy"]["duration_s"], 120.0)
        self.assertEqual(rows["agy"]["session_hash"], harvester_logs.hash_session_id("agy", "conv-xyz-999", "gemini-2.5-pro"))

        self.assertEqual(rows["opencode"]["join_confidence"], "repo_only")
        self.assertIsNone(rows["opencode"]["pr_number"])
        self.assertEqual(rows["opencode"]["input_tokens"], 260)  # 200 + 50 + 10
        self.assertAlmostEqual(rows["opencode"]["duration_s"], 60.0)

        self.assertEqual(rows["dgx"]["join_confidence"], "unmatched")
        self.assertEqual(rows["dgx"]["input_tokens"], 400)
        self.assertEqual(rows["dgx"]["cached_input_tokens"], 400)

        # Verify zero prompt text stored anywhere in DB
        dumped = json.dumps([dict(r) for r in self.conn.execute("SELECT * FROM harness_sessions").fetchall()])
        self.assertNotIn("SECRET PROMPT", dumped)
        self.assertNotIn("SECRET CODE", dumped)

        # Re-run with grown DGX session -> ON CONFLICT(session_hash) DO UPDATE
        dgx_file.write_text(
            dgx_file.read_text(encoding="utf-8")
            + json.dumps(
                {
                    "timestamp": "2026-12-06T00:01:00Z",
                    "session_id": "dgx-s2",
                    "model": "local-model",
                    "prompt_tokens": 100,
                    "completion_tokens": 50,
                }
            )
            + "\n",
            encoding="utf-8",
        )
        res2 = harvester_logs.sync_local_logs(self.conn, self.pricing_cfg, log_dirs=[f"dgx={dgx_file}"])
        self.assertEqual(res2["sessions_upserted"], 2)


if __name__ == "__main__":
    unittest.main()
