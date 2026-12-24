# drive_test: MCU pin reorder for routing

Goal: reorder the ATmega328P (U8) nets, and the RP2040-Zero (A1) pins that
face it, so the board routes with few crossings. The user applies this a few
steps at a time and says which step comes next.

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

## Done

In `gen/design.py`, the regenerated schematic and `handoff.md`. Not yet on
the board as of 2026-12-24 (needs the user's "Update PCB from Schematic").

| Pin | Was | Now |
|---|---|---|
| 9 (PD5) / 10 (PD6) | AIN2 / AIN1 | AIN1 / AIN2 |
| 13 (PB1) / 14 (PB2) | BIN1 / BIN2 | BIN2 / BIN1 |
| 19 (ADC6) / 22 (ADC7) | BEMF1 / BEMF2 | IPROPI_A / IPROPI_B |
| 23 (PC0) / 24 (PC1) | IPROPI_A / IPROPI_B | BEMF1 / BEMF2 |

## Proposed, not applied

Suggestions; the user has not decided on these.

### 1. Top-side ADC and TRIG

| Pin | Now | Proposed | Why |
|---|---|---|---|
| 28 (PC5) | SPARE_PC5 | VBAT_ADC | RESET, VBAT, VM in order, left to right |
| 27 (PC4) | SPARE_PC4 | VM_ADC | same |
| 26 (PC3) | VM_ADC | spare | |
| 25 (PC2) | VBAT_ADC | TRIG | TP22 is on the right |

### 2. FILM and nFAULT

Needs pin 2 free, so TRIG has to move first (step 1).

| Pin | Now | Proposed | Why |
|---|---|---|---|
| 2 (PD4) | TRIG | FILM | exits left, avoids the AIN pair |
| 11 (PD7) | FILM | NFAULT | faces the DRV |
| 32 (PD2) | NFAULT | spare | near the spare test loops |

Both signals then use pin-change interrupts (PCINT20, PCINT23). FLASH stays
on 12 (PB0) and PD3 stays spare. The spares become PD2, PD3 and PC3, so the
`SPARE_PC4`/`SPARE_PC5` nets on TP23/TP24 need renaming.

### 3. RP2040 pins and top-row order

TXD/RXD sit left of RESET on U8, so the order that matches it is TXD, RXD,
RESET, VBAT_ADC, VM_ADC, SCK, MISO, MOSI. The same six RP2040 pins can follow
it, leaving the relay and EN pins alone:

| RP2040 pin | Now (DUT signal) | Proposed (DUT signal) |
|---|---|---|
| GP5 | RESET | DUT_TXD (UART1 RX) |
| GP4 | MISO | DUT_RXD (UART1 TX) |
| GP3 | MOSI | RESET (through Q1) |
| GP2 | SCK | SCK |
| GP1 | DUT_TXD (UART0 RX) | MISO |
| GP0 | DUT_RXD (UART0 TX) | MOSI |

- R38–R42 and Q1/R43 have to be placed in the same order.
- ISP must be bit-banged: these pins don't match the RP2040's hardware SPI.
  An off-the-shelf ISP firmware needs its pins remapped, so the GP2–GP4 note
  in `decisions.md` (2026-12-18) would change.

## Crossings that remain with everything applied

- **ISP:** leaves U8's bottom-right corner and passes the right-side signals.
  Put vias just inside pins 15–17, under U8, and run all three up on B.Cu.
- **FLASH and NFAULT:** each crosses the BIN pair.
- **IPROPI_A/B:** leave the DRV between the AIN and BIN pins, so they cross
  the BIN pair.

## Applying a step

1. Edit the U8 pin map in `drive_test/gen/design.py` (A1's map for step 3).
2. Run `drive_test/gen/build.sh`. It doesn't touch the board. Symbols on the
   MCU sheet may shift when label widths change; that is only cosmetic.
3. Export the netlist to a scratch directory and check the moved nets.
4. Update the pin lists in `handoff.md` and the tables here.
