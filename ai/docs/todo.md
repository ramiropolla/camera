# Deferred work

## Parts order for the test board (not placed yet)

Chinese imports now carry a tariff that makes small orders impractical:
source in Europe (Mouser) or wait for one big order from China. LCSC also
charges the user ~€25 per order.

- **Mouser** (free EU shipping over ~€50, duties included): DRV8411APWPR,
  TPS63020DSJR, ATmega328P-AU, MCP1727-3002E/SN and MCP1727 adjustable,
  AP61300, AP7362 adjustable, a 3.0 V LDO for the MCU supply option,
  INA181A2 + shunt, Keystone test loops, JST B2B-XH-A, female 2.54 mm
  headers for the RP2040-Zero, 8 MHz crystal, low-side MOSFETs and flyback
  diodes for the relay coils, passives.
- **China-only:** HK4100F-DC5V-SHG C12072 (chosen relay for now). Look for a
  European distributor, or wait for a big order.
- Already on hand: RP2040-Zero (fixture), SM-2P mating pigtail. Check the
  pigtail's polarity with a multimeter before soldering (no reverse
  protection on board).

## Bench measurements (when the user is back)

- Solenoid coil DC resistance on each camera (Trip 301, BF-800, BF-80),
  leads nulled. Sets the worst-case solenoid current (V/R at up to 4.2 V
  with VBAT direct) for the bridge B RIPROPI set and ITRIP. Estimates:
  800 mA (user), 500 mA at 3 V (`../camera/camera.txt`). Pull-in and hold
  minimums get measured on the test board itself.
- HK4100F relay pinout, with a multimeter (see `datasheets/hk4100f.md`).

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

- Port to RISC-V (CH32V003 or another part) once the hardware is settled.
- Reduce per-camera calibration (goal of the DRV8411A move).
