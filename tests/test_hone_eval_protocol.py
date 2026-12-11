"""Protocol, line-budget, and seeded-corpus tests for Hone test-integrity audit."""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evals import run_eval  # noqa: E402


class TestHoneTestIntegrityProtocol(unittest.TestCase):
    def test_prompt_line_budgets_and_model_agnosticism(self) -> None:
        hone_lines = (REPO_ROOT / "skills" / "hone" / "SKILL.md").read_text(encoding="utf-8").splitlines()
        critic_text = (REPO_ROOT / "agents" / "hone-critic.md").read_text(encoding="utf-8")
        judge_text = (REPO_ROOT / "agents" / "review-judge.md").read_text(encoding="utf-8")

        self.assertLessEqual(len(hone_lines), 260)
        self.assertLessEqual(len(critic_text.splitlines()), 150)
        self.assertLessEqual(len(judge_text.splitlines()), 150)
        self.assertIn("model: inherit", critic_text)
        self.assertIn("model: inherit", judge_text)

    def test_hone_skill_enforces_dual_trace_and_fake_green_blocking(self) -> None:
        hone_text = (REPO_ROOT / "skills" / "hone" / "SKILL.md").read_text(encoding="utf-8")
        lowered = hone_text.lower()

        # Dual trace: production file:line + falsifying test assertion file:line
        self.assertIn("falsifying test assertion", lowered)
        self.assertRegex(lowered, r"dual[- ]trace|both.*production.*test assertion")

        # All four fake-green test defect categories explicitly classified BLOCKING
        self.assertIn("fake-green", lowered)
        self.assertIn("mocked-out", lowered)
        self.assertIn("tautological", lowered)
        self.assertRegex(lowered, r"weakened/skipped `inv-nnn`|weakened.*inv-nnn")
        self.assertRegex(lowered, r"existence.*state/behavior mutation|asserting existence without")

        # Critic Prompt Template & Judge discard rule require dual-trace artifact
        template_section = hone_text.split("## Critic Prompt Template", 1)[1].split("## The Rating Ladder", 1)[0]
        self.assertIn("test assertion", template_section.lower())
        self.assertIn("discard", template_section.lower())

        judge_section = hone_text.split("### 2. Adjudicate", 1)[1].split("### 3. Cool", 1)[0]
        self.assertIn("dual", judge_section.lower())
        self.assertIn("test assertion", judge_section.lower())

    def test_agents_aligned_with_dual_trace_and_temper_compatibility(self) -> None:
        critic_text = (REPO_ROOT / "agents" / "hone-critic.md").read_text(encoding="utf-8").lower()
        judge_text = (REPO_ROOT / "agents" / "review-judge.md").read_text(encoding="utf-8").lower()

        self.assertIn("test assertion", critic_text)
        self.assertIn("fake-green", critic_text)
        self.assertIn("repro", critic_text)

        # Judge enforces dual-trace in hone while preserving temper artifact checks
        self.assertIn("temper", judge_text)
        self.assertIn("hone", judge_text)
        self.assertIn("test assertion", judge_text)
        self.assertIn("fake-green", judge_text)

    def test_seeded_fake_green_corpus_case_and_eval_score(self) -> None:
        corpus = json.loads((REPO_ROOT / "evals" / "corpus" / "seeded_cases.json").read_text(encoding="utf-8"))
        hone_cases = {c["id"]: c for c in corpus.get("hone_cases", [])}
        self.assertIn("hone-03-fake-green-tests", hone_cases)

        fg_case = hone_cases["hone-03-fake-green-tests"]
        self.assertGreaterEqual(len(fg_case.get("seeded_blocking_defects", [])), 1)

        errors = run_eval.check_corpus()
        self.assertEqual(errors, [], f"Corpus self-check errors: {errors}")

        echo = run_eval.echo_baseline()
        self.assertEqual(echo["matched_defects"], 0)
        self.assertEqual(echo["clean_false_positives"], 0)

        proto_pts, proto_notes = run_eval.eval_protocol_and_model_agnosticism()
        self.assertEqual(proto_pts, 25.0, proto_notes)

        simp_pts, _, simp_notes = run_eval.eval_simplicity_regularizer()
        self.assertEqual(simp_pts, 15.0, simp_notes)

    def test_worked_example_code_review_reflects_dual_trace(self) -> None:
        cr_text = (
            REPO_ROOT / "examples" / "cart-discounts" / "specs" / "001-cart-discount-codes" / "code-review.md"
        ).read_text(encoding="utf-8")
        self.assertIn("A++", cr_text)
        self.assertTrue(
            re.search(r"dual[- ]trace|prod.*test assertion", cr_text, re.IGNORECASE),
            "Worked example code-review.md must reflect dual-trace conformance artifact",
        )


if __name__ == "__main__":
    unittest.main()
