# Deferred work

## Flash (`../flash_smd`, built and working)

- USB-C PD sometimes restarts (renegotiates / drops) during operation.
  Not yet troubleshot.
- Explore designs that drain most of the storage capacitor per flash (e.g. a
  buck converter driving the COB LED from the capacitor), so the capacitor and
  the whole flash board can be much smaller. Today a lot of charge stays on the
  capacitor after each flash.
- Schematic TODOs left in the UC3843 design: compute RCOMP/CCOMP and
  RCSF/CCSF.

## Tooling

- Run the KiCad MCP's `download_jlcpcb_database` (several hundred MB). The
  user will do it on wifi, so don't run it on a metered connection.
- `usbc_pd_serial`: bring out CH340C DTR for auto-reset.
- The user is looking for a PC-controllable bench supply so Claude can sweep
  the battery voltage over 3.0–4.2 V. Options discussed:
  - FNIRSI DPS-150: USB CDC-ACM, reverse-engineered binary protocol
    (philipp-iot.github.io/fnirsi_protocol), can be driven with pyserial.
  - Riden RD6006/RD6012: documented Modbus.
  - Rigol DP800 / Siglent SPD3303X-E: linear, SCPI over LAN, same pyvisa
    stack as the scope. Best fit. Check for LAN and remote sense.
  
  Whatever is chosen, compare one run against the real cell. A ~0.15 Ω series
  resistor emulates the cell's internal resistance.

## Firmware

- Get the CH32V003 reference manual into `../pdfs/` before writing fixture
  firmware. `datasheets/ch32v003.md` marks the facts that still need checking
  against it with (RM).

- Port to RISC-V (CH32V003 or another part) once the hardware is settled.
- Reduce per-camera calibration (goal of the DRV8411A move).
