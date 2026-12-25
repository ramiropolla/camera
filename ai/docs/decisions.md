# Decisions

Newest first. Each entry: what was decided, why, and what is still open.

## 2026-12-25

- **Buy the DMP2035U now** (P-MOSFET, 20 pieces) as the final board's battery
  switch, in case VBAT direct wins. The regulator choice stays open. The
  expected circuit is in `final-board.md`.
- **Buttons, switch, LEDs and 0603 passives for the final board: bought
  later**, once the design settles which ones are needed.
- **Final-board battery connector: S2B-XH-A** (side entry, 2 pins). The cell
  stays swappable, and the plug is keyed, rated 3 A and crimpable with the
  user's kit. Any wired, protected 14500 can be fitted with an XH plug. Open:
  whether it fits the board. See `batteries.md`.
- **Final-board camera wires: not the current XH connectors**, for lack of
  space. Open: soldered directly or a smaller connector.
- **Final-board MCU: CH32V006F8U7** (QFN-20 3×3 mm, 62 KB flash, 8 KB RAM,
  12-bit ADC, 2.4–5.5 V with ADC). Runs from the motor rail, no crystal.
  CH32V006K8U7 (QFN-32) if more pins are needed. The F8P6 is the same chip in
  TSSOP-20, not found at LCSC.
- **Final-board signals** (15 of 18 pins, 17 with a serial port): motor PWM 2,
  solenoid PWM 2, motor and solenoid current (IPROPI) 2, film sensor, flash
  trigger, record button, photo/flash switch, mode LED, exposure button,
  exposure LEDs 2, SWIO. No battery voltage or nFAULT. Motor current also
  detects the end of the film (stall). Keeping back-EMF as well would take 2
  more pins: 19 with serial, which needs the K8U7.
- **Final-board exposure: four steps**, one button and two LEDs, one stop
  apart. Starting values: photo 5/10/20/40 ms, flash 0.6/1.2/2.5/5 ms. An LDR
  for automatic exposure may come later. The film moves ~150 mm/s at 4 fps, so
  a 5 ms flash smears the image by ~0.75 mm.
- **Parts come from LCSC and Mouser**, each part where it is cheaper, except
  the ATmega328P (see `todo.md`). Part search: the `pcbparts` MCP server
  (pcbparts.dev) has JLCPCB, Mouser and DigiKey stock and prices; mouser.be
  blocks automated access.
- **Inductors: Cjiang FTC404020S instead of Coilcraft XFL4020** (1.5, 1 and
  0.47 µH; ~$0.30 instead of $2.50–5.80). Similar resistance, saturation
  9.5 A or more. Own footprint with the maker's larger pads.
- **AP7362-HA-7 (U-DFN2030-8) instead of AP7362-SP-13.** LCSC and Mouser
  don't list the adjustable part in SO-8EP; Mouser stocks the DFN. Same pin
  numbers and divider. θJA is 85 °C/W instead of 52.8 °C/W.

## 2026-12-24

- **ATmega and RP2040 pins reordered for routing** (`pin-reorder.md`). ISP
  stays on the RP2040's hardware SPI (no bit-banging), at the cost of RESET
  crossing MOSI and SCK. The UART moves to UART1.

## 2026-12-18

- **No ISP header on drive_test** (J21 removed). The board needs the
  RP2040-Zero fixture to run anyway, and the fixture is the ISP programmer.
  If the fixture's own ISP code fails, an off-the-shelf AVR ISP firmware
  (e.g. ArduinoISP on the arduino-pico core) runs on the same pins (GP0, GP2,
  GP3), since they are a hardware SPI0 set.

## 2026-12-16

- **VM range 3.0–3.9 V on the test board.** Two lithium AA cells give up to
  ~3.6 V, so the cameras' motors and solenoids already ran above 3 V in
  normal use. Still don't overdrive the magnetics, but the limit is likely
  above 3.0 V, and a higher VM gives a higher frame rate. The final board
  will probably use 3.3 V, 3.6 V or VBAT direct with PWM. Measure frame
  rate, motor temperature after a 15 s burst, and braking accuracy at each
  voltage.
- **VM voltage jumpers** (J25–J29): one 2×2 header each on
  the TPS63020, TPS63802, AP61300, AP7362 and MCP1727 feedback dividers.
  Each jumper adds a resistor in parallel with the bottom resistor: none
  3.0 V, A 3.3 V, B 3.6 V, both ≈ 3.9 V. The MCP1727 becomes the
  adjustable MCP1727-ADJE/SN (same footprint, pin 7 = ADJ, 0.410 V).
  The AP61300, AP7362 and MCP1727 can't exceed VBAT: below their setpoint they pass
  VBAT minus their switch/pass resistance, so at 3.6 V they act as VBAT
  direct with a ceiling.
- **No DRV8411A current regulation.** VREF is fixed and ITRIP sits above
  every load current, so the chip never chops and IPROPI_A keeps its full
  range for braking. VREF = V3V0_MCU (3.0 V) and RIPROPI 4.7 kΩ on both
  bridges give ITRIP 3.2 A, just under the 4 A minimum OCP. The
  trimmer/PWM/VM selection on VREF and the RIPROPI jumpers are gone (VREF =
  VM would also exceed the 3.6 V VREF limit at VM 3.9 V). Supersedes the
  open "Solenoid drive" entry.
- **Solenoid pull-in and hold by PWM** on BIN1/BIN2 (Timer1), slow decay
  (drive/brake) so IPROPI_B reads the coil current throughout and a
  closed-loop hold current is possible. The motor PWMs on AIN1/AIN2
  (Timer0), also slow decay.
- **Flash mode sequence:** pull the solenoid in, drop to hold, then start
  the motor. No braking per frame: one ordinary brake at the end of the
  roll. Keeps the peak under the cell's 2 A.
- **PWM from VBAT direct** at 20–30 kHz, duty scaled by VBAT_ADC (ATmega
  1.1 V reference, calibrated per board; on the test board against the
  fixture's FIX_VBAT_ADC).

## 2026-12-11

- **VBAT current sense: INA180A3 + 10 mΩ, always fitted** (supersedes the
  INA181 entry of 2026-12-09). Still 1 V/A to TP4 and RP2040 GP28. 10 mΩ
  halves the series drop in the battery path (20 mV at 2 A); the larger
  zero-current error (±40 mA worst case) does not matter at motor and
  solenoid currents. Reverse current is dropped: a returned-energy bump
  shows on the VBAT/VM voltages, so the INA181's REF pin and its R2/R3
  option are not needed. The INA180 comes in pinouts A and B; the board
  uses A.

## 2026-12-10

- **KiCad 10.0.8** (AppImage) replaces KiCad 9 for all work. The generators
  write KiCad 10 files and take stock libraries from the AppImage.
- **drive_test board: 4 layers, routed by hand.** In1 GND plane, In2 VBAT
  plane, GND pours on F/B. Freerouting (2.6.0, Java 25) was tried on 2
  layers and dropped: it split the ground into ~40 islands and could not
  route around the DRV8411A. The user routes the board manually; Claude
  pre-routed only the switcher loops and exposed-pad/plane vias.
- **Relay drivers: one ULN2003LV** (COM/outputs to 8 V, 3.3 V inputs,
  ~0.2 V drop, flyback diodes and input pull-downs inside) instead of
  discrete MOSFETs/diodes. TPL7407L/LA rejected: COM needs ≥ 8.5/6.5 V.
- **HK4100F pinout from the tinytronics datasheet:** COM = pads 1/12,
  coil = 5/8, NO = 6, NC = 7 of `Relay_SPDT_HJR-4102`. NO/NC to be checked
  with a meter. COM is wired on pad 1 only; pad 12 (tied inside) is soldered
  but left unconnected.
- **Sixth VM source: TPS63802** (2 A buck-boost, 2 × 3 mm, no exposed pad):
  the likely regulator for the final AA-slot board if buck-boost wins, so
  the test board tests it directly. Relay K6 on RP2040 GP29.
- **Converter enables from the fixture:** RP2040 GP9–GP13 (bottom row,
  1×5 header) through 100 kΩ straight to each EN, 1 MΩ pull-downs. The
  board needs the fixture to run: no manual EN fallback. 100 kΩ keeps the
  current into EN clamps (rated VIN + 0.3 V) small when VBAT is absent. EN
  jumpers dropped.
- **Converters in forced PWM, no PFM tests.** On the final board the
  camera's lens switch (two wires added by the user; the original camera
  electronics are removed entirely) drives the converter EN: lens closed =
  everything off, nothing else on VBAT before the switch. With the lens
  open some idle draw is acceptable and fast response matters, so forced
  PWM. Mode jumpers J5/J6/J23 dropped: PS/SYNC (TPS63020) and MODE
  (TPS63802) tie straight to VBAT, with no option to go back to power
  save. The AP61300 EN sits on the fixture-driven R12/R13 divider at
  2.2 V (its forced-PWM level). Closing the lens mid-burst is the user's
  problem, not the board's. Measure each converter's idle input current in
  forced PWM once (multimeter, µA range).
- **Schematic as code.** `design.py` stays the source of the schematic,
  with literal references and name-derived UUIDs so edits give small diffs;
  the user may edit it too. The board is a hand-edited file once routing
  starts: schematic changes reach it through KiCad's "Update PCB from
  Schematic", never `build_pcb.sh`.
- **Board stays 100 × 80 mm:** JLCPCB charges the same up to 100 × 100 mm.

## 2026-12-09

- **Fixture controller: Waveshare RP2040-Zero on female headers**
  (removable; the user has two). It replaces the CH342 bridge, the CH32V003,
  the fixture 3.3 V LDO and the USB-C connector. Why: Chinese imports now
  carry a tariff that makes small orders impractical, and the CH342K and
  CH32V003 are China-only. One USB cable gives two CDC-ACM ports (TinyUSB
  composite): DUT UART passthrough (DTR pulses the DUT reset) and fixture
  commands. 3.3 V logic needs only series resistors toward the DUT, no level
  shifters. The RISC-V fixture project moves off this board. An Arduino Nano
  was rejected: one serial port and 5 V logic.
- **The fixture is also the DUT's ISP programmer** (SPI0 through series
  resistors). The 2×3 ISP header stays on the same nets (dropped on
  2026-12-18).
- **VM relay: HK4100F 5 V (tinytronics.nl).** Pinout from its datasheet;
  NO/NC still needs the multimeter check.
- **ATmega328P supply: three-position jumper, VBAT / VM / 3.0 V LDO from
  VBAT.** The LDO keeps the MCU regulated down to about 3.1 V VBAT and gives
  the ADC a stable VDD.
- **Scope access: Keystone test loops** on every signal in the test access
  list, several GND loops, and a GND loop paired with each source output
  and VM (TP29–TP34) at ground-spring distance for a short probe ground.
- **Trigger marker:** a spare ATmega pin on a test loop, toggled by the
  firmware at events (brake start, solenoid on) so scope captures trigger at
  the same point.
- **VBAT current sense: INA181 + shunt, optional** (superseded on
  2026-12-11; unpopulated = shunt bridged). Analog output to a test loop and an RP2040 ADC pin. INA181 over
  INA180 because its REF pin allows a mid-scale offset if reverse current
  ever needs to be seen; REF to GND by default. The user's ACS712 is too
  noisy, and the INA219/INA226/INA3221 modules are I²C-only with 0.1 Ω
  shunts.

## 2026-12-08

- **`ai/` is the new working tree; the repo root stays as-is.**
- **Next test board keeps the ATmega328P.** Fewer variables while the motor
  driver and power stage change. RISC-V comes later.
- **Motor driver direction: DRV8411A.** Its IPROPI current mirror should give
  speed/stop information with less per-camera calibration than the DRV8833 +
  back-EMF approach. Not yet validated; the earlier DRV8411A measurements and
  captures are lost and must be redone.
- **Power source: one 14500 Li-ion cell (3.0–4.2 V) in one AA slot; PCB in the
  other AA slot.**
- **Fabrication: JLCPCB bare boards, hand-soldered.**
- **Connectors: one 2-pin JST-XH (B2B-XH-A) per camera element** (motor,
  solenoid, film sensor), as on the earlier boards. The final board may change
  this if space is short.
- **Battery: protected 14500 cells only.** No cell protection on the board.
- **The next test board carries everything needed to run a full cycle**:
  motor, solenoid, film sensor input, and flash trigger output to the
  `flash_smd` board.
- **Flash trigger is driven straight from an MCU pin.** `flash_smd`'s trigger
  input (J2) goes to the LED MOSFET gate through 22 Ω, with a 10 kΩ pulldown.
  The user confirmed that its MOSFET works with gate drive from an MCU running
  on the Li-ion cell (3.0–4.2 V), so no gate driver is needed.
- **Test board programming: ATmega328P through a serial bootloader over the
  on-board USB bridge**, reset by the CH32V003 fixture MCU. An ISP header stays
  as a fallback (the user has an ISP programmer; it must not drive 5 V into the
  board). CH32V003 through SWIO with the user's WCH-LinkE. (Fixture changed
  to the RP2040-Zero on 2026-12-09; it resets and ISP-programs the ATmega.)
- **Battery: the cell's SM-2P pigtail is soldered straight to pads** on the
  test board.
- **Current sensing: IPROPI (DRV8411A) is the preferred path.** The DRV8833 +
  terminal back-EMF approach is the fallback. The test board keeps a
  terminal back-EMF divider as an independent check of IPROPI stop
  detection.
- **VM source selection on the test board: one relay per source, coils from
  USB 5 V.** No MOSFET power switching. The bypass jumpers across the relay
  contacts were dropped on 2026-12-11: the board needs the fixture anyway.
- **A RISC-V MCU (CH32V003) on the test board is the test-fixture
  controller** (replaced by the RP2040-Zero on 2026-12-09), separate from
  the ATmega328P under test. It switches the relays and controls the
  ATmega's RESET, and is the user's first RISC-V project. Claude drives it
  over USB.
- **Test board size: preferably within 50 × 50 mm** so it reflows on the
  MHP50 in one go. Otherwise all SMD parts sit within 50 × 50 mm, and the
  relays and connectors are hand-soldered.

- **Next KiCad project: the drive & power test board** specified in
  `docs/handoff.md`, not the integrated AA-sized board.

## Open

- **Regulator topology.** One rail for everything, or a 3.3 V MCU rail plus a
  ~3 V motor/solenoid rail. Constraints: don't overdrive the magnetics, don't
  brown out the MCU, fit in an AA envelope. No circuit has been shown to be
  "best behaved" yet. The test board re-tests all of them from the Li-ion
  cell, each selectable as the motor/solenoid supply (VM):
  - TPS63020 buck-boost (with the correct DSJ footprint this time);
  - AP61300 buck;
  - AP7362 LDO;
  - MCP1727 LDO (kept despite its 150 °C/W package because the worst-case
    load lasts < 15 s);
  - VBAT direct, with PWM duty scaled by measured battery voltage.
  
  On the test board the MCU supply is a jumper choice (VBAT, VM, or its
  own 3.0 V LDO), so the shared-rail question is tested directly.
- **VM relay for later boards.** The HK4100F's silver contacts are switched
  dry here, which can raise contact resistance over time. Gold-clad
  alternatives: Omron G5V-1 DC5 (KiCad footprint exists, Mouser) or
  Panasonic TQ2-5V.
