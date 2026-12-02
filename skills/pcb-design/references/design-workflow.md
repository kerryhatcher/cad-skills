# Design workflow

Each decision names the record that stores its value and the check that closes it.

| # | Decision | Recorded in | Closed by |
|---|---|---|---|
| 1 | Requirements and board statement | `board.yaml` (`restrictions`, `electrical_limits`) | `check` (record validation) |
| 2 | Circuit topology and values | `${PROJECT}/kicad/board.kicad_sch` | `erc` (no unwaived violation) |
| 3 | Datasheet and pin-to-pad map | `${PROJECT}/components/part.yaml` (`pin_map`, `datasheet_url`) | `check` (part record validation) |
| 4 | Power budget | `board.yaml` `electrical_limits` and a hand calculation | Reviewer note in `${PROJECT}/docs/` |
| 5 | Simulated response | `${PROJECT}/simulations/*.cir` and `${PROJECT}/simulations/assertions.json` | `sim` (each assertion within tolerance). For tests from the current schematic, use the `pcb-test-review` skill. |
| 6 | Footprints and placement | `${PROJECT}/kicad/board.kicad_pcb` | `drc` (with schematic parity) |
| 7 | Routing and copper | `${PROJECT}/kicad/board.kicad_pcb` | `drc` (no unwaived violation) |
| 8 | Zone fill | `${PROJECT}/kicad/board.kicad_pcb` | `drc --refill-zones` (the command saves the board) |
| 9 | Decoupling and return path | `${PROJECT}/docs/layout-notes.md` | Reviewer note |
| 10 | Interface geometry | `${PROJECT}/mechanical/board-interface.json` | `interface --apply` or `interface --record-review` |
| 11 | Waivers | `${PROJECT}/manufacturing/waivers.yaml` | `erc` and `drc` (exact UUID match) |
| 12 | Supplier limits | `${PROJECT}/manufacturing/supplier.yaml` | `check` (record validation) |
| 13 | Export contract | `${PROJECT}/manufacturing/export.yaml` | `export` (seven checks) |
| 14 | Plot settings | Saved board (`pcbplotparams`) | `settings` |
| 15 | Toolchain | `toolchain.lock.json` | `env` (image ID equals the lock) |
| 16 | Release revision | `board.yaml` `release_revision` | `check` (waiver and interface revision match) |
| 17 | Ready state | `${PROJECT}/out/reports/*.result.json` | `check --for ready` |

Do the decisions in this order. Each change to the board stales the results that depend on it.

## Supplier profile

- The `pcb-fab-package` skill holds profiles for OSH Park, JLCPCB and PCBWay.
- A profile from that skill is an applicable `${PROJECT}/manufacturing/supplier.yaml`. Give its path to `pcb.py init --supplier-profile`.
- `evidence_sha256` is the hash of the supplier page. The retrieval and the source review belong to `pcb-fab-package` (`fetch_sources.py` and `fab.py review-source`).
- The JLCPCB and PCBWay profiles contain values only. Fabrication checks for these suppliers stop with exit 2.
- Do not calculate `evidence_sha256` from text that you wrote. If no captured page exists, keep `example-two-layer` and report that the supplier is not qualified.
- To apply the rules of the supplier in KiCad, copy the matching `.kicad_dru` file from the `supplier/rules/` folder of `pcb-fab-package` to `${PROJECT}/kicad/board.kicad_dru`. KiCad reads the rules file that has the same base name as `board.kicad_pro`. `closure_paths()` already includes `kicad/*.kicad_dru`.

## Read a dimension drawing

1. Put the downloaded file in a new, empty directory.
2. Record the part number, the source URL, the revision, the page, the units and the view direction (top or bottom).
3. Read the vector data first with `pdftotext`:

   ```bash
   pdftotext -bbox-layout -f PAGE -l PAGE FILE.pdf -
   ```

   If the page gives dimension text, use these values.
4. Render the page and crop the detail with `pdftoppm`:

   ```bash
   pdftoppm -r 600 -png -f PAGE -l PAGE -x X -y Y -W W -H H FILE.pdf OUT
   ```

   Read the crop with the image reader of the agent.
5. Write each dimension in a table with its source (vector or image). Write "unknown" for a dimension that you cannot read. Do not estimate.
6. Do the arithmetic checks. Compare the pitch total with the overall dimension. Compare the hole positions with the body outline.
7. After you make the footprint, export it with `kicad-cli fp export svg`. Compare the export with the crop. Examine the pattern for a mirror image.
8. Record the table in `${PROJECT}/components/` with the part record.

## A part that is not in the stock libraries

The skill does not ship a library of maker parts. A footprint that no person compared with the physical part is not qualified.

1. Make a project-local library: `${PROJECT}/kicad/NAME.kicad_sym` and `${PROJECT}/kicad/NAME.pretty/`.
2. Add `${KIPRJMOD}` entries for those paths to `${PROJECT}/kicad/sym-lib-table` and `${PROJECT}/kicad/fp-lib-table`. The input closure already includes these paths.
3. For XIAO modules, examine `Seeed-Studio/OPL_Kicad_Library` as a supplier source.
4. Record the source URL, the license, `lifecycle` (`active`, `nrnd`, `obsolete` or `unknown`) and `lifecycle_checked` in the part record in `${PROJECT}/components/`.
5. Run `pcb.py check`. A part with `lifecycle` set to `nrnd` or `obsolete` gives a warning finding. It does not stop readiness.
