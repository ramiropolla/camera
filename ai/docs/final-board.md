# Expected final board

Written 2026-12-25, before any `drive_test` measurement. This is a prediction
to test against, not a set of decisions (those are in `decisions.md`).

## Prediction

- **Power: VBAT direct**, no converter, PWM duty scaled by the battery
  voltage. The bridge has to PWM anyway to hold the solenoid. A roll uses only
  ~4 mAh (~1 A for 15 s), so the cell can stay well charged and boosting
  hardly matters.
- **Runner-up: TPS63802 at 3.3 V.** It wins if battery dips disturb the MCU or
  PWM noise spoils the IPROPI readings.
- **Braking:** full reverse until IPROPI falls to the stall current measured
  at motor start, then short brake. The stop must be repeatable, not exact: a
  constant overshoot shifts every frame equally.
- **Solenoid:** full pull-in for 10–20 ms, then hold at about a third of the
  current. This should fix most of the flash-mode slowdown.
- **Board:** ~14 × 48 mm, 4 layers, parts on both sides, camera wires
  soldered. The XH battery connector is the tightest fit. Buttons and LEDs
  probably go on wires, since the battery door covers the board.
- **Speed:** ~3 fps in photo mode, 4–5 fps in flash mode.
- **Main risk:** mechanics (film drag along the roll, gear backlash, sensor
  differences), worst on the half-frame cameras.

## Circuit with VBAT direct

No regulator, not even for the MCU: the CH32V006 takes 2.4–5.5 V with its ADC.

- **MCU supply filter:** ~10 Ω + 10 µF at VDD.
- **DRV8411A VREF:** two-resistor divider from VM. Limit: 3.6 V, or VM when
  VM is below 3.6 V.
- **ADC:** its reference is VDD, which follows the battery. Measure the
  internal 1.2 V reference to get VDD, also for the PWM scaling; no pin
  needed. Known from the CH32V003, to confirm for the CH32V006.
- **Weak point:** a nearly empty cell. A 2 A peak at 3.0 V could pull VDD near
  2.4 V. Refuse to start a roll below ~3.3 V. An LDO for the MCU would not
  help, since its input dips too.

### Battery switch

The lens contacts can't carry 2 A, so they switch the gate of a P-MOSFET
(DMP2035U, SOT-23). With a converter, they drive its EN and the MOSFET is not
needed.

```
cell + --+------ S  DMP2035U  D --+-- VM (DRV8411A, bulk caps, MCU)
         |            G           |
         +--- 1M -----+--- 10n ---+
                      |
                     100k
                      |
                 lens contacts (closed = lens open)
                      |
                     GND
```

- **Off:** the gate resistors draw nothing; IDSS is 1 µA max (25 °C, 20 V).
  **On:** ~4 µA in the gate resistors.
- **RDS(on)** at 2.5 V gate drive: 30 mΩ typical, 45 mΩ max, so 60–90 mV at
  2 A. VGSS ±10 V.
- **Soft start:** the 10 nF gives a ~1 ms ramp, under 1 A into ~200 µF.
  Turn-off takes tens of ms.
- **No reverse-battery protection:** the body diode conducts. The keyed XH
  plug covers that.
- **Contacts that open with the lens:** contacts between gate and cell +, 1 MΩ
  from gate to GND, no 100 kΩ. Recalculate the 10 nF for the 1 MΩ.
