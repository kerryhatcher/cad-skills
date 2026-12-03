# New board from an empty schematic

This procedure builds a new bare board from an empty KiCad project or from a copy of the template.

## Procedure

1. Copy `../templates/rc-bare-board`, or run `pcb.py init` on an empty KiCad project.
2. Select the supplier profile (see `design-workflow.md`).
3. Add the parts to `${PROJECT}/kicad/board.kicad_sch` with native edits (see `native-edit.md`).
4. For each derived symbol that uses `extends`, flatten it with `../scripts/sym_flatten.py` before you put it in `lib_symbols`.
5. Run `pcb.py erc`.
6. Export the netlist with `kicad-cli sch export netlist`. Compare it with the intended connections.
7. Write an identity expectation that lists each new footprint.
8. Run `pcb.py update --adapter gui --expect FILE`.
9. Write a YAML placement table with `ref`, `x`, `y`, `rotation` and `side`.
10. Run `pcb.py place --project DIR --table FILE`.
11. Route the board manually, or lock important nets and run `pcb.py route --project DIR` (see `placement-routing.md`).
12. Run `pcb.py drc --refill-zones`.
13. Update `${PROJECT}/mechanical/board-interface.json` with the current outline, holes, height limits and `board_sha256` of the saved board.
14. Run `pcb.py interface --project DIR --record-review --reviewer NAME` with `--examined` pointers.
    - For the first inspection (no prior review), give `--examined` for each top-level field of `board-interface.json`:

      ```text
      --examined /board_revision --examined /board_sha256 --examined /connector_frames \
      --examined /cutouts --examined /dimension_owners --examined /enclosure_clearance_mm \
      --examined /geometry_tolerance_mm --examined /height_limits --examined /holes \
      --examined /origin_mm --examined /outline --examined /schema_id \
      --examined /schema_version --examined /thickness_mm --examined /units
      ```

      Add `--examined /extensions` if the record has that field.
    - For a subsequent inspection, give `--examined` for each changed JSON pointer (for example `/board_sha256`).
15. Run `pcb.py export`, then run `pcb.py check --for ready`.

## Measured limits

- Copper layers: two layers (`F.Cu` and `B.Cu`).
- Trial count: 14 parts (one derived symbol `74xx:74HC165`, one project-local footprint and one repeated sheet with two instances).
- KiCad version: 10.0.5 only.
- Certified runtime images: `localhost/cad-skills-pcb:b7` (`GUI_IMAGE_IDS` digest `171251078c4d61f367af362b1f0b2845a4487d92ec39bc3816650d5a190c3b57`) and `localhost/cad-skills-pcb:b6` (`b2731833711a1df0d955038c10582f1893d27743df5d9fcd52e107cb35892a5f`).
- Parity check: zero `schematic_parity` findings after the GUI update and after `pcb.py place`. A second GUI update changes zero bytes.
