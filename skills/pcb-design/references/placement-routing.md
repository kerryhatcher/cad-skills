# Placement and routing

The agent places and routes the parts in KiCad. The CLI checks the result. The CLI does not place or route.

## Steps

1. Place each footprint at its measured position. Record the position in the expected-difference file when it is a planned change.
2. Route the copper with the traces and vias of the design. Keep through-board vias only.

   CAUTION: Do not fill zones with `pcbnew.ZONE_FILLER`. A board that `pcbnew` loads does not use the rules of the project. The fill can put copper too near to holes and to the board edge.

3. Refill the zones with `pcb.py drc --refill-zones`. This command is the only supported zone refill. It saves the board after a whole-board comparison so that only the zone-fill cache changes.
4. For a project without records, copy the board, the root schematic, all child sheets, `.kicad_pro` and `.kicad_dru` together. Keep their relative paths.
5. Run the direct refill command on that copy:

   ```bash
   kicad-cli pcb drc --refill-zones --save-board --schematic-parity --exit-code-violations board.kicad_pcb
   ```

6. Run `drc` with schematic parity. A parity finding is never waived by a KiCad UI exclusion alone.
7. Record the interface with `interface --record-review` after the outline or the holes change.

## Limits

- The refill of a board that KiCad saved after a text edit can change more than the zone fill. The tool refuses such a refill. The reviewer then examines the board.
- Mounting holes and the connector frame are part of the interface. A change to them needs a review record.
- A routing change stales the ERC waivers. The user must renew them.
