# drive_test: MCU pin reorder for routing

Goal: reorder the ATmega328P (U8) nets, and the RP2040-Zero (A1) pins that
face it, so the board routes with few crossings.

## Layout

U8 stays at rotation 0 (pins 32–25 along the top, left to right). Rotating it
doesn't help: the DRV inputs already face down and the crystal is out of the
way on the left.

- **Top (RP2040):** RESET, VBAT_ADC, VM_ADC, ISP, UART.
- **Right:** TRIG loop TP22, then BEMF2, BEMF1 and IPROPI parts, top to
  bottom.
- **Bottom:** film connector on the left, DRV8411A (U7) in the middle (its
  inputs face U8), flash connector on the right.
- **Left:** crystal, spare-pin test loops.

Fixed in hardware: RESET (29), UART (30/31), ISP (15–17), crystal (7/8),
ADC6/ADC7 (19/22, analog input only), motor/solenoid PWM on OC0A/OC0B (10/9)
and OC1A/OC1B (13/14).

## Pin changes

In `gen/design.py`, the regenerated schematic and `handoff.md`. Not yet on
the board as of 2026-12-24 (needs the user's "Update PCB from Schematic").

ATmega328P (U8):

| Pin | Was | Now | Why |
|---|---|---|---|
| 2 (PD4) | TRIG | FILM | exits left, avoids the AIN pair |
| 9 (PD5) / 10 (PD6) | AIN2 / AIN1 | AIN1 / AIN2 | DRV input order |
| 11 (PD7) | FILM | NFAULT | faces the DRV |
| 13 (PB1) / 14 (PB2) | BIN1 / BIN2 | BIN2 / BIN1 | DRV input order |
| 19 (ADC6) / 22 (ADC7) | BEMF1 / BEMF2 | IPROPI_A / IPROPI_B | order of the parts on the right |
| 23 (PC0) / 24 (PC1) | IPROPI_A / IPROPI_B | BEMF1 / BEMF2 | same |
| 25 (PC2) | VBAT_ADC | TRIG | TP22 is on the right |
| 26 (PC3) | VM_ADC | SPARE_PC3 (TP24) | |
| 27 (PC4) | SPARE_PC4 | VM_ADC | top-row order |
| 28 (PC5) | SPARE_PC5 | VBAT_ADC | top-row order |
| 32 (PD2) | NFAULT | SPARE_PD2 (TP23) | near the spare test loops |

FLASH stays on 12 (PB0), SPARE_PD3 on 1 (TP37). FILM and NFAULT use
pin-change interrupts (PCINT20, PCINT23).

RP2040-Zero (A1), hardware SPI0 for ISP and UART1 for the DUT UART:

| Pin | Was (DUT signal) | Now (DUT signal) |
|---|---|---|
| GP5 | RESET | DUT_TXD (UART1 RX) |
| GP4 | MISO | DUT_RXD (UART1 TX) |
| GP3 | MOSI | MOSI (SPI0 TX) |
| GP2 | SCK | SCK (SPI0 SCK) |
| GP1 | DUT_TXD | RESET (GPIO, through Q1) |
| GP0 | DUT_RXD | MISO (SPI0 RX) |

Top-row placement, left to right: TXD, RXD, VBAT_ADC, VM_ADC, MOSI, SCK,
RESET, MISO. R38–R42 and Q1/R43 follow that order.

## Crossings that remain

- **ISP:** leaves U8's bottom-right corner and passes the right-side signals.
  Put vias just inside pins 15–17, under U8, and run all three up on B.Cu.
- **RESET:** crosses MOSI and SCK near the RP2040, on F.Cu over their B.Cu
  tracks.
- **FLASH and NFAULT:** each crosses the BIN pair.
- **IPROPI_A/B:** leave the DRV between the AIN and BIN pins, so they cross
  the BIN pair.
