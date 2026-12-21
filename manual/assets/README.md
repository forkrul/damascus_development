# Cover Blueprint Provenance (`manual/assets/pipeline-map.png`)

The upstream graphic `docs/assets/pipeline-map.png` (`1600 × 900` px) is a pre-rendered raster asset with no checked-in HTML/SVG generator script in this repository (see `docs/assets/README.md`).

For *The Damascus User Manual*, we keep a patched copy at `manual/assets/pipeline-map.png` generated deterministically via `manual/scripts/patch_cover.tex` (LuaLaTeX + TikZ + Ghostscript at `72 DPI`, exact `1600 × 900` px) so `docs/assets/pipeline-map.png` outside `manual/` stays untouched:

1. **Hone node verification:** Confirmed directly at high resolution that the Hone pill already reads **`3 Diff Critics · Judge`** (no defect present).
2. **Left-sidebar reconciliation:** Replaced the numbered **`06 Ship`** row (`Finish & PR`) with a subtle dashed divider and an unnumbered **`Finish`** arrow pill (`Handoff & PR`), and updated the guarantee badge directly below from **`5 Stages`** (`Disk-resumable`) to **`5 Gated Stages`** (`+ Finish handoff`).

If the upstream `docs/assets/pipeline-map.png` is ever regenerated from its external HTML/SVG source, apply the same two sidebar changes upstream and re-copy it into `manual/assets/pipeline-map.png`.

To re-run the deterministic patch from `docs/assets/pipeline-map.png` via `tex_docker:local`:

```bash
cid=$(docker run -d --entrypoint sleep --label claudebox.namespace=damascus-manual tex_docker:local 120)
docker exec -i "$cid" sh -c 'mkdir -p /work'
docker cp docs/assets/pipeline-map.png "$cid":/work/pipeline-map-orig.png
docker cp manual/scripts/patch_cover.tex "$cid":/work/patch_cover.tex
docker exec -i "$cid" sh -c 'cd /work && HOME=/tmp lualatex -interaction=nonstopmode -halt-on-error patch_cover.tex && gs -q -dNOPAUSE -dBATCH -sDEVICE=png16m -r72 -g1600x900 -dPDFFitPage -sOutputFile=pipeline-map.png patch_cover.pdf'
docker cp "$cid":/work/pipeline-map.png manual/assets/pipeline-map.png
docker rm -f "$cid"
```
