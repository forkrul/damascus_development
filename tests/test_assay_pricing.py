"""Unit tests for skills/assay/scripts/pricing.py."""

import json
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
import pricing


class AssayPricingTests(unittest.TestCase):
    def test_pricing_init_permissions_fallback_and_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}):
                # Missing default pricing.json falls back read-only without creating file
                cfg, warns = pricing.load_pricing_config()
                self.assertIsNone(cfg.get("default_org"))
                self.assertEqual(cfg["display_currency"], "USD")
                self.assertEqual(cfg["subscription_windows"], [])
                self.assertEqual(cfg["hardware_profiles"][0]["power_w"], 0.0)
                self.assertEqual(cfg["hardware_profiles"][0]["electricity_per_kwh"], 0.0)
                self.assertEqual(cfg["hardware_profiles"][0]["amortization_per_h"], 0.0)
                self.assertFalse((Path(tmp) / "damascus" / "pricing.json").exists())

                # Explicit missing --pricing PATH raises FileNotFoundError
                with self.assertRaises(FileNotFoundError):
                    pricing.load_pricing_config(Path(tmp) / "explicit-missing.json")

                # init creates 0700 dir and 0600 file
                p = pricing.init_pricing_config()
                self.assertEqual(stat.S_IMODE(p.parent.stat().st_mode), 0o700)
                self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600)

                # 0644 triggers permission warning
                os.chmod(p, 0o644)
                _cfg2, warns2 = pricing.load_pricing_config(p)
                self.assertTrue(any("0600" in w for w in warns2))

    def test_lens1_api_and_lens2_deduplicated_stacked_windows(self) -> None:
        tier = {
            "provider": "anthropic",
            "model_id": "claude-sonnet-4-5",
            "input_per_1m": 3.0,
            "cached_input_per_1m": 0.30,
            "output_per_1m": 15.0,
            "reasoning_per_1m": 15.0,
            "thinking_multiplier": 2.0,
        }
        # input=1_000_000 includes cached=400_000 -> uncached=600_000 -> 1.80 + 0.12 + 3.00 + 1.50 = 6.42
        cost_obs = pricing.compute_lens1_api(
            {"input": 1_000_000, "cached_input": 400_000, "output": 200_000, "reasoning": 100_000},
            tier,
        )
        self.assertAlmostEqual(cost_obs, 6.42, places=6)

        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "costing.db"
            conn = db.init_db(db_file)
            # Two sessions on Dec 5 & Dec 10 (one repo_only, one unmatched) matching provider 'anthropic'
            # Window 1: Dec 1..Dec 31 ($200), Window 2: Dec 1..Dec 15 ($200) -> stacked overlapping!
            # Spend: Dec 1..31 ($200 * 31/31) + Dec 1..15 ($200 * 15/31) -> clamped at as_of Dec 15:
            # W1 active Dec 1..15 (15/31 * 200) + W2 active Dec 1..15 (15/31 * 200)
            # Observed tokens counted ONCE per session_hash over union [Dec 1, Dec 15] -> 2_000_000 + 2_000_000 = 4_000_000
            conn.execute(
                "INSERT INTO harness_sessions (session_hash, harness, provider, model_id, repo_full_name, branch, pr_number, join_confidence, started_at, duration_s, input_tokens, cached_input_tokens, output_tokens, reasoning_tokens, source_file) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("s1", "claude", "anthropic", "claude-sonnet-4-5", "example-org/x", None, None, "repo_only", "2026-12-05T10:00:00Z", 60.0, 1_500_000, 0, 500_000, 0, "a.jsonl"),
            )
            conn.execute(
                "INSERT INTO harness_sessions (session_hash, harness, provider, model_id, repo_full_name, branch, pr_number, join_confidence, started_at, duration_s, input_tokens, cached_input_tokens, output_tokens, reasoning_tokens, source_file) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("s2", "opencode", "anthropic", "claude-opus-4-5", None, None, None, "unmatched", "2026-12-10T10:00:00Z", 60.0, 1_500_000, 0, 400_000, 100_000, "opencode.db"),
            )
            conn.commit()
            conn.close()

            cfg, _ = pricing.load_pricing_config()
            cfg["subscription_windows"] = [
                {"window_id": "w1", "provider": "anthropic", "plan_label": "Seat #1", "quantity": 1, "monthly_cost": 200.0, "start_date": "2026-12-01", "end_date": None},
                {"window_id": "w2", "provider": "anthropic", "plan_label": "Seat #2", "quantity": 1, "monthly_cost": 200.0, "start_date": "2026-12-01", "end_date": "2026-12-20"},
                {"window_id": "w_future", "provider": "anthropic", "plan_label": "Future", "quantity": 1, "monthly_cost": 200.0, "start_date": "2027-01-01", "end_date": None},
            ]
            l2 = pricing.compute_lens2_provider_metrics(db_file, cfg, "anthropic", as_of="2026-12-15T12:00:00Z")
            expected_spend = 2.0 * 200.0 * (15.0 / 31.0)
            self.assertEqual(l2["observed_tokens"], 4_000_000)
            self.assertAlmostEqual(l2["total_spend"], expected_spend, places=4)
            self.assertAlmostEqual(l2["effective_per_1m"], expected_spend / 4.0, places=4)
            self.assertAlmostEqual(l2["active_monthly_spend"], 400.0, places=4)

            # Gemini has zero observed tokens -> effective_per_1m is None
            l2_gem = pricing.compute_lens2_provider_metrics(db_file, cfg, "google", as_of="2026-12-15T12:00:00Z")
            self.assertIsNone(l2_gem["effective_per_1m"])

    def test_5row_matrix_dgx_sensitivity_fx_and_sparse_shapes(self) -> None:
        cfg, _ = pricing.load_pricing_config()
        cfg["display_currency"] = "EUR"
        cfg["fx_rate_from_usd"] = 0.88
        cfg["hardware_profiles"][0].update(
            {
                "thinking_token_multiplier": 2.0,
                "power_w": 150.0,
                "electricity_per_kwh": 0.25,
            }
        )
        est_cal = {
            "status": "calibrated",
            "n_timeline": 10,
            "n_tokens": 5,
            "complexity_vector": {"parallel_task_ratio": 0.5},
            "timeline_bands_h": {
                "wall_clock_h": {"p25": 4.0, "p50": 8.0, "p80": 16.0},
                "active_span_h": {"p25": 2.0, "p50": 4.0, "p80": 8.0},
            },
            "token_bands": {
                "input": {"p25": 500_000.0, "p50": 1_000_000.0, "p80": 2_000_000.0},
                "cached_input": {"p25": 200_000.0, "p50": 400_000.0, "p80": 800_000.0},
                "output": {"p25": 50_000.0, "p50": 100_000.0, "p80": 200_000.0},
                "reasoning": {"p25": 0.0, "p50": 0.0, "p80": 0.0},
            },
        }
        rows = pricing.build_comparison_matrix(est_cal, cfg, as_of="2026-12-07T00:00:00Z")
        self.assertEqual(len(rows), 5)
        by_name = {r["strategy"]: r for r in rows}
        self.assertIsNone(by_name["Full Claude"]["dgx_concurrent_h"])
        dgx = by_name["Full Local DGX"]
        self.assertEqual(dgx["api_cost"], 0.0)
        self.assertIsNone(dgx["sub_projected_cost"])
        self.assertIsNotNone(dgx["dgx_concurrent_h"])
        self.assertGreater(dgx["dgx_thinking_on_h"], dgx["wall_clock_h"])
        self.assertGreater(dgx["energy_kwh"], 0.0)
        self.assertGreater(dgx["energy_cost"], 0.0)

        # timeline-only keeps wall_clock_h on Full Cloud rows and sets token cells to None
        est_tl = dict(est_cal, status="timeline-only", n_tokens=1, token_bands=None)
        rows_tl = pricing.build_comparison_matrix(est_tl, cfg, as_of="2026-12-07T00:00:00Z")
        self.assertEqual(len(rows_tl), 5)
        self.assertEqual(rows_tl[0]["wall_clock_h"], 8.0)
        self.assertIsNone(rows_tl[0]["api_cost"])
        self.assertIsNone(rows_tl[4]["wall_clock_h"])

        # uncalibrated returns []
        est_unc = dict(est_cal, status="uncalibrated", n_timeline=0, n_tokens=0, token_bands=None)
        self.assertEqual(pricing.build_comparison_matrix(est_unc, cfg), [])


if __name__ == "__main__":
    unittest.main()
