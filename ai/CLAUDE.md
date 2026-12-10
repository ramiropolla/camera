# Filmadora / analogif — AI working tree

Turns 90s point-and-shoot 35 mm film cameras into motion-picture cameras
(~3–5 fps). The original electronics are replaced by a custom board that drives
the camera's own film motor and shutter solenoid, reads its film sensor, and
fires an external LED flash. Background and history:
`/home/ramiro/project-catalog/projects/filmadora.md`.

## Repository layout

- `ai/` (this directory) is the new working tree. All new work goes here.
- `../` (repo root) holds the earlier work. Read it for reference, never
  reorganize or edit it. See `docs/legacy.md` for what each directory is.
- `../pdfs/` holds datasheet PDFs supplied by the user. Their token-friendly
  summaries live in `datasheets/<part>.md`. Read the summary first and open the
  PDF (pdftotext -layout, or Read with `pages`) only for details it lacks.
- `docs/decisions.md`: decisions taken and why. `docs/todo.md`: deferred work.
  Keep both up to date as the conversation settles things.
- `docs/handoff.md`: where the last session stopped and what comes next.
  Read it at the start of a session and rewrite it at the end.

## Target cameras

Olympus Trip 301, Canon Prima BF-800, Canon Prima BF-80, plus a wide range of
similarly built cameras. All run from 2×AA (nominal 3 V, ~2.0–3.2 V).

- **Film motor**: brushed DC, ~200 mA steady state at ~3 V. Must start as fast
  as possible and be actively braked to stop on the next frame.
- **Shutter solenoid**: ~800 mA (user estimate). `../camera/camera.txt` notes
  500 mA at 3 V. Measure before relying on either figure.
- **Film sensor**: digital, one pulse per full frame. Some cameras have a
  half-frame window, so the next half frame is extrapolated in time from the
  full-frame period (`EXTRAPOLATE_FRAME` in the firmware).

Each camera exposes three wire pairs (motor, solenoid, film sensor), each
ending in a 2-pin JST-XH (2.50 mm) plug. Boards use
`Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical`, one per element. The
final board may switch to a smaller connector or soldered wires if space runs
out. The user crimps XH with their own kit.

## Operating modes

1. **Flash mode (dark room)**: shutter solenoid held open for the whole roll,
   film advances continuously, each frame is defined by a flash pulse.
   Problem: with the solenoid on, the film advances noticeably slower (rail
   droops a bit; no stall, no MCU reset).
2. **Photo mode (most common)**: start motor at full speed, actively brake to
   stop on the next frame, open the shutter for a fixed exposure (~5–10 ms, set
   from a hand-held light meter), close it, repeat.

## Power

The camera's battery holder takes two AA cells. One AA slot holds a 14500
Li-ion cell (LUFEIS 3.7 V 800 mAh, 51×14 mm, SM-2P connector, 2 A rated,
3.0–4.2 V, with a protection board; only protected cells are used, so the
board needs no cell protection of its own). **The whole PCB must fit in the other AA slot** (AA envelope
≈ 14.5 mm diameter × 50.5 mm).

Worst-case load is flash mode: solenoid held on, motor running non-stop,
for a whole 36-exposure roll in under 15 s. The flash itself has its own
supply (`flash_smd`, USB-C PD). That load is short, so thermal limits can be
judged on a ~15 s pulse, not on continuous operation.

The regulator choice is open: see `docs/decisions.md`.

## Hardware workflow

- KiCad 10.0.8 (AppImage; `kicad`, `kicad-cli`, `kicad-python` in
  `~/.local/bin`). `kicad-cli` for ERC/DRC/netlist/BOM/Gerbers/renders.
- Boards are ordered bare from JLCPCB and **hand-soldered by the user**: no
  PCBA. Choose parts that are hand-solderable and available from LCSC.
- Test boards come before the final board: one board per open question, with
  test points and jumpers to swap configurations.
- Soldering: MINIWARE MHP50 hot plate (50 × 50 mm, 100–350 °C), used
  successfully for QFN/VSON-type parts, and a FNIRSI HS-02A iron with a fine
  tip. Exposed-pad parts are fine. Keep them where a 50 × 50 mm plate can heat
  them.
- Goal: Claude drives test boards autonomously over USB (serial commands to
  the MCU, flashing via avrdude, scope captures via SCPI) to compare power
  ICs and braking algorithms. avr-gcc, avrdude and pyserial are installed,
  and the user is in `dialout`.
- Bench: Rigol DS1054Z (unlocked to DS1104Z features), controllable over
  USB/LAN via SCPI with python3-pyvisa + python3-pyvisa-py (installed).
- Host packages: prefer Debian `apt` (`python3-*`). Use pip only when there is
  no Debian package or it is too old, and then in a venv.

## Firmware

`../arduino/camera/camera.ino` (ATmega328P, bare-metal avr-libc despite the
`.ino` name) is the current, working firmware on the camera_arduino boards. It
detects back-EMF during short coast windows between reverse pulses, which needs
per-camera calibration (commands A/B/C/Z). Long-term goal: move to RISC-V
(CH32V003 or similar). The next test board keeps the ATmega328P to limit the
variables. Software work is deferred for now.
