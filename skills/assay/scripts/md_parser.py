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
_ROUND_RE = re.compile(r"^##\s+Round\s+\d+\b")
_RATING_RE = re.compile(r"^-?\s*Rating:\s*([A-F][+]{0,2})(?=\s|$)", re.M)
_BLOCKING_RE = re.compile(r"^-?\s*Blocking:\s*(\d+)\b", re.M)
_QUENCH_TASK_HEADING_RE = re.compile(r"^##\s+(T\d+[A-Za-z]*)\b")
_QUENCH_TASK_BULLET_RE = re.compile(r"^\s*[-*]\s+`?(T\d+[A-Za-z]*)`?(?::|\s|$)")
_BACK_TO_RED_RE = re.compile(r"\bback[- ]to[- ]red\b", re.I)
_WAIVED_RE = re.compile(r"(?:\*\*WAIVED\*\*|\bWAIVED\s*:)", re.I)
_FREEZE_HEADING_RE = re.compile(r"^##\s+Freeze\s+exception\b", re.I)
_FREEZE_INLINE_RE = re.compile(r"\bfreeze[- ]exception\s*:", re.I)
_STALL_RE = re.compile(r"(?:^|[\s\-*])STALL:")
_BYPASS_RE = re.compile(r"(?:^|[\s\-*])BYPASS:")
_SCR_ID_RE = re.compile(r"\bSCR-\d+\b")


def normalize_spec_slug(raw: str) -> str:
    name = Path(raw.strip()).name
    if name.endswith(".md"):
        name = name[:-3]
    name = re.sub(r"^\d+[-_]+", "", name)
    return name.lower()


def _parse_round_log_md(text: str) -> tuple[int, int, int, str | None]:
    blocks: list[list[str]] = []
    in_fence = False
    current: list[str] | None = None
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            if current is not None:
                current.append(line)
            continue
        if not in_fence and _ROUND_RE.match(line):
            if current is not None:
                blocks.append(current)
            current = [line]
        elif current is not None:
            current.append(line)
    if current is not None:
        blocks.append(current)

    clean_rounds = 0
    rework_rounds = 0
    last_rating: str | None = None
    for blk in blocks:
        blk_text = "\n".join(blk)
        b_match = _BLOCKING_RE.search(blk_text)
        r_matches = _RATING_RE.findall(blk_text)
        r_val = r_matches[-1] if r_matches else None
        if r_val:
            last_rating = r_val
        b_val = int(b_match.group(1)) if b_match else None
        is_rework = (b_val is not None and b_val > 0) or (
            r_val is not None and r_val not in ("A+", "A++")
        )
        if is_rework:
            rework_rounds += 1
        else:
            clean_rounds += 1

    if last_rating is None:
        all_ratings = _RATING_RE.findall(text)
        if all_ratings:
            last_rating = all_ratings[-1]

    return len(blocks), clean_rounds, rework_rounds, last_rating


def parse_review_md(text: str) -> dict[str, Any]:
    rounds, clean, rework, rating = _parse_round_log_md(text)
    return {
        "temper_rounds": rounds,
        "temper_clean_rounds": clean,
        "temper_rework_rounds": rework,
        "temper_first_pass": (rework == 0) if rounds > 0 else None,
        "review_rating": rating,
    }


def parse_code_review_md(text: str) -> dict[str, Any]:
    rounds, clean, rework, rating = _parse_round_log_md(text)
    return {
        "hone_rounds": rounds,
        "hone_clean_rounds": clean,
        "hone_rework_rounds": rework,
        "hone_first_pass": (rework == 0) if rounds > 0 else None,
        "code_review_rating": rating,
    }


def parse_quench_log_md(text: str) -> dict[str, int]:
    in_fence = False
    section = ""
    heading_tasks: set[str] = set()
    bullet_tasks: set[str] = set()
    retries = 0
    waivers = 0
    freeze_exceptions = 0
    in_freeze_section = False

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        hm = _HEADING_RE.match(line)
        if hm and len(hm.group(1)) == 2:
            section = hm.group(2).strip().lower()
            in_freeze_section = bool(_FREEZE_HEADING_RE.match(line))
            if in_freeze_section:
                freeze_exceptions += 1
            tm = _QUENCH_TASK_HEADING_RE.match(line)
            if tm:
                heading_tasks.add(tm.group(1))
            continue

        bm = _QUENCH_TASK_BULLET_RE.match(line)
        if bm and not section.startswith("completion"):
            bullet_tasks.add(bm.group(1))

        if section.startswith("completion"):
            continue

        if _BACK_TO_RED_RE.search(line):
            retries += len(_BACK_TO_RED_RE.findall(line))
        if _WAIVED_RE.search(line):
            waivers += 1
        if not in_freeze_section and _FREEZE_INLINE_RE.search(line):
            freeze_exceptions += 1

    task_count = len(heading_tasks) if heading_tasks else len(bullet_tasks)
    return {
        "quench_task_count": task_count,
        "quench_retry_count": retries,
        "quench_waiver_count": waivers,
        "freeze_exception_count": freeze_exceptions,
    }


def parse_smithy_log_md(text: str) -> dict[str, Any]:
    in_fence = False
    stalls = 0
    bypasses = 0
    scr_ids: set[str] = set()
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if _STALL_RE.search(line):
            stalls += 1
        if _BYPASS_RE.search(line):
            bypasses += 1
        scr_ids.update(_SCR_ID_RE.findall(line))
    ordered_scr = sorted(scr_ids)
    return {
        "stall_count": stalls,
        "bypass_count": bypasses,
        "scr_ids": ordered_scr,
        "micro_temper_count": len(ordered_scr),
    }


def parse_spec_scr_ids(text: str) -> list[str]:
    in_fence = False
    scr_ids: set[str] = set()
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            scr_ids.update(_SCR_ID_RE.findall(line))
    return sorted(scr_ids)


def extract_trail_churn_from_texts(
    *,
    spec_text: str | None = None,
    review_text: str | None = None,
    code_review_text: str | None = None,
    quench_log_text: str | None = None,
    smithy_log_text: str | None = None,
) -> dict[str, Any]:
    rev = parse_review_md(review_text) if review_text is not None else None
    crev = parse_code_review_md(code_review_text) if code_review_text is not None else None
    qlog = parse_quench_log_md(quench_log_text) if quench_log_text is not None else None
    slog = parse_smithy_log_md(smithy_log_text) if smithy_log_text is not None else None

    spec_scr = parse_spec_scr_ids(spec_text) if spec_text is not None else []
    smithy_scr = slog["scr_ids"] if slog is not None else []
    if spec_text is not None or smithy_log_text is not None:
        micro_temper_count: int | None = len(set(spec_scr) | set(smithy_scr))
    else:
        micro_temper_count = None

    t_rounds = rev["temper_rounds"] if rev is not None else None
    t_rework = rev["temper_rework_rounds"] if rev is not None else None
    h_rounds = crev["hone_rounds"] if crev is not None else None
    h_rework = crev["hone_rework_rounds"] if crev is not None else None

    total_review_rounds = (t_rounds or 0) + (h_rounds or 0)
    rework_rounds = (t_rework or 0) + (h_rework or 0)
    first_pass_rounds = total_review_rounds - rework_rounds
    rework_round_share = (
        round(float(rework_rounds) / float(total_review_rounds), 4)
        if total_review_rounds > 0
        else None
    )

    return {
        "temper_rounds": t_rounds,
        "temper_clean_rounds": rev["temper_clean_rounds"] if rev is not None else None,
        "temper_rework_rounds": t_rework,
        "temper_first_pass": rev["temper_first_pass"] if rev is not None else None,
        "review_rating": rev["review_rating"] if rev is not None else None,
        "hone_rounds": h_rounds,
        "hone_clean_rounds": crev["hone_clean_rounds"] if crev is not None else None,
        "hone_rework_rounds": h_rework,
        "hone_first_pass": crev["hone_first_pass"] if crev is not None else None,
        "code_review_rating": crev["code_review_rating"] if crev is not None else None,
        "quench_task_count": qlog["quench_task_count"] if qlog is not None else None,
        "quench_retry_count": qlog["quench_retry_count"] if qlog is not None else None,
        "quench_waiver_count": qlog["quench_waiver_count"] if qlog is not None else None,
        "freeze_exception_count": qlog["freeze_exception_count"] if qlog is not None else None,
        "stall_count": slog["stall_count"] if slog is not None else None,
        "bypass_count": slog["bypass_count"] if slog is not None else None,
        "micro_temper_count": micro_temper_count,
        "total_review_rounds": total_review_rounds,
        "first_pass_rounds": first_pass_rounds,
        "rework_rounds": rework_rounds,
        "rework_round_share": rework_round_share,
    }


def extract_trail_churn(spec_dir: str | Path) -> dict[str, Any]:
    path = Path(spec_dir)
    if not path.is_dir():
        raise FileNotFoundError(f"Spec directory does not exist: {path}")

    def _read_opt(name: str) -> str | None:
        f = path / name
        return f.read_text(encoding="utf-8") if f.is_file() else None

    result = extract_trail_churn_from_texts(
        spec_text=_read_opt("spec.md"),
        review_text=_read_opt("review.md"),
        code_review_text=_read_opt("code-review.md"),
        quench_log_text=_read_opt("quench-log.md"),
        smithy_log_text=_read_opt("smithy-log.md"),
    )
    result["spec_dir"] = path.name
    return result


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
