# Earlier work in the repo root (read-only reference)

Paths are relative to the repo root (`../` from here).

| Directory | What it is | State |
|---|---|---|
| `arduino/camera/` | Current firmware (`camera.ino`, avr-libc, ATmega328P @16 MHz). Serial commands: `e` engage, `+`/`-` step, `A`/`B`/`C`/`Z` calibrations, `P`/`F` photo/flash runs. Per-camera constants in an `#if 0` block. | Works. Latest `ok` WIP commit adds the `Z` calibration (dump 768 ADC samples after a reverse pulse). |
| `camera_arduino_v0/`, `camera_arduino_v1/` | Arduino Nano + DRV8833 breakout module + LM1086 3.3 V LDO from USB 5 V. Motor on bridge B (J1), shutter on bridge A (J2). Back-EMF: motor terminal OUT4 → 22k/10k divider + 10 nF + Schottky clamp → A0, read against the internal 1.1 V reference. Milled single-sided (gcode in `grb/out`). | Working platform for the firmware. |
| `camera_standalone/` | Test board: four regulators on separate headers (TPS63020 buck-boost, AP61300 buck, AP7362 LDO, MCP1727 LDO), DRV8411A breakout, CH32V003F4P6 breakout. JLCPCB. | Regulators tested except TPS63020 (wrong IC bought). DRV8411A tests inconclusive, captures lost. See note below. |
| `flash/`, `flash_v2/` | UC3843 boost (~21–42 V adjustable, ~33 V used) charging 4700 µF, MOSFET fires a COB LED. THT, milled. | Superseded by `flash_smd`. |
| `flash_smd/` | Same flash with CH224K USB-C PD trigger (12 V input). JLCPCB. | Built and working. Open issues in `docs/todo.md`. |
| `flash_coil/` | Experiment: flash with inductor + IPD90N10S4 MOSFET. | Experiment. |
| `usbc_pd_serial/` | CH224K PD trigger + CH340C USB-serial + AP7363 3.3 V LDO. | Bench utility. |
| `mp2338/`, `buck/` | TPS62933 buck layout attempt; buck/MOSFET ngspice sims. | Experiments. |
| `controller/` | Bare-metal AVR blink/test. | Scratch. |
| `csv/` | ADC traces (768 samples × 104 µs ≈ 80 ms) of motor back-EMF decay after reverse pulses of 5/10/15 ms (`bwd*.csv`), filter-cap variants (`cap10n*`), tails. ~1 ms commutator ripple is visible. | Data. |
| `mkdigital/` | Scan pipeline: split scanned strips into frames, expose, assemble with ffmpeg/mkvmerge. | Tools. |
| `brake_charts.ods`, `fwd_bwd_bwd.ods` | Braking measurements and charts. | Data. |
| `uc3842.txt` | Hand notes from the UC3842/3 datasheet. | Notes. |

## Lessons from camera_standalone

- **The TPS63020 section would not have started.** VINA, EN and PS/SYNC sit
  on their own net (with C8) that is not connected to VIN. VINA is the
  control supply and UVLO input, so it must be tied to VIN. TI's own
  drawings from Rev. G on omit that wire, see `datasheets/tps63020.md`. It
  was never soldered (wrong IC bought).
- **The TPS63020 footprint was wrong too.** The board used
  `VSON-14-1EP_3x4.45mm_P0.65mm`. The TPS63020 comes in DSJ: 4 × 3 mm body,
  7 pins per long side at 0.5 mm pitch, rows 2.8 mm apart, exposed pad
  2.85 × 1.58 mm with tabs out to 4.4 mm. KiCad 9 has no stock footprint
  for it, so it needs a custom one from TI's land pattern (datasheet p. 33).

- **DRV8411A current regulation was almost certainly active during the
  braking tests.** VREF is tied to VM and RIPROPI = 47 kΩ, so
  ITRIP = VREF / (RIPROPI × 200 µA/A) ≈ 0.35 A at VM = 3.3 V. Motor inrush and
  reverse-braking currents exceed that, so the driver chopped (brake for 20 µs,
  re-drive) and held the current at ITRIP, and IPROPI clamped at VREF. That
  masks the current signature of the motor stopping. Size RIPROPI so that
  ITRIP is above the stall/plugging current and VIPROPI stays inside the ADC
  range (≤ VM − 1.25 V), or give VREF its own voltage.
- **The zero-speed signature depends on the braking mode.**
  - Reverse drive (plugging): I = (V + E)/R. At standstill I = V/R (stall
    current), not 0, and current keeps falling as the motor spins up in reverse.
    A usable reference: the stall current measured at every motor start (motor
    at rest), through the same IPROPI → ADC path, which cancels the offset.
  - Short brake (both low sides on): I = E/R, so I → 0 at standstill. IPROPI
    reports this (only the low side with drain→source current is mirrored,
    and in brake one low side always conducts that way).
  - Coast (Hi-Z): IPROPI reads nothing. Back-EMF must be measured on the
    terminals, as the DRV8833 firmware does.
