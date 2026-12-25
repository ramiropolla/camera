# Deferred work

## Parts order for the test board

The boards (JLCPCB) and the LCSC parts were ordered on 2026-12-25; what was
ordered is in `../test_board_v1/`. The Mouser order is not placed yet.

Split between two suppliers:

- `lcsc_order.csv`: LCSC (~€25 charge per order). Passives, connectors, test
  loops, relays, inductors, crystals, TPS63020, TPS63802, INA180.
  The last nine rows are extra parts the user wants, not for this board: they
  include the XH battery connector and its plug parts, and the DMP2035U battery
  switch.
- `mouser_order.csv`: Mouser. The other ICs and the SM pigtail. Free shipping
  needs at least €75, and this list is about €57 before VAT: add more items
  before ordering.
- `mouser_instead_of_lcsc.csv`: Mouser equivalents of the LCSC list, made to
  compare costs. LCSC was cheaper for five boards.
- The LCSC order has 15 relays and 4 each of the TPS63020 and TPS63802: enough
  for two complete boards.
- `part_prices.csv`: every price looked up, with alternatives. Mouser prices
  are converted from CAD: check the cart on mouser.be.
- Already on hand: RP2040-Zero (fixture), SM-2P mating pigtail. Check the
  pigtail's polarity with a multimeter before soldering (no reverse
  protection on board).

## Bench measurements (when the user is back)

- Solenoid coil, measured 2026-12-10: 2.1 Ω and 2.5 Ω (two cameras, BM235).
  A cheap bench supply at 3.0 V showed 0.55–0.8 A, 0.9 A at 3.3 V (lead and
  contact resistance included). Design for ~2 A worst case (4.2 V, VBAT
  direct): the 1.5 A LDOs current-limit with the solenoid held, so hold by
  PWM. Real pull-in/hold currents get measured on the board (IPROPI B),
  including the lowest hold current that survives motor vibration.
- On the test board: each converter's idle input current in forced PWM
  (multimeter on µA in series with the cell; the INA180 can't resolve µA),
  and the delay/droop from EN to motor start.
- HK4100F NO/NC, with a multimeter when the relays arrive: with the coil off,
  NC beeps to COM. The footprint assumes NO = pad 6, NC = pad 7
  (see `datasheets/hk4100f.md`).
- For the final board (see `final-board.md`): battery dips at 3.0–3.3 V under
  peak load, and the DMP2035U circuit's inrush at lens opening and when the
  cell is plugged in.
- For each camera: AA slot length and diameter, and a path for the battery
  wires between the two slots (see `batteries.md`).
- AMZZN cell, if bought: plug type, polarity, and whether it has a protection
  board.

## Firmware (drive_test)

- Stop the motor as soon as film-sensor pulses stop at the end of the roll:
  a stall at up to 3.9 V draws the full stall current.
- If back-EMF or IPROPI readings are noisy while the other bridge PWMs,
  sample the ADC at a fixed point of the PWM cycle.

## Flash (`../flash_smd`, built and working)

- USB-C PD sometimes restarts (renegotiates / drops) during operation.
  Not yet troubleshot.
- Explore designs that drain most of the storage capacitor per flash (e.g. a
  buck converter driving the COB LED from the capacitor), so the capacitor and
  the whole flash board can be much smaller. Today a lot of charge stays on the
  capacitor after each flash.
- Schematic TODOs left in the UC3843 design: compute RCOMP/CCOMP and
  RCSF/CCSF.

## Tooling

- `usbc_pd_serial`: bring out CH340C DTR for auto-reset.
- The user is looking for a PC-controllable bench supply so Claude can sweep
  the battery voltage over 3.0–4.2 V. Needs: linear, ≥ 3 A, remote sense,
  SCPI over USB/LAN (same pyvisa stack as the scope). Options discussed:
  - Siglent SPD1305X: 30 V / 5 A, linear, 4-wire sense, LAN + USB SCPI.
    Closest fit.
  - Rigol DP832: 3 channels, linear, rear sense on CH1/CH2, SCPI.
  - Korad KA3005P (Distrelec RND 320-KA3005P): cheap, linear, 5 A, serial
    commands over USB, no remote sense.
  - Riden RD6006/RD6012 (Modbus) or FNIRSI DPS-150 (reverse-engineered
    protocol, philipp-iot.github.io/fnirsi_protocol): buck modules, slower
    transients and more ripple. Slow sweeps only.
  
  Whatever is chosen, compare one run against the real cell. A ~0.15 Ω series
  resistor emulates the cell's internal resistance.

## Firmware

- RP2040-Zero fixture firmware: TinyUSB composite with two CDC-ACM ports
  (DUT UART passthrough with DTR → reset; fixture commands: relays, reset,
  ADC, AVR ISP). Needs `gcc-arm-none-eabi` and `picotool` (apt) and the
  pico-sdk from git; ask the user to install them first.
- CH32V003 (the user has a few): get its reference manual into `../pdfs/`
  before writing firmware for it. `datasheets/ch32v003.md` marks the facts
  that still need checking against it with (RM).

- Port to RISC-V (CH32V006, see `decisions.md`) once the hardware is settled.
- Reduce per-camera calibration (goal of the DRV8411A move).
