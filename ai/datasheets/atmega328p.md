# ATmega328P — 8-bit AVR, 32 KB flash, 2 KB SRAM, 1 KB EEPROM

Source: `../pdfs/ATmega48A-PA-88A-PA-168A-PA-328-P-DS-DS40002061B.pdf`
(Microchip DS40002061B, 2020; covers ATmega48A…328P, only the 328P is
summarized here). Page numbers below are the datasheet's own.

## Key numbers

- VCC 1.8–5.5 V. Abs max: VCC 6.0 V; any pin except RESET −0.5 V to
  VCC + 0.5 V; RESET −0.5 to +13 V; 40 mA DC per I/O pin; 200 mA through the
  VCC/GND pins.
- Signature 0x1E 0x95 0x0F (the non-P ATmega328 is 0x1E 0x95 0x14).
- Temperature −40 to 85 °C (ch. 29) or −40 to 105 °C (ch. 30).
- Supply current (Table 29-8, 25 °C, "minimizing power" settings):
  active 4 MHz / 3 V 1.7 mA typ, 2.5 mA max; active 8 MHz / 5 V 5.2 mA typ,
  9 mA max. Idle 4 MHz / 3 V 0.3 mA typ. Power-down 3 V: 0.1 µA typ / 2 µA
  max (WDT off), 4.2 µA typ / 8 µA max (WDT on). Power-save with 32 kHz TOSC,
  3 V: 0.9 µA.
- Typical curves (Fig. 31-333/336): **8 MHz ≈ 3.0 mA at 3.0 V, ≈ 3.5 mA at
  3.3 V, ≈ 4.0 mA at 4.0 V, ≈ 4.3 mA at 4.2 V** (internal RC; an external
  crystal adds the oscillator current, more for full swing).
- Peripheral current at 3 V / 4 MHz (Table 31-15): ADC 62 µA, TIM1 41 µA,
  TIM2 51 µA, TIM0 14 µA, USART0 22 µA, SPI 44 µA, TWI 47 µA. Turn unused
  ones off via PRR.

## Speed grade (safe operating area, §29.3)

Max frequency is linear in VCC between the corners 4 MHz @ 1.8 V,
10 MHz @ 2.7 V, 20 MHz @ 4.5 V:

- 1.8–2.7 V: fmax = 4 + (VCC − 1.8) × 6.67 MHz/V
- 2.7–4.5 V: fmax = 10 + (VCC − 2.7) × 5.56 MHz/V

| VCC | fmax |
|---|---|
| 2.4 V | 8.0 MHz (minimum VCC for 8 MHz) |
| 2.7 V | 10 MHz |
| 3.0 V | 11.7 MHz |
| 3.3 V | 13.3 MHz |
| 4.2 V | 18.3 MHz |
| 4.5 V | 20 MHz |

8 MHz has margin over the whole 3.0–4.2 V cell range, and still at the
lowest 2.7 V BOD trip point (2.5 V min → 8.7 MHz).

## Brown-out detector (Table 29-12, Extended fuse BODLEVEL[2:0])

| BODLEVEL | VBOT min / typ / max |
|---|---|
| 111 | disabled (default) |
| 110 | 1.7 / 1.8 / 2.0 V |
| 101 | 2.5 / 2.7 / 2.9 V |
| 100 | 4.1 / 4.3 / 4.5 V |
| 0xx | reserved |

Hysteresis 50 mV, min brown-out pulse tBOD 2 µs. BOD draws current in all
sleep modes unless disabled by software (BODS/BODSE in MCUCR, power-down and
power-save only). POR: 1.1–1.6 V rising, 0.6–1.6 V falling; VCC slope
0.01–10 V/ms; POR only re-arms after VCC fell below VPOT(falling).

## Pinout (TQFP-32, top view)

| Pin | Name | Alt functions | Pin | Name | Alt functions |
|---|---|---|---|---|---|
| 1 | PD3 | INT1, OC2B, PCINT19 | 17 | PB5 | SCK (ISP), PCINT5 |
| 2 | PD4 | T0, XCK, PCINT20 | 18 | AVCC | ADC / PC0–3 / ADC6–7 supply |
| 3 | GND | | 19 | ADC6 | analog only |
| 4 | VCC | | 20 | AREF | ADC reference |
| 5 | GND | | 21 | GND | |
| 6 | VCC | | 22 | ADC7 | analog only |
| 7 | PB6 | XTAL1, TOSC1, PCINT6 | 23 | PC0 | ADC0, PCINT8 |
| 8 | PB7 | XTAL2, TOSC2, PCINT7 | 24 | PC1 | ADC1, PCINT9 |
| 9 | PD5 | OC0B, T1, PCINT21 | 25 | PC2 | ADC2, PCINT10 |
| 10 | PD6 | OC0A, AIN0, PCINT22 | 26 | PC3 | ADC3, PCINT11 |
| 11 | PD7 | AIN1, PCINT23 | 27 | PC4 | ADC4, SDA, PCINT12 |
| 12 | PB0 | ICP1, CLKO, PCINT0 | 28 | PC5 | ADC5, SCL, PCINT13 |
| 13 | PB1 | OC1A, PCINT1 | 29 | PC6 | RESET, PCINT14 |
| 14 | PB2 | OC1B, SS, PCINT2 | 30 | PD0 | RXD, PCINT16 |
| 15 | PB3 | OC2A, MOSI (ISP), PCINT3 | 31 | PD1 | TXD, PCINT17 |
| 16 | PB4 | MISO (ISP), PCINT4 | 32 | PD2 | INT0, PCINT18 |

- ADC6/ADC7 (TQFP/VQFN only): analog inputs only, no digital buffer, no
  pullup, no DIDR bit, powered from AVCC.
- AVCC powers the ADC, PC0–PC3 and ADC6–7. PC4–PC6 run from VCC.
- Comparator inputs: AIN0 = PD6 (shared with OC0A), AIN1 = PD7; ADC mux can
  replace AIN1 (ACME).
- Only INT0 (PD2) and INT1 (PD3) have edge-selectable external interrupts;
  every other pin has only pin-change interrupts (PCINT, any edge, one vector
  per port).

## Power pins and decoupling

- Two VCC/GND pairs (4/3, 6/5) plus GND 21 next to AVCC/AREF. The datasheet
  gives no decoupling values for VCC; the usual practice is 100 nF per VCC pin
  at the pin plus bulk on the rail.
- AVCC must stay within VCC ± 0.3 V (absolute 1.8–5.5 V), must be connected
  even when the ADC is unused, and with the ADC in use should be fed through
  an LC filter: **10 µH series from VCC + 100 nF to GND** (Fig. 24-9).
- AREF: capacitor to GND only (100 nF typical) when using the internal AVCC
  or 1.1 V reference. Never drive AREF with an external source while
  REFS selects AVCC or 1.1 V: they short. RREF (external ref input) 32 kΩ.
- Analog tracks short, over an analog ground area, away from switching
  digital lines. Don't toggle PC0–PC3 as outputs during conversions.

## Clock (ch. 9)

CKSEL[3:0]: 1111–1000 low-power crystal, 0111–0110 full-swing crystal,
0101–0100 32 kHz crystal, 0011 128 kHz RC, 0010 calibrated 8 MHz RC,
0000 external clock.

- **Default as shipped**: internal 8 MHz RC, CKDIV8 programmed → **1 MHz**,
  SUT = 10 (slow rise). ISP must clock SCK ≤ fCK/4 (low and high > 2 CPU
  cycles each) → ≤ 250 kHz on a virgin part.
- Crystal caps C1 = C2, 12–22 pF for both oscillator types (minus stray
  capacitance; follow the crystal's CL).
- **Low-power crystal** (reduced XTAL2 swing, lowest current, more noise
  sensitive, can't drive other clock inputs): CKSEL3:1 = 110 for 3–8 MHz,
  111 for 8–16 MHz. 8 MHz sits on the boundary; 111 (more gain) is the safe
  pick.
- **Full-swing crystal** (rail-to-rail XTAL2, better in noisy environments,
  more current, **VCC 2.7–5.5 V only**): CKSEL3:1 = 011, 0.4–20 MHz.
- Start-up with a crystal (CKSEL0 = 1): SUT 01 = 16K CK + 14 CK (BOD
  enabled), 10 = 16K CK + 14 CK + 4.1 ms (fast-rising power), 11 = 16K CK +
  14 CK + 65 ms (slowly rising power). The 4.1/65 ms delays are 4.3/69 ms at
  3 V. Without BOD, don't drop the delay.
- Internal RC: 8.0 MHz ± 10 % factory calibrated (3 V, 25 °C); ± 1 % after
  user calibration via OSCCAL over 1.8–5.5 V, −40–85 °C. Too loose for
  reliable UART without calibration.
- CKOUT outputs the system clock on PB0.

Low-fuse values for an 8 MHz crystal, CKDIV8 and CKOUT unprogrammed:

| Oscillator | Start-up | CKSEL | SUT | Low fuse |
|---|---|---|---|---|
| Low-power, 8–16 MHz | slow rise, 65 ms | 1111 | 11 | 0xFF |
| Low-power, 8–16 MHz | BOD on, no delay | 1111 | 01 | 0xDF |
| Low-power, 3–8 MHz | slow rise, 65 ms | 1101 | 11 | 0xFD |
| Full swing | slow rise, 65 ms | 0111 | 11 | 0xF7 |
| Full swing | BOD on, no delay | 0111 | 01 | 0xD7 |

## Reset (ch. 11, Table 29-11)

- RESET threshold VRST 0.2–0.9 VCC; for guaranteed levels VIL2 ≤ 0.1 VCC,
  VIH2 ≥ 0.9 VCC. Minimum low pulse tRST **2.5 µs**; shorter pulses are not
  ensured to reset. Works without a running clock.
- Internal pullup RRST 30–60 kΩ. An external 10 kΩ pullup is common
  practice (not specified in this datasheet).
- After RESET rises past VRST, the part waits tTOUT (SUT/CKSEL) then the
  oscillator start-up count.
- Reset cause in MCUSR: PORF, EXTRF, BORF, WDRF.
- **RSTDISBL** turns PC6 into a weak I/O pin. Once programmed, ISP no longer
  works; only 12 V high-voltage (parallel) programming recovers the part.
  **DWEN** (debugWIRE) also takes over RESET and blocks ISP until disabled
  via debugWIRE.
- RESET tolerates up to 13 V, so the positive overshoot when a DTR coupling
  cap releases is harmless to the pin.
- DTR auto-reset (serial bootloader): 100 nF from the USB-serial DTR to
  RESET, with the RESET pullup. Not in the datasheet. With 10 kΩ, the low
  pulse lasts ~1 ms, far above tRST.

## ADC (ch. 24, Table 29-15)

- 10-bit SAR, 8 single-ended channels on TQFP (ADC0–5, ADC6, ADC7) plus
  temperature sensor (MUX 1000, needs 1.1 V ref, ~1 mV/°C, ± 10 °C), 1.1 V
  bandgap (MUX 1110) and GND (MUX 1111). No differential channels, no gain.
- Result = VIN × 1024 / VREF; input range GND..VREF (VREF − 1 LSB max code;
  inputs above VREF read ≈ 0x3FF). Pin abs max still VCC + 0.5 V.
- **References** (REFS1:0): 00 AREF pin, 01 AVCC (cap on AREF), 11 internal
  1.1 V (cap on AREF), 10 reserved. External VREF 1.0 V–AVCC.
- **Internal 1.1 V: 1.0 / 1.1 / 1.2 V min/typ/max (± 9 %)**, start-up
  40–70 µs, ~10 µA. Calibrate per chip for absolute readings. Discard the
  first conversion after switching reference; switching from AVCC down to
  1.1 V also has to discharge the AREF cap.
- Clock 50–200 kHz for full 10-bit resolution (spec allows up to 1 MHz with
  reduced accuracy). Prescaler (ADPS) ÷2, 2, 4, 8, 16, 32, 64, 128. At
  8 MHz: ÷64 → 125 kHz (full res), ÷32 → 250 kHz, ÷16 → 500 kHz.
- Conversion: 13 ADC clocks normal (S/H at 1.5), 25 for the first after ADEN
  (S/H at 13.5), 13.5 when auto-triggered (S/H 2 clocks after the trigger
  edge + 3 CPU clocks sync). At 125 kHz: 104 µs → 9.6 kSPS. Max 76.9 kSPS
  (1 MHz clock), 15 kSPS at full resolution.
- **Auto-trigger sources** (ADATE + ADTS[2:0] in ADCSRB): 000 free running,
  001 analog comparator, 010 INT0, 011 Timer0 compare A, 100 Timer0
  overflow, 101 Timer1 compare B, 110 Timer1 overflow, 111 Timer1 capture.
  The trigger resets the prescaler → fixed delay from the edge to S/H. The
  trigger flag must be cleared (or serviced) to get the next trigger.
- ADMUX changes take effect only between conversions; update ≥ 1 ADC clock
  after the trigger, or with ADATE/ADEN off. In free-running mode the
  conversion after a mux change still uses the old channel.
- **Input**: optimized for source impedance ≤ 10 kΩ. S/H 14 pF behind
  1–100 kΩ; RAIN 100 MΩ; input bandwidth 38.5 kHz. Remove content above
  fADC/2 with an RC. For high-impedance dividers put a cap at the pin so the
  S/H charge comes from it.
- Accuracy (VREF = 4 V, VCC = 4 V, 200 kHz): INL 0.5 LSB, DNL 0.25 LSB, gain
  2 LSB, offset 2 LSB, absolute 2 LSB (4.5 LSB at 1 MHz). No figures are
  given for the 1.1 V reference; at 1.1 V one LSB is 1.07 mV, so the offset
  error becomes a larger fraction of full scale.
- Noise reduction: ADC Noise Reduction sleep (or Idle) starts the conversion
  once the CPU halts; requires single conversion mode and ADIE.
- DIDR0 disables digital buffers on ADC0–5 (saves power on analog pins).
- PRADC must be 0 to use the ADC. Turn ADEN off before sleeping deeper than
  Idle/ADC-NR or it keeps drawing current.

## USART0 (ch. 20)

- Normal: BAUD = fOSC / (16 (UBRR + 1)). Double speed (U2X0 = 1):
  BAUD = fOSC / (8 (UBRR + 1)).
- Recommended max receiver baud error for 8 data bits, no parity (Tables
  20-2/20-3): ± 2.0 % (U2X = 0), ± 1.5 % (U2X = 1). The budget covers both
  ends' errors combined.

fOSC = 8.0000 MHz (Table 20-6):

| Baud | UBRR U2X=0 | Error | UBRR U2X=1 | Error |
|---|---|---|---|---|
| 9600 | 51 | 0.2 % | 103 | 0.2 % |
| 19.2k | 25 | 0.2 % | 51 | 0.2 % |
| 38.4k | 12 | 0.2 % | 25 | 0.2 % |
| 57.6k | 8 | −3.5 % | 16 | 2.1 % |
| 76.8k | 6 | −7.0 % | 12 | 0.2 % |
| 115.2k | 3 | 8.5 % | 8 | −3.5 % |
| 230.4k | 1 | 8.5 % | 3 | 8.5 % |
| 250k | 1 | 0.0 % | 3 | 0.0 % |
| 500k | 0 | 0.0 % | 1 | 0.0 % |
| 1M | – | – | 0 | 0.0 % |

**115200 is unusable at 8 MHz** (−3.5 % best, above the ± 1.5 % U2X budget).
Use 38400/76800 (U2X) or 250k/500k/1M (exact).

## Timers and PWM pins

| Timer | Width | PWM pins | Prescaler N |
|---|---|---|---|
| Timer0 | 8 bit | OC0A PD6, OC0B PD5 | 1, 8, 64, 256, 1024 |
| Timer1 | 16 bit | OC1A PB1, OC1B PB2 | 1, 8, 64, 256, 1024 |
| Timer2 | 8 bit (async capable) | OC2A PB3, OC2B PD3 | 1, 8, 32, 64, 128, 256, 1024 |

- 8-bit fast PWM: f = fclk / (N × 256); phase-correct: f = fclk / (N × 510).
  With TOP = OCRxA (modes 7/5) only OCxB remains as a PWM output.
- Timer1 fast PWM: f = fclk / (N × (1 + TOP)), TOP = 0xFF/0x1FF/0x3FF/ICR1/
  OCR1A; phase-correct: f = fclk / (2 × N × TOP).
- At 8 MHz, N = 1: 8-bit fast PWM 31.25 kHz; Timer1 with ICR1 = 399 → 20 kHz
  at 400 steps.
- OC2A shares PB3 with MOSI; T1 input shares PD5 with OC0B.
- Timer0 Compare A / overflow and Timer1 Compare B / overflow / capture can
  auto-trigger the ADC (see above).

## I/O electrical (Table 30-1, common DC characteristics)

| Parameter | Spec | at 3.0 V | at 4.2 V |
|---|---|---|---|
| VIL (I/O) | ≤ 0.3 VCC (VCC ≥ 2.4 V) | 0.9 V | 1.26 V |
| VIH (I/O) | ≥ 0.6 VCC | 1.8 V | 2.52 V |
| VIL1 / VIH1 XTAL1 | 0.1 / 0.7 VCC | 0.3 / 2.1 V | |
| VIL2 / VIH2 RESET | 0.1 / 0.9 VCC | 0.3 / 2.7 V | 0.42 / 3.78 V |
| VOL @ 10 mA, 3 V | ≤ 0.6 V (85 °C) | | |
| VOH @ −10 mA, 3 V | ≥ 2.3 V (85 °C) | | |

- Test conditions are 10 mA at 3 V / 20 mA at 5 V; pins can do more but VOH/VOL
  are then unspecified. Abs max 40 mA per pin.
- Sum of IOH ≤ 150 mA per group: {PC0–5, PD0–4, ADC7, RESET} and {PB0–5,
  PD5–7, ADC6, XTAL1, XTAL2}.
- Sum of IOL ≤ 100 mA per group: {PC0–5, ADC6, ADC7}, {PB0–5, PD5–7, XTAL1,
  XTAL2}, {PD0–4, RESET}.
- Input leakage ≤ 1 µA (5.5 V). Pullup RPU 20–50 kΩ (PUD in MCUCR disables
  all). RESET pullup 30–60 kΩ.
- Analog comparator offset < 15 mV typ, 60 mV max (VCC < 3.6 V, Vin < 0.5 V);
  propagation 750 ns at 2.7 V.
- All pins tri-state during reset.

## ISP (serial programming, §28.8)

- Pins: MOSI PB3, MISO PB4, SCK PB5, RESET held low, plus VCC/GND. AVCC
  must be powered (VCC ± 0.3 V).
- A valid clock per CKSEL must be running: a crystal-fused part needs its
  crystal. SCK low and high each > 2 CPU clocks (fCK < 12 MHz) → SCK ≤
  fCK/4 (2 MHz at 8 MHz, 250 kHz at the 1 MHz default).
- Power up with RESET and SCK low (or pulse RESET high ≥ 2 CPU clocks after
  SCK goes low), wait ≥ 20 ms, send Programming Enable (0x53 echo).
- SPIEN is not writable over ISP. Fuses are latched on entering programming
  mode and at power-up. Chip erase does not touch fuses.
- Keep loads on PB3–PB5 light (series resistors if they also drive other
  circuits) so the programmer can override them.

## Fuses (ATmega328P; 0 = programmed)

| Byte | Bit 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 | Default |
|---|---|---|---|---|---|---|---|---|---|
| Low | CKDIV8=0 | CKOUT=1 | SUT1=1 | SUT0=0 | CKSEL3=0 | CKSEL2=0 | CKSEL1=1 | CKSEL0=0 | 0x62 |
| High | RSTDISBL=1 | DWEN=1 | SPIEN=0 | WDTON=1 | EESAVE=1 | BOOTSZ1=0 | BOOTSZ0=0 | BOOTRST=1 | 0xD9 |
| Ext | – | – | – | – | – | BODLEVEL2=1 | BODLEVEL1=1 | BODLEVEL0=1 | 0xFF |

- Boot section (BOOTSZ1:0): 11 = 256 words @ 0x3F00, 10 = 512 @ 0x3E00,
  01 = 1024 @ 0x3C00, 00 = 2048 @ 0x3800 (word addresses). BOOTRST = 0 jumps
  to the boot section on reset. Optiboot-style 256-word loader: high fuse
  0xDE. NRWW section is 0x3800–0x3FFF.
- BOD at 2.7 V: extended fuse 0xFD (upper bits read back as 1; some tools
  show 0x05).
- Lock bit LB1 freezes fuses; program fuses before lock bits.

## Notes for 3.0–4.2 V at 8 MHz

- 8 MHz is inside the speed grade down to 2.4 V. BODLEVEL 101 (2.7 V) is the
  matching brown-out level and lets the crystal start-up delay go (SUT 01).
- Full-swing crystal mode needs VCC ≥ 2.7 V: fine for the cell range, but
  stops guaranteeing oscillation below it.
- Pin abs max is VCC + 0.5 V. Anything driving pins while the MCU is
  unpowered or at a lower rail (a USB-serial chip powered from USB, a 5 V ISP
  programmer when the cell sits at 3.0 V) back-feeds VCC through the clamp
  diodes or overstresses the pin.
- I/O thresholds scale with VCC: VIH is 2.52 V at 4.2 V. A 3.3 V logic high
  still passes, with less margin than at 3.0 V.
- The 1.1 V reference does not track VCC, so ADC readings stay valid as the
  cell discharges; AVCC as reference would not.
