# Electrical tests for a PCB

Select tests from the electrical requirements of the board.
For each test, record the input, the measurement point, and the applicable limits.
Identify the board revision and populated variant.
Record which requirements have test results.

| Test | Tools | Example |
|---|---|---|
| Connections and layout | KiCad CLI, `pcb_review.py`, and `pytest` | Connector pins, nets, and clearance rules |
| Circuit unit test | `ngspice` and `pytest` | Output voltage of an RC filter at a specified time |
| Electrical end-to-end test | `ngspice` and `pytest` | Power input to rail voltage, reset timing, and current |
| Power and signal integrity | Ki-PIDA or openEMS with `gerber2ems` | Voltage drop in copper or impedance of a differential pair |
| Firmware integration | Renode and Robot Framework | Sensor input to UART output |
| Assembled-board and HIL test | OpenHTF, PyVISA, `sigrok-cli`, and JTAG | Supply current, rail voltage, bus decode, and boundary scan |

## Connection tests with KiCad and pytest

1. Run `kicad-cli sch erc` and `kicad-cli pcb drc --schematic-parity` on the current project.
2. Export the schematic netlist as XML in the locked KiCad runtime.

   ```bash
   kicad-cli sch export netlist --format kicadxml --output out/design.xml kicad/board.kicad_sch
   ```

   If the test applies to a named variant, give that name with `--variant`.

3. Run `uv run scripts/pcb_review.py netlist-check --netlist out/design.xml --expect tests/netlist-expect.json` for declarative pin-to-net assertions.
4. For custom logic in `pytest`, read the `nets/net/node` elements with `xml.etree.ElementTree`.
   Compare each specified `(ref, pin)` pair with its expected net.
   Use `pytest.mark.parametrize` for connector pin assignments and power or ground connections.
   Get the expected assignments from the design requirements or the mating connector drawing.
5. Run the tests with `uv run --with pytest pytest tests/electrical` if the tests are in that directory.
   Keep the ERC and DRC reports with the test results.

[KiCad CLI manual](https://docs.kicad.org/10.0/en/cli/cli.html) · [pytest parameter examples](https://docs.pytest.org/en/stable/how-to/parametrize.html)

## Circuit tests from the schematic

1. In KiCad, select the applicable models in **Symbol Properties -> Simulation Model**.
   Compare the symbol pins with the model pins in **Pin Assignments**.
   Use **Exclude from simulation** for items such as mounting holes.
2. Put hierarchical labels on the nets that connect to the test circuit.
   Include a return connection.
   Export the sheet as a SPICE subcircuit each time you do the test.

   ```bash
   kicad-cli sch export netlist --format spicemodel --output out/rc-model.cir kicad/board.kicad_sch
   ```

   If the test applies to a named variant, give that name with `--variant`.

3. Read the subcircuit name and pin sequence from `.subckt` and its continuation lines.
   Connect the test circuit in that sequence.
   Connect the return to SPICE node `0`.
   Make sure that each device in the test has an applicable model.
4. Keep the source, load, and `.measure` commands in a test file.
   For a unit test, connect one circuit block.
   For an end-to-end test, connect the circuit blocks from input to output.
   Use transient analysis to measure power rail voltage, peak input current, or the time from power input to reset release.
5. Run `ngspice -b -o rc-step.log rc-step.cir` in the directory with the test and model files.
   Use `pytest` to compare each named measurement with the specified limits.
   Make the test fail on an export error, simulation error, or missing or invalid measurement.
   Use a new output directory for each test.
6. Select test conditions for the specified supply, load, temperature, and component tolerances.
   Use one test case for each corner condition (worst-case minimum and maximum).
   Record the schematic revision and the model and tool versions with the results.

[KiCad SPICE export and model setup](https://docs.kicad.org/10.0/en/eeschema/eeschema.html#spice-model-netlist-format) · [ngspice manual](https://ngspice.sourceforge.io/docs.html)

### RC test example

Apply this example to a simple RC low-pass filter (`R2 = 10 kOhm`, `C1 = 100 nF`).
Set unrelated symbols to **Exclude from simulation** in a temporary schematic copy.
Add hierarchical labels on `VIN`, `N_RC`, and `GND` at the RC circuit.
Export the resulting schematic with the `spicemodel` command above.

Write this test file as `rc-step.cir`.
The example uses the model name `board` and the pin sequence `GND N_RC VIN`.
Use the pin sequence from your exported `.subckt` line.

```spice
RC unit test
.include rc-model.cir
VSTEP vin 0 PULSE(0 3.3 0 1n 1n 1 2)
XRC 0 out vin board
.tran 1u 5m
.measure tran v_at_1ms FIND v(out) AT=1m
.end
```

For this example, the nominal output is 2.086 V at 1 ms.
Use 2.05 V to 2.12 V as the pass limits.
Change `R2` to 22 kOhm in the schematic copy, export a new model, and run the test again.
The result decreases to approximately 1.205 V.
This change confirms that the simulation reads the current schematic value.

## Power integrity with Ki-PIDA

1. Enable the KiCad IPC API.
   Install the plugin for the KiCad version you use.
   Open the board with current copper zones.
2. Select a power net in the plugin.
   Set the source pad and its voltage.
   Set the load pads and the current for each load.
   Use the stackup and copper thickness for the board.
3. Run the DC analysis.
   Compare the voltage at each load with its minimum voltage.
   Examine the current density at narrow copper sections and vias.
   Do the analysis again for maximum load.

[Ki-PIDA installation and DC tutorial](https://github.com/kbralten/KiPIDA)

## Signal integrity with openEMS and gerber2ems

1. Select a trace or differential pair with its return plane and nearby copper.
   Prepare Gerber, drill, and stackup data for this area.
   Use the fabrication stackup if it is available.
2. Use the `gerber2ems` guide to assign the simulation ports.
   Set the frequency range and port impedances in `simulation.json`.
   The Antmicro KiCad wrapper documents KiCad 9.0.x.
   For other versions, use the `gerber2ems` file input procedure or do a compatibility test of the wrapper.
3. Run `gerber2ems -a` with openEMS installed.
   Compare the impedance and S-parameter CSV results with the design limits.
   Include a nearby trace and its ports when you measure crosstalk.

[openEMS](https://docs.openems.de/en/latest/intro.html) · [gerber2ems input and results](https://github.com/antmicro/gerber2ems) · [Antmicro KiCad wrapper](https://github.com/antmicro/kicad-si-simulation-wrapper)

## Firmware tests with Renode

1. Select a model for the MCU and the necessary peripherals.
   Describe their connections in a Renode `.repl` file.
   Use a `.resc` file to load the platform and firmware.
2. In a `.robot` test, start the simulation and apply a known input.
   For example, set data in a simulated sensor and use `Wait For Line On Uart` to find the expected output.
3. Run `renode-test tests/boot.robot` if the test is at that path.
   Record the firmware build and the peripheral models in use.
   Use the circuit tests for voltage or timing requirements that the models do not represent.

[Renode tests with Robot Framework](https://renode.readthedocs.io/en/latest/introduction/testing.html) · [Renode test keywords](https://renode.readthedocs.io/en/latest/basic/renode-testing-api.html)

## Assembled-board and HIL tests

Use automated bench tests after fabrication and assembly to measure the physical board.

### Power and analog tests with OpenHTF and PyVISA

1. Use the same measurement points and electrical limits as the applicable simulations.
   Connect the board to a bench supply, measurement instruments, and a load as necessary.
2. Use a PyVISA instrument plug in OpenHTF.
   Select `pyvisa.ResourceManager('@py')` if you use PyVISA-py.
   Use `*IDN?` to read the instrument identity.
   Use the SCPI commands from the instrument manual.
3. In an OpenHTF test phase, set the supply voltage and current limit before you set the output to on.
   Measure the rail voltage and supply current.
   Use an oscilloscope when the test specifies startup timing.
   Use `@htf.measures` to declare a measurement for the phase.
   Set the limits with `htf.Measurement('rail_voltage').in_range(minimum_voltage, maximum_voltage)`.
   Write the reading to `test.measurements.rail_voltage`.
4. In the plug's `tearDown()` method, set the supply output to off before you close the instrument connection.
   Record the board serial number, variant, firmware build, and measured values.

[OpenHTF test phases and plugs](https://github.com/google/openhtf) · [PyVISA and PyVISA-py setup](https://pyvisa.readthedocs.io/en/stable/introduction/getting.html)

### Digital bus capture with sigrok-cli

Use `sigrok-cli` with a supported USB logic analyzer to capture and decode SPI, I2C, UART, or CAN traffic in automated scripts.

```bash
sigrok-cli --driver fx2lafw --config samplerate=1M --time 500ms \
  --channels D0=SCL,D1=SDA -P i2c:scl=SCL:sda=SDA -A i2c=data-read:data-write
```

Compare the decoded frames against expected startup transactions in `pytest`.

### Structural tests with JTAG boundary scan

For dense boards with BGA packages or limited probe access, use IEEE 1149.1 JTAG boundary scan to test pin connectivity without physical probes.
Run interconnect tests (shorts and opens) and cluster logic tests across the JTAG chain before functional bring-up.
Keep the BSDL files for each compliant IC in the project test repository.

### Hardware-in-the-loop (HIL) rigs

Connect the tested board to programmable loads, sensor emulators, and fault-injection relays.
Run automated `pytest` or OpenHTF suites to test edge cases, brownout recovery, over-current protection, and closed-loop control timing.
