# Placement and routing

The agent places and routes the parts in KiCad, or runs `pcb.py place` and `pcb.py route` with whole-board comparisons. The CLI checks the result.

## Steps

1. Place each footprint at its measured position. Record the position in the expected-difference file when it is a planned change.
2. Route the copper with the traces and vias of the design. Keep through-board vias only.

   CAUTION: Do not fill zones with `pcbnew.ZONE_FILLER`. A board that `pcbnew` loads does not use the rules of the project. The fill can put copper too near to holes and to the board edge.

3. If the project has records, refill the zones with `pcb.py drc --refill-zones`. This command is the only supported zone refill. The command compares the two versions of the board. It saves the board only if all changes are in the zone-fill cache.
4. If the project has records, run `drc` with schematic parity. A KiCad UI exclusion alone does not waive a parity finding.
5. If the project has records, record the interface with `interface --record-review` after the outline or the holes change.

### Project without records

1. Copy the board, the root schematic, all child sheets and the `.kicad_pro` file into one temporary directory. Keep their relative paths.
2. If a `.kicad_dru` file exists, copy it into the same directory.
3. Run the direct refill command on that copy. The command refills the zones, saves the board and does the schematic parity check:

   ```bash
   kicad-cli pcb drc --refill-zones --save-board --schematic-parity --exit-code-violations board.kicad_pcb
   ```

### Automatic routing (`pcb.py route`)

1. Route and lock power traces and important nets before you run the router.
2. Run `uv run scripts/pcb.py route --project DIR [--max-passes N] [--timeout SEC]`. This command runs only in the container runtime (`route.container_only`).
3. The command exports a Specctra DSN file and runs `freerouting-cli` with no network, no GUI and analytics disabled. It then imports the SES file with no display.
4. The controller compares the complete board before publication. It lets only unlocked traces and vias change. If a footprint, zone, net, board setup or locked trace changes, the controller refuses the result. If a locked trace changes, the controller keeps the input board.
5. A route that is not complete (`route.incomplete`) or a timeout (`route.timeout`) keeps the input board.
6. The command does not refill zones. Run `pcb.py drc --refill-zones` next. Then examine the routed board.

## Limits

- After automatic routing, run DRC with schematic parity. Then examine the board.
- Route and lock power traces and other important nets before you run `pcb.py route`.

- The refill of a board that KiCad saved after a text edit can change more than the zone fill. The tool refuses such a refill. The reviewer then examines the board.
- Mounting holes and the connector frame are part of the interface. A change to them needs a review record.
- A routing change stales the ERC waivers. The user must renew them.
