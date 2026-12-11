"""Unit and integration tests for SPDD verification vs. rework churn telemetry in assay."""

from __future__ import annotations

import io
import json
import os
import socket
import sqlite3
import subprocess
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

try:
    import _assay_path  # noqa: F401
except ImportError:
    from tests import _assay_path  # noqa: F401

import assay_cli
import db
import estimator
import harvester_gh
import harvester_logs
import md_parser

REPO_ROOT = Path(__file__).resolve().parent.parent


class AssayChurnParserTests(unittest.TestCase):
    """FR-002: Deterministic trail extraction from specs/NNN-<slug>/."""

    def test_parses_real_example_and_spec_002_trails(self) -> None:
        cart_dir = REPO_ROOT / "examples" / "cart-discounts" / "specs" / "001-cart-discount-codes"
        cart_churn = md_parser.extract_trail_churn(cart_dir)
        self.assertEqual(cart_churn["temper_rounds"], 3)
        self.assertEqual(cart_churn["temper_rework_rounds"], 1)
        self.assertEqual(cart_churn["temper_clean_rounds"], 2)
        self.assertFalse(cart_churn["temper_first_pass"])
        self.assertEqual(cart_churn["review_rating"], "A++")

        self.assertEqual(cart_churn["hone_rounds"], 3)
        self.assertEqual(cart_churn["hone_rework_rounds"], 1)
        self.assertEqual(cart_churn["hone_clean_rounds"], 2)
        self.assertFalse(cart_churn["hone_first_pass"])
        self.assertEqual(cart_churn["code_review_rating"], "A++")

        self.assertEqual(cart_churn["quench_task_count"], 6)
        self.assertEqual(cart_churn["quench_retry_count"], 1)
        self.assertEqual(cart_churn["quench_waiver_count"], 1)
        self.assertEqual(cart_churn["freeze_exception_count"], 1)
        self.assertEqual(cart_churn["stall_count"], 0)
        self.assertEqual(cart_churn["bypass_count"], 0)
        self.assertEqual(cart_churn["micro_temper_count"], 0)
        self.assertAlmostEqual(cart_churn["rework_round_share"], 2.0 / 6.0, places=4)

        s002_dir = REPO_ROOT / "specs" / "002-hone-proof-test-integrity-audit"
        s002_churn = md_parser.extract_trail_churn(s002_dir)
        self.assertEqual(s002_churn["temper_rounds"], 2)
        self.assertEqual(s002_churn["temper_rework_rounds"], 0)
        self.assertTrue(s002_churn["temper_first_pass"])
        self.assertEqual(s002_churn["hone_rounds"], 2)
        self.assertEqual(s002_churn["hone_rework_rounds"], 0)
        self.assertTrue(s002_churn["hone_first_pass"])
        self.assertEqual(s002_churn["quench_task_count"], 7)
        self.assertEqual(s002_churn["quench_retry_count"], 0)
        self.assertEqual(s002_churn["stall_count"], 0)
        self.assertEqual(s002_churn["rework_round_share"], 0.0)

    def test_parses_stall_bypass_and_deduplicates_scr_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sdir = Path(tmp) / "specs" / "009-churn"
            sdir.mkdir(parents=True)
            (sdir / "spec.md").write_text(
                "# Spec\n- FR-001: x\nTemplate placeholder SCR-NNN must be ignored.\n"
                "### Spec Change Record SCR-001\n- Trigger: edge case\n"
                "### Spec Change Record SCR-002\n- Trigger: rounding\n",
                encoding="utf-8",
            )
            (sdir / "smithy-log.md").write_text(
                "# Smithy Log\n"
                "2026-12-10 STALL: quench T002 failed 3 times\n"
                "2026-12-10 STALL: hone unit U1 loop\n"
                "2026-12-10 BYPASS: temper skipped at 2026-12-10T12:00:00Z by user\n"
                "2026-12-10 SCR-001: ratified micro-temper\n"
                "2026-12-10 SCR-003: extra micro-temper logged in smithy\n",
                encoding="utf-8",
            )
            churn = md_parser.extract_trail_churn(sdir)
            self.assertEqual(churn["stall_count"], 2)
            self.assertEqual(churn["bypass_count"], 1)
            # SCR-001 (deduplicated across spec.md & smithy-log.md), SCR-002, SCR-003 => 3
            self.assertEqual(churn["micro_temper_count"], 3)
            self.assertIsNone(churn["temper_rounds"])
            self.assertIsNone(churn["hone_rounds"])
            self.assertIsNone(churn["rework_round_share"])


class AssayStageAttributionTests(unittest.TestCase):
    """FR-003, INV-001, INV-002: Evidence-only SPDD stage attribution across all 4 harnesses."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.conn = db.init_db(self.root / "costing.db")
        self.pricing_cfg = {"log_sources": {"claude": [], "agy": [], "opencode": [], "dgx": []}}

    def tearDown(self) -> None:
        self.conn.close()
        self.tmp.cleanup()

    def test_explicit_stage_signals_and_unknown_fallback_no_prompt_leakage(self) -> None:
        c_dir = self.root / "claude"
        c_dir.mkdir()
        # Session 1: explicit /forge -> planning
        (c_dir / "c1.jsonl").write_text(
            "\n".join(
                [
                    json.dumps({"type": "user", "sessionId": "s-forge", "content": "/forge SECRET_FORGE_PROMPT"}),
                    json.dumps(
                        {
                            "sessionId": "s-forge",
                            "requestId": "r1",
                            "timestamp": "2026-12-01T10:00:00Z",
                            "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 100, "output_tokens": 20}},
                        }
                    ),
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        # Session 2: explicit read of skills/hone/SKILL.md -> hone
        (c_dir / "c2.jsonl").write_text(
            json.dumps(
                {
                    "sessionId": "s-hone",
                    "requestId": "r2",
                    "timestamp": "2026-12-01T11:00:00Z",
                    "message": {
                        "model": "claude-sonnet-4-5",
                        "content": [{"type": "tool_use", "name": "Read", "input": {"file_path": ".claude/skills/hone/SKILL.md"}}],
                        "usage": {"input_tokens": 200, "output_tokens": 30},
                    },
                }
            )
            + "\n",
            encoding="utf-8",
        )
        # Session 3: ordinary prose containing English words "plan", "forge", "temper" without slash/path -> unknown!
        (c_dir / "c3.jsonl").write_text(
            json.dumps(
                {
                    "sessionId": "s-prose",
                    "requestId": "r3",
                    "timestamp": "2026-12-01T12:00:00Z",
                    "message": {
                        "model": "claude-sonnet-4-5",
                        "content": "Let us plan to forge ahead and temper our expectations SECRET_PROSE_PROMPT",
                        "usage": {"input_tokens": 300, "output_tokens": 40},
                    },
                }
            )
            + "\n",
            encoding="utf-8",
        )

        # AGY: explicit /temper in USER step -> temper
        agy_dir = self.root / "agy" / "conv-temper-1" / ".system_generated" / "logs"
        agy_dir.mkdir(parents=True)
        (agy_dir / "transcript.jsonl").write_text(
            "\n".join(
                [
                    json.dumps({"type": "STEP", "source": "USER", "content": "Run /temper on specs/003 SECRET_AGY_PROMPT"}),
                    json.dumps(
                        {
                            "type": "PLANNER_RESPONSE",
                            "model": "gemini-2.5-pro",
                            "input_tokens": 400,
                            "output_tokens": 50,
                            "created_at": "2026-12-01T13:00:00Z",
                        }
                    ),
                ]
            )
            + "\n",
            encoding="utf-8",
        )

        # OpenCode: explicit /quench in prompt column -> quench
        oc_db = self.root / "opencode.db"
        oc = sqlite3.connect(str(oc_db))
        oc.execute(
            "CREATE TABLE session (id TEXT, directory TEXT, model TEXT, prompt TEXT, tokens_input INTEGER, tokens_output INTEGER, tokens_reasoning INTEGER, tokens_cache_read INTEGER, tokens_cache_write INTEGER, time_created TEXT, time_updated TEXT)"
        )
        oc.execute(
            "INSERT INTO session VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("oc-q", "/tmp/repo", "local-model", "/quench T001 SECRET_OC_PROMPT", 500, 60, 10, 0, 0, "2026-12-01T14:00:00Z", "2026-12-01T14:05:00Z"),
        )
        oc.commit()
        oc.close()

        # DGX: explicit skills/anvil/SKILL.md -> planning, and untagged line -> unknown
        dgx_file = self.root / "dgx.jsonl"
        dgx_file.write_text(
            "\n".join(
                [
                    json.dumps(
                        {
                            "session_id": "dgx-anvil",
                            "timestamp": "2026-12-01T15:00:00Z",
                            "model": "local-model",
                            "prompt": "Read skills/anvil/SKILL.md SECRET_DGX_PROMPT",
                            "prompt_tokens": 600,
                            "completion_tokens": 70,
                        }
                    ),
                    json.dumps(
                        {
                            "session_id": "dgx-untagged",
                            "timestamp": "2026-12-01T16:00:00Z",
                            "model": "local-model",
                            "prompt_tokens": 700,
                            "completion_tokens": 80,
                        }
                    ),
                ]
            )
            + "\n",
            encoding="utf-8",
        )

        res = harvester_logs.sync_local_logs(
            self.conn,
            self.pricing_cfg,
            log_dirs=[
                f"claude={c_dir}",
                f"agy={self.root / 'agy'}",
                f"opencode={oc_db}",
                f"dgx={dgx_file}",
            ],
        )
        self.assertEqual(res["sessions_upserted"], 7)

        rows = {
            r["session_hash"]: r["stage"]
            for r in self.conn.execute("SELECT session_hash, stage FROM harness_sessions").fetchall()
        }
        self.assertEqual(rows[harvester_logs.hash_session_id("claude", "s-forge", "claude-sonnet-4-5")], "planning")
        self.assertEqual(rows[harvester_logs.hash_session_id("claude", "s-hone", "claude-sonnet-4-5")], "hone")
        self.assertEqual(rows[harvester_logs.hash_session_id("claude", "s-prose", "claude-sonnet-4-5")], "unknown")
        self.assertEqual(rows[harvester_logs.hash_session_id("agy", "conv-temper-1", "gemini-2.5-pro")], "temper")
        self.assertEqual(rows[harvester_logs.hash_session_id("opencode", "oc-q", "local-model")], "quench")
        self.assertEqual(rows[harvester_logs.hash_session_id("dgx", "dgx-anvil", "local-model")], "planning")
        self.assertEqual(rows[harvester_logs.hash_session_id("dgx", "dgx-untagged", "local-model")], "unknown")

        db_bytes = (self.root / "costing.db").read_bytes()
        for secret in (b"SECRET_FORGE_PROMPT", b"SECRET_PROSE_PROMPT", b"SECRET_AGY_PROMPT", b"SECRET_OC_PROMPT", b"SECRET_DGX_PROMPT"):
            self.assertNotIn(secret, db_bytes)


class AssayGhChurnHarvestTests(unittest.TestCase):
    """FR-004: GitHub PR harvesting fetches code-review.md and smithy-log.md."""

    def test_harvests_all_spdd_churn_columns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            conn = db.init_db(Path(tmp) / "costing.db")
            now = datetime(2026, 12, 11, 12, 0, 0, tzinfo=timezone.utc)

            def runner(cmd, **_kwargs):
                text = " ".join(cmd)
                if "auth status" in text:
                    return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")
                if "repository(owner:" in text and "pullRequests(" not in text and "object(" not in text:
                    return subprocess.CompletedProcess(
                        cmd,
                        0,
                        stdout=json.dumps(
                            {
                                "data": {
                                    "rateLimit": {"remaining": 4999, "resetAt": "2026-12-11T13:00:00Z"},
                                    "repository": {
                                        "nameWithOwner": "example-org/repo",
                                        "defaultBranchRef": {"name": "master"},
                                        "isPrivate": True,
                                        "pushedAt": "2026-12-11T00:00:00Z",
                                    },
                                }
                            }
                        ),
                        stderr="",
                    )
                if "pullRequests(" in text:
                    return subprocess.CompletedProcess(
                        cmd,
                        0,
                        stdout=json.dumps(
                            {
                                "data": {
                                    "rateLimit": {"remaining": 4998, "resetAt": "2026-12-11T13:00:00Z"},
                                    "repository": {
                                        "pullRequests": {
                                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                                            "nodes": [
                                                {
                                                    "number": 12,
                                                    "title": "Feature 12",
                                                    "body": "",
                                                    "author": {"login": "alice"},
                                                    "headRefName": "feat/12",
                                                    "createdAt": "2026-12-10T00:00:00Z",
                                                    "updatedAt": "2026-12-10T10:00:00Z",
                                                    "mergedAt": "2026-12-10T10:00:00Z",
                                                    "mergeCommit": {"oid": "abc12", "statusCheckRollup": None},
                                                    "additions": 50,
                                                    "deletions": 10,
                                                    "changedFiles": 3,
                                                    "commits": {"totalCount": 1, "nodes": []},
                                                    "files": {"nodes": [{"path": "specs/001-feat/spec.md"}]},
                                                }
                                            ],
                                        }
                                    },
                                }
                            }
                        ),
                        stderr="",
                    )
                if "object(expression:" in text:
                    return subprocess.CompletedProcess(
                        cmd,
                        0,
                        stdout=json.dumps(
                            {
                                "data": {
                                    "rateLimit": {"remaining": 4997, "resetAt": "2026-12-11T13:00:00Z"},
                                    "repository": {
                                        "f0": {"text": "# Spec\n- FR-001: x\n### Spec Change Record SCR-001\n"},
                                        "f1": {"text": "# Plan\n## Operations\n| o | i |\n|---|---|\n| x | y |\n"},
                                        "f2": {"text": "# Tasks\n- [x] T001 Do `a.py`\n"},
                                        "f3": {"text": "# Review\n## Round 1\n- Blocking: 1\n- Rating: B+\n## Round 2\n- Blocking: 0\n- Rating: A+\n## Round 3\n- Blocking: 0\n- Rating: A++\n"},
                                        "f4": {"text": "# Quench Log\n## T001 — 2026-12-10\n- green: back to red.\n- gates: **WAIVED**\n## Freeze exception — 2026-12-10\n"},
                                        "f5": {"text": "# Code Review\n## Round 1\n- Blocking: 0\n- Rating: A+\n## Round 2\n- Blocking: 0\n- Rating: A++\n"},
                                        "f6": {"text": "# Smithy Log\nSTALL: quench T001\nBYPASS: anvil skipped\nSCR-001\n"},
                                    },
                                }
                            }
                        ),
                        stderr="",
                    )
                raise AssertionError(text)

            harvester_gh.sync_github_history(conn, repo="example-org/repo", runner=runner, now_dt=now)
            row = conn.execute("SELECT * FROM spec_artifacts WHERE pr_number = 12").fetchone()
            conn.close()
            self.assertEqual(row["temper_rounds"], 3)
            self.assertEqual(row["hone_rounds"], 2)
            self.assertEqual(row["code_review_rating"], "A++")
            self.assertEqual(row["stall_count"], 1)
            self.assertEqual(row["bypass_count"], 1)
            self.assertEqual(row["micro_temper_count"], 1)
            self.assertEqual(row["quench_task_count"], 1)
            self.assertEqual(row["quench_retry_count"], 1)
            self.assertEqual(row["quench_waiver_count"], 1)
            self.assertEqual(row["freeze_exception_count"], 1)


class AssayChurnCliTests(unittest.TestCase):
    """FR-005, INV-002, INV-004: Offline `assay churn` command, degradation, and performance."""

    def _run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with mock.patch("sys.stdout", out_buf), mock.patch("sys.stderr", err_buf):
            code = assay_cli.main(argv)
        return code, out_buf.getvalue(), err_buf.getvalue()

    def test_if_configured_silent_and_uncalibrated_degradation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing_db = root / "missing.db"
            missing_pricing = root / "missing_pricing.json"
            with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(root / "c"), "XDG_CONFIG_HOME": str(root / "g")}):
                rc_s, out_s, err_s = self._run_cli(
                    ["churn", "--repo-dir", str(REPO_ROOT), "--db", str(missing_db), "--pricing", str(missing_pricing), "--if-configured"]
                )
            self.assertEqual(rc_s, 0)
            self.assertEqual(out_s, "")
            self.assertEqual(err_s, "")

            # Missing DB -> uncalibrated, N/A in markdown/text, null in json, still parses trail
            rc_j, out_j, _ = self._run_cli(
                ["churn", str(REPO_ROOT / "examples" / "cart-discounts" / "specs" / "001-cart-discount-codes"), "--db", str(missing_db), "--format", "json"]
            )
            self.assertEqual(rc_j, 0)
            data = json.loads(out_j)
            self.assertEqual(data["status"], "uncalibrated")
            self.assertIsNone(data["stage_tokens"]["stages"]["planning"]["total_tokens"])
            self.assertEqual(data["trail"]["specs_scanned"], 1)
            self.assertEqual(data["trail"]["totals"]["quench_retry_count"], 1)

            rc_m, out_m, _ = self._run_cli(
                ["churn", "--repo-dir", str(REPO_ROOT / "examples" / "cart-discounts"), "--db", str(missing_db), "--format", "markdown"]
            )
            self.assertEqual(rc_m, 0)
            self.assertIn("uncalibrated", out_m.lower())
            self.assertIn("N/A", out_m)

            rc_t, out_t, _ = self._run_cli(
                ["churn", "--repo-dir", str(REPO_ROOT / "examples" / "cart-discounts"), "--db", str(missing_db), "--format", "text"]
            )
            self.assertEqual(rc_t, 0)
            self.assertIn("uncalibrated", out_t.lower())

    def test_v1_readonly_db_degrades_without_operational_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            v1_db = root / "v1.db"
            conn = sqlite3.connect(str(v1_db))
            conn.executescript(
                """
                CREATE TABLE sync_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL);
                CREATE TABLE repositories (repo_full_name TEXT PRIMARY KEY, default_branch TEXT, is_private INTEGER NOT NULL DEFAULT 1, pushed_at TEXT, last_synced_at TEXT, synced_since TEXT, watermark_merged_at TEXT, watermark_sha TEXT);
                CREATE TABLE pull_requests (id INTEGER PRIMARY KEY AUTOINCREMENT, repo_full_name TEXT NOT NULL, pr_number INTEGER NOT NULL, title TEXT NOT NULL, branch TEXT, author TEXT, created_at TEXT NOT NULL, merged_at TEXT NOT NULL, wall_clock_h REAL NOT NULL DEFAULT 0.0, active_span_h REAL NOT NULL DEFAULT 0.0, files_changed INTEGER NOT NULL DEFAULT 0, additions INTEGER NOT NULL DEFAULT 0, deletions INTEGER NOT NULL DEFAULT 0, commit_count INTEGER NOT NULL DEFAULT 0, model_trailers TEXT NOT NULL DEFAULT '[]', ci_runs INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE spec_artifacts (id INTEGER PRIMARY KEY AUTOINCREMENT, repo_full_name TEXT NOT NULL, pr_number INTEGER NOT NULL, spec_slug TEXT NOT NULL);
                CREATE TABLE harness_sessions (session_hash TEXT PRIMARY KEY, harness TEXT NOT NULL, provider TEXT NOT NULL, model_id TEXT NOT NULL, repo_full_name TEXT, branch TEXT, pr_number INTEGER, join_confidence TEXT NOT NULL, started_at TEXT NOT NULL, duration_s REAL NOT NULL DEFAULT 0.0, input_tokens INTEGER NOT NULL DEFAULT 0, cached_input_tokens INTEGER NOT NULL DEFAULT 0, output_tokens INTEGER NOT NULL DEFAULT 0, reasoning_tokens INTEGER NOT NULL DEFAULT 0, source_file TEXT NOT NULL);
                INSERT INTO harness_sessions VALUES ('h1', 'claude', 'anthropic', 'claude-sonnet-4-5', 'o/r', 'b', 1, 'exact_branch', '2026-12-01T00:00:00Z', 10.0, 100, 0, 20, 0, 's.jsonl');
                """
            )
            conn.commit()
            conn.close()

            rc, out, err = self._run_cli(["churn", "--repo-dir", str(REPO_ROOT), "--db", str(v1_db), "--format", "json"])
            self.assertEqual(rc, 0, msg=err)
            payload = json.loads(out)
            self.assertEqual(payload["status"], "uncalibrated")
            self.assertEqual(payload["stage_tokens"]["total_sessions"], 1)
            self.assertEqual(payload["stage_tokens"]["attributed_sessions"], 0)
            self.assertEqual(payload["stage_tokens"]["stages"]["unknown"]["total_tokens"], 120)

    def test_1000_pr_5000_session_offline_benchmark_under_2s(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "bench.db"
            conn = db.init_db(db_file)
            conn.execute(
                "INSERT INTO repositories (repo_full_name, default_branch, is_private, last_synced_at) VALUES (?, ?, ?, ?)",
                ("example-org/bench", "master", 1, "2026-12-10T00:00:00Z"),
            )
            conn.executemany(
                "INSERT INTO pull_requests (repo_full_name, pr_number, title, branch, author, created_at, merged_at, wall_clock_h, active_span_h) VALUES (?,?,?,?,?,?,?,?,?)",
                [("example-org/bench", i, f"PR {i}", f"b-{i}", "alice", "2026-12-01T00:00:00Z", "2026-12-02T00:00:00Z", 5.0, 2.0) for i in range(1, 1001)],
            )
            stages = ("planning", "temper", "quench", "hone", "unknown")
            conn.executemany(
                "INSERT INTO harness_sessions (session_hash, harness, provider, model_id, repo_full_name, branch, pr_number, join_confidence, started_at, duration_s, input_tokens, cached_input_tokens, output_tokens, reasoning_tokens, source_file, stage) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [
                    (f"h-{j}", "claude", "anthropic", "claude-sonnet-4-5", "example-org/bench", f"b-{(j % 200) + 1}", (j % 200) + 1, "exact_branch", "2026-12-01T00:00:00Z", 15.0, 1000, 100, 200, 50, "s.jsonl", stages[j % 5])
                    for j in range(5000)
                ],
            )
            conn.commit()
            conn.close()

            def deny_socket(*_a, **_kw):
                raise AssertionError("Network socket access forbidden during offline assay churn")

            with mock.patch.object(socket, "socket", side_effect=deny_socket):
                t0 = time.perf_counter()
                rc, out, err = self._run_cli(["churn", "--repo-dir", str(REPO_ROOT), "--db", str(db_file), "--format", "json"])
                elapsed = time.perf_counter() - t0
            self.assertEqual(rc, 0, msg=err)
            self.assertLess(elapsed, 2.0)
            payload = json.loads(out)
            self.assertEqual(payload["status"], "calibrated")
            self.assertEqual(payload["stage_tokens"]["total_sessions"], 5000)
            self.assertEqual(payload["stage_tokens"]["attributed_sessions"], 4000)
            self.assertAlmostEqual(payload["stage_tokens"]["stages"]["quench"]["share_of_attributed_pct"], 25.0, places=2)


if __name__ == "__main__":
    unittest.main()
