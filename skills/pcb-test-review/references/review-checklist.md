# PCB design review checklist

Automated ERC and DRC checks catch syntax and geometry rule violations.
They do not catch architectural mistakes, inverted footprints, or missing protection circuits.
Use this checklist during every schematic and layout review.

## Schematic review

- **Power budget and rails:** Compare total load current with regulator ratings and thermal limits. Confirm rail sequencing and enable pin logic.
- **Decoupling capacitors:** Make sure each IC power pin has local ceramic decoupling rated for DC bias derating and working voltage.
- **Pin-to-pad mapping:** Compare each custom or new symbol against the manufacturer datasheet pinout and footprint pad numbers.
- **Reset and boot straps:** Confirm pull-up or pull-down resistors on reset, enable, and MCU boot-mode pins.
- **Open-drain buses:** Confirm pull-up resistors on I2C (`SDA`, `SCL`) and open-drain interrupt or fault lines.
- **Voltage domain crossings:** Confirm level translation or tolerant inputs wherever signals cross between different supply rails.
- **ESD and reverse-polarity protection:** Confirm transient protection on external connectors and power inputs.
- **Power flags and unconnected pins:** Confirm that every intentionally unused pin has an explicit no-connect flag and that power inputs have driven sources.

## Layout review

- **Return paths and reference planes:** Make sure high-speed and clock traces route over a continuous reference plane without crossing plane splits.
- **Controlled impedance and differential pairs:** Confirm trace width, spacing, length matching, and stackup match the selected fabricator.
- **Current capacity and vias:** Confirm power traces pass IPC-2221/IPC-2152 width limits and use multiple stitching vias where high currents change layers.
- **Thermal reliefs and exposed pads:** Confirm thermal reliefs on standard pads tied to copper pours, and confirm thermal via arrays and solder-paste ratios on exposed power pads.
- **Decoupling placement:** Confirm ceramic decoupling capacitors sit close to IC power and ground pins with short, low-inductance via paths.
- **Component courtyards and mechanical clearance:** Confirm no courtyard overlaps and confirm clearance around connectors, mounting holes, and tall parts.
- **Silkscreen and polarity:** Confirm reference designators are legible, do not overlap exposed pads, and show clear pin-1 and diode/capacitor polarity marks after assembly.

## DFT and bring-up review

- **Test points:** Confirm accessible test pads on all power rails, ground, reset, clocks, and key debug signals.
- **Debug and programming headers:** Confirm standard JTAG, SWD, or UART headers with keyed orientation and ground pins.
- **Isolation jumpers:** Consider 0-ohm resistors or solder jumpers on power rails for bring-up current measurement and fault isolation.
- **Board markings:** Confirm board name, revision, date code, and variant mark appear on silkscreen or copper.

## Evidence and waivers

- Record the exact Git commit, schematic SHA-256, board SHA-256, variant, and KiCad version in the review report.
- Bind each ERC or DRC waiver to the exact item UUIDs and board revision.
- Re-examine every waiver after any schematic or board change. A stale waiver fails the review.
- Record the reviewer name. A self-review is not an independent review.
