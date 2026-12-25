#!/usr/bin/env python3
"""Generate drive_test.kicad_sym (project symbols missing from the KiCad libraries)."""
import sys

G = 2.54


def prop(name, value, x, y, hide=False):
    h = " (hide yes)" if hide else ""
    return (f'\t\t(property "{name}" "{value}"\n\t\t\t(at {x:.2f} {y:.2f} 0)\n'
            f'\t\t\t(effects (font (size 1.27 1.27)){h})\n\t\t)\n')


def pin(ptype, x, y, angle, name, number, length=G):
    return (f'\t\t\t(pin {ptype} line (at {x:.2f} {y:.2f} {angle}) (length {length})\n'
            f'\t\t\t\t(name "{name}" (effects (font (size 1.27 1.27))))\n'
            f'\t\t\t\t(number "{number}" (effects (font (size 1.27 1.27))))\n\t\t\t)\n')


def symbol(name, ref, footprint, desc, w, left=(), right=(), top=(), bottom=(),
           datasheet="~"):
    """Pins given as lists of (name, number, type) or None for a gap.
    w = half body width in grid units. Body height follows the longest side."""
    n_side = max(len(left), len(right), 1)
    h = (n_side + 1) / 2  # half height in grid units
    n_tb = max(len(top), len(bottom))
    w = max(w, (n_tb + 1) / 2)
    hw = w * G
    top_ext = 3 if top else 0
    bot_ext = 3 if bottom else 0
    y_top = (h + top_ext) * G
    y_bot = -(h + bot_ext) * G
    out = [f'\t(symbol "{name}"\n\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n']
    out.append(prop("Reference", ref, -hw, y_top + 3.81 + (G if top else 0)))
    out.append(prop("Value", name, -hw, y_top + 1.27 + (G if top else 0)))
    out.append(prop("Footprint", footprint, 0, y_bot - 5.08, True))
    out.append(prop("Datasheet", datasheet, 0, y_bot - 7.62, True))
    out.append(prop("Description", desc, 0, y_bot - 10.16, True))
    out.append(f'\t\t(symbol "{name}_0_1"\n\t\t\t(rectangle (start {-hw:.2f} {y_top:.2f}) '
               f'(end {hw:.2f} {y_bot:.2f})\n\t\t\t\t(stroke (width 0.254) (type default))'
               f' (fill (type background))\n\t\t\t)\n\t\t)\n')
    out.append(f'\t\t(symbol "{name}_1_1"\n')

    def side(pins, fn):
        for i, p in enumerate(pins):
            if p is None:
                continue
            out.append(fn(i, len(pins), *p))

    side(left, lambda i, n, nm, no, t: pin(t, -hw - G, (h - 1 - i) * G, 0, nm, no))
    side(right, lambda i, n, nm, no, t: pin(t, hw + G, (h - 1 - i) * G, 180, nm, no))
    side(top, lambda i, n, nm, no, t: pin(t, (i - (n - 1) / 2) * G, y_top + G, 270, nm, no))
    side(bottom, lambda i, n, nm, no, t: pin(t, (i - (n - 1) / 2) * G, y_bot - G, 90, nm, no))
    out.append('\t\t)\n\t\t(embedded_fonts no)\n\t)\n')
    return "".join(out)


syms = []

syms.append(symbol(
    "DRV8411A", "U",
    "Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm",
    "Dual H-bridge, 4 A, current sense/regulation (IPROPI), HTSSOP-16 PWP", 5,
    left=[("AIN1", 16, "input"), ("AIN2", 15, "input"), None,
          ("BIN1", 9, "input"), ("BIN2", 10, "input"), None,
          ("VREF", 1, "input"), ("nFAULT", 8, "open_collector")],
    right=[("AOUT1", 2, "output"), ("AOUT2", 4, "output"), None,
           ("BOUT1", 7, "output"), ("BOUT2", 5, "output"), None,
           ("AIPROPI", 14, "output"), ("BIPROPI", 11, "output")],
    top=[("VM", 12, "power_in")],
    bottom=[("GND", 13, "power_in"), ("PGNDA", 3, "power_in"),
            ("PGNDB", 6, "power_in"), ("PAD", 17, "passive")],
    datasheet="https://www.ti.com/lit/ds/symlink/drv8411a.pdf"))

syms.append(symbol(
    "TPS63020", "U", "drive_test:TI_DSJ_VSON-14_3x4mm_P0.5mm",
    "Buck-boost converter, 4 A switches, adjustable, VSON-14 DSJ", 4,
    left=[("VIN", 10, "power_in"), ("VIN", 11, "passive"), ("VINA", 1, "power_in"),
          None, ("EN", 12, "input"), ("PS/SYNC", 13, "input")],
    right=[("L1", 8, "passive"), ("L1", 9, "passive"), ("L2", 6, "passive"),
           ("L2", 7, "passive"), ("VOUT", 4, "power_out"), ("VOUT", 5, "passive"),
           ("FB", 3, "input"), ("PG", 14, "open_collector")],
    bottom=[("GND", 2, "power_in"), ("PGND", 15, "power_in")],
    datasheet="https://www.ti.com/lit/ds/symlink/tps63020.pdf"))

syms.append(symbol(
    "TPS63802", "U", "drive_test:TI_DLA_VSON-HR-10_2x3mm_P0.5mm",
    "Buck-boost converter, 2 A, 1.3-5.5 V in, adjustable, VSON-HR-10 DLA", 4,
    left=[("VIN", 10, "power_in"), None, ("EN", 1, "input"), ("MODE", 2, "input")],
    right=[("L1", 9, "passive"), ("L2", 7, "passive"), ("VOUT", 6, "power_out"),
           ("FB", 4, "input"), ("PG", 5, "open_collector")],
    bottom=[("AGND", 3, "power_in"), ("GND", 8, "power_in")],
    datasheet="https://www.ti.com/lit/ds/symlink/tps63802.pdf"))

syms.append(symbol(
    "AP61300", "U", "Package_TO_SOT_SMD:SOT-563",
    "3 A synchronous buck, 2.4-5.5 V in, adjustable, SOT-563", 3,
    left=[("VIN", 3, "power_in"), None, ("EN", 5, "input")],
    right=[("SW", 4, "output"), ("OUT", 6, "input"), ("FB", 1, "input")],
    bottom=[("GND", 2, "power_in")],
    datasheet="https://www.diodes.com/assets/Datasheets/AP61300-AP61302.pdf"))

syms.append(symbol(
    "AP7362-ADJ", "U", "drive_test:Diodes_U-DFN2030-8_2x3mm_P0.5mm_EP1.5x1.6mm",
    "1.5 A low-dropout regulator, adjustable, U-DFN2030-8", 3,
    left=[("IN", 3, "power_in"), ("IN", 4, "passive"), None, ("EN", 2, "input")],
    right=[("OUT", 5, "power_out"), ("OUT", 6, "passive"), ("OUT", 7, "passive"),
           ("ADJ", 8, "input")],
    bottom=[("GND", 1, "power_in"), ("EP", 9, "passive")],
    datasheet="https://www.diodes.com/assets/Datasheets/AP7362.pdf"))

# Pin numbers follow Relay_THT:Relay_SPDT_HJR-4102. Mapping from the HK4100F
# bottom-view wiring diagram (tinytronics datasheet); NO/NC still to be checked.
syms.append(symbol(
    "HK4100F", "K", "Relay_THT:Relay_SPDT_HJR-4102",
    "Relay SPDT, 5 V coil (HK4100F-DC5V-SHG), NO/NC unverified", 3,
    left=[("COIL+", 5, "passive"), ("COIL-", 8, "passive")],
    right=[("COM", 1, "passive"), ("COM", 12, "passive"), ("NO", 6, "passive"),
           ("NC", 7, "passive")]))

syms.append(symbol(
    "RP2040-Zero", "A", "drive_test:RP2040-Zero_Socket_BottomRow",
    "Waveshare RP2040-Zero on 1x9 + 1x9 + 1x5 female headers", 5,
    left=[("5V", 1, "power_out"), ("GND", 2, "power_in"), ("3V3", 3, "power_out"),
          ("GP29", 4, "bidirectional"), ("GP28", 5, "bidirectional"),
          ("GP27", 6, "bidirectional"), ("GP26", 7, "bidirectional"),
          ("GP15", 8, "bidirectional"), ("GP14", 9, "bidirectional")],
    right=[(f"GP{i}", 10 + i, "bidirectional") for i in range(9)],
    bottom=[(f"GP{9 + i}", 19 + i, "bidirectional") for i in range(5)],
    datasheet="https://www.waveshare.com/wiki/RP2040-Zero"))

with open(sys.argv[1], "w") as f:
    f.write('(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "make_lib.py")\n'
            '\t(generator_version "10.0")\n')
    f.write("".join(syms))
    f.write(")\n")
