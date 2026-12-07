"""Deterministic Markdown complexity parser shared by harvester_gh and estimator."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_FR_RE = re.compile(r"\bFR-\d+\b")
_NFR_RE = re.compile(r"\bNFR-\d+\b")
_TASK_RE = re.compile(r"^\s*-\s+\[[ xX]\]\s+T\d+[A-Za-z]*\b")
_FILE_PATH_RE = re.compile(r"(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+\.[A-Za-z0-9]+")
_ENTITY_BULLET_RE = re.compile(r"^\s*[-*]\s+\*\*[^*]+\*\*")
_TABLE_SEP_RE = re.compile(r"^\s*\|[\s:-]+(?:\|[\s:-]+)+\|?\s*$")
_ROUND_RE = re.compile(r"^##\s+Round\s+\d+\b", re.M)
_RATING_RE = re.compile(r"^-?\s*Rating:\s*([A-F][+]{0,2})(?=\s|$)", re.M)


def normalize_spec_slug(raw: str) -> str:
    name = Path(raw.strip()).name
    if name.endswith(".md"):
        name = name[:-3]
    name = re.sub(r"^\d+[-_]+", "", name)
    return name.lower()


def parse_review_md(text: str) -> dict[str, Any]:
    rounds = len(_ROUND_RE.findall(text))
    ratings = _RATING_RE.findall(text)
    return {
        "temper_rounds": rounds,
        "review_rating": ratings[-1] if ratings else None,
    }


def _extract_section(text: str, heading_names: tuple[str, ...]) -> str:
    lines = text.splitlines()
    in_fence = False
    target_level: int | None = None
    captured: list[str] = []
    wanted = {h.lower() for h in heading_names}

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            if target_level is not None:
                captured.append(line)
            continue
        if not in_fence:
            m = _HEADING_RE.match(line)
            if m:
                level = len(m.group(1))
                title = m.group(2).strip().lower()
                if target_level is not None and level <= target_level:
                    break
                if target_level is None and title in wanted:
                    target_level = level
                    continue
        if target_level is not None:
            captured.append(line)
    return "\n".join(captured)


def _count_table_data_rows(section_text: str) -> int:
    lines = section_text.splitlines()
    count = 0
    for idx, line in enumerate(lines):
        s = line.strip()
        if not s.startswith("|"):
            continue
        if _TABLE_SEP_RE.match(s):
            continue
        # Exclude header row immediately above a |---| separator
        if idx + 1 < len(lines) and _TABLE_SEP_RE.match(lines[idx + 1].strip()):
            continue
        count += 1
    return count


def _has_markdown_heading(text: str) -> bool:
    in_fence = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence and _HEADING_RE.match(line):
            return True
    return False


def extract_complexity_from_texts(
    prd_text: str | None = None,
    spec_text: str | None = None,
    plan_text: str | None = None,
    tasks_text: str | None = None,
) -> dict[str, Any]:
    has_triplet = int(
        bool(spec_text and spec_text.strip())
        and bool(plan_text and plan_text.strip())
        and bool(tasks_text and tasks_text.strip())
    )
    source_type = "triplet" if has_triplet else "prd"

    req_source = spec_text if (spec_text and spec_text.strip()) else (prd_text or "")
    fr_count = len(set(_FR_RE.findall(req_source)))
    nfr_count = len(set(_NFR_RE.findall(req_source)))

    if spec_text and spec_text.strip():
        key_entities_sec = _extract_section(spec_text, ("key entities", "key entities *(include if feature involves data)*"))
        if key_entities_sec:
            entity_count = sum(1 for ln in key_entities_sec.splitlines() if _ENTITY_BULLET_RE.match(ln))
        else:
            entity_count = _count_table_data_rows(_extract_section(plan_text or "", ("entities",)))
    else:
        entity_count = _count_table_data_rows(_extract_section(prd_text or "", ("entities",)))

    ops_source = plan_text if (plan_text and plan_text.strip()) else (prd_text or "")
    operation_count = _count_table_data_rows(_extract_section(ops_source, ("operations",)))

    if tasks_text is not None and tasks_text.strip():
        task_lines = [ln for ln in tasks_text.splitlines() if _TASK_RE.match(ln)]
        task_count: int | None = len(task_lines)
        parallel_task_count: int | None = sum(1 for ln in task_lines if "[P]" in ln)
        parallel_task_ratio: float | None = (
            float(parallel_task_count) / float(task_count) if task_count > 0 else 0.0
        )
        ux_task_count: int | None = sum(
            1
            for ln in task_lines
            if "[UX]" in ln or "frontend/" in ln or "web/" in ln or "ui/" in ln
        )
    else:
        task_count = None
        parallel_task_count = None
        parallel_task_ratio = None
        ux_task_count = None

    if has_triplet and tasks_text:
        file_source = tasks_text
    elif plan_text and plan_text.strip():
        file_source = _extract_section(plan_text, ("structure",)) or plan_text
    else:
        file_source = _extract_section(prd_text or "", ("structure",)) or (prd_text or "")
    file_touch_count = len(set(_FILE_PATH_RE.findall(file_source)))

    if has_triplet:
        spec_words = len(f"{spec_text or ''}\n{plan_text or ''}\n{tasks_text or ''}".split())
    else:
        spec_words = len((prd_text or spec_text or "").split())

    return {
        "source_type": source_type,
        "fr_count": fr_count,
        "nfr_count": nfr_count,
        "entity_count": entity_count,
        "operation_count": operation_count,
        "task_count": task_count,
        "parallel_task_count": parallel_task_count,
        "parallel_task_ratio": parallel_task_ratio,
        "ux_task_count": ux_task_count,
        "file_touch_count": file_touch_count,
        "spec_words": spec_words,
        "has_triplet": has_triplet,
    }


def extract_complexity_vector(target_path: str | Path) -> dict[str, Any]:
    path = Path(target_path)
    if not path.exists():
        raise FileNotFoundError(f"Target path does not exist: {path}")

    if path.is_dir():
        spec_file = path / "spec.md"
        plan_file = path / "plan.md"
        tasks_file = path / "tasks.md"
        spec_text = spec_file.read_text(encoding="utf-8") if spec_file.is_file() else None
        plan_text = plan_file.read_text(encoding="utf-8") if plan_file.is_file() else None
        tasks_text = tasks_file.read_text(encoding="utf-8") if tasks_file.is_file() else None

        non_empty = [t for t in (spec_text, plan_text, tasks_text) if t and t.strip()]
        if not non_empty or not any(_has_markdown_heading(t) for t in non_empty):
            raise ValueError(f"Spec directory has no valid markdown artifacts: {path}")
        return extract_complexity_from_texts(
            spec_text=spec_text, plan_text=plan_text, tasks_text=tasks_text
        )

    text = path.read_text(encoding="utf-8")
    if not text.strip() or not _has_markdown_heading(text):
        raise ValueError(f"Target file is empty or missing markdown headings: {path}")
    return extract_complexity_from_texts(prd_text=text)
