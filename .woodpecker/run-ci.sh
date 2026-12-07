#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$REPO_ROOT"

# Hydrate submodules inside wp-local's detached worktree without mutating :ro WP_LOCAL_GITDIR.
for sub in superpowers spec-kit; do
  if [ ! -e "vendor/$sub/.git" ] && [ -z "$(ls -A "vendor/$sub" 2>/dev/null || true)" ]; then
    sha="$(git ls-tree HEAD "vendor/$sub" | awk '{print $3}')"
    if [ -n "${WP_LOCAL_GITDIR:-}" ] && [ -d "${WP_LOCAL_GITDIR}/modules/vendor/$sub" ]; then
      git init -q "vendor/$sub"
      git -C "vendor/$sub" fetch --quiet "${WP_LOCAL_GITDIR}/modules/vendor/$sub" "$sha"
      git -C "vendor/$sub" checkout -q FETCH_HEAD
    else
      url="$(git config -f .gitmodules --get "submodule.vendor/$sub.url")"
      git init -q "vendor/$sub"
      git -C "vendor/$sub" fetch --quiet --depth=1 "$url" "$sha"
      git -C "vendor/$sub" checkout -q FETCH_HEAD
    fi
  fi
done

echo "==> bash syntax + shellcheck"
bash -n install.sh tests/smoke.sh tests/dogfood_e2e.sh .woodpecker/run-ci.sh
shellcheck install.sh tests/smoke.sh tests/dogfood_e2e.sh .woodpecker/run-ci.sh

echo "==> python syntax + script security tests"
python3 -m py_compile scripts/damascus-* evals/run_eval.py docs/_ext/damascus_sources.py tests/test_scripts_security.py
python3 -m unittest discover -s tests -p 'test_*.py' -v

echo "==> alias symlink + install.sh parity + frontmatter lint"
for l in skills/*; do
  [ -L "$l" ] || continue
  target="$(readlink "$l")"
  case "$target" in
    /*) echo "ERROR: $l is an absolute symlink" >&2; exit 1 ;;
  esac
  [ -f "$l/SKILL.md" ] || { echo "ERROR: $l does not resolve to a skill" >&2; exit 1; }
done

# shellcheck disable=SC1091
source ./install.sh
for s in "${STAGE_SKILLS[@]}"; do
  [ -f "skills/$s/SKILL.md" ] || { echo "ERROR: skills/$s/SKILL.md missing" >&2; exit 1; }
done
for pair in "${ALIASES[@]}"; do
  alias="${pair%%:*}" stage="${pair#*:}"
  [ -L "skills/$alias" ] || { echo "ERROR: skills/$alias is not a symlink" >&2; exit 1; }
  [ "$(readlink "skills/$alias")" = "$stage" ] || { echo "ERROR: skills/$alias should point at $stage" >&2; exit 1; }
done
for a in "${AGENTS[@]}"; do
  [ -f "agents/$a.md" ] || { echo "ERROR: agents/$a.md missing" >&2; exit 1; }
done
for s in "${SUPERPOWERS_KEEP[@]}"; do
  [ -f "vendor/superpowers/skills/$s/SKILL.md" ] || { echo "ERROR: KEEP skill $s missing upstream" >&2; exit 1; }
done

in_list() { local want=$1 x; shift; for x in "$@"; do [ "$x" = "$want" ] && return 0; done; return 1; }
for d in skills/*; do
  name="$(basename "$d")"
  in_list "$name" "${STAGE_SKILLS[@]}" "${ALIASES[@]%%:*}" \
    || { echo "ERROR: $d is not listed in install.sh" >&2; exit 1; }
done
for d in vendor/superpowers/skills/*; do
  name="$(basename "$d")"
  in_list "$name" "${SUPERPOWERS_KEEP[@]}" && continue
  grep -Eq "^\| \`$name\` \| DENY \|" README.md \
    || { echo "ERROR: upstream skill '$name' is neither KEEP in install.sh nor DENY in README.md" >&2; exit 1; }
done

for f in skills/*/SKILL.md agents/*.md; do
  head -1 "$f" | grep -qx -- '---' || { echo "ERROR: $f has no YAML frontmatter" >&2; exit 1; }
  awk '/^---$/{c++; next} c==1 && /^name:/{n=1} c==1 && /^description:/{d=1} END{exit !(n && d)}' "$f" \
    || { echo "ERROR: $f frontmatter is missing name or description" >&2; exit 1; }
done

echo "==> example artifact trail completeness"
ex=examples/cart-discounts
for f in .prd/001_cart-discount-codes.md \
         specs/001-cart-discount-codes/spec.md specs/001-cart-discount-codes/plan.md \
         specs/001-cart-discount-codes/tasks.md specs/001-cart-discount-codes/review.md \
         specs/001-cart-discount-codes/quench-log.md specs/001-cart-discount-codes/code-review.md \
         specs/001-cart-discount-codes/smithy-log.md; do
  [ -f "$ex/$f" ] || { echo "ERROR: $ex/$f missing" >&2; exit 1; }
done
spec="$ex/specs/001-cart-discount-codes"
grep -q 'A++' "$spec/review.md"      || { echo "ERROR: review.md never reaches A++" >&2; exit 1; }
grep -q 'A++' "$spec/code-review.md" || { echo "ERROR: code-review.md never reaches A++" >&2; exit 1; }
grep -q '^FINISH:\|FINISH:' "$spec/smithy-log.md" || { echo "ERROR: smithy-log.md has no FINISH entry" >&2; exit 1; }
grep -q '^- \[ \]' "$spec/tasks.md" && { echo "ERROR: tasks.md has unchecked tasks at pipeline end" >&2; exit 1; }

echo "==> smoke, dogfood, eval, corpus, and Sphinx docs"
bash tests/smoke.sh
bash tests/dogfood_e2e.sh
bash ./install.sh eval
python3 evals/run_eval.py --check-corpus

DOCS_OUT="$(mktemp -d)"
trap 'rm -rf "$DOCS_OUT" docs/_generated' EXIT
uv run --with-requirements docs/requirements.txt sphinx-build -W --keep-going -n -b html docs "$DOCS_OUT"
