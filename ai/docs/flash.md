# Flash redesign: constant-current buck

Proposal from 2026-12-26, **on hold until the existing flash is measured**.
Nothing is ordered. Replaces the direct capacitor discharge of `../flash_smd`.

## Problem

`flash_smd` puts the COB LED straight across 4700 µF charged to ~33 V. The LED
stops conducting around 27–28 V (typical for this kind of COB, not measured),
so ~70% of the stored energy never reaches it, and the light fades during the
flash.

## Proposed circuit

- **Boost:** the same UC3843 circuit, set to 58 V. RFBH 330 kΩ and RFBL 15 kΩ
  (1%) with the 10 kΩ trimmer give ~35–59 V, which stays under the capacitor's
  63 V. Q1 and D1 must be rated for 100 V.
- **Buck:** capacitor+ → LED → inductor → low-side MOSFET → sense resistor →
  GND, with the freewheel diode from the MOSFET drain to capacitor+.
- **Buck controller:** HV9910B in constant off-time mode (RT between RT and
  GATE). RT 28 kΩ gives 2 µs. The trigger drives PWMD (high ≥ 2.0 V). Supply
  VIN from 12 V. Needs a MOSFET with low gate charge: < 15 nC above 100 kHz.

100 V on the capacitor would use more of its energy, but is a shock hazard and
needs 150 V parts. 58 V stays under 60 V DC.

`../flash_coil` becomes this buck if its diode's anode moves from the
LED/inductor node to the MOSFET drain: usable for a bench test.

## Measure first

The LED model, voltage and current are not recorded. The user recalls
overdriving it at ~300 W for a few milliseconds. From 33 V down to 28 V the
capacitor releases only ~0.7 J, so 300 W can't have lasted 5 ms at that
setting: it was a peak, a ~2 ms flash, or a higher trimmer setting.

Scope one flash on the current board, and note the flash duration:

- Capacitor voltage before and after (V1, V2): energy = ½ · C · (V1² − V2²).
- Its slope at the start: peak current = C · dV/dt (8 A is ~1.7 V/ms).
- LED voltage: one channel on each LED terminal, subtracted, probe grounds on
  board GND. A probe ground on LED− shorts the MOSFET.

C is 4700 µF ± 20%, which carries into both results.

## Values for the two LED assumptions

| | 100 W (33 V, 3 A) | 300 W (~36 V, ~8 A) |
|---|---|---|
| Flash capacitor, 63 V, 58 → 42 V | 680 µF for 5 ms | ~830 µF for 2 ms, ~1000 µF for 2.5 ms, ~2100 µF for 5 ms |
| Buck inductor | SRP1265A-470M (Isat 9.5 A) | SRP1265A-330M (Isat 11 A) |
| Buck MOSFET | IRLR120NTRPBF | FDD86102LZ |
| Sense resistor | 68 mΩ | ~27 mΩ, pulse-rated 2512 |
| Hand-wound buck coil | 2 stacked T50-26, 40 turns of 0.5 mm: 106 µH, 61 µH at 3 A | not usable: ~20 µH at 8 A |

Capacitor sizes assume 90% buck efficiency. Sense resistor = 0.25 V /
(LED current + half the ripple).

## Parts (Mouser, stock checked 2026-12-26)

Prices are from mouser.ca, in CAD.

| Use | Part | Price | Note |
|---|---|---|---|
| Buck controller | HV9910BNG-G | 1.96 | SOIC-16; the SOIC-8 HV9910BLG-G is out of stock |
| Buck MOSFET | IRLR120NTRPBF / FDD86102LZ | 1.67 / 3.72 | not IPD90N10S4-06: 52 nC gate charge |
| Buck inductor | SRP1265A-470M / -330M | 2.55 | |
| Capacitor 680 µF 63 V | EEU-FC1J681 | 3.04 | 16 × 25 mm, 7.5 mm pitch; the S suffix is 18 × 20 mm |
| Boost inductor | SRR1210-101M | 1.80 | Isat 2.2 A; or a hand-wound T50-26 |
| Diodes, 100 V | V10P10-M3/86A | 1.96 | or a leftover SK1010 |
| Boost controller | UC3843BD1R2G | 1.02 | if none left over |
| Boost MOSFET, 100 V | IPD90N10S406ATMA1 | 4.39 | if none left over |

Also needed: 2.2 µF for the HV9910B VDD, 1 µF 100 V across the 58 V rail at the
buck. The user has CH224K, T50-26 cores and enamelled wire left over.

## Check on the first board

- Overshoot of the 58 V rail at power-up and after a flash: only 5 V of margin,
  and the boost compensation was never calculated. 55 V gives more margin.
- Sense resistor voltage: a ramp that curves sharply upward means the inductor
  saturates.
- USB-C PD restarts: a smaller capacitor may help at plug-in, where 12 V
  charges it through L1 and D1 with no current limit.
