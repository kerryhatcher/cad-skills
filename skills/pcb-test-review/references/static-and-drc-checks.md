# Static schematic, DRC, netlist, and DFT checks

Run static checks on every commit and pull request before simulation or manufacturing export.

## Schematic ERC with kicad-cli

Run ERC in JSON format so automated scripts can parse each violation and sheet path.

```bash
kicad-cli sch erc \
  --format json \
  --severity-all \
  --exit-code-violations \
  --output out/erc.json \
  kicad/board.kicad_sch
```

Then summarize the JSON report with the skill helper:

```bash
uv run scripts/pcb_review.py erc-summary --report out/erc.json --json
```

Rules for ERC automation:

- Always pass `--exit-code-violations` in CI so errors stop the build.
- Treat warnings as failures unless an explicit, hashed waiver exists.
- Examine all GUI exclusions. An excluded error is still listed in the JSON output under `excluded: true`.

## PCB DRC and schematic parity

Run DRC with both `--schematic-parity` and `--refill-zones`.
Schematic parity compares the board netlist and footprints with the schematic so unrouted nets or out-of-sync changes cannot pass silently.

```bash
kicad-cli pcb drc \
  --format json \
  --schematic-parity \
  --refill-zones \
  --severity-all \
  --exit-code-violations \
  --output out/drc.json \
  kicad/board.kicad_pcb
```

Then summarize the JSON report:

```bash
uv run scripts/pcb_review.py drc-summary --report out/drc.json --json
```

`pcb_review.py drc-summary` exits 1 if any unwaived error, warning (without `--allow-warnings`), unconnected item, or schematic parity mismatch exists.

## Custom DRC rules (.kicad_dru)

Track `<project>.kicad_dru` in version control next to `<project>.kicad_pcb`.
`kicad-cli pcb drc` loads this file automatically.

Important syntax rules for generated or hand-edited `.kicad_dru` files:

- Start the file with `(version 1)`.
- Write explicit units on every dimension (for example `0.2mm` or `5mil`). KiCad can silently ignore a bare number.
- Give each rule a clear name and a `severity error` statement for mandatory constraints.

Example high-voltage clearance and silkscreen rule:

```lisp
(version 1)

(rule "HV_clearance"
  (constraint clearance (min 2.5mm))
  (condition "A.NetClass == 'HV' && B.NetClass != 'HV'")
  (severity error))

(rule "silk_to_pad_clearance"
  (constraint silk_clearance (min 0.15mm))
  (severity error))
```

## Netlist assertions

Export the schematic netlist in `kicadxml` format and compare critical pins and nets against a JSON expectations file.

```bash
kicad-cli sch export netlist \
  --format kicadxml \
  --output out/design.xml \
  kicad/board.kicad_sch

uv run scripts/pcb_review.py netlist-check \
  --netlist out/design.xml \
  --expect tests/netlist-expect.json
```

Example `${PROJECT}/tests/netlist-expect.json`:

```json
{
  "pin_nets": [
    {"ref": "J1", "pin": "1", "net": "/VIN"},
    {"ref": "J1", "pin": "2", "net": "/GND"}
  ],
  "required_nets": ["/VIN", "/GND", "/3V3"],
  "component_values": [
    {"ref": "R1", "value": "10k"}
  ],
  "forbidden_single_pin_nets": true
}
```

## IPC-D-356 and IPC-2581 netlist verification

Export an IPC-D-356 bare-board test netlist for electrical bed-of-nails or flying-probe verification at fabrication:

```bash
kicad-cli pcb export ipcd356 \
  --output out/board.d356 \
  kicad/board.kicad_pcb
```

Export an IPC-2581 XML package when you want one unified file for fabrication, stackup, netlist, and BOM inspection:

```bash
kicad-cli pcb export ipc2581 \
  --version C \
  --units mm \
  --output out/board.cvg \
  kicad/board.kicad_pcb
```

## Trace current capacity (IPC-2221 and IPC-2152)

IPC-2221 gives a conservative baseline for trace width from current, copper weight, and temperature rise.
IPC-2152 refines that baseline with board thickness, copper plane proximity, and enclosure airflow.

Run the conservative IPC-2221 baseline check with `pcb_review.py`:

```bash
uv run scripts/pcb_review.py trace-current \
  --current-a 2.0 \
  --copper-oz 1.0 \
  --temp-rise-c 10 \
  --width-mm 0.8
```

Add `--internal` for inner copper layers.
If the board uses high currents or tight thermal budgets, follow up with an IPC-2152 calculator or DC power-integrity analysis in Ki-PIDA.

## DFT test-point coverage and JTAG readiness

Automated DFT checks measure how many nets have accessible physical test pads and whether each pad is large enough for a probe.
Typical minimum test-pad diameters are 0.8 mm for flying-probe testers and 1.0 mm for bed-of-nails fixtures.

Run the automated test-point check on the board file:

```bash
uv run scripts/pcb_review.py dft-check \
  --board kicad/board.kicad_pcb \
  --min-pad-mm 0.8 \
  --nets /VIN /3V3 /GND /RESET
```

Omit `--nets` to measure coverage across all non-unconnected nets on the board.
For nets that cannot have physical test pads (such as fine-pitch BGA signals), make sure the ICs connect in a continuous IEEE 1149.1 JTAG boundary-scan chain with accessible `TCK`, `TMS`, `TDI`, `TDO`, and `GND` pads.
