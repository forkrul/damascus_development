#!/usr/bin/env bash
# Build the Simplified Chinese Damascus User Manual PDF via tex_docker (daemon-agnostic tar-pipe).
# Never uses bind mounts (-v), so it works against both local and remote Docker daemons.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
IMG="${IMG:-tex_docker:local}"
BUILD_DIR="$SCRIPT_DIR/build"
OUT_DIR="$SCRIPT_DIR/output"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_NAME="damascus-user-manual-v0.0.1-zh.pdf"

mkdir -p "$BUILD_DIR" "$OUT_DIR"

if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: docker not found on PATH" >&2
  exit 1
fi

echo "==> Starting ephemeral container from $IMG"
cid="$(docker run -d --entrypoint sleep \
  --label claudebox.namespace=damascus-manual \
  "$IMG" 600)"

cleanup() {
  docker rm -f "$cid" >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "==> Staging manual/zh sources into container ($cid) via tar-pipe"
tar -C "$SCRIPT_DIR" -c main.tex preamble.tex chapters assets \
  | docker exec -i "$cid" sh -c 'mkdir -p /work/build && tar -C /work -x'

echo "==> Compiling main.tex with LuaLaTeX (latexmk)"
compile_rc=0
docker exec -i "$cid" sh -c '
  cd /work &&
  HOME=/tmp latexmk -lualatex -interaction=nonstopmode -halt-on-error -file-line-error -outdir=build main.tex
' >"$BUILD_DIR/latexmk.stdout" 2>&1 || compile_rc=$?

# Always extract log for diagnosis even on failure (try docker cp first, fall back to tar-pipe when running outside docker cp allowlist).
extract_file() {
  local src="$1" dst="$2"
  local base dir
  base="$(basename "$src")"
  dir="$(dirname "$src")"
  if docker cp "$cid:$src" "$dst" >/dev/null 2>&1; then
    return 0
  fi
  docker exec -i "$cid" tar -C "$dir" -c "$base" | tar -C "$(dirname "$dst")" -x
  local extracted="$(dirname "$dst")/$base"
  if [[ "$extracted" != "$dst" && -f "$extracted" ]]; then
    mv -f "$extracted" "$dst"
  fi
}

extract_file /work/build/main.log "$BUILD_DIR/main.log" || true

if [[ "$compile_rc" -ne 0 ]]; then
  echo "ERROR: latexmk exited $compile_rc. Last 60 lines of output:" >&2
  tail -n 60 "$BUILD_DIR/latexmk.stdout" >&2
  if [[ -f "$BUILD_DIR/main.log" ]]; then
    echo "--- Key errors from main.log ---" >&2
    grep -nE '^!|Error:|Fatal|Undefined control sequence' "$BUILD_DIR/main.log" | head -n 30 >&2 || true
  fi
  exit "$compile_rc"
fi

echo "==> Copying PDF back from container"
if ! extract_file /work/build/main.pdf "$BUILD_DIR/main.pdf"; then
  echo "BLOCKED: compile succeeded in-container, but extraction failed (exit 3)." >&2
  exit 3
fi

# Get page count via pdfinfo in-container if available, else fallback to log shipout count.
pages="$(docker exec -i "$cid" sh -c 'command -v pdfinfo >/dev/null 2>&1 && pdfinfo /work/build/main.pdf | awk "/^Pages:/ {print \$2}" || true' | tr -d '\r\n')"

cp "$BUILD_DIR/main.pdf" "$OUT_DIR/$OUT_NAME"
cp "$BUILD_DIR/main.pdf" "$OUT_DIR/damascus-user-manual-v0.0.1-zh-${STAMP}.pdf"

# Build-health report from main.log
python3 - "$BUILD_DIR/main.log" "$OUT_DIR/$OUT_NAME" "${pages:-}" <<'PY'
import pathlib, re, sys

log_path = pathlib.Path(sys.argv[1])
pdf_path = pathlib.Path(sys.argv[2])
pages_arg = sys.argv[3].strip()
log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""

undef_refs = len(re.findall(r"LaTeX Warning: Reference .* undefined", log))
undef_cites = len(re.findall(r"Citation .* undefined", log))
undef_seq = len(re.findall(r"Undefined control sequence", log))
rerun_warn = len(re.findall(r"Rerun to get|Label\(s\) may have changed", log))
missing_char = re.findall(r"Missing character: There is no .*", log)
overfull_h = []
for m in re.finditer(r"Overfull \\hbox \(([0-9.]+)pt too wide\).*?line[s]? ([0-9-]+)", log):
    overfull_h.append((float(m.group(1)), m.group(2)))
overfull_v = len(re.findall(r"Overfull \\vbox", log))
shipouts = re.findall(r"Output written on .*? \(([0-9]+) page", log)
pages = pages_arg or (shipouts[-1] if shipouts else "?")
size_bytes = pdf_path.stat().st_size

def fmt_si(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f} MB"
    if n >= 1_000:
        return f"{n / 1_000:.1f} kB"
    return f"{n} B"

print("")
print("=== Build-Health Report (ZH) ===")
print(f"PDF:                   {pdf_path}")
print(f"Pages:                 {pages}")
print(f"Size (SI):             {fmt_si(size_bytes)} ({size_bytes} bytes)")
print(f"Undefined references:  {undef_refs}")
print(f"Undefined citations:   {undef_cites}")
print(f"Undefined ctrl seqs:   {undef_seq}")
print(f"Rerun warnings:        {rerun_warn}")
print(f"Missing characters:    {len(missing_char)}")
print(f"Overfull \\vbox:        {overfull_v}")
big_h = [x for x in overfull_h if x[0] > 6.0]
print(f"Overfull \\hbox:        {len(overfull_h)} total ({len(big_h)} > 6 pt)")
if big_h:
    for pt, ln in sorted(big_h, reverse=True)[:12]:
        print(f"   - {pt:.1f} pt too wide near line {ln}")
if missing_char:
    for mc in missing_char[:20]:
        print(f"   - {mc}")
PY
