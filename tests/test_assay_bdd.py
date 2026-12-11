"""Stdlib Gherkin parser and BDD test suite for tests/features/costing-estimate.feature."""

from __future__ import annotations

import contextlib
import io
import json
import os
import pathlib
import re
import shutil
import socket
import sqlite3
import stat
import subprocess
import tempfile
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
import harvester_gh

REPO_ROOT = Path(__file__).resolve().parent.parent
FEATURE_PATH = Path(__file__).resolve().parent / "features" / "costing-estimate.feature"
KEEP_SUPERPOWERS = [
    "systematic-debugging",
    "dispatching-parallel-agents",
    "verification-before-completion",
    "receiving-code-review",
    "finishing-a-development-branch",
    "using-git-worktrees",
    "writing-skills",
    "test-driven-development",
]


def parse_feature_scenarios(path: pathlib.Path) -> list[dict]:
    """Parse Scenario blocks and Given/When/Then steps from a .feature file."""
    scenarios = []
    current = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("Scenario:"):
            if current is not None:
                scenarios.append(current)
            current = {"name": line.split(":", 1)[1].strip(), "steps": []}
        elif current is not None and re.match(r"^(Given|When|Then|And|But)\b", line):
            current["steps"].append(line)
    if current is not None:
        scenarios.append(current)
    return scenarios


def _slug_method(name: str) -> str:
    return "test_bdd_" + re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def _deny_socket(*_args, **_kwargs):
    raise AssertionError("Network socket access is forbidden during offline BDD execution.")


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = assay_cli.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _seed_pr(
    conn: sqlite3.Connection,
    repo: str,
    pr_num: int,
    branch: str,
    created_at: str,
    merged_at: str,
    wall_clock_h: float,
    active_span_h: float,
    fr_count: int = 4,
    task_count: int = 8,
    parallel_count: int = 4,
    ux_count: int = 1,
    with_tokens: bool = False,
) -> None:
    conn.execute(
        """
        INSERT OR IGNORE INTO repositories (repo_full_name, default_branch, is_private, pushed_at, last_synced_at, synced_since, watermark_merged_at, watermark_sha)
        VALUES (?, 'master', 1, ?, ?, '2025-06-01T00:00:00Z', ?, ?)
        """,
        (repo, merged_at, merged_at, merged_at, f"sha-{pr_num}"),
    )
    conn.execute(
        """
        INSERT INTO pull_requests (
            repo_full_name, pr_number, title, branch, author, created_at, merged_at,
            wall_clock_h, active_span_h, files_changed, additions, deletions,
            commit_count, model_trailers, ci_runs
        ) VALUES (?, ?, ?, ?, 'alice', ?, ?, ?, ?, 6, 320, 40, 5, '["gemini-2.5-pro"]', 1)
        """,
        (repo, pr_num, f"Feature {pr_num}", branch, created_at, merged_at, wall_clock_h, active_span_h),
    )
    conn.execute(
        """
        INSERT INTO spec_artifacts (
            repo_full_name, pr_number, spec_slug, prd_path, fr_count, nfr_count,
            entity_count, operation_count, task_count, parallel_task_count, ux_task_count,
            file_touch_count, spec_words, has_triplet, temper_rounds, review_rating, has_quench_log
        ) VALUES (?, ?, '001-feat', '.prd/001.md', ?, 2, 3, 5, ?, ?, ?, 8, 900, 1, 2, 'A++', 1)
        """,
        (repo, pr_num, fr_count, task_count, parallel_count, ux_count),
    )
    if with_tokens:
        conn.execute(
            """
            INSERT INTO harness_sessions (
                session_hash, harness, provider, model_id, repo_full_name, branch, pr_number,
                join_confidence, started_at, duration_s, input_tokens, cached_input_tokens,
                output_tokens, reasoning_tokens, source_file
            ) VALUES (?, 'claude', 'anthropic', 'claude-sonnet-4-5', ?, ?, ?, 'exact_branch', ?, 600.0, 200000, 80000, 25000, 0, 'sess.jsonl')
            """,
            (f"hashc{pr_num:011d}", repo, branch, pr_num, created_at),
        )
        conn.execute(
            """
            INSERT INTO harness_sessions (
                session_hash, harness, provider, model_id, repo_full_name, branch, pr_number,
                join_confidence, started_at, duration_s, input_tokens, cached_input_tokens,
                output_tokens, reasoning_tokens, source_file
            ) VALUES (?, 'agy', 'google', 'gemini-2.5-pro', ?, ?, ?, 'exact_branch', ?, 400.0, 150000, 50000, 15000, 5000, 'transcript.jsonl')
            """,
            (f"hashg{pr_num:011d}", repo, branch, pr_num, created_at),
        )


def _write_triplet(spec_dir: Path, include_review: bool = False) -> None:
    spec_dir.mkdir(parents=True, exist_ok=True)
    (spec_dir / "spec.md").write_text(
        "# Feature Spec\n"
        "- FR-001: Harvest PR timelines\n- FR-002: Harvest token logs\n"
        "- FR-003: Estimate bands\n- FR-004: Build pricing matrix\n"
        "- NFR-001: Offline execution\n- NFR-002: Privacy hashing\n"
        "Entities: PullRequest, HarnessSession, PricingConfig.\n"
        "Operations: sync, status, pricing, estimate.\n",
        encoding="utf-8",
    )
    (spec_dir / "plan.md").write_text(
        "# Plan\nImplement `skills/assay/scripts/db.py`, `skills/assay/scripts/estimator.py`, `skills/assay/scripts/pricing.py`.\n",
        encoding="utf-8",
    )
    (spec_dir / "tasks.md").write_text(
        "# Tasks\n"
        "- [ ] T001 Create `skills/assay/scripts/db.py`\n"
        "- [ ] T002 [P] Implement `skills/assay/scripts/estimator.py`\n"
        "- [ ] T003 [P] Implement `skills/assay/scripts/pricing.py`\n"
        "- [ ] T004 [UX] Wire `skills/assay/SKILL.md` output\n",
        encoding="utf-8",
    )
    if include_review:
        (spec_dir / "review.md").write_text(
            "# Temper Review\n- Round 1 rating: `A++  ← exit (clean pass 2 of 2)`\n",
            encoding="utf-8",
        )


def _prepare_damascus_source(tmp_root: Path) -> Path:
    if (REPO_ROOT / "vendor" / "superpowers" / "skills" / "systematic-debugging" / "SKILL.md").is_file():
        return REPO_ROOT

    staged = tmp_root / "damascus-src"
    staged.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / "install.sh", staged / "install.sh")
    shutil.copytree(REPO_ROOT / "skills", staged / "skills", symlinks=True)
    shutil.copytree(REPO_ROOT / "agents", staged / "agents", symlinks=True)
    for skill in KEEP_SUPERPOWERS:
        skill_dir = staged / "vendor" / "superpowers" / "skills" / skill
        skill_dir.mkdir(parents=True, exist_ok=True)
        (skill_dir / "SKILL.md").write_text(
            f"---\nname: {skill}\ndescription: test fixture\n---\n# {skill}\n",
            encoding="utf-8",
        )
    tpl_dir = staged / "vendor" / "spec-kit" / "templates"
    tpl_dir.mkdir(parents=True, exist_ok=True)
    for tpl in ("spec-template.md", "plan-template.md", "tasks-template.md"):
        (tpl_dir / tpl).write_text(f"# {tpl}\n", encoding="utf-8")
    return staged


class AssayBDDTests(unittest.TestCase):
    """BDD scenarios mapped 1:1 to tests/features/costing-estimate.feature."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.scenarios = parse_feature_scenarios(FEATURE_PATH)

    def _run_scenario(self, index: int) -> bool:
        name = self.scenarios[index]["name"]
        dispatch = {
            "Incremental GitHub history sync and status reporting": self._scenario_1_sync_and_status,
            "Local harness token log ingestion without prompt retention": self._scenario_2_local_log_ingestion,
            "Offline PRD and tempered-spec estimation with sparse token degradation": self._scenario_3_sparse_estimation,
            "3-lens pricing matrix across API, stacked subscriptions, and local hardware": self._scenario_4_three_lens_matrix,
            "Temper A++ exit hook, Smithy handoff, and Damascus installer integration": self._scenario_5_pipeline_integration,
            "Verification vs. rework churn telemetry with evidence-only stage attribution": self._scenario_6_verification_churn_telemetry,
        }
        fn = dispatch.get(name)
        if fn is None:
            self.fail(f"No BDD runner registered for scenario: {name}")
        with (
            mock.patch.object(socket, "socket", side_effect=_deny_socket),
            mock.patch.object(socket, "create_connection", side_effect=_deny_socket),
        ):
            return fn()

    def _scenario_1_sync_and_status(self) -> bool:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            db_path = tmp_path / "costing.db"
            pricing_path = tmp_path / "pricing.json"
            self.assertEqual(_run_cli(["pricing", "init", "--pricing", str(pricing_path)])[0], 0)
            cfg = json.loads(pricing_path.read_text(encoding="utf-8"))
            cfg["log_sources"] = {"claude": [], "agy": [], "opencode": [], "dgx": []}
            pricing_path.write_text(json.dumps(cfg), encoding="utf-8")
            conn = db.init_db(db_path)
            now = datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc)

            def fake_gh(cmd, **_kwargs):
                text = " ".join(cmd)
                if "auth status" in text:
                    return subprocess.CompletedProcess(cmd, 0, stdout="Logged in", stderr="")
                if "organization(login:" in text:
                    return subprocess.CompletedProcess(
                        cmd,
                        0,
                        stdout=json.dumps(
                            {
                                "data": {
                                    "rateLimit": {"remaining": 4990, "resetAt": "2026-12-07T13:00:00Z"},
                                    "organization": {
                                        "repositories": {
                                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                                            "nodes": [
                                                {
                                                    "nameWithOwner": "example-org/private-alpha",
                                                    "defaultBranchRef": {"name": "master"},
                                                    "isPrivate": True,
                                                    "pushedAt": "2026-12-06T18:00:00Z",
                                                }
                                            ],
                                        }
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
                                    "rateLimit": {"remaining": 4988, "resetAt": "2026-12-07T13:00:00Z"},
                                    "repository": {
                                        "pullRequests": {
                                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                                            "nodes": [
                                                {
                                                    "number": 10,
                                                    "title": "Add endpoint",
                                                    "headRefName": "feat/endpoint",
                                                    "createdAt": "2026-12-05T10:00:00Z",
                                                    "mergedAt": "2026-12-06T10:00:00Z",
                                                    "changedFiles": 5,
                                                    "additions": 200,
                                                    "deletions": 20,
                                                    "author": {"login": "alice"},
                                                    "mergeCommit": {"oid": "abc10"},
                                                    "commits": {
                                                        "totalCount": 3,
                                                        "nodes": [
                                                            {
                                                                "commit": {
                                                                    "committedDate": "2026-12-05T11:00:00Z",
                                                                    "message": "init\nModel: gemini-2.5-pro",
                                                                }
                                                            },
                                                            {
                                                                "commit": {
                                                                    "committedDate": "2026-12-06T09:00:00Z",
                                                                    "message": "done\nModel: gemini-2.5-pro",
                                                                }
                                                            },
                                                        ],
                                                    },
                                                    "statusCheckRollup": None,
                                                }
                                            ],
                                        }
                                    },
                                }
                            }
                        ),
                        stderr="",
                    )
                return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps({"data": {}}), stderr="")

            res1 = harvester_gh.sync_github_history(conn, org="example-org", months=18, runner=fake_gh, now_dt=now)
            res2 = harvester_gh.sync_github_history(conn, org="example-org", months=18, runner=fake_gh, now_dt=now)
            conn.close()

            self.assertEqual(res1["prs_upserted"], 1)
            self.assertEqual(res2["prs_upserted"], 0)
            self.assertEqual(stat.S_IMODE(db_path.stat().st_mode), 0o600)

            rc, out, err = _run_cli(
                [
                    "status",
                    "--db",
                    str(db_path),
                    "--pricing",
                    str(pricing_path),
                    "--as-of",
                    "2026-12-07T12:00:00Z",
                    "--format",
                    "json",
                ]
            )
            self.assertEqual(rc, 0, msg=err)
            st = json.loads(out)
            self.assertEqual(st["n_timeline"], 1)
            self.assertEqual(st["n_tokens"], 0)
            self.assertEqual(st["status"], "timeline-only")
            self.assertEqual(st["permission_warnings"], [])
        return True

    def _scenario_2_local_log_ingestion(self) -> bool:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            db_path = tmp_path / "costing.db"
            pricing_path = tmp_path / "pricing.json"
            self.assertEqual(_run_cli(["pricing", "init", "--pricing", str(pricing_path)])[0], 0)
            cfg = json.loads(pricing_path.read_text(encoding="utf-8"))
            cfg["log_sources"] = {"claude": [], "agy": [], "opencode": [], "dgx": []}
            pricing_path.write_text(json.dumps(cfg), encoding="utf-8")
            conn = db.init_db(db_path)
            _seed_pr(conn, "example-org/alpha", 1, "feat/x", "2026-12-01T08:00:00Z", "2026-12-01T14:00:00Z", 6.0, 4.0)
            _seed_pr(conn, "example-org/beta", 2, "feat/y", "2026-12-02T08:00:00Z", "2026-12-02T14:00:00Z", 6.0, 4.0)
            conn.commit()
            conn.close()

            claude_dir = tmp_path / "claude"
            claude_dir.mkdir()
            (claude_dir / "s1.jsonl").write_text(
                json.dumps(
                    {
                        "sessionId": "cl-sess-1",
                        "timestamp": "2026-12-01T09:00:00Z",
                        "gitBranch": "feat/x",
                        "repo": "example-org/alpha",
                        "message": {
                            "model": "claude-sonnet-4-5",
                            "content": "SECRET_PROMPT_CLAUDE_DO_NOT_STORE",
                            "usage": {"input_tokens": 5000, "cache_read_input_tokens": 2000, "output_tokens": 900},
                        },
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            agy_dir = tmp_path / "agy" / "conv-abc" / ".system_generated" / "logs"
            agy_dir.mkdir(parents=True)
            (agy_dir / "transcript.jsonl").write_text(
                json.dumps(
                    {
                        "created_at": "2026-12-01T10:00:00Z",
                        "branch": "feat/x",
                        "repo": "example-org/alpha",
                        "prompt": "SECRET_PROMPT_AGY_DO_NOT_STORE",
                        "model": "gemini-2.5-pro",
                        "input_tokens": 4000,
                        "cache_read_tokens": 1000,
                        "output_tokens": 800,
                        "reasoning_tokens": 200,
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            oc_dir = tmp_path / "opencode"
            oc_dir.mkdir()
            oc_db = oc_dir / "opencode.db"
            oc_conn = sqlite3.connect(oc_db)
            oc_conn.execute(
                """
                CREATE TABLE session (
                    id TEXT PRIMARY KEY,
                    directory TEXT,
                    model TEXT,
                    prompt TEXT,
                    tokens_input INTEGER,
                    tokens_output INTEGER,
                    tokens_reasoning INTEGER,
                    tokens_cache_read INTEGER,
                    tokens_cache_write INTEGER,
                    time_created TEXT,
                    time_updated TEXT
                )
                """
            )
            oc_conn.execute(
                "INSERT INTO session VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    "oc-sess-1",
                    "/repos/beta",
                    "local-model",
                    "SECRET_PROMPT_OPENCODE_DO_NOT_STORE",
                    3000,
                    700,
                    500,
                    0,
                    0,
                    "2026-12-02T09:00:00Z",
                    "2026-12-02T09:05:00Z",
                ),
            )
            oc_conn.commit()
            oc_conn.close()

            dgx_dir = tmp_path / "dgx"
            dgx_dir.mkdir()
            (dgx_dir / "usage.jsonl").write_text(
                json.dumps(
                    {
                        "session_id": "dgx-sess-1",
                        "timestamp": "2026-12-02T10:00:00Z",
                        "repo": "example-org/beta",
                        "prompt": "SECRET_PROMPT_DGX_DO_NOT_STORE",
                        "model": "local-model",
                        "prompt_tokens": 6000,
                        "cached_tokens": 1000,
                        "completion_tokens": 1200,
                        "reasoning_tokens": 1500,
                        "duration_s": 60.0,
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            rc, out, err = _run_cli(
                [
                    "sync",
                    "--logs-only",
                    "--db",
                    str(db_path),
                    "--pricing",
                    str(pricing_path),
                    "--log-dir",
                    f"claude={claude_dir}",
                    "--log-dir",
                    f"agy={tmp_path / 'agy'}",
                    "--log-dir",
                    f"opencode={oc_db}",
                    "--log-dir",
                    f"dgx={dgx_dir / 'usage.jsonl'}",
                ]
            )
            self.assertEqual(rc, 0, msg=err)
            sync_res = json.loads(out)
            self.assertEqual(sync_res["sessions_upserted"], 4)

            conn = db.open_readonly_db(db_path)
            rows = conn.execute(
                "SELECT session_hash, harness, join_confidence, pr_number FROM harness_sessions"
            ).fetchall()
            conn.close()
            self.assertEqual(len(rows), 4)
            by_h = {r["harness"]: r for r in rows}
            for h in ("claude", "agy", "opencode", "dgx"):
                self.assertRegex(by_h[h]["session_hash"], r"^[0-9a-f]{16}$")
            self.assertEqual(by_h["claude"]["join_confidence"], "exact_branch")
            self.assertEqual(by_h["claude"]["pr_number"], 1)
            self.assertEqual(by_h["agy"]["join_confidence"], "exact_branch")
            self.assertEqual(by_h["opencode"]["join_confidence"], "repo_window")
            self.assertEqual(by_h["dgx"]["join_confidence"], "repo_window")
            self.assertEqual(by_h["dgx"]["pr_number"], 2)

            db_bytes = db_path.read_bytes()
            for secret in (
                b"SECRET_PROMPT_CLAUDE_DO_NOT_STORE",
                b"SECRET_PROMPT_AGY_DO_NOT_STORE",
                b"SECRET_PROMPT_OPENCODE_DO_NOT_STORE",
                b"SECRET_PROMPT_DGX_DO_NOT_STORE",
            ):
                self.assertNotIn(secret, db_bytes)
        return True

    def _scenario_3_sparse_estimation(self) -> bool:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            db_path = tmp_path / "costing.db"
            pricing_path = tmp_path / "pricing.json"
            self.assertEqual(_run_cli(["pricing", "init", "--pricing", str(pricing_path)])[0], 0)
            cfg = json.loads(pricing_path.read_text(encoding="utf-8"))
            cfg["log_sources"] = {"claude": [], "agy": [], "opencode": [], "dgx": []}
            pricing_path.write_text(json.dumps(cfg), encoding="utf-8")
            conn = db.init_db(db_path)
            _seed_pr(conn, "example-org/a", 1, "feat/1", "2026-11-01T08:00:00Z", "2026-11-01T10:00:00Z", 2.0, 1.5, with_tokens=True)
            _seed_pr(conn, "example-org/a", 2, "feat/2", "2026-11-02T08:00:00Z", "2026-11-02T14:00:00Z", 6.0, 4.0, with_tokens=False)
            _seed_pr(conn, "example-org/a", 3, "feat/3", "2026-11-03T08:00:00Z", "2026-11-03T18:00:00Z", 10.0, 7.0, with_tokens=False)
            db.set_sync_meta(conn, "last_gh_sync_at", "2026-12-07T00:00:00Z")
            conn.commit()
            conn.close()

            prd_path = tmp_path / "001_target.md"
            prd_path.write_text("# Target PRD\n- FR-001: Auth\n- FR-002: Sync\n- FR-003: CLI\n", encoding="utf-8")

            rc_j, out_j, err_j = _run_cli(
                [
                    "estimate",
                    str(prd_path),
                    "--db",
                    str(db_path),
                    "--pricing",
                    str(pricing_path),
                    "--as-of",
                    "2026-12-07T12:00:00Z",
                    "--format",
                    "json",
                ]
            )
            self.assertEqual(rc_j, 0, msg=err_j)
            data = json.loads(out_j)
            self.assertEqual(data["status"], "timeline-only")
            self.assertEqual(data["n_timeline"], 3)
            self.assertEqual(data["n_tokens"], 1)
            wc = data["timeline_bands_h"]["wall_clock_h"]
            self.assertIsNotNone(wc["p25"])
            self.assertIsNotNone(wc["p50"])
            self.assertIsNotNone(wc["p80"])
            self.assertIsNone(data["token_bands"])
            self.assertEqual(len(data["matrix"]), 5)
            self.assertTrue(all(row["api_cost"] is None for row in data["matrix"]))

            rc_m, out_m, err_m = _run_cli(
                [
                    "estimate",
                    str(prd_path),
                    "--db",
                    str(db_path),
                    "--pricing",
                    str(pricing_path),
                    "--as-of",
                    "2026-12-07T12:00:00Z",
                    "--format",
                    "markdown",
                ]
            )
            self.assertEqual(rc_m, 0, msg=err_m)
            self.assertIn("timeline-only", out_m.lower())
            self.assertIn("uncalibrated", out_m.lower())
        return True

    def _scenario_4_three_lens_matrix(self) -> bool:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            db_path = tmp_path / "costing.db"
            pricing_path = tmp_path / "pricing.json"
            self.assertEqual(_run_cli(["pricing", "init", "--pricing", str(pricing_path)])[0], 0)
            cfg = json.loads(pricing_path.read_text(encoding="utf-8"))
            cfg["log_sources"] = {"claude": [], "agy": [], "opencode": [], "dgx": []}
            pricing_path.write_text(json.dumps(cfg), encoding="utf-8")
            cfg = json.loads(pricing_path.read_text(encoding="utf-8"))
            cfg["subscription_windows"] = [
                {
                    "provider": "anthropic",
                    "plan_name": "Team Seat Pool",
                    "quantity": 2,
                    "monthly_cost": 150.0,
                    "start_date": "2026-12-01",
                    "end_date": "2026-12-31",
                },
                {
                    "provider": "google",
                    "plan_name": "Gemini Seat",
                    "quantity": 1,
                    "monthly_cost": 250.0,
                    "start_date": "2026-12-01",
                    "end_date": "2026-12-31",
                },
            ]
            cfg["hardware_profiles"][0].update(
                {
                    "thinking_token_multiplier": 3.0,
                    "power_w": 150.0,
                    "electricity_per_kwh": 0.25,
                }
            )
            pricing_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

            conn = db.init_db(db_path)
            _seed_pr(conn, "example-org/a", 1, "feat/1", "2026-12-01T08:00:00Z", "2026-12-01T12:00:00Z", 4.0, 2.5, with_tokens=True)
            _seed_pr(conn, "example-org/a", 2, "feat/2", "2026-12-02T08:00:00Z", "2026-12-02T14:00:00Z", 6.0, 4.0, with_tokens=True)
            _seed_pr(conn, "example-org/a", 3, "feat/3", "2026-12-03T08:00:00Z", "2026-12-03T18:00:00Z", 10.0, 6.5, with_tokens=True)
            db.set_sync_meta(conn, "last_gh_sync_at", "2026-12-07T00:00:00Z")
            conn.commit()
            conn.close()

            spec_dir = tmp_path / "specs" / "001-feat"
            _write_triplet(spec_dir)

            rc, out, err = _run_cli(
                [
                    "estimate",
                    str(spec_dir),
                    "--db",
                    str(db_path),
                    "--pricing",
                    str(pricing_path),
                    "--as-of",
                    "2026-12-07T12:00:00Z",
                    "--format",
                    "json",
                ]
            )
            self.assertEqual(rc, 0, msg=err)
            data = json.loads(out)
            self.assertEqual(data["status"], "calibrated")
            self.assertEqual(len(data["matrix"]), 5)
            rows = {r["strategy"]: r for r in data["matrix"]}
            self.assertEqual(
                set(rows.keys()),
                {"Full Gemini", "Full Claude", "Mixed Gemini + DGX", "Mixed Claude + DGX", "Full Local DGX"},
            )
            claude_row = rows["Full Claude"]
            self.assertGreater(claude_row["api_cost"], 0.0)
            self.assertEqual(claude_row["active_monthly_spend"], 300.0)
            self.assertGreater(claude_row["sub_burn_share_pct"], 0.0)

            dgx_row = rows["Full Local DGX"]
            self.assertEqual(dgx_row["api_cost"], 0.0)
            self.assertGreater(dgx_row["dgx_single_stream_h"], 0.0)
            self.assertGreater(dgx_row["dgx_concurrent_h"], 0.0)
            self.assertGreater(dgx_row["dgx_thinking_on_h"], dgx_row["dgx_single_stream_h"])
            self.assertGreater(dgx_row["energy_kwh"], 0.0)
            self.assertGreater(dgx_row["energy_cost"], 0.0)
        return True

    def _scenario_5_pipeline_integration(self) -> bool:
        temper_md = (REPO_ROOT / "skills" / "temper" / "SKILL.md").read_text(encoding="utf-8")
        smithy_md = (REPO_ROOT / "skills" / "smithy" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(".claude/skills/assay/scripts/assay_cli.py", temper_md)
        self.assertIn("skills/assay/scripts/assay_cli.py", temper_md)
        self.assertIn("--if-configured", temper_md)
        self.assertIn("--write-report", temper_md)
        self.assertIn("--append-review", temper_md)
        self.assertIn("uncalibrated", temper_md.lower())
        self.assertIn("cost-estimate.md", smithy_md)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            damascus_src = _prepare_damascus_source(tmp_path)
            consumer = tmp_path / "consumer-repo"
            consumer.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=str(consumer), check=True)

            inst = subprocess.run(
                ["bash", str(damascus_src / "install.sh"), "--install"],
                cwd=str(consumer),
                capture_output=True,
                text=True,
            )
            self.assertEqual(inst.returncode, 0, msg=inst.stdout + inst.stderr)
            ver = subprocess.run(
                ["bash", str(damascus_src / "install.sh"), "--verify"],
                cwd=str(consumer),
                capture_output=True,
                text=True,
            )
            self.assertEqual(ver.returncode, 0, msg=ver.stdout + ver.stderr)
            self.assertTrue((consumer / ".claude" / "skills" / "assay" / "SKILL.md").is_file())
            self.assertTrue((consumer / ".claude" / "skills" / "prd-cost-estimate" / "SKILL.md").is_file())

            spec_dir = consumer / "specs" / "001-feat"
            _write_triplet(spec_dir, include_review=True)
            missing_db = tmp_path / "nonexistent.db"
            missing_pricing = tmp_path / "nonexistent_pricing.json"
            installed_cli = consumer / ".claude" / "skills" / "assay" / "scripts" / "assay_cli.py"

            # Unconfigured user: --if-configured exits 0 completely silently
            silent_res = subprocess.run(
                [
                    "python3",
                    str(installed_cli),
                    "estimate",
                    str(spec_dir),
                    "--db",
                    str(missing_db),
                    "--pricing",
                    str(missing_pricing),
                    "--if-configured",
                    "--write-report",
                    "--append-review",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(silent_res.returncode, 0, msg=silent_res.stderr)
            self.assertEqual(silent_res.stdout, "")
            self.assertEqual(silent_res.stderr, "")
            self.assertFalse((spec_dir / "cost-estimate.md").exists())

            # Configured user (pricing.json initialized): emits report & updates review idempotently
            subprocess.run(
                ["python3", str(installed_cli), "pricing", "init", "--pricing", str(missing_pricing)],
                check=True,
                capture_output=True,
                text=True,
            )
            for _ in range(2):
                hook_res = subprocess.run(
                    [
                        "python3",
                        str(installed_cli),
                        "estimate",
                        str(spec_dir),
                        "--db",
                        str(missing_db),
                        "--pricing",
                        str(missing_pricing),
                        "--if-configured",
                        "--write-report",
                        "--append-review",
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(hook_res.returncode, 0, msg=hook_res.stderr)

            report_file = spec_dir / "cost-estimate.md"
            self.assertTrue(report_file.is_file())
            self.assertIn("uncalibrated", report_file.read_text(encoding="utf-8").lower())

            review_text = (spec_dir / "review.md").read_text(encoding="utf-8")
            self.assertEqual(review_text.count("<!-- assay:cost-estimate:start -->"), 1)
            self.assertEqual(review_text.count("<!-- assay:cost-estimate:end -->"), 1)
            self.assertIn("A++", review_text)
        return True

    def _scenario_6_verification_churn_telemetry(self) -> bool:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            db_path = tmp_path / "costing.db"
            pricing_path = tmp_path / "pricing.json"
            self.assertEqual(_run_cli(["pricing", "init", "--pricing", str(pricing_path)])[0], 0)
            cfg = json.loads(pricing_path.read_text(encoding="utf-8"))
            cfg["log_sources"] = {"claude": [], "agy": [], "opencode": [], "dgx": []}
            pricing_path.write_text(json.dumps(cfg), encoding="utf-8")

            repo_dir = tmp_path / "repo"
            spec_dir = repo_dir / "specs" / "001-demo"
            _write_triplet(spec_dir, include_review=False)
            (spec_dir / "spec.md").write_text(
                (spec_dir / "spec.md").read_text(encoding="utf-8")
                + "\n### Spec Change Record SCR-001\n- Trigger: boundary clarification\n",
                encoding="utf-8",
            )
            (spec_dir / "review.md").write_text(
                "# Adversarial Review Log\n\n"
                "## Round 1 — 2026-12-01\n- Blocking: 2  Unconfirmed: 0  Nits: 1\n- Rating: B+\n\n"
                "## Round 2 — 2026-12-01\n- Blocking: 0  Unconfirmed: 0  Nits: 0\n- Rating: A+\n\n"
                "## Round 3 — 2026-12-01\n- Blocking: 0  Unconfirmed: 0  Nits: 0\n- Rating: A++\n",
                encoding="utf-8",
            )
            (spec_dir / "code-review.md").write_text(
                "# Adversarial Code Review Log\n\n"
                "## Round 1 — 2026-12-02\n- Blocking: 0  Unconfirmed: 0  Nits: 0\n- Rating: A+\n\n"
                "## Round 2 — 2026-12-02\n- Blocking: 0  Unconfirmed: 0  Nits: 0\n- Rating: A++\n",
                encoding="utf-8",
            )
            (spec_dir / "quench-log.md").write_text(
                "# Quench Log\n\n"
                "## T001 — 2026-12-02\n- red: 09:00\n- amber: 09:05\n- green: 09:15\n\n"
                "## T002 — 2026-12-02\n- red: 09:20\n- amber: 09:25\n- green: 09:30 stable-green 2/3 -> back to red.\n- green: 09:40\n",
                encoding="utf-8",
            )
            (spec_dir / "smithy-log.md").write_text(
                "# Smithy Log\n"
                "2026-12-02 STALL: quench T002 flaky fixture\n"
                "2026-12-02 SCR-001: clarified edge case\n",
                encoding="utf-8",
            )

            claude_dir = tmp_path / "claude"
            claude_dir.mkdir()
            (claude_dir / "s_temper.jsonl").write_text(
                "\n".join(
                    [
                        json.dumps({"type": "user", "sessionId": "s-temper", "content": "/temper specs/001-demo SECRET_STAGE_PROMPT"}),
                        json.dumps(
                            {
                                "sessionId": "s-temper",
                                "requestId": "r1",
                                "timestamp": "2026-12-01T10:00:00Z",
                                "message": {
                                    "model": "claude-sonnet-4-5",
                                    "usage": {"input_tokens": 1000, "cache_read_input_tokens": 200, "output_tokens": 300},
                                },
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            (claude_dir / "s_quench.jsonl").write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "type": "assistant",
                                "sessionId": "s-quench",
                                "message": {
                                    "model": "claude-sonnet-4-5",
                                    "content": [{"type": "tool_use", "name": "Read", "input": {"file_path": "skills/quench/SKILL.md"}}],
                                    "usage": {"input_tokens": 3000, "cache_read_input_tokens": 500, "output_tokens": 700},
                                },
                                "timestamp": "2026-12-02T10:00:00Z",
                            }
                        ),
                        json.dumps(
                            {
                                "sessionId": "s-plain",
                                "requestId": "r2",
                                "timestamp": "2026-12-02T11:00:00Z",
                                "message": {
                                    "model": "claude-sonnet-4-5",
                                    "content": "just fixing a typo without stage markers",
                                    "usage": {"input_tokens": 500, "cache_read_input_tokens": 0, "output_tokens": 100},
                                },
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            rc_sync, _, err_sync = _run_cli(
                [
                    "sync",
                    "--logs-only",
                    "--db",
                    str(db_path),
                    "--pricing",
                    str(pricing_path),
                    "--log-dir",
                    f"claude={claude_dir}",
                ]
            )
            self.assertEqual(rc_sync, 0, msg=err_sync)
            self.assertNotIn(b"SECRET_STAGE_PROMPT", db_path.read_bytes())

            rc_ch, out_ch, err_ch = _run_cli(
                [
                    "churn",
                    "--repo-dir",
                    str(repo_dir),
                    "--db",
                    str(db_path),
                    "--format",
                    "json",
                ]
            )
            self.assertEqual(rc_ch, 0, msg=err_ch)
            payload = json.loads(out_ch)
            self.assertEqual(payload["status"], "calibrated")
            stages = payload["stage_tokens"]["stages"]
            self.assertEqual(stages["temper"]["total_tokens"], 1500)
            self.assertEqual(stages["quench"]["total_tokens"], 4200)
            self.assertEqual(stages["unknown"]["total_tokens"], 600)
            self.assertEqual(stages["planning"]["sessions"], 0)
            self.assertEqual(stages["hone"]["sessions"], 0)

            totals = payload["trail"]["totals"]
            self.assertEqual(totals["temper_rounds"], 3)
            self.assertEqual(totals["temper_rework_rounds"], 1)
            self.assertEqual(totals["hone_rounds"], 2)
            self.assertEqual(totals["hone_rework_rounds"], 0)
            self.assertEqual(totals["quench_task_count"], 2)
            self.assertEqual(totals["quench_retry_count"], 1)
            self.assertEqual(totals["stall_count"], 1)
            self.assertEqual(totals["micro_temper_count"], 1)
            self.assertAlmostEqual(totals["rework_round_share"], 0.2, places=4)
        return True


def _attach_scenario_tests() -> None:
    scenarios = parse_feature_scenarios(FEATURE_PATH)
    for idx, sc in enumerate(scenarios):
        method_name = _slug_method(sc["name"])

        def _make_test(i: int, title: str):
            def _test(self: AssayBDDTests) -> None:
                self.assertTrue(self._run_scenario(i), f"BDD scenario failed: {title}")

            return _test

        setattr(AssayBDDTests, method_name, _make_test(idx, sc["name"]))


_attach_scenario_tests()

if __name__ == "__main__":
    unittest.main()
