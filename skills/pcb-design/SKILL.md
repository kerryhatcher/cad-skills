---
name: pcb-design
description: Edit a KiCad 10 board project with native schematic edits, check it with ERC, DRC, simulation and export checks, and prepare a neutral manufacturing export. Use for RC and small bare-board designs. Not for SKiDL circuits.
metadata:
  version: "1.4.0"
---

# pcb-design

This skill guides an agent through a KiCad board design. The agent designs and edits the circuit.
The script `scripts/pcb.py` checks the project and runs the tools. The script never designs a circuit.

## Scope

| Route | Status |
|---|---|
| Native schematic (`${PROJECT}/kicad/board.kicad_sch`) with six measured edit kinds: value, add part, remove part, footprint, reorder, no edit | Supported. See `references/native-edit.md`. |
| New board from an empty schematic | Supported in the measured limits (two layers, 14-part trial, KiCad 10.0.5, certified image IDs). See `references/new-board.md`. |
| SKiDL generated schematic | Refused. `source.skidl_unsupported`, exit 2. |
| Netlist import, IPC API, pcbnew updater | Not used. `pcbnew` writes only in `place` and `route`, each with a whole-board comparison. |
| GUI update adapter (`update --adapter gui`) | Supported only for the measured image IDs (KiCad 10.0.5, one measured dialog layout). The controller refuses another image ID. See `references/gui-update.md`. |
| Mechanical fit (`pcb.py mechanical`) for the test fixture `mech-fit-a` | Supported for the fixture only. It uses proxy components. See `references/mechanical-fit.md`. |

Open limits: one measured fixture, one machine, KiCad 10.0.5 only, no supplier qualification, no zone refill inside a GUI update.

For automated electrical tests, schematic-driven simulation, visual diffs, and design reviews, use the `pcb-test-review` skill.

## Procedure

1. Read `references/design-workflow.md`. It lists the decisions and the check that closes each one.
2. If the project has KiCad files and no records, run `uv run scripts/pcb.py init --project PROJECT --supplier-profile FILE`.
3. Run `uv run scripts/pcb.py env --project PROJECT`. Stop if the report does not show the lock image.
4. Edit the schematic as described in `references/native-edit.md`. Write the expected-difference file before the edit.
5. Run `uv run scripts/pcb.py erc --project PROJECT`. Repair each unwaived violation.
6. Update the board from the schematic with `uv run scripts/pcb.py update --project PROJECT --adapter gui --expect FILE`. `FILE` is the identity expectation that you wrote before the edit (see `references/gui-update.md`). Use the manual route for any other board edit, and follow `references/placement-routing.md`.
7. Run `uv run scripts/pcb.py drc --project PROJECT` (add `--refill-zones` to refill the zones and save the board).
8. Run `uv run scripts/pcb.py sim --project PROJECT` when `${PROJECT}/simulations/` exists. For simulation from the current schematic and additional test suites, use the `pcb-test-review` skill.
9. After a board change that the wrapper made, run `uv run scripts/pcb.py interface --project PROJECT --apply --expect EXPECT`. `EXPECT` is the expectation of that operation: `${PROJECT}/out/reports/update.expect.json` (GUI update), `${PROJECT}/out/reports/settings.expect.json` (settings) or `${PROJECT}/out/reports/refill.expect.json` (refill). Otherwise record a review with `interface --record-review`.
10. Run `uv run scripts/pcb.py export --project PROJECT` after clean ERC and DRC results.
11. Run `uv run scripts/pcb.py check --project PROJECT --for ready`. Report the exit code and the state. Run `check --for export` after an export to compare the published files with their bound hashes. A refused run keeps its logs under `${PROJECT}/out/history/failures/`. A residual staging directory is a finding (`staging.residual`, exit 1).

Run every command from the skill directory, or give the absolute path to `scripts/pcb.py`.

## Mechanical fit

Use this route to examine the mechanical fit of the test fixture `mech-fit-a`. Read `references/mechanical-fit.md` first.

The fixture uses proxy components. `check` validates only the fixture contract. `fit` examines the proxy envelope. Neither command proves detailed component fit or supplier approval.

Run these commands from the skill directory. `DIR` is the fixture directory:

```bash
uv run templates/mech-fit-a/make_fixture.py --out DIR
uv run scripts/pcb.py mechanical check DIR
uv run scripts/pcb.py mechanical readiness DIR
uv run scripts/pcb.py mechanical export DIR [--image REF] [--with-models] [--models-image REF]
uv run scripts/pcb.py mechanical fit DIR
uv run scripts/pcb.py mechanical release DIR
```

`make_fixture.py` generates the fixture in `DIR`. Run the other commands on that fixture.

The `--image` option is optional. It applies to `export` only. Run `release` only after `fit` reports a complete pass. The exit codes are listed in `references/mechanical-fit.md`.

## Rules for the agent

- Never edit a hash by hand, for example `board_sha256` in `${PROJECT}/mechanical/board-interface.json` or a waiver hash. A hand edit gives an `interface.review_stale` or `interface.geometry_stale` finding (exit 1). Run the command that owns the hash instead.
- Before you edit `${PROJECT}/kicad/board.kicad_pcb` by hand, run `uv run scripts/pcb.py update --project ${PROJECT} --adapter manual`. It preserves the prior board. It exits 2 by design. Then edit the board. Without the preserved board, the interface rebinding fails.

- Keep the symbol UUID and the `instances` path of each existing symbol. Never remove and re-add a part to change it.
- Change a footprint only through its `Footprint` property.
- Never move a symbol to another sheet. The identity is lost.
- A board change makes every ERC waiver stale. No operation renews a waiver. The user must renew the waivers.
- A GUI save by the user has no prior copy. The rebinding of the interface is then refused. Use the review record.
- Do not claim that a board is ready when `check --for ready` exits 1.
- Do not claim an identity-kept change when the identity comparison shows an unexpected difference.

## Records

The validators are separate:

- `scripts/validate.py --schemas contracts/schemas --project PROJECT` checks the registry records of the project: `board.yaml`, `variants.yaml`, `${PROJECT}/manufacturing/supplier.yaml`, `${PROJECT}/manufacturing/export.yaml`, `${PROJECT}/manufacturing/waivers.yaml`, `toolchain.lock.json` and `${PROJECT}/mechanical/board-interface.json`. It also checks the relations between them and the hashes of the board and the schematic. It does not check `${PROJECT}/mechanical/interface-review.json` or `${PROJECT}/components/*.yaml`.
- `pcb.py check` runs `validate.py` on each part record in `${PROJECT}/components/*.yaml`, one file at a time. Its readiness check reads `${PROJECT}/mechanical/interface-review.json` (a skill record outside the registry, see `references/design-workflow.md`).
- The schemas are in `contracts/schemas/`.

## Waivers

A waiver lists the exact KiCad item UUIDs of one finding. The set of UUIDs must equal the set of the finding. A label shows the item in the report only. A UUID that occurs two times in the project cannot be waived. A waiver for another board or revision is stale and fails the check.

## Exit codes

See `references/exit-codes.md`. The precedence is 3, then 2, then 1, then 0.

## Runtime

See `references/runtime.md`. The option `--runtime auto|container|native` selects the route. The default `auto` follows `toolchain.lock.json`, and nothing falls back silently. A conflicting explicit runtime exits 2. The native route runs the same tools without podman, and it checks each operation's own tools and the lock versions. The tests run the native route inside the runtime image only. `native` exits 2 on this host with `runtime.native_unavailable`, because KiCad and pcbnew are not installed outside the image. The lock names the image and its ID. A different ID fails the command.

## Files

- `scripts/pcb.py`: the commands.
- `scripts/mechanical.py`: the mechanical fit commands. It uses `scripts/mechanical_fit.py`, the geometry library. See `references/mechanical-fit.md`.
- `templates/mech-fit-a/`: the mechanical fixture and its generator `make_fixture.py`.
- `scripts/board_inventory.py`: the pcbnew worker that reads holes and placement in the container.
- `scripts/place_footprints.py`: the pcbnew worker that moves, rotates and flips existing footprints in the container.
- `scripts/route_board.py`: the container worker that exports Specctra DSN, runs Freerouting and imports SES through pcbnew.
- `scripts/sym_flatten.py`: flattens derived KiCad symbols with `extends` for `lib_symbols`.
- `scripts/validate.py`, `scripts/project_io.py`, `scripts/identity.py`, `scripts/sexp.py`: accepted helpers. They are copies and do not change.
- `contracts/`: the record schemas and the copy of their README.
- `runtime/`: the build recipe with pinned versions.
- `templates/rc-bare-board/`: a bare RC board project.
- `examples/rc-edit/`: one value edit with its before files, after files and expected difference.
