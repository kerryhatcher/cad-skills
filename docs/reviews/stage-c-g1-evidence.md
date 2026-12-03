# Stage C Gate G1 trial evidence

This record gives the measured results of the Stage C Gate G1 trial on image `localhost/cad-skills-pcb:b6`.

## Trial environment and inputs

- Container image: `localhost/cad-skills-pcb:b6`
- Image ID (`GUI_IMAGE_IDS`): `b2731833711a1df0d955038c10582f1893d27743df5d9fcd52e107cb35892a5f`
- KiCad version: `10.0.5`
- Starting board: a copy of `skills/pcb-design/templates/rc-bare-board/kicad/board.kicad_pcb` with all footprints, tracks, vias, zones and non-zero nets removed
- Schematic parts: 14 parts
  - One derived symbol flattened with `sym_flatten.py`: `U1` (`74xx:74HC165`, footprint `Package_SO:SOIC-16_3.9x9.9mm_P1.27mm`)
  - One project-local footprint from `${KIPRJMOD}/Local.pretty`: `TP1` (`Local:TestPad_2mm`)
  - One repeated hierarchical sheet (`channel.kicad_sch`) with two instances: `R101`, `C101`, `R201`, `C201`
  - Eight standard root-sheet parts: `J1`, `R1`, `R2`, `R3`, `R4`, `C1`, `C2`, `MH1`

## Board hashes

| Stage | `kicad/board.kicad_pcb` SHA-256 |
|---|---|
| Before Run 1 (empty board) | `c5302b78956e7ef7ac152953c603bea0563d0f3ab87adcee172430ca082d124a` |
| After Run 1 (`update --adapter gui`) | `3887a355be3cbcea03958fd431d95b2d39033457e2e780bff5f9a4bf31c5387c` |
| Before Run 2 | `3887a355be3cbcea03958fd431d95b2d39033457e2e780bff5f9a4bf31c5387c` |
| After Run 2 (`update --adapter gui`, no-op) | `3887a355be3cbcea03958fd431d95b2d39033457e2e780bff5f9a4bf31c5387c` |

The second GUI update changed zero bytes of the board.

## Update results

Run 1 command: `pcb.py update --project DIR --adapter gui --expect expect/populate.json` (exit 0).

```json
{
  "binding_sha256": "a79fde7ee52166804f02cf222b557041d8c5b60fa3464625d29f62439034a78e",
  "exit_code": 0,
  "findings": [],
  "identity": "equal",
  "operation": "update",
  "options": {
    "delete": "off",
    "relink": "off",
    "replace": "off"
  },
  "record": "pcb-design/result",
  "state": "ready",
  "status": "pass",
  "tool_exit": 0,
  "unwaived": [],
  "version": "1",
  "waived": []
}
```

Run 2 command: `pcb.py update --project DIR --adapter gui --expect expect/noop.json` (exit 0).

```json
{
  "binding_sha256": "b19776375deee972a49931137b9333bcc4bd778633f8a92e252d5bd2a0072dbd",
  "exit_code": 0,
  "findings": [],
  "identity": "equal",
  "operation": "update",
  "options": {
    "delete": "off",
    "relink": "off",
    "replace": "off"
  },
  "record": "pcb-design/result",
  "state": "ready",
  "status": "pass",
  "tool_exit": 0,
  "unwaived": [],
  "version": "1",
  "waived": []
}
```

## DRC and schematic parity report

Command: `pcb.py drc --project DIR` (exit 0).

- `drc.result.json`: `status: "pass"`, `exit_code: 0`, `tool_exit: 0`, `findings: []`, `waived: []`, `unwaived: []`, `binding_sha256: "6d6622710494d224109d55b9bf4369e1dc61ae769fc569bc7dc6b11279ed1cc8"`
- Raw `kicad-cli pcb drc` sections: `schematic_parity: []`, `violations: []`, `unconnected_items: []`

## Populated footprints and paths

| Reference | Schematic path | Footprint library identifier |
|---|---|---|
| `C1` | `/40000000-0000-4000-8000-000000000008` | `Capacitor_SMD:C_0603_1608Metric` |
| `C2` | `/40000000-0000-4000-8000-000000000009` | `Capacitor_SMD:C_0603_1608Metric` |
| `C101` | `/10000000-0000-4000-8000-000000000001/30000000-0000-4000-8000-000000000002` | `Capacitor_SMD:C_0603_1608Metric` |
| `C201` | `/10000000-0000-4000-8000-000000000002/30000000-0000-4000-8000-000000000002` | `Capacitor_SMD:C_0603_1608Metric` |
| `J1` | `/40000000-0000-4000-8000-000000000003` | `Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical` |
| `MH1` | `/40000000-0000-4000-8000-000000000010` | `MountingHole:MountingHole_3.2mm_M3` |
| `R1` | `/40000000-0000-4000-8000-000000000004` | `Resistor_SMD:R_0603_1608Metric` |
| `R2` | `/40000000-0000-4000-8000-000000000005` | `Resistor_SMD:R_0603_1608Metric` |
| `R3` | `/40000000-0000-4000-8000-000000000006` | `Resistor_SMD:R_0603_1608Metric` |
| `R4` | `/40000000-0000-4000-8000-000000000007` | `Resistor_SMD:R_0603_1608Metric` |
| `R101` | `/10000000-0000-4000-8000-000000000001/30000000-0000-4000-8000-000000000001` | `Resistor_SMD:R_0603_1608Metric` |
| `R201` | `/10000000-0000-4000-8000-000000000002/30000000-0000-4000-8000-000000000001` | `Resistor_SMD:R_0603_1608Metric` |
| `TP1` | `/40000000-0000-4000-8000-000000000002` | `Local:TestPad_2mm` |
| `U1` | `/40000000-0000-4000-8000-000000000001` | `Package_SO:SOIC-16_3.9x9.9mm_P1.27mm` |
