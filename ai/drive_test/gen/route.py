#!/usr/bin/env python3
"""Hand-route the critical copper of drive_test.kicad_pcb: switcher loops,
exposed-pad GND vias, plane vias at the switcher and bridge capacitors.
Coordinates are local board mm (see make_pcb.py).

Usage: route.py <in.kicad_pcb> <out.kicad_pcb>
"""
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
from make_pcb import mm, pt  # noqa: E402

F = pcbnew.F_Cu

# (net, width, [points]) on F.Cu.
TRACKS = [
    # TPS63020 (U3). VIN pins 10/11 to C5/C6, VINA (pin 1) to C7.
    ("VBAT", 0.24, [(9.4, 26.0), (9.4, 26.5)]),
    ("VBAT", 0.3, [(9.4, 26.5), (10.2, 26.5), (11.3, 27.4)]),
    ("VBAT", 0.8, [(11.7, 27.55), (14.0, 27.55)]),
    ("VBAT", 0.25, [(6.6, 24.5), (6.6, 24.2), (7.05, 23.0)]),
    # VOUT pins 4/5 to C8, C9, C10 and the R5 divider top.
    ("SRC_TPS", 0.24, [(6.6, 26.0), (6.6, 26.5)]),
    ("SRC_TPS", 0.4, [(6.6, 26.4), (5.0, 26.4), (5.0, 27.35)]),
    ("SRC_TPS", 0.8, [(4.9, 27.35), (2.8, 27.35), (2.7, 30.6)]),
    ("SRC_TPS", 0.25, [(2.69, 22.9), (1.5, 24.1), (1.5, 27.35), (2.8, 27.35)]),
    # Switch nodes to L1.
    ("LX1_TPS", 0.24, [(9.4, 27.0), (9.4, 27.85)]),
    ("LX1_TPS", 0.8, [(9.4, 27.85), (9.4, 29.6)]),
    ("LX2_TPS", 0.24, [(6.6, 27.0), (6.6, 27.85)]),
    ("LX2_TPS", 0.8, [(6.6, 27.85), (6.6, 29.6)]),
    # GND pin 2 to the exposed pad.
    ("GND", 0.24, [(6.6, 25.0), (7.4, 25.0)]),
    # FB (pin 3) to R5/R6, left of the pin column.
    ("FB_TPS", 0.25, [(6.6, 25.5), (5.95, 25.5), (5.95, 24.0), (4.51, 22.9)]),
    # PS (pin 13) to R8; EN (pin 12) drops to a via.
    ("PS_TPS", 0.25, [(9.4, 25.0), (9.85, 25.0), (10.3, 24.55), (11.7, 23.3)]),
    ("EN_TPS", 0.25, [(9.4, 25.5), (10.3, 25.55)]),

    # AP61300 (U4). VIN (pin 3) to C11, GND (pin 2) to C11.
    ("VBAT", 0.35, [(22.79, 25.5), (22.79, 26.3)]),
    ("VBAT", 0.5, [(22.79, 26.3), (21.3, 26.3)]),
    ("GND", 0.3, [(22.79, 25.0), (22.2, 25.0), (21.6, 24.5)]),
    # SW (pin 4) to L2.
    ("LX_AP61", 0.3, [(24.21, 25.5), (24.21, 26.5)]),
    ("LX_AP61", 0.6, [(24.3, 26.5), (26.5, 26.5)]),
    # VOUT sense (pin 6) to L2, L2 to C12/C13, C14/C15 loop.
    ("SRC_AP61", 0.3, [(24.21, 24.5), (24.6, 24.1), (26.2, 24.1)]),
    ("SRC_AP61", 0.8, [(28.8, 24.4), (30.0, 25.15), (33.3, 25.15)]),
    ("SRC_AP61", 0.6, [(31.2, 28.95), (34.2, 28.95), (34.2, 25.15), (33.3, 25.15)]),
    ("SRC_AP61", 0.8, [(31.2, 28.95), (26.12, 28.95), (26.12, 30.0)]),
    # FB (pin 1) up to R9.
    ("FB_AP61", 0.25, [(22.79, 24.5), (22.79, 23.0), (24.2, 21.6)]),
    # EN (pin 5) drops to a via.
    ("EN_AP61", 0.25, [(24.21, 25.0), (25.4, 25.05)]),

    # DRV8411A (U7): GND pins 3, 6, 13 into the exposed pad.
    ("GND", 0.3, [(21.36, 41.81), (21.36, 40.4)]),
    ("GND", 0.3, [(23.31, 41.81), (23.31, 40.4)]),
    ("GND", 0.3, [(22.01, 36.08), (22.01, 37.5)]),
]

VIAS = [
    ("EN_TPS", 10.3, 25.55),
    ("EN_AP61", 25.4, 25.05),
    # TPS63020 exposed pad.
    *[("GND", x, y) for x in (7.6, 8.4) for y in (25.2, 26.0, 26.8)],
    # DRV8411A exposed pad.
    *[("GND", x, y) for x in (20.6, 21.8, 23.0, 24.1) for y in (38.2, 39.7)],
]

# Pads of these parts join the pours solidly (switcher and bridge currents;
# U8 GND pins are too narrow for two thermal spokes).
# Pads that get their own via to the In1 GND / In2 VBAT plane, placed just
# outside the pad on the side away from the IC: (ref, pad, IC).
PLANE_VIAS = [
    *[(c, "2", "U3") for c in ("C5", "C6", "C7", "C8", "C9", "C10")],
    *[(r, "2", "U3") for r in ("R6", "R7", "R8")],
    ("C6", "1", "U3"), ("C7", "1", "U3"),
    *[(c, "2", "U4") for c in ("C11", "C12", "C13", "C14", "C15")],
    *[(r, "2", "U4") for r in ("R10", "R11", "R13")],
    ("C11", "1", "U4"),
    *[(c, "2", "U7") for c in ("C22", "C23", "C24")],
]
VIA_D = 0.6
VIA_DRILL = 0.3
CLEARANCE = 0.2
HOLE_CLEARANCE = 0.25

SOLID = ["U3", "C5", "C6", "C7", "C8", "C9", "C10", "U4", "C11", "C12", "C13",
         "C14", "C15", "U7", "C22", "C23", "C24", "U8"]


def copper_items(board):
    items = [p for fp in board.GetFootprints() for p in fp.Pads()]
    return items + list(board.GetTracks())


def via_fits(v, items):
    pos = v.GetPosition()
    for layer in (F, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        sh = v.GetEffectiveShape(layer)
        for it in items:
            if it.IsOnLayer(layer) and it.GetNetCode() != v.GetNetCode() and \
                    sh.Collide(it.GetEffectiveShape(layer), mm(CLEARANCE)):
                return False
    for it in items:
        if it.GetClass() == "PCB_VIA" or (it.GetClass() == "PAD" and it.HasHole()):
            gap = math.dist((pos.x, pos.y), (it.GetPosition().x, it.GetPosition().y))
            r = (it.GetDrillValue() if it.GetClass() == "PCB_VIA"
                 else it.GetDrillSize().x) / 2
            if gap < r + mm(VIA_DRILL / 2 + HOLE_CLEARANCE):
                return False
    return True


def plane_via(board, items, ref, num, ic):
    """Via just outside a pad, preferring the side away from the IC."""
    pad = next(p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == num)
    c = pad.GetPosition()
    o = board.FindFootprintByReference(ic).GetPosition()
    away = math.atan2(c.y - o.y, c.x - o.x)
    half = pad.GetSize(F)
    rot = math.radians(pad.GetOrientation().AsDegrees())
    angles = sorted((2 * math.pi * k / 16 for k in range(16)),
                    key=lambda a: abs(math.remainder(a - away, 2 * math.pi)))
    for a in angles:
        # Distance from the pad centre to its edge along a, plus the via radius.
        la = a + rot
        edge = min(half.x / 2 / max(abs(math.cos(la)), 1e-6),
                   half.y / 2 / max(abs(math.sin(la)), 1e-6))
        for extra in (0.05, 0.3, 0.6):
            r = edge + mm(VIA_D / 2 + extra)
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(int(c.x + r * math.cos(a)), int(c.y + r * math.sin(a))))
            v.SetWidth(mm(VIA_D))
            v.SetDrill(mm(VIA_DRILL))
            v.SetNet(pad.GetNet())
            if not via_fits(v, items):
                continue
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(c)
            t.SetEnd(v.GetPosition())
            t.SetWidth(mm(0.5))
            t.SetLayer(F)
            t.SetNet(pad.GetNet())
            tsh = t.GetEffectiveShape(F)
            if any(it.IsOnLayer(F) and it.GetNetCode() != t.GetNetCode() and
                   tsh.Collide(it.GetEffectiveShape(F), mm(CLEARANCE)) for it in items):
                continue
            for item in (v, t):
                item.SetLocked(True)
                board.Add(item)
                items.append(item)
            return
    print(f"no plane via for {ref} pad {num}")


def main(src, out):
    # Deterministic UUIDs, so regenerating gives identical files.
    pcbnew.KIID.SeedGenerator(2)
    board = pcbnew.LoadBoard(src)
    nets = board.GetNetsByName()

    for net, w, pts in TRACKS:
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pt(x1, y1))
            t.SetEnd(pt(x2, y2))
            t.SetWidth(mm(w))
            t.SetLayer(F)
            t.SetNet(nets[net])
            t.SetLocked(True)
            board.Add(t)

    for net, x, y in VIAS:
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pt(x, y))
        v.SetWidth(mm(0.6))
        v.SetDrill(mm(0.3))
        v.SetNet(nets[net])
        v.SetLocked(True)
        board.Add(v)

    items = copper_items(board)
    for ref, num, ic in PLANE_VIAS:
        plane_via(board, items, ref, num, ic)

    for ref in SOLID:
        board.FindFootprintByReference(ref).SetLocalZoneConnection(
            pcbnew.ZONE_CONNECTION_FULL)

    board.Save(out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
