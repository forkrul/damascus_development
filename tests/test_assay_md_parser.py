"""Unit tests for skills/assay/scripts/md_parser.py."""

import tempfile
import unittest
from pathlib import Path

try:
    import _assay_path  # noqa: F401
except ImportError:
    from tests import _assay_path  # noqa: F401

import md_parser

SAMPLE_PRD = """# PRD 001: Demo Feature

## Requirements
- **FR-1**: First requirement
- **FR-2**: Second requirement
- **NFR-1**: Performance target
(Traceability note repeats FR-1 and FR-2 and NFR-1)

## Entities
| Name | Description | Key fields |
| --- | --- | --- |
| Alpha | First entity | a, b |
| Beta | Second entity | c, d |

## Approach
Use `skills/assay/scripts/db.py` and `skills/assay/scripts/cli.py`.

## Structure
```text
skills/assay/scripts/db.py
skills/assay/scripts/cli.py
```

## Operations
| Op | Input | Output | Notes |
|----|-------|--------|-------|
| sync | org | db | incremental |
"""

SAMPLE_SPEC = """# Feature Specification: Demo

### Key Entities
- **Alpha**: First entity
- **Beta**: Second entity
- **Gamma**: Third entity

## Requirements
- **FR-001**: One
- **FR-002**: Two
- **FR-003**: Three
- **NFR-001**: Fast
(Matrix mentions FR-001, FR-002, NFR-001 again)
"""

SAMPLE_PLAN = """# Implementation Plan: Demo

## Operations
| Command | Input | Output |
|---------|-------|--------|
| run | cfg | report |
| check | db | status |
"""

SAMPLE_TASKS = """# Tasks: Demo

- [ ] T001 Setup in `skills/assay/scripts/db.py`
- [ ] T001b [P] Tests in `tests/test_assay_db.py`
- [ ] T002 [UX] Page in `frontend/app/page.tsx` and `skills/assay/scripts/db.py`
"""

SAMPLE_REVIEW = """# Adversarial Review Log

## Round 1 — 2026-12-07
- Rating: B+

## Round 2 — 2026-12-07
- Rating: A++
"""


class AssayMDParserTests(unittest.TestCase):
    def test_normalize_spec_slug(self) -> None:
        self.assertEqual(md_parser.normalize_spec_slug("001-costing-estimate"), "costing-estimate")
        self.assertEqual(md_parser.normalize_spec_slug("001_costing-estimate.md"), "costing-estimate")

    def test_parse_prd_vector_null_triplet_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            prd = Path(tmp) / "001_demo.md"
            prd.write_text(SAMPLE_PRD, encoding="utf-8")
            vec = md_parser.extract_complexity_vector(prd)
            self.assertEqual(vec["source_type"], "prd")
            self.assertEqual(vec["has_triplet"], 0)
            self.assertEqual(vec["fr_count"], 2)
            self.assertEqual(vec["nfr_count"], 1)
            self.assertEqual(vec["entity_count"], 2)
            self.assertEqual(vec["operation_count"], 1)
            self.assertIsNone(vec["task_count"])
            self.assertIsNone(vec["parallel_task_ratio"])
            self.assertIsNone(vec["ux_task_count"])
            self.assertEqual(vec["file_touch_count"], 2)
            self.assertGreater(vec["spec_words"], 20)

    def test_parse_triplet_vector_and_zero_tasks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sdir = Path(tmp) / "001-demo"
            sdir.mkdir()
            (sdir / "spec.md").write_text(SAMPLE_SPEC, encoding="utf-8")
            (sdir / "plan.md").write_text(SAMPLE_PLAN, encoding="utf-8")
            (sdir / "tasks.md").write_text(SAMPLE_TASKS, encoding="utf-8")
            vec = md_parser.extract_complexity_vector(sdir)
            self.assertEqual(vec["source_type"], "triplet")
            self.assertEqual(vec["has_triplet"], 1)
            self.assertEqual(vec["fr_count"], 3)
            self.assertEqual(vec["nfr_count"], 1)
            self.assertEqual(vec["entity_count"], 3)
            self.assertEqual(vec["operation_count"], 2)
            self.assertEqual(vec["task_count"], 3)
            self.assertEqual(vec["parallel_task_count"], 1)
            self.assertAlmostEqual(vec["parallel_task_ratio"], 1.0 / 3.0)
            self.assertEqual(vec["ux_task_count"], 1)
            self.assertEqual(vec["file_touch_count"], 3)

            zero_res = md_parser.extract_complexity_from_texts(
                spec_text=SAMPLE_SPEC, plan_text=SAMPLE_PLAN, tasks_text="# Tasks\nNo tasks yet\n"
            )
            self.assertEqual(zero_res["task_count"], 0)
            self.assertEqual(zero_res["parallel_task_ratio"], 0.0)

    def test_parse_review_md_and_invalid_targets(self) -> None:
        rev = md_parser.parse_review_md(SAMPLE_REVIEW)
        self.assertEqual(rev["temper_rounds"], 2)
        self.assertEqual(rev["review_rating"], "A++")

        with tempfile.TemporaryDirectory() as tmp:
            empty_file = Path(tmp) / "empty.md"
            empty_file.write_text("   \n", encoding="utf-8")
            with self.assertRaises(ValueError):
                md_parser.extract_complexity_vector(empty_file)
            no_headings = Path(tmp) / "plain.md"
            no_headings.write_text("just plain text without markdown headings", encoding="utf-8")
            with self.assertRaises(ValueError):
                md_parser.extract_complexity_vector(no_headings)
            with self.assertRaises(FileNotFoundError):
                md_parser.extract_complexity_vector(Path(tmp) / "missing.md")


if __name__ == "__main__":
    unittest.main()
