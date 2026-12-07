"""CLI integration tests for skills/assay/scripts/assay_cli.py."""

import io
import json
import os
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

try:
    import _assay_path  # noqa: F401
except ImportError:
    from tests import _assay_path  # noqa: F401

import assay_cli
import db


class AssayCLITests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.spec_dir = self.root / "specs" / "001-demo"
        self.spec_dir.mkdir(parents=True)
        (self.spec_dir / "spec.md").write_text(
            "# Spec\n- **FR-001**: a\n### Key Entities\n- **Item**: x\n",
            encoding="utf-8",
        )
        (self.spec_dir / "plan.md").write_text(
            "# Plan\n## Operations\n| O | I |\n|---|---|\n| run | x |\n",
            encoding="utf-8",
        )
        (self.spec_dir / "tasks.md").write_text(
            "# Tasks\n- [ ] T001 [P] Do `src/a.py`\n",
            encoding="utf-8",
        )
        (self.spec_dir / "review.md").write_text(
            "# Review\n\n## Round 1\n- Rating: A++\n",
            encoding="utf-8",
        )
        self.prd_file = self.root / ".prd" / "001_demo.md"
        self.prd_file.parent.mkdir(parents=True)
        self.prd_file.write_text("# PRD\n## Requirements\n- FR-1: a\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with mock.patch("sys.stdout", out_buf), mock.patch("sys.stderr", err_buf):
            code = assay_cli.main(argv)
        return code, out_buf.getvalue(), err_buf.getvalue()

    def test_pricing_init_force_show_and_invalid_json_exit_1(self) -> None:
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.root / "cfg")}):
            c1, out1, _ = self._run_cli(["pricing", "init"])
            self.assertEqual(c1, 0)
            pfile = self.root / "cfg" / "damascus" / "pricing.json"
            self.assertTrue(pfile.is_file())
            # Re-init without --force exits 1
            c2, _, _ = self._run_cli(["pricing", "init"])
            self.assertEqual(c2, 1)
            # Re-init with --force succeeds
            c3, _, _ = self._run_cli(["pricing", "init", "--force"])
            self.assertEqual(c3, 0)
            # show --format json
            c4, out4, _ = self._run_cli(["pricing", "show", "--format", "json"])
            self.assertEqual(c4, 0)
            parsed = json.loads(out4)
            self.assertEqual(parsed["display_currency"], "USD")
            # Invalid JSON -> exit 1
            pfile.write_text("{bad json", encoding="utf-8")
            c5, _, _ = self._run_cli(["pricing", "show"])
            self.assertEqual(c5, 1)

    def test_sync_modes_log_dir_isolation_and_exit_codes(self) -> None:
        db_file = self.root / "costing.db"
        p_file = self.root / "p.json"
        p_file.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "display_currency": "USD",
                    "fx_rate_from_usd": 1.0,
                    "stale_cache_days": 7,
                    "stage_split": {"planning_temper_share": 0.25, "quench_share": 0.75},
                    "default_models": {"google": "gemini-2.5-pro", "anthropic": "claude-sonnet-4-5", "local_dgx": "local-hardware"},
                    "models": [],
                    "subscription_windows": [],
                    "hardware_profiles": [],
                    "log_sources": {"claude": [str(self.root / "should_be_ignored/*.jsonl")], "agy": [], "opencode": [], "dgx": []},
                }
            ),
            encoding="utf-8",
        )
        os.chmod(p_file, 0o600)
        d1 = self.root / "d1.jsonl"
        d1.write_text(json.dumps({"model": "local-model", "prompt_tokens": 100, "completion_tokens": 20, "timestamp": "2026-12-06T00:00:00Z"}) + "\n", encoding="utf-8")
        d2 = self.root / "d2.jsonl"
        d2.write_text(json.dumps({"model": "local-model", "prompt_tokens": 200, "completion_tokens": 30, "timestamp": "2026-12-06T01:00:00Z"}) + "\n", encoding="utf-8")

        # --logs-only never calls gh/subprocess for gh, and repeated --log-dir appends
        with mock.patch("harvester_gh.sync_github_history", side_effect=AssertionError("must not call gh")):
            code, out, _ = self._run_cli(
                ["sync", "--logs-only", "--db", str(db_file), "--pricing", str(p_file), "--log-dir", f"dgx={d1}", "--log-dir", f"dgx={d2}"]
            )
        self.assertEqual(code, 0)
        self.assertIn("sessions_upserted", out)

        # Invalid --log-dir -> exit 1; --months + --since -> exit 1
        c_bad, _, _ = self._run_cli(["sync", "--logs-only", "--db", str(db_file), "--log-dir", "badarg"])
        self.assertEqual(c_bad, 1)
        c_conflict, _, _ = self._run_cli(["sync", "--db", str(db_file), "--months", "6", "--since", "2026-01-01"])
        self.assertEqual(c_conflict, 1)

        # Sync without --org, --repo, or default_org -> exit 1
        c_no_org, _, _ = self._run_cli(["sync", "--db", str(db_file), "--pricing", str(p_file)])
        self.assertEqual(c_no_org, 1)

        # Auth error -> exit 2; RateLimit -> exit 3 (with explicit --org or default_org)
        with mock.patch("harvester_gh.subprocess.run", return_value=subprocess.CompletedProcess(["gh"], 1, "", "not logged in")):
            c_auth, _, _ = self._run_cli(["sync", "--org", "example-org", "--db", str(db_file)])
        self.assertEqual(c_auth, 2)

        with mock.patch("harvester_gh.sync_github_history", side_effect=assay_cli.harvester_gh.GhRateLimitError("rate limited", 0, 60.0)):
            c_rl, _, _ = self._run_cli(["sync", "--org", "example-org", "--db", str(db_file)])
        self.assertEqual(c_rl, 3)

        # default_org from pricing.json is passed cleanly to sync_github_history
        p_org = self.root / "p_org.json"
        p_org_cfg = json.loads(p_file.read_text(encoding="utf-8"))
        p_org_cfg["default_org"] = "example-org"
        p_org.write_text(json.dumps(p_org_cfg), encoding="utf-8")
        os.chmod(p_org, 0o600)
        with mock.patch("harvester_gh.sync_github_history", return_value={"warnings": []}) as m_sync:
            c_def_org, _, _ = self._run_cli(["sync", "--db", str(db_file), "--pricing", str(p_org)])
        self.assertEqual(c_def_org, 0)
        self.assertEqual(m_sync.call_args.kwargs["org"], "example-org")

    def test_status_and_estimate_outputs_reports_and_1000_5000_benchmark(self) -> None:
        db_file = self.root / "bench.db"
        p_file = self.root / "pricing.json"
        # Missing DB status -> uncalibrated, exit 0, default pricing.json fallback
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.root / "empty_cfg")}):
            c_miss, out_miss, _ = self._run_cli(["status", "--db", str(db_file), "--format", "json"])
        self.assertEqual(c_miss, 0)
        st_miss = json.loads(out_miss)
        self.assertEqual(st_miss["status"], "uncalibrated")

        # Unconfigured --if-configured is completely silent and writes nothing
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.root / "empty_cfg")}):
            c_sil, out_sil, err_sil = self._run_cli([
                "estimate", str(self.spec_dir), "--db", str(db_file),
                "--if-configured", "--write-report", "--append-review",
            ])
        self.assertEqual(c_sil, 0)
        self.assertEqual(out_sil, "")
        self.assertEqual(err_sil, "")
        self.assertFalse((self.spec_dir / "cost-estimate.md").exists())

        # Seed 1000 PRs / 5000 sessions + stale > 7d + 0644 permission warnings
        conn = db.init_db(db_file)
        conn.execute("INSERT INTO repositories (repo_full_name, default_branch, is_private, last_synced_at) VALUES (?,?,?,?)", ("example-org/bench", "master", 1, "2026-11-20T00:00:00Z"))
        conn.executemany(
            "INSERT INTO pull_requests (repo_full_name, pr_number, title, branch, author, created_at, merged_at, wall_clock_h, active_span_h, files_changed) VALUES (?,?,?,?,?,?,?,?,?,?)",
            [("example-org/bench", i, f"PR {i}", f"b-{i}", "alice", "2026-11-01T00:00:00Z", "2026-11-20T00:00:00Z", float(i % 24 + 2), float(i % 12 + 1), i % 5 + 1) for i in range(1, 1001)],
        )
        conn.executemany(
            "INSERT INTO harness_sessions (session_hash, harness, provider, model_id, repo_full_name, branch, pr_number, join_confidence, started_at, duration_s, input_tokens, cached_input_tokens, output_tokens, reasoning_tokens, source_file) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(f"h-{j}", "claude", "anthropic", "claude-sonnet-4-5", "example-org/bench", f"b-{(j % 200) + 1}", (j % 200) + 1, "exact_branch", "2026-12-01T00:00:00Z", 30.0, 2000, 500, 300, 50, "s.jsonl") for j in range(5000)],
        )
        db.set_sync_meta(conn, "last_gh_sync_at", "2026-11-20T00:00:00Z")
        conn.commit()
        conn.close()
        os.chmod(db_file, 0o644)

        cfg = json.loads((Path(assay_cli.__file__).resolve().parent / "default_pricing.json").read_text(encoding="utf-8"))
        cfg["subscription_windows"] = [
            {"window_id": "c1", "provider": "anthropic", "plan_label": "Claude #1", "quantity": 2, "monthly_cost": 200.0, "start_date": "2026-12-01", "end_date": None}
        ]
        p_file.write_text(json.dumps(cfg), encoding="utf-8")
        os.chmod(p_file, 0o644)

        def deny_socket(*_a, **_kw):
            raise AssertionError("Socket call forbidden")

        with mock.patch.object(socket, "socket", side_effect=deny_socket):
            t0 = time.perf_counter()
            c_st, out_st, _ = self._run_cli(["status", "--db", str(db_file), "--pricing", str(p_file), "--as-of", "2026-12-07T00:00:00Z", "--format", "json"])
            el_st = time.perf_counter() - t0

            t1 = time.perf_counter()
            c_e1, out_e1, _ = self._run_cli([
                "estimate", str(self.spec_dir), "--db", str(db_file), "--pricing", str(p_file),
                "--k", "5", "--gemini-model", "gemini-2.5-pro", "--claude-model", "claude-opus-4-5",
                "--dgx-profile", "local-hardware", "--as-of", "2026-12-07T00:00:00Z", "--format", "json",
            ])
            el_est = time.perf_counter() - t1
            c_e2, out_e2, _ = self._run_cli([
                "estimate", str(self.spec_dir), "--db", str(db_file), "--pricing", str(p_file),
                "--k", "5", "--gemini-model", "gemini-2.5-pro", "--claude-model", "claude-opus-4-5",
                "--dgx-profile", "local-hardware", "--as-of", "2026-12-07T00:00:00Z", "--format", "json",
            ])

        self.assertEqual(c_st, 0)
        self.assertLess(el_st, 2.0)
        st = json.loads(out_st)
        self.assertEqual(st["status"], "calibrated")
        self.assertTrue(st["stale_warning"])
        self.assertEqual(st["n_timeline"], 1000)
        self.assertEqual(st["n_tokens"], 200)
        self.assertEqual(st["n_tokens_by_harness"], {"claude": 5000})
        self.assertEqual(len(st["active_subscriptions"]), 1)
        self.assertGreaterEqual(len(st["permission_warnings"]), 2)

        self.assertEqual(c_e1, 0)
        self.assertEqual(c_e2, 0)
        self.assertLess(el_est, 2.0)
        self.assertEqual(out_e1, out_e2)  # byte-identical determinism
        est_json = json.loads(out_e1)
        self.assertNotIn("generated_at", est_json)
        self.assertEqual(est_json["status"], "calibrated")
        self.assertEqual(len(est_json["matrix"]), 5)
        self.assertIsNone(est_json["matrix"][0]["dgx_concurrent_h"])  # JSON null, not "N/A"

        # --include-timestamp adds generated_at; --write-report + --append-review idempotency
        c_wr, out_md, _ = self._run_cli([
            "estimate", str(self.spec_dir), "--db", str(db_file), "--pricing", str(p_file),
            "--as-of", "2026-12-07T00:00:00Z", "--include-timestamp", "--write-report", "--append-review",
        ])
        self.assertEqual(c_wr, 0)
        self.assertTrue((self.spec_dir / "cost-estimate.md").is_file())
        rev_text1 = (self.spec_dir / "review.md").read_text(encoding="utf-8")
        self.assertIn("<!-- assay:cost-estimate:start -->", rev_text1)
        # Re-run replaces marker block in-place (count == 1)
        self._run_cli([
            "estimate", str(self.spec_dir), "--db", str(db_file), "--pricing", str(p_file),
            "--as-of", "2026-12-07T00:00:00Z", "--write-report", "--append-review",
        ])
        rev_text2 = (self.spec_dir / "review.md").read_text(encoding="utf-8")
        self.assertEqual(rev_text2.count("<!-- assay:cost-estimate:start -->"), 1)

        # --write-report on PRD + missing review.md skip + --output override
        c_prd, _, _ = self._run_cli([
            "estimate", str(self.prd_file), "--db", str(db_file), "--pricing", str(p_file),
            "--write-report", "--append-review",
        ])
        self.assertEqual(c_prd, 0)
        self.assertTrue((self.prd_file.parent / "001_demo.cost-estimate.md").is_file())
        custom_out = self.root / "custom.md"
        c_out, _, _ = self._run_cli([
            "estimate", str(self.prd_file), "--db", str(db_file), "--pricing", str(p_file),
            "--write-report", "--output", str(custom_out),
        ])
        self.assertEqual(c_out, 0)
        self.assertTrue(custom_out.is_file())

        # Missing target -> exit 1
        c_missing, _, _ = self._run_cli(["estimate", str(self.root / "nope.md")])
        self.assertEqual(c_missing, 1)


if __name__ == "__main__":
    unittest.main()
