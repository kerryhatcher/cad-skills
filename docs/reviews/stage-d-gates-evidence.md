# Stage D gate and runtime certification evidence

This record gives the measured results for Gate G2, Gate G3 and the GUI update certification on image `localhost/cad-skills-pcb:b7`.

## Final local images

| Image tag | Image ID | Byte count |
|---|---|---|
| `localhost/cad-skills-pcb:b7` | `171251078c4d61f367af362b1f0b2845a4487d92ec39bc3816650d5a190c3b57` | `4,074,510,499` bytes (4.07 GB) |
| `localhost/cad-skills-pcb:b7-models` | `eb52cbf1d7c2587da47c76bae6eb04e1767408ee55a5da04f1253b4a7c7bfaaf` | `7,451,897,588` bytes (7.45 GB) |

- Freerouting archive: `freerouting-cli-2.6.0-linux-x64.tar.gz`, SHA-256 `dafccebde17577c6752e755eaba40504a6b37df03842b57be8b1bc9d17132445` (matches `freerouting-cli-2.6.0-checksums.txt`).
- Stock 3D model package in `b7-models`: `kicad-packages3d` `10.0.4~ubuntu25.10.1` (+3.38 GB compared to `b7`). The KiCad 10 PPA publishes `kicad-footprints`, `kicad-symbols`, `kicad-templates` and `kicad-packages3d` at `10.0.4~ubuntu25.10.1` alongside `kicad` `10.0.5-testing` (no `10.0.5` library package exists in the repository). Gate G3 measured compatibility with KiCad `10.0.5`.

## Gate G2 and 14-part new-board GUI trial on `localhost/cad-skills-pcb:b7`

This trial ran the complete Stage C 14-part board procedure on `localhost/cad-skills-pcb:b7` (`171251078c4d61f367af362b1f0b2845a4487d92ec39bc3816650d5a190c3b57`): one derived symbol `U1` (`74xx:74HC165`), one project-local footprint `TP1` (`Local:TestPad_2mm`), one repeated sheet (`channel.kicad_sch`, two instances `R101`/`C101` and `R201`/`C201`), eight standard root-sheet parts (`J1`, `R1` to `R4`, `C1`, `C2`, `MH1`), and ten wired nets across the root and repeated sheets.

### 14-part GUI update certification on `b7`

- Board SHA-256 before Run 1 (empty board): `c5302b78956e7ef7ac152953c603bea0563d0f3ab87adcee172430ca082d124a`
- Run 1 (`pcb.py update --adapter gui --expect expect/populate.json`): exit `0`, `status: pass`, `identity: equal`, `binding_sha256: c80d2b4dad02c8161602860b0b39c7a797970b8ab4e4b9ae525b2aa314f1b580`, 14 footprints populated.
- Board SHA-256 after Run 1: `77dfdf115e29e386b284c0e57952d8f4bbb60afbfb7a8c07fad6b9c76d952eec`
- DRC parity after Run 1: `schematic_parity: []`
- Run 2 (`pcb.py update --adapter gui --expect expect/noop.json`): exit `0`, `status: pass`, `identity: equal`, `binding_sha256: 69c01d14717ac0d53f7ea97d0f16756856a21c41a57f844cdef4fdd57539d2c2`.
- Board SHA-256 after Run 2: `77dfdf115e29e386b284c0e57952d8f4bbb60afbfb7a8c07fad6b9c76d952eec` (zero bytes changed).

### Gate G2 automatic routing on the 14-part Stage C board (`b7`)

- Placement (`pcb.py place`): placed all 14 footprints inside the 40 mm by 25 mm board outline. Board SHA-256: `3233d6bbd9982acd815e011d7f9669bcc274961345bff2f84e756e974a3f0c03`.
- Locked trace setup: pre-routed and locked three copper segments (`(locked yes)`) on `NET_A1` between `R1` pad 1 and `R2` pad 1, leaving `9` unconnected nets. Board SHA-256 before routing: `b2524f6ab2faaff881979752175545a2201e75ee710c6696e91c2b50d9197412`.
- Route command: `pcb.py route --project DIR --max-passes 20 --timeout 120` (container runtime, `--network none`, `--gui.enabled=false`, analytics disabled, `DISPLAY` unset).
- Measured route result (`route.result.json`): exit `0`, `status: pass`, `ses_bytes: 3334`, `unconnected: 0`, `findings: []`, `binding_sha256: 8f14837305c4a1b8652ac9e8352650b4603c98cf4f632ab5c6fc0146e24aa338`.
- Board SHA-256 after routing: `dbd8ad7b971d154c7d9264a4f71d0dd23d706106c74bffc49959c26567b7973a`. Locked segments and all 14 footprint positions are unchanged.
- Post-route `pcb.py drc --refill-zones`: exit `0`, `violations: []`, `unconnected_items: []`, `schematic_parity: []`.

### Additional RC template GUI edit certification on `b7`

- Pre-certification check before adding `b7` to `GUI_IMAGE_IDS`: `gui_preflight` returned `update.adapter_unavailable`.
- Trial edit: `R2` value `10k` to `20k` on a copy of `templates/rc-bare-board`.
- Board SHA-256 before Run 1: `befb05abe79c644fe266b49474b92936ddc1c6e7cfaf1411de67ebfdae17632f`
- Run 1 (`update --adapter gui`): exit `0`, `status: pass`, `state: ready`, `identity: equal`, `findings: []`, board SHA-256 `2191e8946a0ccf5935edb08395ca4399bde8e236d71f1a7b62c5f324c19d742a`.
- DRC parity (`pcb.py drc`): exit `0`, `schematic_parity: []`, `violations: []`.
- Run 2 (`update --adapter gui`, no-op): exit `0`, board SHA-256 `2191e8946a0ccf5935edb08395ca4399bde8e236d71f1a7b62c5f324c19d742a` (zero bytes changed).

## Gate G3: stock and project-local 3D models

- Fixture board: `R1` with stock model `${KICAD10_3DMODEL_DIR}/Resistor_SMD.3dshapes/R_0603_1608Metric.step` at `(115, 106)` and `R2` with project-local model `${KIPRJMOD}/models/local_box.step` (4 mm by 4 mm by 5 mm) at `(115, 118)`.
- Measured path resolution in `b7-models`:
  - Default `kicad-cli pcb export step --subst-models`, `-e KICAD10_3DMODEL_DIR=/usr/share/kicad/3dmodels`, and `-D KICAD10_3DMODEL_DIR=/usr/share/kicad/3dmodels` all resolved `${KICAD10_3DMODEL_DIR}` to `/usr/share/kicad/3dmodels`.
- Measured STEP solids in `b7-models` (CadQuery bounding boxes):
  - `R1` stock body: `x=[114.200, 115.800]`, `y=[-106.400, -105.600]`, `z=[1.595, 2.045]` (`1.600 x 0.800 x 0.450` mm).
  - `R2` project-local body: `x=[113.000, 117.000]`, `y=[-120.000, -116.000]`, `z=[1.595, 6.595]` (`4.000 x 4.000 x 5.000` mm).
  - PCB substrate: `x=[100.000, 140.000]`, `y=[-125.000, -100.000]`, `z=[0.000, 1.510]` (`40.000 x 25.000 x 1.510` mm).
- Mechanical fixture verification (`test_with_models_export_and_fit_on_b7_models`): `mechanical.py export --with-models --models-image localhost/cad-skills-pcb:b7-models` exported board-only `board.step` on `b7` and separate `assembly.step` on `b7-models` with both stock and project-local models (`assembly_status: complete`, exit `0`), and `mechanical.py fit` passed all `C01` to `C12` comparisons (exit `0`).
- Missing-model warning format measured in `kicad-cli` stdout (exit `0`):
  - `Could not add 3D model for R1.` followed by `File not found: ${KICAD10_3DMODEL_DIR}/Resistor_SMD.3dshapes/R_0603_1608Metric.step`.
