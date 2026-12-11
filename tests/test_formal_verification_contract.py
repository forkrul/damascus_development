"""Contract, line-budget, and eval tests for opt-in formal verification."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evals import run_eval  # noqa: E402


class TestFormalVerificationContract(unittest.TestCase):
    def test_prompt_line_budgets_and_agent_model_inherit(self) -> None:
        for skill_md in sorted((REPO_ROOT / "skills").glob("*/SKILL.md")):
            if skill_md.parent.is_symlink():
                continue
            lines = skill_md.read_text(encoding="utf-8").splitlines()
            self.assertLessEqual(
                len(lines),
                260,
                f"{skill_md.relative_to(REPO_ROOT)} is {len(lines)} lines (budget <= 260)",
            )

        for agent_md in sorted((REPO_ROOT / "agents").glob("*.md")):
            text = agent_md.read_text(encoding="utf-8")
            self.assertLessEqual(
                len(text.splitlines()),
                150,
                f"{agent_md.relative_to(REPO_ROOT)} exceeds 150 lines",
            )
            self.assertIn("model: inherit", text)

    def test_forge_presents_and_records_opt_in_formal_choice(self) -> None:
        forge_text = (REPO_ROOT / "skills" / "forge" / "SKILL.md").read_text(encoding="utf-8")
        lowered = forge_text.lower()

        self.assertIn("state machine", lowered)
        self.assertIn("concurrency", lowered)
        self.assertIn("distributed protocol", lowered)
        self.assertIn("idempotency", lowered)
        self.assertIn("algebraic", lowered)

        for option in ("none (default)", "TLA+/TLC", "Lean 4", "Z3/Alloy"):
            self.assertIn(option, forge_text)
        self.assertIn("Formal verification:", forge_text)

    def test_anvil_propagates_formal_choice_to_plan_and_hard_tasks(self) -> None:
        anvil_text = (REPO_ROOT / "skills" / "anvil" / "SKILL.md").read_text(encoding="utf-8")
        lowered = anvil_text.lower()

        self.assertIn("formal verification", lowered)
        self.assertRegex(lowered, r"plan\.md.*norms.*safeguards|norms/safeguards")
        self.assertIn("[HARD]", anvil_text)
        self.assertRegex(lowered, r"bounded formal model check|formal model check")

    def test_temper_verifies_opted_in_criteria_and_surfaces_missing_choice(self) -> None:
        temper_text = (REPO_ROOT / "skills" / "temper" / "SKILL.md").read_text(encoding="utf-8")
        lowered = temper_text.lower()

        self.assertIn("formal verification", lowered)
        self.assertIn("critic-b", lowered)
        self.assertRegex(lowered, r"state[- ]transition|formal model check")
        self.assertIn("Needs your call", temper_text)
        self.assertRegex(lowered, r"concurrency/protocol|concurrency.*protocol")

    def test_quench_has_third_opt_in_hard_mode_and_log_lines(self) -> None:
        quench_text = (REPO_ROOT / "skills" / "quench" / "SKILL.md").read_text(encoding="utf-8")
        lowered = quench_text.lower()

        self.assertIn("Bounded Formal Model Check", quench_text)
        for tool in ("TLA+/TLC", "Lean 4", "Alloy", "Z3"):
            self.assertIn(tool, quench_text)
        self.assertIn("formal:", quench_text)
        self.assertIn("skipped (user opted out)", lowered)
        self.assertIn("tool not installed", lowered)
        self.assertRegex(lowered, r"never silently dropped|never mandatory when opted out")

    def test_smithy_surfaces_pending_formal_choice_and_waiver(self) -> None:
        smithy_text = (REPO_ROOT / "skills" / "smithy" / "SKILL.md").read_text(encoding="utf-8")
        lowered = smithy_text.lower()

        self.assertIn("Needs your call", smithy_text)
        self.assertIn("formal: tool not installed", lowered)
        self.assertRegex(lowered, r"pending formal[- ]verification|formal[- ]verification opt-in choice")

    def test_docs_reference_has_formal_verification_addenda_recipe(self) -> None:
        ref_text = (REPO_ROOT / "docs" / "reference.md").read_text(encoding="utf-8")
        self.assertIn("formal verification", ref_text.lower())
        self.assertIn("TLA+", ref_text)
        self.assertIn("Lean 4", ref_text)
        self.assertIn("temper.md", ref_text)
        self.assertIn("quench.md", ref_text)

    def test_eval_harness_checks_formal_contract_and_simplicity(self) -> None:
        eval_source = (REPO_ROOT / "evals" / "run_eval.py").read_text(encoding="utf-8")
        self.assertIn("Bounded Formal Model Check", eval_source)
        self.assertIn("Formal verification:", eval_source)

        proto_pts, proto_notes = run_eval.eval_protocol_and_model_agnosticism()
        self.assertEqual(proto_pts, 25.0, proto_notes)

        simp_pts, _, simp_notes = run_eval.eval_simplicity_regularizer()
        self.assertEqual(simp_pts, 15.0, simp_notes)


if __name__ == "__main__":
    unittest.main()
