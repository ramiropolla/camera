#!/usr/bin/env python3
"""Generate drive_test.pretty footprints missing from the KiCad libraries."""
import os
import sys
import uuid


_NS = uuid.UUID("3b8e5f0c-27d4-4c61-9a0e-6d2f4b7c1a95")
_seq = ["", 0]


def u():
    """UUIDs numbered within the footprint being generated, so regenerating
    gives identical files and editing one footprint leaves the others alone."""
    _seq[1] += 1
    return str(uuid.uuid5(_NS, f"{_seq[0]}#{_seq[1]}"))


def line(layer, x1, y1, x2, y2, w):
    return (f'\t(fp_line (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f})\n'
            f'\t\t(stroke (width {w}) (type solid)) (layer "{layer}") (uuid "{u()}"))\n')


def rect(layer, x1, y1, x2, y2, w):
    return (line(layer, x1, y1, x2, y1, w) + line(layer, x2, y1, x2, y2, w) +
            line(layer, x2, y2, x1, y2, w) + line(layer, x1, y2, x1, y1, w))


def text(kind, value, x, y, layer, hide=False):
    h = " (hide yes)" if hide else ""
    return (f'\t(property "{kind}" "{value}" (at {x:.3f} {y:.3f} 0) (layer "{layer}")'
            f' (uuid "{u()}")\n\t\t(effects (font (size 1 1) (thickness 0.15))){h})\n')


def smd(num, x, y, w, h, shape="roundrect", paste=True):
    layers = '"F.Cu" "F.Mask"' + (' "F.Paste"' if paste else "")
    rr = " (roundrect_rratio 0.25)" if shape == "roundrect" else ""
    return (f'\t(pad "{num}" smd {shape} (at {x:.3f} {y:.3f}) (size {w:.3f} {h:.3f})'
            f' (layers {layers}){rr} (uuid "{u()}"))\n')


def tht(num, x, y, size, drill, shape="circle"):
    return (f'\t(pad "{num}" thru_hole {shape} (at {x:.3f} {y:.3f}) (size {size} {size})'
            f' (drill {drill}) (layers "*.Cu" "*.Mask") (uuid "{u()}"))\n')


def footprint(name, descr, attr, body):
    return (f'(footprint "{name}"\n\t(version 20260206)\n\t(generator "make_fp.py")\n'
            f'\t(generator_version "10.0")\n'
            f'\t(layer "F.Cu")\n\t(descr "{descr}")\n\t(attr {attr})\n' + body +
            '\t(embedded_fonts no)\n)\n')


def tps63020_dsj():
    # TI DSJ (R-PVSON-N14) land pattern, TPS63020 datasheet SLVS916I p. 33.
    # Pins 1-7 down the left side, 8-14 up the right side, top view.
    b = text("Reference", "REF**", 0, -3.2, "F.SilkS")
    b += text("Value", "TI_DSJ_VSON-14_3x4mm_P0.5mm", 0, 3.2, "F.Fab")
    for i in range(7):
        y = -1.5 + 0.5 * i
        b += smd(i + 1, -1.4, y, 0.6, 0.24)
        b += smd(14 - i, 1.4, y, 0.6, 0.24)
    # Exposed pad (PGND) 1.58 x 2.85 with three 0.23 mm fingers out to 4.4 mm.
    b += smd(15, 0, 0, 1.58, 2.85, "rect", paste=False)
    b += smd(15, 0, 0, 1.2, 2.3, "rect", paste=True).replace('"F.Cu" "F.Mask" ', "")
    for x in (-0.675, 0, 0.675):
        for s in (-1, 1):
            b += smd(15, x, s * (1.425 + 0.3875), 0.23, 0.775, "rect", paste=False)
    b += rect("F.Fab", -1.5, -2.0, 1.5, 2.0, 0.1)
    b += rect("F.CrtYd", -1.95, -2.45, 1.95, 2.45, 0.05)
    b += line("F.SilkS", -2.1, -1.5, -2.1, -1.0, 0.12)
    b += line("F.SilkS", -1.6, -2.15, -0.9, -2.15, 0.12)
    b += line("F.SilkS", 0.9, 2.15, 1.6, 2.15, 0.12)
    b += line("F.SilkS", 0.9, -2.15, 1.6, -2.15, 0.12)
    b += line("F.SilkS", -1.6, 2.15, -0.9, 2.15, 0.12)
    return footprint("TI_DSJ_VSON-14_3x4mm_P0.5mm",
                     "TI DSJ VSON-14 3x4 mm, 0.5 mm pitch, EP with fingers (TPS63020)",
                     "smd", b)


def rp2040_zero_socket():
    # Waveshare RP2040-Zero: side columns 15.24 mm apart, 1.38 mm in from the
    # edges, first pin 1.59 mm below the USB edge. The bottom row (GP9 on the
    # right, 3.92 mm from the edge, to GP13) is in line with the last side pins.
    b = text("Reference", "REF**", 7.62, -3.5, "F.SilkS")
    b += text("Value", "RP2040-Zero_Socket_BottomRow", 7.62, 24.5, "F.Fab")
    for i in range(9):
        y = 2.54 * i
        b += tht(i + 1, 0, y, 1.7, 1.0, "rect" if i == 0 else "circle")
        b += tht(10 + i, 15.24, y, 1.7, 1.0)
    for i in range(5):
        b += tht(19 + i, 12.7 - 2.54 * i, 20.32, 1.7, 1.0)
    # Module outline (USB-C end at the top, y < 0).
    x0 = -1.38
    y0 = -1.59
    b += rect("F.Fab", x0, y0, x0 + 18.0, y0 + 23.5, 0.1)
    b += rect("F.SilkS", x0 - 0.1, y0 - 0.1, x0 + 18.1, y0 + 23.6, 0.12)
    b += line("F.SilkS", 3.2, -0.5, 12.0, -0.5, 0.12)
    b += (f'\t(fp_text user "USB" (at 7.62 0.8 0) (layer "F.SilkS") (uuid "{u()}")\n'
          '\t\t(effects (font (size 1 1) (thickness 0.15))))\n')
    # The female headers lift the module, so the courtyard covers only the
    # header bodies and leaves the area under the module free for parts.
    c = 1.27 + 0.25
    xl = 0.0
    xr = 15.24
    yt = 0.0
    yb = 20.32
    pts = [(xl - c, yt - c), (xl + c, yt - c), (xl + c, yb - c), (xr - c, yb - c),
           (xr - c, yt - c), (xr + c, yt - c), (xr + c, yb + c), (xl - c, yb + c)]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        b += line("F.CrtYd", x1, y1, x2, y2, 0.05)
    return footprint("RP2040-Zero_Socket_BottomRow",
                     "Waveshare RP2040-Zero on 1x9 + 1x9 + 1x5 2.54 mm female headers",
                     "through_hole", b)


def tps63802_dla():
    # TI DLA0010A (VSON-HR-10) land pattern, TPS63802 datasheet SLVSEU9D p. 36.
    # Pins 1-5 down the left side, 6-10 up the right side, top view. Pin 8
    # (GND) is a long pad reaching in under the body; no exposed pad.
    b = text("Reference", "REF**", 0, -2.4, "F.SilkS")
    b += text("Value", "TI_DLA_VSON-HR-10_2x3mm_P0.5mm", 0, 2.4, "F.Fab")
    for i in range(5):
        y = -1.0 + 0.5 * i
        b += smd(i + 1, -0.9, y, 0.6, 0.25)
        if i == 2:
            b += smd(8, 0.55, y, 1.3, 0.25)
        else:
            b += smd(10 - i, 0.75, y, 0.9, 0.25)
    b += rect("F.Fab", -1.0, -1.5, 1.0, 1.5, 0.1)
    b += rect("F.CrtYd", -1.45, -1.7, 1.45, 1.7, 0.05)
    b += line("F.SilkS", -1.1, -1.6, 1.1, -1.6, 0.12)
    b += line("F.SilkS", -1.1, 1.6, 1.1, 1.6, 0.12)
    b += line("F.SilkS", -1.35, -1.6, -1.35, -1.25, 0.12)
    return footprint("TI_DLA_VSON-HR-10_2x3mm_P0.5mm",
                     "TI DLA VSON-HR-10 2x3 mm, 0.5 mm pitch, no EP (TPS63802)",
                     "smd", b)


def ap7362_dfn():
    # Diodes U-DFN2030-8 land pattern, AP7362 datasheet DS35058 p. 14.
    # Pins 1-4 down the left side, 5-8 up the right side, top view.
    name = "Diodes_U-DFN2030-8_2x3mm_P0.5mm_EP1.5x1.6mm"
    b = text("Reference", "REF**", 0, -2.2, "F.SilkS")
    b += text("Value", name, 0, 2.2, "F.Fab")
    for i in range(4):
        y = -0.75 + 0.5 * i
        b += smd(i + 1, -1.35, y, 0.6, 0.35)
        b += smd(8 - i, 1.35, y, 0.6, 0.35)
    b += smd(9, 0, 0, 1.6, 1.5, "rect", paste=False)
    b += smd(9, 0, 0, 1.3, 1.2, "rect", paste=True).replace('"F.Cu" "F.Mask" ', "")
    b += rect("F.Fab", -1.5, -1.0, 1.5, 1.0, 0.1)
    b += rect("F.CrtYd", -1.9, -1.25, 1.9, 1.25, 0.05)
    b += line("F.SilkS", -1.5, -1.15, 1.5, -1.15, 0.12)
    b += line("F.SilkS", -1.5, 1.15, 1.5, 1.15, 0.12)
    b += line("F.SilkS", -1.8, -1.15, -1.8, -0.75, 0.12)
    return footprint(name, "Diodes U-DFN2030-8 2x3 mm, 0.5 mm pitch, EP (AP7362)",
                     "smd", b)


def cjiang_ftc4040():
    # Cjiang FTC404020S land pattern, FTC series datasheet rev. 10.0 p. 6.
    # Body 4.1 +-0.2 mm square, terminals across the full width of the body.
    name = "L_Cjiang_FTC4040"
    b = text("Reference", "REF**", 0, -3.3, "F.SilkS")
    b += text("Value", name, 0, 3.3, "F.Fab")
    b += smd(1, -1.35, 0, 1.4, 4.1, "rect")
    b += smd(2, 1.35, 0, 1.4, 4.1, "rect")
    b += rect("F.Fab", -2.05, -2.05, 2.05, 2.05, 0.1)
    b += rect("F.CrtYd", -2.4, -2.4, 2.4, 2.4, 0.05)
    b += line("F.SilkS", -2.05, -2.27, 2.05, -2.27, 0.12)
    b += line("F.SilkS", -2.05, 2.27, 2.05, 2.27, 0.12)
    return footprint(name, "Cjiang FTC4040 series molded inductor, 4.1x4.1 mm",
                     "smd", b)


out = sys.argv[1]
os.makedirs(out, exist_ok=True)
for name, fn in (("TI_DSJ_VSON-14_3x4mm_P0.5mm", tps63020_dsj),
                 ("RP2040-Zero_Socket_BottomRow", rp2040_zero_socket),
                 ("TI_DLA_VSON-HR-10_2x3mm_P0.5mm", tps63802_dla),
                 ("Diodes_U-DFN2030-8_2x3mm_P0.5mm_EP1.5x1.6mm", ap7362_dfn),
                 ("L_Cjiang_FTC4040", cjiang_ftc4040)):
    _seq[0] = name
    _seq[1] = 0
    with open(os.path.join(out, name + ".kicad_mod"), "w") as f:
        f.write(fn())
