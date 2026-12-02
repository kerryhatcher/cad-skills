# Placement and routing

The agent places and routes the parts in KiCad. The CLI checks the result. The CLI does not place or route.

## Steps

1. Place each footprint at its measured position. Record the position in the expected-difference file when it is a planned change.
2. Route the copper with the traces and vias of the design. Keep through-board vias only.

   CAUTION: Do not fill zones with `pcbnew.ZONE_FILLER`. A board that `pcbnew` loads does not use the rules of the project. The fill can put copper too near to holes and to the board edge.

3. If the project has records, refill the zones with `pcb.py drc --refill-zones`. This command is the only supported zone refill. The command compares the two versions of the board. It saves the board only if all changes are in the zone-fill cache.
4. If the project has records, run `drc` with schematic parity. A parity finding is never waived by a KiCad UI exclusion alone.
5. If the project has records, record the interface with `interface --record-review` after the outline or the holes change.

### Project without records

1. Copy the board, the root schematic, all child sheets and the `.kicad_pro` file into one temporary directory. Keep their relative paths.
2. If a `.kicad_dru` file exists, copy it into the same directory.
3. Run the direct refill command on that copy. The command refills the zones, saves the board and does the schematic parity check:

   ```bash
   kicad-cli pcb drc --refill-zones --save-board --schematic-parity --exit-code-violations board.kicad_pcb
   ```

## Limits

- The refill of a board that KiCad saved after a text edit can change more than the zone fill. The tool refuses such a refill. The reviewer then examines the board.
- Mounting holes and the connector frame are part of the interface. A change to them needs a review record.
- A routing change stales the ERC waivers. The user must renew them.
