# Stage D gate and runtime certification evidence

This record gives the measured results for Gate G2, Gate G3 and the GUI update certification on image `localhost/cad-skills-pcb:b7`.

## Final local images

| Image tag | Image ID | Byte count |
|---|---|---|
| `localhost/cad-skills-pcb:b7` | `171251078c4d61f367af362b1f0b2845a4487d92ec39bc3816650d5a190c3b57` | `4,074,510,499` bytes (4.07 GB) |
| `localhost/cad-skills-pcb:b7-models` | `eb52cbf1d7c2587da47c76bae6eb04e1767408ee55a5da04f1253b4a7c7bfaaf` | `7,451,897,588` bytes (7.45 GB) |

- Freerouting archive: `freerouting-cli-2.6.0-linux-x64.tar.gz`, SHA-256 `dafccebde17577c6752e755eaba40504a6b37df03842b57be8b1bc9d17132445` (matches `freerouting-cli-2.6.0-checksums.txt`).
- Stock 3D model package in `b7-models`: `kicad-packages3d` `10.0.4~ubuntu25.10.1` (+3.38 GB compared to `b7`).

## Gate G2: automatic routing with Freerouting v2.6.0

- Starting board: copy of `skills/pcb-design/templates/rc-bare-board/kicad/board.kicad_pcb` with one segment locked (`(locked yes)`) and nine other tracks and vias removed.
- Pre-route DRC: `5` unconnected items.
- Router invocation: `freerouting-cli --gui.enabled=false --usage_and_diagnostic_data.disable_analytics=true -de /work/board.dsn -do /work/board.ses -mp 20 -mt 2` with `--network none` and `DISPLAY` unset.
- Measured results:
  - `ExportSpecctraDSN`: `True`
  - `freerouting-cli`: completed in `0.09` s, wrote `board.ses` (`2,098` bytes), `incomplete connections 0 -> 0`
  - `ImportSpecctraSES` with no display: `True`
  - Board SHA-256 before routing: `c86bd6142ec291361f21a40cb7d1a3cd553ec518de1c3aaa070a95b43abd4076`
  - Board SHA-256 after routing: `b535ad47c51ce3d50156ec0b1a34024cae2e695b7bc8496866ca2c0819ff2703`
  - Locked segment, footprints, nets, zones and board setup: unchanged.
  - Post-route `pcb.py drc --refill-zones`: exit `0`, `violations: []`, `unconnected_items: []`, `schematic_parity: []`.

## Gate G3: stock and project-local 3D models

- Fixture board: `R1` with stock model `${KICAD10_3DMODEL_DIR}/Resistor_SMD.3dshapes/R_0603_1608Metric.step` at `(115, 106)` and `R2` with project-local model `${KIPRJMOD}/models/local_box.step` (4 mm by 4 mm by 5 mm) at `(115, 118)`.
- Measured path resolution in `b7-models`:
  - Default `kicad-cli pcb export step --subst-models`, `-e KICAD10_3DMODEL_DIR=/usr/share/kicad/3dmodels`, and `-D KICAD10_3DMODEL_DIR=/usr/share/kicad/3dmodels` all resolved `${KICAD10_3DMODEL_DIR}` to `/usr/share/kicad/3dmodels`.
- Measured STEP solids in `b7-models` (CadQuery bounding boxes):
  - `R1` stock body: `x=[114.200, 115.800]`, `y=[-106.400, -105.600]`, `z=[1.595, 2.045]` (`1.600 x 0.800 x 0.450` mm).
  - `R2` project-local body: `x=[113.000, 117.000]`, `y=[-120.000, -116.000]`, `z=[1.595, 6.595]` (`4.000 x 4.000 x 5.000` mm).
  - PCB substrate: `x=[100.000, 140.000]`, `y=[-125.000, -100.000]`, `z=[0.000, 1.510]` (`40.000 x 25.000 x 1.510` mm).
- Missing-model warning format measured in `kicad-cli` stdout (exit `0`):
  - `Could not add 3D model for R1.` followed by `File not found: ${KICAD10_3DMODEL_DIR}/Resistor_SMD.3dshapes/R_0603_1608Metric.step`.

## GUI update certification on `localhost/cad-skills-pcb:b7`

- Image ID: `171251078c4d61f367af362b1f0b2845a4487d92ec39bc3816650d5a190c3b57`
- Pre-certification check: `gui_preflight` returned `update.adapter_unavailable`.
- Trial edit: `R2` value `10k` to `20k` on a copy of `templates/rc-bare-board`.
- Board SHA-256 before Run 1: `befb05abe79c644fe266b49474b92936ddc1c6e7cfaf1411de67ebfdae17632f`
- Run 1 (`update --adapter gui`): exit `0`, `status: pass`, `state: ready`, `identity: equal`, `findings: []`, board SHA-256 `2191e8946a0ccf5935edb08395ca4399bde8e236d71f1a7b62c5f324c19d742a`.
- DRC parity (`pcb.py drc`): exit `0`, `schematic_parity: []`, `violations: []`.
- Run 2 (`update --adapter gui`, no-op): exit `0`, board SHA-256 `2191e8946a0ccf5935edb08395ca4399bde8e236d71f1a7b62c5f324c19d742a` (zero bytes changed).
