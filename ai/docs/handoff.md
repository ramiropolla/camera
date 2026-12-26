# Handoff — drive & power test board

Written 2026-12-08, updated 2026-12-26 after ordering the boards. Read
`CLAUDE.md`, `docs/decisions.md` (newest first) and `docs/todo.md` first.

## Where things stand

**Test board v1 is ordered.** Five boards from JLCPCB and the LCSC parts were
ordered on 2026-12-25. The Mouser order is still to be placed (`docs/todo.md`),
and no board can run without it.

- `test_board_v1/` is the snapshot of what was ordered: KiCad project, Gerber
  zip and LCSC order. Don't edit it. `drive_test/` stays the working copy.
- The board matches the schematic, except that R56 still shows 1.65M as its
  value (the ordered part is 1.6 MΩ; not printed on the board).
- **Never overwrite the board:** don't run `gen/build_pcb.sh`, `make_pcb.py`
  or `route.py` on it, and don't touch the board or project file unless the
  user asks. Schematic changes reach it through KiCad's "Update PCB from
  Schematic".
- **ERC writes into the project file:** run `kicad-cli sch erc` on a copy.
- **Refill and save the zones before plotting.** A stale fill once shorted a
  SRC_802 via to GND and VBAT in the saved file. DRC with `--refill-zones`
  hides this: run it without that option too.

## Project files and tooling

- **KiCad 10.0.8 AppImage:** `kicad`, `kicad-cli` and `kicad-python` (its
  Python 3.11 with pcbnew) in `~/.local/bin`; KiCad 9 stays as `kicad-9` /
  `kicad-cli-9`. The AppImage sets `KICAD10_SYMBOL_DIR` and
  `KICAD10_FOOTPRINT_DIR` (its mount path changes per run). KiCad 10 stock
  symbol libraries are `.kicad_symdir` folders with one file per symbol.
- **KiCad MCP server** (`ai/.mcp.json`) runs on `kicad-python`. Its Python
  packages are in `~/.local/share/kicad10-python`, installed with the system
  pip (`--target`, cp311 wheels), since the AppImage has no pip.
- **Freerouting** 2.6.0 is at `~/.kicad-mcp/freerouting.jar`, and needs Java
  25 (`openjdk-25-jre-headless`, installed). It was tried and dropped (see
  `docs/decisions.md`). Pass `--feature_flags.offline_mode=true` if it is
  ever used again: it sends telemetry by default.
- **Schematic** (`drive_test/*.kicad_sch`, 182 parts, 5 sheets) is
  **generated** by `gen/design.py`, netlist-style: every pin gets a global
  label with its net name. `design.py` is ordinary code that the user may
  edit too. Run `gen/build.sh` (library, footprints, schematic only), and
  never hand-edit the `.kicad_sch` files.
  - Every part has a literal reference.
  - UUIDs and power-symbol numbers derive from sheet/reference/pin names, so
    editing one part only changes its lines.
  - Add new blocks at the end of a sheet to keep the others' drawing in place.
  - Custom symbols: `gen/make_lib.py` → `drive_test.kicad_sym`.
  - Custom footprints (TPS63020 DSJ, TPS63802 DLA, AP7362 U-DFN2030-8,
    FTC4040 inductor, RP2040-Zero socket with bottom row): `gen/make_fp.py` →
    `drive_test.pretty`. UUIDs are numbered per footprint.
- **Board generation** (`gen/build_pcb.sh` = netlist → `make_pcb.py` →
  `route.py`) made the initial placement and critical copper. It is history
  now; see "Never overwrite the board" above.
  - `make_pcb.py` writes the net classes into `drive_test.kicad_pro`.
  - `route.py` pre-routes the TPS63020/AP61300/TPS63802 loops, FB/EN/PS
    pins, the DRV8411A GND pins and exposed-pad vias, the VM run through
    C22–C24, and a plane via at each switcher/bridge capacitor pad.
  - Nothing is locked: locked items are unselectable in KiCad by default.

## Board summary (`drive_test`)

- **Layers and size:** 4 layers, 100 × 100 mm. In1 is a solid GND plane. In2
  is VBAT on the left and GND on the right, with the relay coil and ISP/UART
  tracks. No GND pours on F/B.
- **Net classes:**
  - Power 0.8 mm: battery, VM, regulator outputs, inductor nodes,
    motor/solenoid outputs.
  - Supply 0.4 mm: MCU rails, 5V_USB, relay coil nets.
- **Placement:** battery input, current sense and MCU supply along the top. The
  five converters are stacked on the left (TPS63020, MCP1727, AP61300, AP7362,
  TPS63802), each with its relay to its right. RP2040-Zero, ATmega and DRV8411A
  on the right, camera connectors at the bottom right.

## Purpose of the board

Answer two questions, with Claude running the tests autonomously over USB:

1. Which supply for the motor/solenoid rail (VM) behaves best from a 14500
   cell: droop, film advance speed with the solenoid held, efficiency, heat.
   All converters run in forced PWM. Also measure each converter's idle
   input current (multimeter, µA range) and the delay/droop between enabling
   it and starting the motor.
2. Which braking/stop-detection algorithm works across cameras with the
   least calibration: DRV8411A IPROPI (short brake I → 0, or reverse drive
   compared against the stall current measured at start), checked against
   terminal back-EMF.

Worst-case load: solenoid held + motor non-stop + flash triggering, one
36-exposure roll in < 15 s.

**Final-board power concept:**
- The camera's lens switch (two wires added by the user; the original camera
  electronics are removed entirely) drives the converter EN. Lens closed =
  everything off.
- MCU and DRV8411A run from the converter output. Nothing sits on VBAT
  before the switch (no dividers).
- Forced PWM: some idle draw with the lens open is acceptable, fast response
  matters.

## Spec as built (details in `design.py` and the datasheet summaries)

### Device under test (battery domain)

- **Input:** 14500 cell through an SM-2P pigtail soldered to pads (VBAT
  3.0–4.2 V), plus a parallel XH for a bench supply. No reverse protection.
  The cell's red wire is positive (measured); check that the pigtail's red
  wire reads positive with the cell plugged in before soldering.
- **MCU:** ATmega328P TQFP-32, 8 MHz crystal. Supply by 2×3 jumper J3:
  VBAT, VM, or its own 3.0 V LDO (TLV75530). No ISP header: programmed by
  the fixture over ISP or through its UART passthrough.
  UART 76800 (U2X) or 38400. ADC on the 1.1 V reference.
- **ATmega pins:**
  - AIN1/AIN2 on PD5/PD6 (OC0B/OC0A), BIN1/BIN2 on PB2/PB1 (OC1B/OC1A), all
    off the ISP lines.
  - Film sensor on PD4 (PCINT20), nFAULT on PD7 (PCINT23), flash on PB0,
    trigger marker on PC2.
  - ADC: IPROPI A/B (ADC6/ADC7), VBAT/VM dividers (PC5/PC4), back-EMF
    1/2 (PC0/PC1).
  - PD2/PD3/PC3 spare, on test loops (TP23/TP37/TP24).
- **VBAT current sense:** 10 mΩ + INA180A3 (1 V/A) to RP2040 GP28.
  Microamps need a multimeter instead.
- **DRV8411A:** bridge A = motor (J17), bridge B = solenoid (J18).
  - No current regulation in use: VREF = V3V0_MCU (3.0 V), RIPROPI 4.7 kΩ
    per bridge, so ITRIP = VREF / (RIPROPI × 200 µA/A) = 3.2 A, above every
    load current and below OCP (4 A min). IPROPI reads 0.94 V/A.
    camera_standalone's schematic shows 47 kΩ, but the fitted value was
    different and current regulation never tripped there.
  - Autosleep after ~1 ms of coast on both bridges (100 µs wake).
- **Solenoid:** 2.1–2.5 Ω (measured), so up to ~2 A at 4.2 V. The 1.5 A
  LDOs current-limit with it held: hold by PWM.
- **Back-EMF dividers, film sensor input, flash trigger output** as in
  `design.py`.

### VM sources and selection

| # | Source | Notes |
|---|---|---|
| 1 | TPS63020 buck-boost (DSJ) | VINA tied to VIN; PS/SYNC tied high (forced PWM); VM jumpers J25 |
| 2 | AP61300 buck (SOT-563) | EN on the R12/R13 divider = forced PWM; hiccups after 0.6 ms at its 3.2 A limit; VM jumpers J26 |
| 3 | AP7362 LDO | adjustable, 3.04 V; VM jumpers J27 |
| 4 | MCP1727-ADJE LDO | adjustable, 3.01 V; VM jumpers J29 |
| 5 | VBAT direct | firmware scales PWM by VBAT |
| 6 | TPS63802 buck-boost (DLA) | MODE tied high (forced PWM); final-board candidate; VM jumpers J28 |

VM jumpers (2×2, change only with the converter disabled): none 3.0 V, A
3.3 V, B 3.6 V, both ≈ 3.9 V (AP7362: 3.04 / 3.3 / 3.6 / 3.86 V). Each adds
a resistor from FB to GND in parallel with the bottom divider resistor;
the resistor sits at the FB pin and the header on its GND side.

**Relays:**
- One HK4100F 5 V relay per source (K1–K6) on the source's output.
- Driven by a ULN2003LV from USB 5 V. The fixture pins are not in relay order
  (the driver outputs follow the routing):

  | Fixture pin | Net | Relay | Source |
  |---|---|---|---|
  | GP15 | RLYG5 | K1 | TPS63020 |
  | GP7 | RLYG2 | K2 | AP61300 |
  | GP8 | RLYG3 | K3 | AP7362 |
  | GP6 | RLYG1 | K4 | MCP1727 |
  | GP29 | RLYG6 | K5 | VBAT direct |
  | GP14 | RLYG4 | K6 | TPS63802 |

- Firmware rule: open all, wait ≥ 5 ms, close one, only with the motor
  stopped.

**Converter EN:** the fixture's GP9–GP13 drive the TPS63020, AP61300,
AP7362, MCP1727 and TPS63802 enables, each through 100 kΩ, with a 1 MΩ
pull-down (R12/R13 divider for the AP61300). No manual fallback: the board
needs the fixture.

### Fixture (USB domain, 3.3 V)

- **Waveshare RP2040-Zero** on female headers: 1×9 + 1×9 + 1×5 (the bottom
  row is in line with the last side pins, GP9 at the right). All side and
  bottom pins are used.
- **Pins:**
  - GP4/GP5: UART1 TX/RX ↔ DUT through 4.7 kΩ.
  - GP2/GP3/GP0: ISP SCK/MOSI/MISO (hardware SPI0) through
    1 k / 1 k / 4.7 kΩ.
  - GP1: DUT RESET via BSS138.
  - GP26/GP27: VBAT/VM dividers.
  - GP28: INA180.
  - GP16: on-module LED.
- **Firmware (not written yet):** TinyUSB composite with two CDC-ACM ports:
  DUT UART passthrough (DTR resets the DUT) and fixture commands (relays,
  EN, reset, ADC, AVR ISP).
  - With VBAT absent, drive DUT-facing pins and EN low.
  - Needs `gcc-arm-none-eabi`, `picotool` (apt) and the pico-sdk: ask the
    user to install them first.

## Next steps

1. Place the Mouser order.
2. When the parts arrive: check HK4100F NO/NC with a meter, and the pigtail
   polarity.
3. Solder the first board.
4. Fixture firmware, then the test scripts.

## Still open

- Final-board design: the current prediction is in `docs/final-board.md`.
- Bench supply choice (options in `docs/todo.md`).
- Flash redesign: proposal in `docs/flash.md`, waiting for the user's
  measurements of the existing flash.
