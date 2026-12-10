# Decisions

Newest first. Each entry: what was decided, why, and what is still open.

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
  resistors). The 2×3 ISP header stays on the same nets.
- **VM relay: HK4100F 5 V (tinytronics.nl).** Pinout from its datasheet;
  NO/NC still needs the multimeter check.
- **ATmega328P supply: three-position jumper, VBAT / VM / 3.0 V LDO from
  VBAT.** The LDO keeps the MCU regulated down to about 3.1 V VBAT and gives
  the ADC a stable VDD.
- **Scope access: Keystone test loops** on every signal in the test access
  list, several GND loops, and a GND pad next to each regulator output for a
  short probe ground.
- **Trigger marker:** a spare ATmega pin on a test loop, toggled by the
  firmware at events (brake start, solenoid on) so scope captures trigger at
  the same point.
- **VBAT current sense: INA181 + shunt, optional** (unpopulated = shunt
  bridged). Analog output to a test loop and an RP2040 ADC pin. INA181 over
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
  USB 5 V, with a jumper across each relay's contacts.** All jumpers come out
  before automated runs. No MOSFET power switching.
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
- **Solenoid drive.** Peak-and-hold (full current to pull in, then PWM or
  DRV8411A current regulation to hold) would cut most of the ~800 mA hold
  load in flash mode. Untested.
- **drive_test board: 4 layers, routed by hand** (2026-12-10). In1 GND plane,
  In2 VBAT plane. On 2 layers Freerouting split the ground into islands and
  could not route around the DRV8411A; the user routes manually.
- **Sixth VM source: TPS63802** (2026-12-10). 2 A buck-boost in a 2 × 3 mm
  package without exposed pad: the likely regulator for the final AA-slot
  board if buck-boost wins, so the test board tests it directly.
- **Schematic as code** (2026-12-10). `design.py` stays the source of the
  schematic, with literal references and name-derived UUIDs so edits give
  small diffs; the board becomes a hand-edited file once routing starts.
- **Converters in forced PWM, no PFM tests** (2026-12-10). On the final
  board the camera's lens switch (two wires added by the user, original
  electronics removed) drives the converter EN: lens closed = everything
  off. With the lens open some idle draw is acceptable and fast response
  matters, so forced PWM. Measure each converter's idle input current in
  forced PWM once (multimeter, µA range) to know the cost of a lens left
  open.
