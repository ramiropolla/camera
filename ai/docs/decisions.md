# Decisions

Newest first. Each entry: what was decided, why, and what is still open.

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
  board). CH32V003 through SWIO with the user's WCH-LinkE.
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
  controller**, separate from the ATmega328P under test. It switches the
  relays and controls the ATmega's RESET, and is the user's first RISC-V
  project. Claude drives it over USB.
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
  
  The MCU stays on VBAT so it is not a variable, with a jumper to feed it
  from VM to test brown-out.
- **USB bridge for two UARTs** (one to the ATmega328P, one to the fixture
  MCU). Proposed: CH342F (QFN-24, CDC-ACM on Linux, no driver). The user did
  not object, but did not explicitly confirm.
- **Solenoid drive.** Peak-and-hold (full current to pull in, then PWM or
  DRV8411A current regulation to hold) would cut most of the ~800 mA hold
  load in flash mode. Untested.
