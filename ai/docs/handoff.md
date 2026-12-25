# Handoff — drive & power test board

Written 2026-12-08, rewritten 2026-12-11 at the end of session 4. Read
`CLAUDE.md`, `docs/decisions.md` (newest first) and `docs/todo.md` first.

## Where things stand

**The user is routing `drive_test.kicad_pcb` by hand in KiCad 10.** Their
board edits so far are committed. Session 4 simplified the schematic (no
power-save option, no manual EN fallbacks, no relay bypass jumpers, one COM
pin per relay, paired GND test loops); none of it is on the board yet.

- **Never overwrite the board:** don't run `gen/build_pcb.sh`,
  `make_pcb.py` or `route.py` on it, and don't touch the board or project
  file unless the user asks. Check `git status` first.
- **ERC writes into the project file:** `kicad-cli sch erc` rewrites
  `drive_test.kicad_pro`, so while the user has uncommitted edits, run ERC on
  a copy: the `.kicad_sch` files, `drive_test.kicad_sym`, `drive_test.pretty`,
  the lib tables, and `git show HEAD:…/drive_test.kicad_pro`.
- **Schematic changes reach the board through the user**, with KiCad's
  "Update PCB from Schematic". The user asked for schematic-only changes
  while routing.
- **Pending for the user's next Update PCB from Schematic** (committed in
  the schematic after their routing started):
  - A1 becomes `RP2040-Zero_Socket_BottomRow` (5 extra pads, GP9–GP13).
  - J4, J5, J6, J7, J8, J22, J23 and R11 disappear.
  - Bypass jumpers J9–J13 and J24 disappear.
  - K1–K6 pad 12 (second COM) becomes unconnected; COM is wired on pad 1.
  - New GND test loops TP29–TP34, one per source/VM test point (TP7, TP8,
    TP9, TP10, TP28, TP11): place each at ground-spring distance
    (~5–8 mm) from its partner, with its own GND via near that output's
    caps.
  - K1–K6 have a short F.Cu track from pad 1 to pad 12; delete it after the
    update (pad 12 is unconnected now).
  - R8 and R51 are placed and must be replaced by VBAT copper to U3 pin 13
    and U10 MODE.
  - R52–R55 (100 kΩ EN feeds) are new.
  - R8 and R51 disappear: U3 PS/SYNC and U10 MODE tie straight to VBAT
    (forced PWM).
  - R12 moves from VBAT to FIX_EN_AP61.
  - L1–L3 become Cjiang FTC404020S with larger pads (`L_Cjiang_FTC4040`).
    L3 pad 2 comes too close to a SRC_802 track and via: move those.
  - U5 becomes the AP7362-HA-7 (U-DFN2030-8, exposed pad, hot plate): new
    footprint, same pin numbers and nets. Redo its copper and give the exposed
    pad GND vias.
  - U6 becomes the MCP1727-ADJE/SN: pin 7 moves from SRC_MCP to FB_MCP,
    with new divider R64/R65 and VM jumper J29 (R66, R67).
  - RV1, R22, R23, R25, R26, R27, R28, C28, J14, J15, J16 and TP15
    disappear. R21/R24 become 4.7 kΩ; U7 VREF and C29 go to V3V0_MCU.
  - New VM jumpers J25–J28 with R56–R63, next to each FB pin (TPS63020,
    AP61300, AP7362, TPS63802). New test loop TP37 on PD3 (spare).
  - ISP header J21 disappears (the fixture programs the ATmega).
  - J18 pins swapped (pin 1 BOUT2, pin 2 BOUT1).
  - A1 footprint courtyard covers only the headers (Update Footprints from
    Library, after restarting KiCad to drop its library cache).
  - New test loops: TP38 (GND, next to TP18), TP39 (BOUT1), TP40 (BOUT2).
  - TP18 moves from FILM to FILM_IN.
  - New GND test loops TP41 (next to TP13), TP42 (TP14), TP43 (TP20),
    TP44 (TP21), TP45 (TP22) and TP46 (TP19).

- **MCU and RP2040 pin reorder done in the schematic**, and also waiting for
  the next Update PCB from Schematic: see `docs/pin-reorder.md`.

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

- **Layers and size:** 4 layers (In1 solid GND, In2 VBAT plane, GND pours on
  F/B), 100 × 80 mm. JLCPCB limits: 0.15 mm track/clearance, 0.3 mm drill.
- **Net classes:**
  - Power 0.8 mm: battery, VM, regulator outputs, inductor nodes,
    motor/solenoid outputs.
  - Supply 0.4 mm: MCU rails, 5V_USB, relay coil nets.
- **Placement:**
  - SMD parts sit in a 50 × 50 mm hot-plate zone on the left (marked on
    User.1). Outside it, soldered by iron:
    - ULN2003LV U9, under K4/K5;
    - R50 (TPS63802 EN pull-down) and relay K6, in the bottom-left strip.
  - Relays K1–K5 along the top, each above its regulator. RP2040-Zero top
    right, USB-C at the edge.
  - DRV8411A U7 turned 180° so its outputs face J17/J18 (motor/solenoid),
    with a free band at y ≈ 43–48 mm under the header row.
- **Routing:** the user routes. Earlier advice given to the user:
  - several vias wherever ≥ 1 A changes layer (≈ 1 A per 0.3 mm via);
  - stitching vias wherever an outer GND pour hangs on one connection, or
    drop the outer pours and rely on In1.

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

1. The board still has the INA181 (SOT-23-6), R2 and R3: "Update PCB from
   Schematic" brings in the INA180A3 (SOT-23-5, pinout A) and the 10 mΩ
   shunt value. Keep IN+/IN− as Kelvin traces from the R1 pads.
   The user finishes routing. Then: DRC, Gerbers (4-layer JLCPCB order),
   and a commit of the board.
2. Mouser part numbers and the order list (`docs/todo.md`), including the
   crystal (its load capacitance sets the 15 pF caps), the TPS63802DLAR and
   XFL4020-471ME, and the ULN2003LVDR.
3. Bench checks once the parts arrive: HK4100F NO/NC with a meter, pigtail
   polarity.
4. Fixture firmware, then the test scripts.

## Still open

- Bench supply choice (options in `docs/todo.md`).
