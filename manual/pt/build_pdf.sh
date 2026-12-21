#!/usr/bin/env bash
# Compila o Manual do Usuário do Damascus (PT-BR) via forkrul/tex_docker (tar-pipe).
# Nunca usa bind mounts (-v), funcionando com daemons Docker locais e remotos.
# Não executa Ghostscript pdfwrite: o PDF 1.4 é emitido nativamente pelo LuaLaTeX
# para preservar os CMaps ToUnicode CFF intactos.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
IMG="${IMG:-tex_docker:local}"
BUILD_DIR="$SCRIPT_DIR/build"
OUT_DIR="$SCRIPT_DIR/output"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

mkdir -p "$BUILD_DIR" "$OUT_DIR"

if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: docker not found on PATH" >&2
  exit 1
fi

echo "==> Iniciando contêiner efêmero a partir de $IMG"
cid="$(docker run -d --entrypoint sleep \
  --label claudebox.namespace=damascus-manual \
  "$IMG" 600)"

cleanup() {
  docker rm -f "$cid" >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "==> Enviando fontes do manual para o contêiner ($cid) via tar-pipe"
tar -C "$SCRIPT_DIR" -c main.tex preamble.tex chapters assets \
  | docker exec -i "$cid" sh -c 'mkdir -p /work/build && tar -C /work -x'

echo "==> Compilando main.tex com LuaLaTeX (latexmk)"
compile_rc=0
docker exec -i "$cid" sh -c '
  cd /work &&
  HOME=/tmp latexmk -lualatex -interaction=nonstopmode -halt-on-error -file-line-error -outdir=build main.tex
' >"$BUILD_DIR/latexmk.stdout" 2>&1 || compile_rc=$?

# Sempre extrai o log para diagnóstico, mesmo em caso de falha.
docker cp "$cid":/work/build/main.log "$BUILD_DIR/main.log" >/dev/null 2>&1 || true

if [[ "$compile_rc" -ne 0 ]]; then
  echo "ERROR: latexmk exited $compile_rc. Last 60 lines of output:" >&2
  tail -n 60 "$BUILD_DIR/latexmk.stdout" >&2
  if [[ -f "$BUILD_DIR/main.log" ]]; then
    echo "--- Key errors from main.log ---" >&2
    grep -nE '^!|Error:|Fatal|Undefined control sequence' "$BUILD_DIR/main.log" | head -n 30 >&2 || true
  fi
  exit "$compile_rc"
fi

echo "==> Copiando PDF de volta do contêiner"
if ! docker cp "$cid":/work/build/main.pdf "$BUILD_DIR/main.pdf" 2>/dev/null; then
  if ! docker exec "$cid" cat /work/build/main.pdf >"$BUILD_DIR/main.pdf"; then
    echo "BLOCKED: compile succeeded in-container, but PDF extraction failed (exit 3)." >&2
    exit 3
  fi
fi

# Obtém contagem de páginas via pdfinfo no contêiner se disponível, ou usa contagem do log.
pages="$(docker exec -i "$cid" sh -c 'command -v pdfinfo >/dev/null 2>&1 && pdfinfo /work/build/main.pdf | awk "/^Pages:/ {print \$2}" || true' | tr -d '\r\n')"

cp "$BUILD_DIR/main.pdf" "$OUT_DIR/damascus-user-manual-v0.0.1-pt.pdf"
cp "$BUILD_DIR/main.pdf" "$OUT_DIR/damascus-user-manual-v0.0.1-pt-${STAMP}.pdf"

# Relatório de saúde da compilação a partir de main.log
python3 - "$BUILD_DIR/main.log" "$OUT_DIR/damascus-user-manual-v0.0.1-pt.pdf" "${pages:-}" <<'PY'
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

pdf_bytes = pdf_path.read_bytes()
header = pdf_bytes[:8].decode("ascii", errors="replace")
has_objstm = b"/ObjStm" in pdf_bytes

def fmt_si(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f} MB"
    if n >= 1_000:
        return f"{n / 1_000:.1f} kB"
    return f"{n} B"

print("")
print("=== Build-Health Report ===")
print(f"PDF:                   {pdf_path}")
print(f"Header:                {header}")
print(f"/ObjStm present:       {has_objstm}")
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
    for mc in missing_char[:8]:
        print(f"   - {mc}")
PY
