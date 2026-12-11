#!/usr/bin/env bash
# End-to-end smoke test for install.sh, run against a throwaway consumer repo.
# Encodes the guarantees the README makes: idempotent install, ownership
# (never touches non-damascus files), stale-link pruning, --verify, --dry-run,
# and clean uninstall.
#
# Usage: tests/smoke.sh
#   SMOKE_BASH=/bin/bash tests/smoke.sh   # exercise a specific bash (e.g. macOS 3.2)
#
# Requires vendor submodules to be initialized in the damascus checkout.
set -euo pipefail

DAMASCUS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
SMOKE_BASH="${SMOKE_BASH:-bash}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

fail() { printf 'FAIL: %s\n' "$*" >&2; exit 1; }
damascus() { "$SMOKE_BASH" "$DAMASCUS/install.sh" "$@"; }

# --- relpath unit checks (install.sh sourced: defines functions, runs nothing) ---
# shellcheck disable=SC2016 # $1..$3 expand inside the child shell, by design
rp() { "$SMOKE_BASH" -c '. "$1/install.sh"; relpath "$2" "$3"' _ "$DAMASCUS" "$@"; }
[ "$(rp /r/vendor/damascus/skills/forge /r/.claude/skills)" = "../../vendor/damascus/skills/forge" ] \
  || fail "relpath: wrong relative path"
[ "$(rp /r/x /r/x)" = "." ] || fail "relpath: same dir should be ."
# no common root (e.g. two drives under Git Bash) must return 1, not loop forever
if command -v timeout >/dev/null 2>&1; then
  rc=0
  # shellcheck disable=SC2016
  timeout 5 "$SMOKE_BASH" -c '. "$1/install.sh"; relpath "C:/a/b" "D:/x/y"' _ "$DAMASCUS" >/dev/null || rc=$?
  [ "$rc" -ne 124 ] || fail "relpath: looped on paths with no common root"
  [ "$rc" -ne 0 ] || fail "relpath: paths with no common root should return 1"
fi

cd "$TMP"
git init -q .

# plant consumer-owned content that install must never touch
mkdir -p .claude/skills
echo keep > .claude/skills/my-own-skill
ln -s /nonexistent-foreign-target .claude/skills/foreign-link

# --- install ---
damascus

for name in forge anvil temper quench hone smithy assay prd-authoring speckit-decomposition \
            adversarial-review-loop bdd-tdd-execution code-review-loop spdd-pipeline prd-cost-estimate; do
  [ -L ".claude/skills/$name" ] || fail "skills/$name not linked"
  [ -e ".claude/skills/$name" ] || fail "skills/$name is a broken link"
  [ -f ".claude/skills/$name/SKILL.md" ] || fail "skills/$name has no SKILL.md"
done
for agent in bdd-scenario-writer tdd-test-generator playwright-e2e-tester \
             fastapi-implementer labcoat temper-critic hone-critic review-judge; do
  [ -L ".claude/agents/$agent.md" ] || fail "agents/$agent.md not linked"
  [ -e ".claude/agents/$agent.md" ] || fail "agents/$agent.md is a broken link"
done
[ -L ".claude/skills/systematic-debugging" ] || fail "superpowers KEEP skills not linked"
for deny in brainstorming writing-plans executing-plans requesting-code-review \
            using-superpowers subagent-driven-development diagnosing-superpowers; do
  [ -e ".claude/skills/$deny" ] && fail "DENY-class superpowers skill was linked: $deny"
done

# every damascus-owned link is relative: a committed .claude/ must survive a fresh clone
for l in .claude/skills/* .claude/agents/*.md; do
  [ -L "$l" ] || continue
  [ "$l" != .claude/skills/foreign-link ] || continue # the planted foreign fixture is absolute by design
  case "$(readlink "$l")" in
    /*) fail "$l is an absolute symlink" ;;
  esac
done

# ownership guarantee
[ "$(cat .claude/skills/my-own-skill)" = keep ] || fail "consumer file modified"
[ -L .claude/skills/foreign-link ] || fail "foreign symlink removed"

# --- idempotent re-run ---
damascus
[ "$(cat .claude/skills/my-own-skill)" = keep ] || fail "re-run modified consumer file"

# --- verify passes on a healthy install ---
damascus --verify || fail "--verify failed on a healthy install"

# --- dry-run changes nothing ---
before="$(find .claude | sort)"
damascus --dry-run
damascus --uninstall --dry-run
after="$(find .claude | sort)"
[ "$before" = "$after" ] || fail "--dry-run mutated .claude"

# --- prune: a damascus-owned link with a retired name is swept on install ---
ln -s "$DAMASCUS/skills/forge" .claude/skills/retired-old-name
damascus
[ -L .claude/skills/retired-old-name ] && fail "stale damascus-owned link not pruned"

# --- verify detects breakage, install repairs it ---
rm .claude/skills/forge
damascus --verify >/dev/null 2>&1 && fail "--verify passed with a missing link"
damascus
damascus --verify || fail "--verify failed after repair"

# --- a non-damascus path in the way is skipped, reported, and fails the run ---
mkdir -p .claude/skills/hone-shadow && mv .claude/skills/hone .claude/skills/hone-shadow/ \
  && mkdir .claude/skills/hone && echo mine > .claude/skills/hone/SKILL.md
damascus >/dev/null 2>&1 && fail "install exited 0 despite a skipped link"
[ "$(cat .claude/skills/hone/SKILL.md)" = mine ] || fail "install touched a consumer-owned directory"
rm -r .claude/skills/hone && mv .claude/skills/hone-shadow/hone .claude/skills/ && rmdir .claude/skills/hone-shadow
damascus --verify || fail "--verify failed after restoring the shadowed link"

# --- --print-root and --all-harnesses (.agents/skills & .gemini/skills) ---
[ "$(damascus --print-root)" = "$DAMASCUS" ] || fail "--print-root returned wrong path"
damascus --all-harnesses
[ -L ".agents/skills/smithy" ] || fail "--all-harnesses did not link .agents/skills/smithy"
[ -L ".agents/agents/labcoat.md" ] || fail "--all-harnesses did not link .agents/agents/labcoat.md"
[ -L ".gemini/skills/smithy" ] || fail "--all-harnesses did not link .gemini/skills/smithy"
[ ! -L ".agents/skills/spdd-pipeline" ] || fail ".agents/skills should not link duplicate aliases"
[ ! -L ".gemini/skills/spdd-pipeline" ] || fail ".gemini/skills should not link duplicate aliases"
damascus --verify || fail "--verify failed after --all-harnesses"
# stale link inside .agents/skills is caught by --verify and swept by install
ln -s "$DAMASCUS/skills/forge" .agents/skills/retired-agent-skill
damascus --verify >/dev/null 2>&1 && fail "--verify missed stale link in .agents/skills"
damascus --all-harnesses
[ ! -L ".agents/skills/retired-agent-skill" ] || fail "stale link in .agents/skills not pruned"
damascus --verify || fail "--verify failed after pruning .agents/skills"

# --- live-check subcommand smoke (positive+negative passes; single-polarity fails) ---
damascus live-check --help >/dev/null || fail "live-check --help failed"
damascus live-check --repo "$TMP" \
  --id smoke-ok --cmd "python3 -c 'print(\"LIVE_OK\")'" --expect-exit 0 --expect-stdout-regex "LIVE_OK" \
  --neg-id smoke-bad --neg-cmd "python3 -c 'raise SystemExit(2)'" --neg-expect-exit 2 \
  --report-out ".damascus/smoke-live-qa.json" >/dev/null || fail "live-check positive+negative smoke failed"
[ -f "$TMP/.damascus/smoke-live-qa.json" ] || fail "live-check did not write --report-out"
if damascus live-check --repo "$TMP" --id smoke-only --cmd "python3 -c 'print(\"OK\")'" --expect-exit 0 >/dev/null 2>&1; then
  fail "live-check passed without mandatory negative probe"
fi

# --- uninstall removes everything owned, nothing else ---
damascus --uninstall
remaining="$(find .claude/skills -mindepth 1 -maxdepth 1 -exec basename {} \; | sort | xargs)"
[ "$remaining" = "foreign-link my-own-skill" ] || fail "unexpected leftovers in skills/: $remaining"
[ -z "$(find .claude/agents -mindepth 1 -print)" ] || fail "agents/ not emptied"
[ -z "$(find .agents/skills -mindepth 1 -print)" ] || fail ".agents/skills/ not emptied"
[ "$(cat .claude/skills/my-own-skill)" = keep ] || fail "uninstall touched consumer file"
[ -L .claude/skills/foreign-link ] || fail "uninstall removed foreign symlink"

# shellcheck disable=SC2016 # $BASH_VERSION must expand in the target bash, not this one
echo "smoke test: OK ($("$SMOKE_BASH" -c 'echo "bash $BASH_VERSION"') on $(uname -s))"
