# Handoff — start of the drive & power test board

Written 2026-12-08, updated 2026-12-09 (second session: fixture changed to
the RP2040-Zero, sourcing moved to Europe). Read `CLAUDE.md`,
`docs/decisions.md` and `docs/todo.md` first. This file holds the agreed spec
and where to start.

## State

- Repo layout, project facts, legacy analysis and datasheet summaries are done
  (`datasheets/`: DRV8411A, DRV8833, ATmega328P, AP61300, AP7362, MCP1727,
  TPS63020, CH340C, CH342, CH32V003, HK4100F).
- KiCad MCP server works (SWIG backend, configured in `ai/.mcp.json`). The
  JLCPCB parts DB (in-stock subset, 2026-12-08) is downloaded to
  `~/.local/share/kicad-mcp/jlcpcb_parts.db`.
- No parts ordered yet. Chinese imports now carry a tariff: source in
  Europe (Mouser) where possible. Sourcing plan: `docs/todo.md`.
- **KiCad project `drive_test/` exists, schematic first draft done** (ERC
  clean with KiCad 9.0.2, 175 parts, 5 sheets). The sheets are **generated**
  by `drive_test/gen/design.py` (netlist-style: every pin gets a global label
  with its net name). Edit `design.py` and rerun it; don't hand-edit the
  `.kicad_sch` files. UUIDs are deterministic so the PCB links survive a
  regeneration. Custom symbols: `gen/make_lib.py` → `drive_test.kicad_sym`;
  custom footprints (TPS63020 DSJ, RP2040-Zero socket): `gen/make_fp.py` →
  `drive_test.pretty`.
- **The KiCad MCP server writes KiCad 10 files** (`version 20260101`), which
  KiCad 9.0.2 refuses to open. Don't use its schematic/PCB writing tools;
  read-only queries are fine. Use kicad-cli and the generator scripts (or
  pcbnew's Python API) instead.
- No PCB layout yet.
- The user is away from the bench for a few days: no hardware tests yet.
  Earlier DRV8411A captures are lost and must be redone on the new board.

## Purpose of the board

Answer two questions, with Claude running the tests autonomously over USB:

1. Which supply for the motor/solenoid rail (VM) behaves best from a 14500
   cell (droop, film advance speed with solenoid held, efficiency, heat).
2. Which braking/stop-detection algorithm works across cameras with the least
   calibration: DRV8411A IPROPI (short brake I → 0, or reverse drive compared
   against the stall current measured at start), checked against terminal
   back-EMF.

Worst-case load: solenoid held + motor non-stop + flash triggering, one
36-exposure roll in < 15 s.

## Agreed spec

### Device under test (battery domain)

- **Input:** 14500 cell, SM-2P pigtail soldered to pads (VBAT 3.0–4.2 V),
  plus a parallel header for a bench supply. No cell protection on board.
- **MCU:** ATmega328P TQFP-32, 8 MHz crystal. Supply by 3-position jumper:
  VBAT, VM (brown-out test), or its own 3.0 V LDO from VBAT. Programmed by
  the fixture over ISP, or by the serial bootloader through the fixture's
  UART passthrough; 2×3 ISP header on the same nets. UART at 76800 baud (0.2 % error with
  U2X), or 38400. ADC on the internal 1.1 V reference, prescaler 64 (104 µs
  per sample, as in the current firmware). RESET pulled up to the MCU
  supply.
- **ATmega pin plan (proposed):** AIN1/AIN2 on OC0A/OC0B (PD6/PD5),
  BIN1/BIN2 on OC1A/OC1B (PB1/PB2). Keep the DRV inputs off PB3–PB5 (ISP
  lines), or programming toggles the bridges. Timer0 then can't pace the ADC
  as in the current firmware. Film sensor on ICP1 (PB0). nFAULT to a GPIO
  with pull-up (the DRV8411A has no nSLEEP). UART on PD0/PD1. ADC: IPROPI A/B,
  VBAT and VM dividers, back-EMF on ADC6/ADC7.
- **Trigger marker:** a spare ATmega pin on a test loop, toggled at events
  (brake start, solenoid on) for repeatable scope triggering.
- **VBAT current sense (optional):** shunt (~20 mΩ) in the VBAT input with
  INA181A2 (50 V/V → ~1 V/A), REF to GND by default with a footprint for a
  mid-scale divider. Supplied from the fixture 3V3 so its output stays inside
  the RP2040 ADC range. Output to a test loop and an RP2040 ADC pin. When
  unpopulated, a 0 Ω/jumper bridges the shunt.
- **DRV8411A** (HTSSOP-16): bridge A = motor, bridge B = solenoid, each on
  its own JST-XH B2B-XH-A 2-pin connector.
  - RIPROPI per bridge selectable by jumper (2–3 values) + 10 nF footprint.
    Starting point for the motor: full scale of the 1.1 V ADC at ~2 A →
    2.7 kΩ; 5.6 kΩ and 10 kΩ for resolution at low current. Keep
    VIPROPI ≤ VM − 1.25 V.
  - VREF from a trimmer, with a jumper to tie it to VM.
    ITRIP = VREF / (RIPROPI × 200 µA/A). VREF is shared by both bridges, so
    solenoid peak-and-hold through current regulation needs its own RIPROPI
    choice. Work that out in the schematic.
  - Both IPROPI → ATmega ADC inputs.
  - **Avoid the camera_standalone mistake:** 47 kΩ with VREF = VM gave
    ITRIP ≈ 0.35 A and masked braking.
  - Coast on both bridges for > ~1 ms puts the DRV8411A to sleep (100 µs
    wake).
- **Back-EMF divider** (independent stop reference): motor terminal → 22k/10k
  → 10 nF + Schottky clamp → ADC6 or ADC7 (analog-only pins on TQFP). Parts
  may be left unpopulated.
- **Film sensor input:** XH 2-pin, pull-up, 10 nF footprint, test point.
- **Flash trigger output:** XH 2-pin straight from an MCU pin (to
  `flash_smd` J2: 22 Ω to gate, 10 kΩ pulldown on that board).
- **VM and VBAT dividers** to ATmega ADC pins.

### VM sources (each its own section, input/output test points, EN to a jumper)

1. **TPS63020** buck-boost. **Footprint must be TI DSJ:** 4 × 3 mm, 7 pins
   per long side, 0.5 mm pitch, rows 2.8 mm apart, EP 2.85 × 1.58 mm with
   tabs to 4.4 mm. No stock KiCad footprint; make one from TI's land pattern
   (`../pdfs/tps63020.pdf` p. 33). **Tie VINA to VIN** (TI's own drawings
   omit it). Its EP is the only PGND contact. It soft-starts at ~400 mA.
2. **AP61300** buck (SOT-563, adjustable). Hiccups if the inductor current
   stays at its 3.2 A limit for 0.6 ms: add output capacitance.
3. **AP7362** LDO (SOIC-8 EP, adjustable for ~3.0 V).
4. **MCP1727** LDO (SOIC-8, fixed 3.0 V MCP1727-3002E/SN exists, 150 °C/W).
5. **VBAT direct** (firmware scales PWM by measured VBAT).

Target VM ≈ 3.0 V (2×AA equivalent).

**Selection:** one HK4100F-DC5V-SHG relay per source (5 V coil, 40 mA, from
USB 5 V) on each source's output, plus a 2-pin jumper across each relay's
contacts (manual mode). Firmware rule: open all, wait ≥ 5 ms, close one, only
with the motor stopped. **Relay pinout must be checked with a multimeter**
(see `datasheets/hk4100f.md`). Footprint = KiCad `Relay_SPDT_HJR-4102`
rotated 180°, pending that check. No MOSFET power switching.

Sense point for VM right at the DRV8411A VM pin.

### Fixture (USB domain, 3.3 V)

- **Waveshare RP2040-Zero** on female 2.54 mm headers (1×9 + 1×9 + 1×5;
  removable, the user solders male pins on it). USB-C end at the board edge.
  The underside pads (GP17–25) are not used.
- Firmware: TinyUSB composite, two CDC-ACM ports. Port 1 = DUT UART
  passthrough, DTR pulses the DUT reset (Arduino bootloader works). Port 2 =
  fixture commands: relays, DUT reset, ADC, AVR ISP programming.
- Pin plan (proposed):

  | Pin | Function |
  |---|---|
  | GP0 / GP1 | UART0 ↔ DUT RXD/TXD, 4.7 kΩ series |
  | GP2 / GP3 / GP4 | SPI0 SCK / MOSI / MISO → DUT ISP, series resistors |
  | GP5 | DUT RESET through a small N-MOSFET (open drain; RESET pull-up is on the DUT supply, up to 4.2 V) |
  | GP6–GP10 | 5 relay drivers: low-side MOSFET + flyback diode, coils from the module's 5V pin |
  | GP12 / GP13 | spare (I2C0 if an INA226 is ever added) |
  | GP26 / GP27 | VBAT, VM through dividers (cross-check only) |
  | GP28 | INA181 output |
  | GP29, GP11, GP14, GP15 | spare (e.g. taps of film sensor / flash trigger through resistors) |
  | GP16 | on-module WS2812 status LED |

- RP2040 pins are not 5 V tolerant (~3.8 V abs max): every DUT-facing line
  has a series resistor. With VBAT absent, the firmware sets DUT-facing pins
  to input or low so they don't back-power the ATmega through its clamps.
- Grounds shared between the domains. USB 5 V only feeds the relay coils;
  the module's 3V3 feeds only fixture-side parts (and the INA181).

### Test access

Keystone test loops (colour-coded) for the scope: VBAT, VM (at the DRV),
each regulator in/out, IPROPI A/B, both motor terminals, the back-EMF ADC
node, film sensor, flash trigger, trigger marker, INA181 output, and several
GND loops. A GND pad next to each regulator output for a short probe ground
(ripple). Space the loops so four probes fit at once, away from tall parts.
Board GND is earthed through USB: probe grounds go only to GND.

### Mechanics and assembly

- JLCPCB bare board, hand assembled.
- Preferably everything within 50 × 50 mm (MINIWARE MHP50 hot plate).
  Fallback: all SMD parts within one 50 × 50 mm zone, with the relays, XH
  connectors and headers in a strip outside it, soldered by iron afterwards.
- Hand-solderable passives (0805 or 1206), Mouser-available parts where
  possible.

## Next steps

1. User review of the schematic draft (open it in KiCad 9).
2. PCB: load the netlist into `drive_test.kicad_pcb` (pcbnew Python API or
   the KiCad GUI), board outline, placement within the 50 x 50 mm SMD zone
   plus the outer strip, routing, DRC. Decide 2 vs 4 layers.
3. Assign Mouser numbers (see the parts order in `docs/todo.md`), including
   the crystal (its load capacitance sets the 15 pF caps).

## Still open (ask the user)

- Bench supply choice (the user is looking at the options in
  `docs/todo.md`).
- Solenoid coil resistance and HK4100F pinout: bench measurements, in
  `docs/todo.md`. Neither blocks the schematic.
