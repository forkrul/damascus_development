#!/usr/bin/env python3
"""Language simplicity, ASD-STE100, readability, and Humanizer AI-pattern checker.

Parses LaTeX chapter files in manual/chapters/*.tex without external dependencies,
strips markup/code/diagrams/tables, and reports per-chapter metrics and flagged lines.
"""

from __future__ import annotations

import argparse
import math
import re
import statistics
import sys
from pathlib import Path

# Terms that are central Damascus/engineering vocabulary rather than prose complexity.
DOMAIN_TERMS = {
    "damascus", "spdd", "smithy", "forge", "anvil", "temper", "quench", "hone",
    "assay", "reasons", "spec", "specs", "plan", "tasks", "prd", "prds",
    "subagent", "subagents", "worktree", "worktrees", "submodule", "submodules",
    "symlink", "symlinks", "playbooks", "playwright", "fastapi", "pytest",
    "gherkin", "alembic", "sqlalchemy", "hypothesis", "proptest", "mutmut",
    "stryker", "mypy", "ruff", "bandit", "semgrep", "ollama", "vllm", "sglang",
    "codex", "opencode", "gemini", "claude", "github", "woodpecker", "gitleaks",
    "shellcheck", "sphinx", "latex", "lualatex", "tikz", "markdown", "json",
    "yaml", "toml", "cli", "api", "http", "rpc", "tcp", "url", "urls", "sha",
    "idempotency", "idempotent", "traceability", "conformance", "adjudicate",
    "adjudication", "nonvacuity", "vacuous", "vacuity", "falsifier", "falsifiers",
    "falsify", "falsifiable", "refute", "refutation", "adversarial", "sycophancy",
    "sycophantic", "unconfirmed", "autoresearch", "brownfield", "middleware",
    "concurrency", "concurrent", "transaction", "transactional", "migration",
    "migrations", "serializer", "parameterized", "parameterised", "loopback",
    "allowlist", "denylist", "frontmatter", "addenda", "addendum", "telemetry",
    "uncalibrated", "tokenizer", "overfitting", "deterministically", "deterministic",
    "preflight", "disjointness", "disjoint", "characterized", "characterization",
    "repository", "repositories", "refactoring", "refactored", "refactor",
    "checklist", "checkpoints", "checkpoint", "walkthrough", "troubleshooting",
    "configuration", "environment", "verification", "requirement", "requirements",
    "implementation", "implementer", "implementers", "integration", "integrations",
    "architecture", "architectural", "documentation", "specification", "specifications",
    "prerequisite", "prerequisites", "orchestrator", "orchestrates", "orchestration",
    "superpowers", "enumeration", "exception", "exceptions", "dependency",
    "dependencies", "reproducible", "reproducibility", "customization", "customizing",
    "invariant", "invariants", "safeguard", "safeguards", "placeholder", "timestamps",
    "timestamp", "untracked", "uncommitted", "untested", "unbound", "interleaving",
    "inconclusive", "regression", "regressions", "vulnerability", "vulnerabilities",
    "authentication", "authorization", "localisation", "localization", "monotonic",
    "microtemper", "roundtrip", "teardown", "checkout", "rollback", "endpoint",
    "endpoints", "database", "databases", "runtime", "runtimes", "lifecycle",
    "harness", "harnesses", "pipeline", "pipelines", "workflow", "workflows",
    "checklist", "appendix", "appendices", "reference", "glossary", "metadata",
    "subcommand", "subcommands", "executable", "executables", "directory",
    "directories", "filesystem", "permission", "permissions", "parameter",
    "parameters", "identifier", "identifiers", "threshold", "thresholds",
    "calibration", "calibrated", "verification", "hardening", "mutation",
    "mutants", "mutant", "coverage", "diagnostic", "diagnostics", "mechanism",
    "mechanized", "mechanical", "heuristics", "heuristic", "automatic",
    "automatically", "sequential", "sequentially", "parallel", "isolation",
    "isolated", "ephemeral", "sandboxed", "sandbox", "container", "containers",
}

# Common AI-writing cliché vocabulary (Humanizer v2.5.1).
BANNED_AI_WORDS = [
    "delve", "tapestry", "leverage", "leveraging", "leveraged", "seamless",
    "seamlessly", "robust", "crucial", "pivotal", "paramount", "foster",
    "fostering", "underscore", "underscores", "underscoring", "testament",
    "vibrant", "intricate", "intricacies", "meticulous", "meticulously",
    "comprehensive", "landscape", "streamline", "streamlining", "empower",
    "empowers", "empowering", "game-changer", "cutting-edge", "holistic",
    "synergy", "elevate", "nuanced", "realm", "beacon", "cornerstone",
    "moreover", "furthermore", "additionally", "ultimately", "utilize",
    "utilizes", "utilized", "utilizing", "showcase", "showcases", "showcasing",
    "boasts", "exemplifies", "breathtaking", "groundbreaking", "renowned",
    "unleash", "harnessing", "unlock", "effortless", "effortlessly",
    "indispensable", "invaluable", "multifaceted", "transformative",
]

FILLER_PATTERNS = [
    (r"\bit is worth noting\b", "filler opener"),
    (r"\bit['’]s important to note\b", "filler opener"),
    (r"\bit is important to note\b", "filler opener"),
    (r"\bin today['’]s\b", "filler opener"),
    (r"\bat the end of the day\b", "cliché filler"),
    (r"\bin order to\b", "use 'to'"),
    (r"\bdue to the fact that\b", "use 'because'"),
    (r"\bserves as a\b", "copula avoidance ('is a')"),
    (r"\bstands as a\b", "copula avoidance ('is a')"),
    (r"\bacts as a\b", "check if 'is a' works"),
    (r"\bin conclusion\b", "filler transition"),
    (r"\bneedless to say\b", "filler"),
    (r"\bhas the ability to\b", "use 'can'"),
    (r"\bmake no mistake\b", "AI rhetoric"),
    (r"\bwhen it comes to\b", "cliché transition"),
    (r"\bdeep dive\b", "blog cliché"),
    (r"\bnot only\b.{1,80}\bbut also\b", "negative parallelism cliché"),
    (r"\bnot just\b.{1,60}\bbut\b", "negative parallelism cliché"),
    (r"\bit['’]s not about\b.{1,60}\bit['’]s about\b", "negative parallelism cliché"),
    (r"\bi hope this helps\b", "chatbot artifact"),
    (r"\bas of my last\b", "cutoff disclaimer"),
    (r"\bstraightforward\b", "AI cliché adjective"),
]

# Common participial adjectives that look like passive voice but aren't.
PASSIVE_EXEMPT = {
    "locked", "frozen", "tagged", "pinned", "configured", "installed", "enabled",
    "disabled", "required", "optional", "owned", "scoped", "shared", "merged",
    "committed", "staged", "tracked", "untracked", "signed", "approved", "verified",
    "checked", "unchecked", "logged", "capped", "bounded", "isolated", "detached",
    "closed", "open", "unused", "expected", "unexpected", "known", "unknown",
    "expired", "redeemed", "discounted", "applied", "rejected", "confirmed",
    "unconfirmed", "waived", "skipped", "completed", "finished", "missing",
    "written", "hidden", "broken", "coupled", "unrelated", "involved", "done",
    "left", "based", "named", "called", "sized", "packed", "wired", "linked",
    "seeded", "generated", "cached", "stored", "saved", "loaded", "mounted",
    "grounded", "scoped", "blind", "clean", "fixed", "changed", "unchanged",
    "mixed", "paired", "ordered", "nested", "grouped", "focused", "tired",
    "worried", "concerned", "allowed", "disallowed", "banned", "permitted",
    "forbidden", "intended", "designed", "suited", "used", "accustomed",
    "dedicated", "allocated", "attached", "included", "excluded", "listed",
    "printed", "shown", "recorded", "marked", "flagged", "rated", "graded",
    "aligned", "balanced", "biased", "blocked", "cached", "carried", "cleared",
    "combined", "compiled", "composed", "compressed", "connected", "contained",
    "covered", "crushed", "cut", "damaged", "dated", "defined", "delayed",
    "deleted", "derived", "described", "detailed", "disabled", "discarded",
    "disjoint", "documented", "dropped", "duplicated", "edited", "embedded",
    "empty", "encoded", "encrypted", "enforced", "ensured", "escaped", "exposed",
    "failed", "filtered", "flattened", "flipped", "forced", "formatted", "framed",
    "gated", "guarded", "hardcoded", "hardened", "ignored", "imported", "indexed",
    "inherited", "initialized", "injected", "inspected", "inverted", "kept",
    "killed", "labeled", "labelled", "layered", "limited", "lined", "localized",
    "located", "lowered", "mapped", "masked", "matched", "measured", "modified",
    "moved", "narrowed", "normalized", "noted", "numbered", "omitted", "opened",
    "overridden", "packed", "padded", "parsed", "passed", "patched", "paused",
    "placed", "planned", "populated", "preserved", "prevented", "processed",
    "produced", "projected", "protected", "pruned", "published", "pulled",
    "pushed", "quoted", "raised", "reached", "read", "rebased", "rebuilt",
    "recomputed", "recreated", "reduced", "referenced", "refined", "refreshed",
    "refused", "registered", "released", "removed", "renamed", "repaired",
    "repeated", "replaced", "reported", "reproduced", "requested", "required",
    "resolved", "restored", "restricted", "reused", "reverted", "reviewed",
    "rewritten", "rotated", "rounded", "routed", "run", "scaled", "scanned",
    "scheduled", "scrubbed", "sealed", "searched", "seeded", "seen", "selected",
    "sent", "separated", "settled", "shipped", "shrunk", "silenced", "simplified",
    "sorted", "split", "stacked", "stale", "started", "stated", "static",
    "stopped", "stripped", "structured", "stubbed", "submitted", "superseded",
    "supported", "suppressed", "synced", "synchronized", "targeted", "tempered",
    "tested", "tightened", "timed", "toggled", "traced", "trained", "transformed",
    "translated", "trimmed", "trusted", "tuned", "turned", "typed", "updated",
    "upgraded", "uploaded", "validated", "valued", "vendored", "versioned",
    "viewed", "warned", "weakened", "wrapped",
}

ENV_DROP_LIST = [
    "tikzpicture", "lstlisting", "terminal", "promptbox", "verbatim",
    "tabular", "tabularx", "longtable", "equation", "align", "jobsplit",
]

NOUN_CLUSTER_WORDS = {
    "system", "power", "control", "panel", "module", "status", "indicator",
    "agent", "skill", "stage", "gate", "test", "lock", "file", "path", "tree",
    "spec", "plan", "task", "code", "diff", "review", "round", "log", "check",
    "probe", "runtime", "process", "group", "branch", "commit", "merge", "repo",
    "config", "hook", "guard", "board", "state", "machine", "model", "server",
    "client", "route", "router", "schema", "table", "index", "query", "session",
    "token", "budget", "limit", "error", "report", "audit", "rule", "policy",
    "security", "artifact", "bundle", "critic", "judge", "feature", "contract",
}


def strip_env(text: str, env: str) -> str:
    pattern = re.compile(rf"\\begin\{{{env}\*?\}}.*?\\end\{{{env}\*?\}}", re.DOTALL)
    return pattern.sub("\n\n", text)


def strip_latex_comments(text: str) -> str:
    lines = []
    for line in text.splitlines():
        # Preserve escaped percent \%
        cleaned = re.sub(r"(?<!\\)%.*$", "", line)
        lines.append(cleaned)
    return "\n".join(lines)


def count_syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    if w in DOMAIN_TERMS:
        return 2 if len(w) >= 6 else 1
    if len(w) <= 3:
        return 1
    # Remove silent trailing e
    w_mod = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w_mod = re.sub(r"^y", "", w_mod)
    groups = re.findall(r"[aeiouy]{1,2}", w_mod)
    return max(1, len(groups))


def clean_inline_latex(text: str) -> str:
    t = text
    # Remove label/ref/index/vspace/hspace/marginnote args where non-prose
    t = re.sub(r"\\(?:label|pageref|autoref|eqref|cite|includegraphics|input|include|vspace|hspace|geometry|newgeometry|restoregeometry|pagebreak|newpage|clearpage|cleardoublepage|FloatBarrier|thispagestyle|pagestyle)\*?(?:\[[^\]]*\])?\{[^}]*\}", " ", t)
    t = re.sub(r"\\ref\{[^}]*\}", "1", t)
    t = re.sub(r"\\hyperref\[[^\]]*\]\{([^}]*)\}", r"\1", t)
    t = re.sub(r"\\href\{[^}]*\}\{([^}]*)\}", r"\1", t)
    t = re.sub(r"\\url\{[^}]*\}", "URL", t)
    t = re.sub(r"\\mgnote\{[^}]*\}", " ", t)
    t = re.sub(r"\\(?:chapter|section|subsection|subsubsection|part|paragraph)\*?(?:\[[^\]]*\])?\{[^}]*\}", "\n\n", t)
    t = re.sub(r"\\caption(?:\[[^\]]*\])?\{[^}]*\}", "\n\n", t)
    t = re.sub(r"\$[^$]*\$", " X ", t)
    # Replace lstinline|...| with single token
    t = re.sub(r"\\lstinline[^a-zA-Z]?\|[^|]*\|", "CODE", t)
    t = re.sub(r"\\(?:code|path|file|cmd|texttt)\{([^}]*)\}", lambda m: " " + re.sub(r"[^A-Za-z0-9]+", "", m.group(1))[:10] or "cmd" + " ", t)
    # Unwrap formatting commands
    for _ in range(3):
        t = re.sub(r"\\(?:textbf|textit|emph|textsf|textsc|textrm|mbox|fbox|color|textcolor|stagebadge|tagchip)\*?(?:\[[^\]]*\])?(?:\{[^}]*\})?\{([^{}]*)\}", r"\1", t)
    t = re.sub(r"\\(?:textbf|textit|emph|textsf|textsc|textrm|mbox)\{([^{}]*)\}", r"\1", t)
    # Drop remaining environment tags
    t = re.sub(r"\\begin\{[^}]*\}(?:\[[^\]]*\])?(?:\{[^}]*\})?", "\n\n", t)
    t = re.sub(r"\\end\{[^}]*\}", "\n\n", t)
    # Convert LaTeX punctuation and escapes
    t = t.replace("---", " — ").replace("--", " - ")
    t = t.replace("~", " ").replace(r"\&", "and").replace(r"\%", "%").replace(r"\$", "$").replace(r"\_", "_").replace(r"\#", "#")
    t = t.replace(r"\textrightarrow", "to").replace(r"\rightarrow", "to").replace(r"\geq", ">=").replace(r"\leq", "<=")
    t = t.replace(r"\checkmark", "").replace(r"\times", "x").replace(r"\item", "\n\n")
    t = t.replace("``", '"').replace("''", '"')
    # Drop standalone commands
    t = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", " ", t)
    t = t.replace("{", " ").replace("}", " ")
    t = re.sub(r"[ \t]+", " ", t)
    return t


def split_sentences(paragraph: str) -> list[str]:
    p = paragraph.strip()
    if not p:
        return []
    # Protect common abbreviations
    p = re.sub(r"\b(e\.g|i\.e|vs|etc|Ch|Fig|Sec|No|v\d)\.", r"\1<DOT>", p)
    parts = re.split(r"(?<=[.!?])\s+", p)
    out = []
    for s in parts:
        s = s.replace("<DOT>", ".").strip()
        words = re.findall(r"[A-Za-z][A-Za-z0-9'-]*", s)
        if len(words) >= 3:
            out.append(s)
    return out


def extract_procedural_items(raw_tex: str) -> list[str]:
    items: list[str] = []
    for block in re.findall(r"\\begin\{enumerate\}(?:\[[^\]]*\])?(.*?)\\end\{enumerate\}", raw_tex, re.DOTALL):
        for chunk in re.split(r"\\item\b", block)[1:]:
            cleaned = clean_inline_latex(chunk).strip()
            cleaned = re.sub(r"\s+", " ", cleaned)
            if cleaned:
                items.append(cleaned)
    return items


def analyze_file(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8")
    raw_no_comments = strip_latex_comments(raw)
    # Strip non-prose environments
    stripped = raw_no_comments
    for env in ENV_DROP_LIST:
        stripped = strip_env(stripped, env)
    em_dash_count = len(re.findall(r"---|—", stripped))

    # Strip pocket-command raw CLI block from prose readability checks
    stripped = re.sub(r"\\(?:small|scriptsize|footnotesize)\\ttfamily.*?(?=\\end\{tcolorbox\})", " ", stripped, flags=re.DOTALL)
    stripped = re.sub(r"fontupper=\\(?:small|scriptsize|footnotesize)\\ttfamily[^\]]*\].*?(?=\\end\{tcolorbox\})", " ", stripped, flags=re.DOTALL)
    # Strip raw frontmatter titlepage layout macros
    proc_items = extract_procedural_items(stripped)

    # Strip enumerate blocks from descriptive prose so steps aren't double-counted as paragraphs
    desc_tex = re.sub(r"\\begin\{enumerate\}.*?\\end\{enumerate\}", "\n\n", stripped, flags=re.DOTALL)
    # Remove itemize markers cleanly
    prose = clean_inline_latex(desc_tex)
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", prose) if len(re.findall(r"[A-Za-z]+", p)) >= 5]

    all_sentences: list[str] = []
    long_sentences: list[tuple[int, str]] = []
    very_long_sentences: list[tuple[int, str]] = []
    long_paragraphs: list[tuple[int, str]] = []

    for p in paragraphs:
        sents = split_sentences(p)
        if len(sents) > 6:
            long_paragraphs.append((len(sents), p[:90]))
        for s in sents:
            wc = len(re.findall(r"[A-Za-z][A-Za-z0-9'-]*", s))
            all_sentences.append(s)
            if wc > 32:
                very_long_sentences.append((wc, s[:100]))
            elif wc > 25:
                long_sentences.append((wc, s[:100]))

    # Procedural checks
    proc_long: list[tuple[int, str]] = []
    for item in proc_items:
        wc = len(re.findall(r"[A-Za-z][A-Za-z0-9'-]*", item))
        if wc > 20:
            proc_long.append((wc, item[:100]))

    # Readability stats
    words: list[str] = []
    sent_lengths: list[int] = []
    for s in all_sentences:
        w = re.findall(r"[A-Za-z][A-Za-z0-9'-]*", s)
        words.extend(w)
        sent_lengths.append(len(w))

    word_count = max(1, len(words))
    sent_count = max(1, len(all_sentences))
    syllables = sum(count_syllables(w) for w in words)
    complex_words = sum(1 for w in words if count_syllables(w) >= 3 and w.lower() not in DOMAIN_TERMS)

    avg_sent_len = word_count / sent_count
    sent_std = statistics.pstdev(sent_lengths) if len(sent_lengths) > 1 else 0.0
    fkgl = 0.39 * avg_sent_len + 11.8 * (syllables / word_count) - 15.59
    fre = 206.835 - 1.015 * avg_sent_len - 84.6 * (syllables / word_count)
    fog = 0.4 * (avg_sent_len + 100.0 * (complex_words / word_count))

    # Humanizer checks (prose + procedural combined)
    combined_prose = " ".join(all_sentences) + " " + " ".join(proc_items)
    combined_lower = combined_prose.lower()
    ai_hits: list[str] = []
    for term in BANNED_AI_WORDS:
        for m in re.finditer(rf"\b{re.escape(term)}\b", combined_lower):
            if term == "unlock" and "test-lock" in combined_lower[max(0, m.start()-20):m.start()+5]:
                continue
            ai_hits.append(f"{term}")

    filler_hits: list[str] = []
    for pat, label in FILLER_PATTERNS:
        m = re.search(pat, combined_lower)
        if m:
            filler_hits.append(f"{label}: '{m.group(0)[:50]}'")

    # Passive voice check
    passive_hits: list[str] = []
    for m in re.finditer(r"\b(?:is|are|was|were|be|been|being)\s+([a-z]+(?:ed|en))\b", combined_lower):
        part = m.group(1)
        if part not in PASSIVE_EXEMPT:
            passive_hits.append(m.group(0))

    # Noun cluster check (4+ consecutive core technical nouns)
    cluster_hits: list[str] = []
    for s in all_sentences:
        toks = re.findall(r"[a-z]+", s.lower())
        run: list[str] = []
        for tok in toks:
            if tok in NOUN_CLUSTER_WORDS:
                run.append(tok)
            else:
                if len(run) >= 4:
                    cluster_hits.append(" ".join(run))
                run = []
        if len(run) >= 4:
            cluster_hits.append(" ".join(run))

    em_dash_per_1k = (em_dash_count / word_count) * 1000.0

    hard_fails = []
    if len(words) >= 80:
        if fkgl > 11.5:
            hard_fails.append(f"FKGL {fkgl:.1f} > 11.5")
        if fre < 50.0:
            hard_fails.append(f"FRE {fre:.1f} < 50.0")
        if fog > 12.5:
            hard_fails.append(f"FOG {fog:.1f} > 12.5")
    if ai_hits:
        hard_fails.append(f"AI-cliché words: {', '.join(ai_hits)}")
    if filler_hits:
        hard_fails.append(f"Filler/AI patterns: {', '.join(filler_hits)}")
    if len(very_long_sentences) > 0:
        hard_fails.append(f"{len(very_long_sentences)} sentence(s) > 32 words")
    if len(proc_long) > 0:
        hard_fails.append(f"{len(proc_long)} procedural step(s) > 20 words")
    if len(long_paragraphs) > 0:
        hard_fails.append(f"{len(long_paragraphs)} paragraph(s) > 6 sentences")

    return {
        "file": path.name,
        "words": len(words),
        "sentences": len(all_sentences),
        "avg_len": avg_sent_len,
        "burstiness": sent_std,
        "fkgl": fkgl,
        "fre": fre,
        "fog": fog,
        "em_per_1k": em_dash_per_1k,
        "ai_hits": ai_hits,
        "filler_hits": filler_hits,
        "passive_hits": passive_hits,
        "cluster_hits": cluster_hits,
        "long_sentences": long_sentences,
        "very_long_sentences": very_long_sentences,
        "proc_long": proc_long,
        "long_paragraphs": long_paragraphs,
        "hard_fails": hard_fails,
        "passed": len(hard_fails) == 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Check LaTeX chapters for simplicity, STE100, and AI tells.")
    parser.add_argument("files", nargs="+", type=Path, help="LaTeX chapter files to analyze")
    parser.add_argument("--report", type=Path, default=None, help="Optional path to save report")
    parser.add_argument("--verbose", action="store_true", help="Print all flagged excerpts")
    args = parser.parse_args()

    results = [analyze_file(p) for p in args.files if p.exists()]
    if not results:
        print("No files found.", file=sys.stderr)
        return 2

    lines = [
        "Language Simplicity, ASD-STE100 & Humanizer QA Report",
        "=" * 92,
        f"{'File':<32} {'Words':>5} {'AvgL':>5} {'StdL':>5} {'FKGL':>5} {'FRE':>5} {'FOG':>5} {'Em/1k':>5} {'Status':>8}",
        "-" * 92,
    ]
    total_words = sum(r["words"] for r in results)
    avg_fkgl = sum(r["fkgl"] * r["words"] for r in results) / max(1, total_words)
    avg_fre = sum(r["fre"] * r["words"] for r in results) / max(1, total_words)
    avg_fog = sum(r["fog"] * r["words"] for r in results) / max(1, total_words)

    any_fail = False
    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        if not r["passed"]:
            any_fail = True
        lines.append(
            f"{r['file']:<32} {r['words']:>5} {r['avg_len']:>5.1f} {r['burstiness']:>5.1f} "
            f"{r['fkgl']:>5.1f} {r['fre']:>5.1f} {r['fog']:>5.1f} {r['em_per_1k']:>5.1f} {status:>8}"
        )

    lines.append("-" * 92)
    lines.append(
        f"{'WEIGHTED TOTAL':<32} {total_words:>5} {'-':>5} {'-':>5} "
        f"{avg_fkgl:>5.1f} {avg_fre:>5.1f} {avg_fog:>5.1f} {'-':>5} {'PASS' if not any_fail else 'FAIL':>8}"
    )
    lines.append("")

    for r in results:
        if r["hard_fails"] or (args.verbose and (r["long_sentences"] or r["passive_hits"] or r["cluster_hits"])):
            lines.append(f"[{r['file']}]")
            for hf in r["hard_fails"]:
                lines.append(f"  FAIL: {hf}")
            for wc, ex in r["very_long_sentences"]:
                lines.append(f"  SENT>{32} ({wc}w): {ex}...")
            for wc, ex in r["proc_long"]:
                lines.append(f"  STEP>{20} ({wc}w): {ex}...")
            for sc, ex in r["long_paragraphs"]:
                lines.append(f"  PARA>6 ({sc}s): {ex}...")
            if args.verbose:
                for wc, ex in r["long_sentences"][:5]:
                    lines.append(f"  warn sent ({wc}w): {ex}...")
                if r["passive_hits"]:
                    lines.append(f"  warn passive ({len(r['passive_hits'])}): {', '.join(r['passive_hits'][:6])}")
                if r["cluster_hits"]:
                    lines.append(f"  warn clusters: {', '.join(r['cluster_hits'][:5])}")
            lines.append("")

    report_text = "\n".join(lines)
    print(report_text)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(report_text + "\n", encoding="utf-8")

    return 1 if any_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
