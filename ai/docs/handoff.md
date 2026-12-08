# Handoff — start of the drive & power test board

Written 2026-12-08 at the end of the first AI session. Read `CLAUDE.md`,
`docs/decisions.md` and `docs/todo.md` first. This file holds the agreed spec
and where to start.

## State

- Repo layout, project facts, legacy analysis and datasheet summaries are done
  (`datasheets/`: DRV8411A, DRV8833, ATmega328P, AP61300, AP7362, MCP1727,
  TPS63020, CH340C, CH342, CH32V003, HK4100F).
- KiCad MCP server works (SWIG backend, configured in `ai/.mcp.json`). The
  JLCPCB parts DB is **not downloaded**. Don't run `download_jlcpcb_database`
  until the user says they are on wifi.
- No KiCad project exists yet. Next step: create it in `ai/` (suggested name
  `drive_test`), then schematic.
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
- **MCU:** ATmega328P TQFP-32 on VBAT, 8 MHz crystal. ISP header (fallback),
  serial bootloader via the USB bridge. UART at 76800 baud (0.2 % error with
  U2X), or 38400. ADC on the internal 1.1 V reference, prescaler 64 (104 µs
  per sample, as in the current firmware). Jumper to feed the MCU from VM
  instead of VBAT (brown-out test). RESET pulled up to the MCU supply.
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

- **USB-C** (5 V bus power, device only, CC pulldowns 5.1 kΩ).
- **CH342F** (QFN-24, proposed): UART0 → ATmega328P, UART1 → CH32V003.
  VDD5 = VBUS = 5 V, VIO = 3.3 V LDO rail, V3 = 0.1 µF. Series resistors
  (1–4.7 kΩ) on both lines to/from the ATmega (it runs at up to 4.2 V; the
  CH342 pins are limited to 3.8 V and it must not back-power the ATmega).
- **3.3 V LDO** from USB 5 V for CH342 VIO and the CH32V003 (AP7362-33 or
  similar; CH342's V3 can only supply 10 mA).
- **CH32V003F4P6** (TSSOP-20):
  - USART on PD5 (TX) / PD6 (RX). PD1 = SWIO only (header with 3V3, GND,
    SWIO for WCH-LinkE). No remaps that touch PD1.
  - 5 relay drivers: AO3400A low-side + flyback diode per coil (2N7002 is
    marginal at 2.9 V gate drive).
  - ATmega RESET: open-drain from a 5 V-tolerant pin (PC1/PC2/PC5/PC6).
  - 2–3 ADC inputs (VBAT, VM) through dividers keeping pins < 3.3 V, 100 nF at
    the pin. Rough cross-check only (reference = VDD).
  - NRST/PD7: set the option byte explicitly.
- Grounds shared between the domains. USB 5 V never reaches VBAT/VM.

### Test access

Test points or loops for the scope: VBAT, VM (at the DRV), each regulator
in/out, IPROPI A/B, both motor terminals, the back-EMF ADC node, film sensor,
flash trigger, and several GND hooks.

### Mechanics and assembly

- JLCPCB bare board, hand assembled.
- Preferably everything within 50 × 50 mm (MINIWARE MHP50 hot plate).
  Fallback: all SMD parts within one 50 × 50 mm zone, with the relays, XH
  connectors and headers in a strip outside it, soldered by iron afterwards.
- Hand-solderable passives (0805 or 1206), LCSC-available parts.

## Next steps

1. Create the KiCad project `ai/drive_test/` (KiCad 9).
2. Make the custom TPS63020 DSJ footprint, and check the relay footprint
   mapping.
3. Schematic in sections: power input, VM sources + relays, DRV8411A +
   sensing, ATmega328P, fixture (USB-C, CH342F, LDO, CH32V003), connectors and
   test points. ERC with `kicad-cli`.
4. Pick values: dividers, RIPROPI set, VREF trimmer, regulator feedback
   networks, bulk caps.
5. When the user is on wifi: download the JLCPCB DB and assign LCSC numbers.

## Still open (ask the user)

- Confirm CH342F as the USB bridge.
- Solenoid current: measure (estimates 500–800 mA).
- Bench supply choice (see `docs/todo.md`).
