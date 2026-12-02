# Visual diffs, renders, and CI/CD pipelines

Text diffs on KiCad S-expression files are hard to read.
Automated visual renders and diff tools let reviewers inspect schematic and copper changes directly in pull requests.

## 3D renders with kicad-cli pcb render

KiCad 9 and KiCad 10 include a headless raytraced 3D renderer.
Render top, bottom, and isometric views on every pull request so reviewers can spot mechanical collisions, silkscreen errors, or missing 3D models.

```bash
kicad-cli pcb render --side top --width 1600 --height 1200 \
  --background opaque --quality high \
  --output out/render-top.png kicad/board.kicad_pcb

kicad-cli pcb render --side bottom --width 1600 --height 1200 \
  --background opaque --quality high \
  --output out/render-bottom.png kicad/board.kicad_pcb

kicad-cli pcb render --side top --rotate -45,0,35 --width 1600 --height 1200 \
  --background opaque --quality high \
  --output out/render-iso.png kicad/board.kicad_pcb
```

## 2D layer renders with gerbv and PCBDraw

Use `gerbv` in headless mode to render exported Gerber and Excellon drill layers to PNG for final manufacturing inspection:

```bash
gerbv --export=png --dpi=600 --output=out/top-composite.png \
  out/gerbers/board-F_Cu.gtl \
  out/gerbers/board-F_Mask.gts \
  out/gerbers/board-F_Silkscreen.gto \
  out/gerbers/board-Edge_Cuts.gm1
```

Use `PCBDraw` to render clean 2D SVG or PNG views of the board with component outlines for assembly and pull-request documentation.

## Revision visual diffs (kidiff, KiRI, and kicad-review)

Use one of these tools to compare two Git commits visually:

| Tool | Best use | Output |
|---|---|---|
| `kidiff` (`kicad-diff`) | Local or CI layer-by-layer visual comparison | Layered PNG/PDF diffs of schematic and PCB |
| `KiRI` (KiCad Revision Inspector) | Interactive Git commit browser for teams | Static HTML viewer with schematic and layout diffs |
| `kicad-review` (GitHub Action) | Automated pull-request review comments | Single PR comment with object diffs, renders, and ERC/DRC tallies |

Visual diffs catch issues that DRC rules do not flag, such as moved decoupling capacitors, shifted silkscreen labels, or accidental copper pour changes.

## Pipeline orchestration with KiBot

Use `KiBot` (`kibot.yaml`) to run preflight checks and export review artifacts in one repeatable command.
Pin the KiBot and KiCad container image digest in CI. Do not use `latest`.

Example `kibot.yaml` for automated test and review:

```yaml
kibot:
  version: 1

preflight:
  run_erc: true
  run_drc: true
  check_zone_fills: true

outputs:
  - name: schematic_pdf
    type: pdf_sch_print
    dir: review
  - name: pcb_layers_pdf
    type: pdf_pcb_print
    dir: review
    options:
      layers:
        - F.Cu
        - B.Cu
        - F.SilkS
        - B.SilkS
        - Edge.Cuts
  - name: interactive_bom
    type: ibom
    dir: review
```

## Recommended CI/CD workflow

Separate fast pull-request gates from full release-tag builds:

1. **On every push and pull request:**
   - Run `kicad-cli sch erc --format json --severity-all --exit-code-violations`.
   - Run `kicad-cli pcb drc --format json --schematic-parity --refill-zones --severity-all --exit-code-violations`.
   - Run `../scripts/pcb_review.py` (`erc-summary`, `drc-summary`, `netlist-check`, `dft-check`).
   - Run `ngspice` and `pytest` circuit tests.
   - Generate 3D renders and visual diffs and attach them to the pull request.
2. **On release tags (for example `v1.0.0`):**
   - Run all pull-request checks again on the tagged commit.
   - Export Gerber, Excellon drill, IPC-D-356, IPC-2581, STEP, and BOM artifacts.
   - Publish hashed reports and artifacts to the release.

Never commit generated Gerbers, drill files, or temporary KiCad cache files (`*.kicad_prl`, `fp-info-cache`, `*-backups`) to Git.
Enforce branch protection so a pull request cannot merge when ERC, DRC, schematic parity, or `pytest` fails.
