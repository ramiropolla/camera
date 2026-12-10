# ULN2003LV — 7-channel low-voltage relay/inductive-load sink driver (TI)

Source: `../pdfs/uln2003lv.pdf` (SLRS059B, June 2015).

## Key numbers

- Outputs and COM to GND: 8 V max (recommended and absolute).
- Inputs: 5.5 V max. Logic high ≥ 1.65 V, low ≤ 0.4 V (3.3 V CMOS fine).
  Internal pull-down 300 kΩ typ (210–390 kΩ) and a ~9 ns RC filter on each
  input. ON input current 12 µA typ at 3.3 V.
- Sink current per channel: 100 mA at VIN = 3.3 V, 140 mA at 5 V.
- VOL at VIN = 3.3 V: 0.17 V typ / 0.24 V max at 50 mA; 0.36 / 0.49 V at
  100 mA.
- GND pin total: 1.0 A (TJ < 100 °C). SOIC-16: RθJA 112 °C/W, 0.58 W at
  85 °C.
- Free-wheeling diodes: common cathode on COM, VF 1.2 V at 140 mA peak.
  Not rated for continuous current: fine for relay coils (flyback at coil
  current, a few ms).
- Propagation: tPHL 25 ns, tPLH 45 ns at 3.3 V.

## Pinout (SOIC-16 D, TSSOP-16 PW)

IN1–IN7 = pins 1–7, GND = 8, COM = 9, OUT7–OUT1 = pins 10–16 (OUT1 on 16,
opposite IN1). Same pinout as the ULN2003A (KiCad
`Transistor_Array:ULN2003A`).

## Use here

Relay coil drivers on the fixture side: IN1–IN5 from RP2040 GP6–GP8,
GP14, GP15 (3.3 V); OUT1–OUT5 to the HK4100F coil low ends; COM to 5V_USB
(coil supply). Replaces discrete MOSFETs, gate pull-downs and flyback
diodes. Relay coil current 30–72 mA depending on the coil variant: VOL
≈ 0.15–0.25 V. Unused IN6/IN7 can float (internal pull-downs).
