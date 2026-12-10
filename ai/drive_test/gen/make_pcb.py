#!/usr/bin/env python3
"""Build drive_test.kicad_pcb from the schematic netlist: footprints, nets,
placement, outline, rules and ground pours. Routing is done afterwards.

Usage: make_pcb.py <netlist.net> <out.kicad_pcb>
"""
import copy
import json
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
from sexp import find, find1, parse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
FPDIR = os.environ["KICAD10_FOOTPRINT_DIR"]

# Board: 100 x 80 mm. Relays along the top, SMD hot-plate zone x 0..50,
# y 19..69 (local mm), headers/connectors/test loops on the right and bottom.
OX = 100.0
OY = 50.0
BW = 100.0
BH = 80.0
ZONE = (0.0, 19.0, 50.0, 69.0)


def mm(v):
    return pcbnew.FromMM(v)


def pt(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def shift(d, dx, dy):
    return {k: (x + dx, y + dy, r) for k, (x, y, r) in d.items()}


# --------------------------------------------------------------------------
# Hand placement: ref -> (x, y, rotation). Local board mm, y down.
# --------------------------------------------------------------------------
TPS = {
    # L2 pins left-bottom, L1 pins right-bottom of U3.
    "U3": (8.0, 17.0, 0), "L1": (8.0, 21.8, 180),
    "C5": (11.7, 17.6, 90), "C6": (14.0, 17.6, 90), "C7": (8.0, 13.4, 0),
    "C8": (4.9, 17.4, 90), "C9": (2.8, 17.4, 90), "C10": (3.6, 21.6, 0),
    "R5": (3.6, 13.9, 0), "R6": (3.6, 11.9, 0),
    "R7": (13.0, 11.9, 0), "R8": (13.0, 14.0, 0),
}
AP61 = {
    "U4": (23.5, 16.0, 0), "L2": (27.6, 16.4, 90),
    "C11": (21.0, 16.4, 90), "C12": (31.2, 15.2, 90), "C13": (33.3, 15.2, 90),
    "C14": (31.2, 19.0, 90), "C15": (27.6, 21.6, 0),
    "R9": (23.5, 12.0, 0), "R10": (23.5, 19.6, 0),
    "R11": (19.6, 12.0, 90), "R12": (21.0, 21.6, 0), "R13": (21.0, 23.7, 0),
}
MANUAL = {
    **shift(TPS, 0, 9.0), **shift(AP61, 0, 9.0),
    # Relays along the top above their regulators (COM pins at the bottom),
    # each with its bypass jumper on the right. K5 = VBAT direct.
    **{f"K{i}": (9.62 + (i - 1) * 16.0, 14.7, 180) for i in range(1, 6)},
    **{f"J{8 + i}": (14.0 + (i - 1) * 16.0, 7.0, 0) for i in range(1, 6)},
    # RP2040-Zero, top right, USB-C at the top edge.
    "A1": (82.6, 3.2, 0),
    # Right strip: regulator jumpers, MCU/ISP/DRV headers, connectors.
    "J4": (54.0, 31.0, 90), "J5": (63.0, 31.0, 90), "J6": (72.0, 31.0, 90),
    "J7": (82.0, 31.0, 90), "J8": (90.0, 31.0, 90),
    "J3": (54.0, 37.0, 0), "J21": (62.0, 37.0, 0), "J14": (70.0, 37.0, 0),
    "J15": (77.0, 37.0, 0), "J16": (84.0, 37.0, 0),
    "J1": (54.0, 51.0, 0), "J2": (66.0, 51.0, 0), "J17": (75.0, 51.0, 0),
    "J18": (84.0, 51.0, 0), "J19": (93.0, 51.0, 0), "J20": (54.0, 59.0, 0),
    # Relay driver under K4/K5, outputs up towards the coils, inputs down.
    "U9": (62.0, 21.5, 90), "C43": (69.0, 18.8, 0),
    # DRV8411A turned so its outputs face J17/J18, VM caps in a row at pin 12.
    "U7": (43.5, 43.0, 180),
    "C22": (38.0, 43.625, 270), "C23": (35.8, 43.625, 270), "C24": (33.3, 43.6, 270),
    # TPS63802: inductor right of the IC, input cap above, output caps below
    # and right, FB divider left (as in TI's layout example).
    "U10": (22.0, 49.3, 0), "L3": (26.0, 49.3, 270), "C46": (23.0, 45.6, 0),
    "C47": (21.9, 52.0, 180), "C48": (29.5, 49.3, 90),
    "R48": (18.3, 47.9, 0), "R49": (18.3, 49.8, 180),
    # Bottom strip: K6 (TPS63802 relay), its bypass and the EN/MODE jumpers.
    "K6": (20.0, 78.2, 90), "J24": (36.5, 72.0, 0),
    "J22": (45.1, 71.0, 90), "J23": (45.1, 77.5, 90),
    "R50": (41.5, 74.25, 0), "R51": (45.0, 74.25, 0),
}

# Test loops packed into strips, in this order.
TP_ROWS = [
    ((60.5, 56.5, 99.5, 61.0), ["TP1", "TP5", "TP4", "TP6", "TP2", "TP3",
                                "TP7", "TP8"]),
    ((52.0, 63.5, 99.5, 79.5), ["TP9", "TP10", "TP11", "TP16", "TP17", "TP13", "TP14",
                                "TP15", "TP20", "TP21", "TP12", "TP18", "TP19",
                                "TP22", "TP23", "TP24", "TP25", "TP28", "TP27"]),
]

# Remaining SMD parts packed into zone regions, in this order.
REGIONS = [
    ((34.5, 19.5, 49.7, 39.5), ["U5", "C16", "C17", "C18", "R14", "R15", "R16",
                                "U6", "C19", "C20", "C21", "R17"]),
    ((0.3, 35.0, 14.5, 53.0), ["R1", "U1", "C1", "R2", "R3", "R4", "C2",
                               "U2", "C3", "C4", "R25", "R26"]),
    ((14.5, 35.0, 31.8, 45.5), ["RV1", "R27", "C28", "C26", "C27", "R21", "R22", "R23"]),
    ((33.0, 47.0, 49.7, 53.0), ["R28", "C29", "R18", "R19", "R20", "C25", "R24"]),
    ((0.3, 53.0, 21.0, 68.7), ["U8", "Y1", "C38", "C39", "C33", "C34", "C35", "C36",
                               "C37", "R35", "C40", "R36", "R37"]),
    ((21.0, 53.0, 49.7, 68.7), ["R38", "R39", "R40", "R41", "R42", "Q1", "R43",
                                "R44", "R45", "C44", "R46", "R47", "C45", "C41", "C42",
                                "R29", "R30", "C30", "R31", "R32", "C31", "D1",
                                "R33", "R34", "C32", "D2"]),
]

NET_CLASSES = {
    "Power": (0.8, ["BAT_IN", "VBAT", "VM", "SRC_TPS", "SRC_AP61", "SRC_AP73",
                    "SRC_MCP", "SRC_802", "LX1_TPS", "LX2_TPS", "LX_AP61", "LX1_802",
                    "LX2_802", "AOUT1", "AOUT2",
                    "BOUT1", "BOUT2"]),
    "Supply": (0.4, ["VMCU", "V3V0_MCU", "5V_USB", "3V3_FIX"] +
               [f"RLY{i}_N" for i in range(1, 7)]),
}


def write_netclasses(pro):
    """Store NET_CLASSES in the project file, where KiCad keeps net classes."""
    with open(pro) as f:
        d = json.load(f)
    ns = d["net_settings"]
    base = next(c for c in ns["classes"] if c["name"] == "Default")
    classes = [base]
    patterns = []
    for i, (cname, (width, nets)) in enumerate(NET_CLASSES.items()):
        c = copy.deepcopy(base)
        c.update(name=cname, track_width=width, clearance=0.15, via_diameter=0.8,
                 via_drill=0.4, priority=i)
        classes.append(c)
        patterns += [{"netclass": cname, "pattern": n} for n in nets]
    ns["classes"] = classes
    ns["netclass_patterns"] = patterns
    with open(pro, "w") as f:
        json.dump(d, f, indent=2)
        f.write("\n")


def load_netlist(path):
    t = parse(open(path).read())[0]
    comps = []
    for c in find(find1(t, "components"), "comp"):
        sp = find1(c, "sheetpath")
        props = {find1(p, "name")[1]: (find1(p, "value") or [None, ""])[1]
                 for p in find(c, "property")}
        comps.append({
            "ref": find1(c, "ref")[1],
            "value": find1(c, "value")[1],
            "fp": find1(c, "footprint")[1],
            "path": find1(sp, "tstamps")[1] + find1(c, "tstamps")[1],
            "dnp": "dnp" in props,
        })
    pins = {}
    for n in find(find1(t, "nets"), "net"):
        name = find1(n, "name")[1]
        for x in find(n, "node"):
            pins[(find1(x, "ref")[1], find1(x, "pin")[1])] = name
    return comps, pins


def load_fp(fpid):
    lib, name = fpid.split(":")
    path = os.path.join(PRJ, "drive_test.pretty") if lib == "drive_test" \
        else os.path.join(FPDIR, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def courtyard(fp):
    """Courtyard bbox in local board mm at the footprint's current pose."""
    shp = fp.GetCourtyard(pcbnew.F_CrtYd)
    bb = shp.BBox() if shp.OutlineCount() else fp.GetBoundingBox(False)
    return (bb.GetLeft() / 1e6 - OX, bb.GetTop() / 1e6 - OY,
            bb.GetRight() / 1e6 - OX, bb.GetBottom() / 1e6 - OY)


def place(fp, x, y, r):
    fp.SetPosition(pt(x, y))
    fp.SetOrientationDegrees(r)


def bbox_mm(item, layer):
    bb = item.GetEffectiveShape(layer).BBox()
    return (bb.GetLeft() / 1e6, bb.GetTop() / 1e6, bb.GetRight() / 1e6, bb.GetBottom() / 1e6)


def place_refs(board, fps):
    """Put each reference where it clears pads, silkscreen and the board edge,
    preferably outside other parts' courtyards. References that fit nowhere
    move to F.Fab."""
    clr = mm(0.15)
    obstacles = []
    courtyards = []
    for fp in fps.values():
        for pad in fp.Pads():
            for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                if pad.IsOnLayer(layer):
                    obstacles.append((pad.GetEffectiveShape(layer), bbox_mm(pad, layer)))
                    break
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS and g.GetClass() != "PCB_TEXT":
                obstacles.append((g.GetEffectiveShape(pcbnew.F_SilkS),
                                  bbox_mm(g, pcbnew.F_SilkS)))
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        if cy.OutlineCount():
            bb = cy.BBox()
            courtyards.append((fp.GetReference(), (bb.GetLeft() / 1e6, bb.GetTop() / 1e6,
                                                   bb.GetRight() / 1e6, bb.GetBottom() / 1e6)))
    edge = (OX + 0.3, OY + 0.3, OX + BW - 0.3, OY + BH - 0.3)

    def overlaps(a, b, m=0.0):
        return a[0] < b[2] + m and b[0] < a[2] + m and a[1] < b[3] + m and b[1] < a[3] + m

    def free(text, own):
        shape = text.GetEffectiveShape(pcbnew.F_SilkS)
        bb = bbox_mm(text, pcbnew.F_SilkS)
        if bb[0] < edge[0] or bb[1] < edge[1] or bb[2] > edge[2] or bb[3] > edge[3]:
            return None
        for sh, obb in obstacles:
            if overlaps(bb, obb, 0.15) and shape.Collide(sh, clr):
                return None
        return sum(1 for r, cbb in courtyards if r != own and overlaps(bb, cbb))

    for ref in sorted(fps, key=lambda r: -len(fps[r].Pads())):
        fp = fps[ref]
        text = fp.Reference()
        cbb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox() \
            if fp.GetCourtyard(pcbnew.F_CrtYd).OutlineCount() else fp.GetBoundingBox(False)
        l, t, r, b = (cbb.GetLeft() / 1e6, cbb.GetTop() / 1e6,
                      cbb.GetRight() / 1e6, cbb.GetBottom() / 1e6)
        cx = (l + r) / 2
        cy = (t + b) / 2
        best = None
        for size in (0.8,):
            text.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
            text.SetTextThickness(mm(size * 0.15))
            for ang in (0, 90):
                text.SetTextAngleDegrees(ang)
                text.SetPosition(pcbnew.VECTOR2I(0, 0))
                tb = bbox_mm(text, pcbnew.F_SilkS)
                hw = (tb[2] - tb[0]) / 2
                hh = (tb[3] - tb[1]) / 2
                spots = [(cx, cy)]
                for g in (0.1, 0.6, 1.2):
                    spots += [(cx, t - hh - g), (cx, b + hh + g),
                              (l - hw - g, cy), (r + hw + g, cy),
                              (l - hw - g, t - hh - g), (r + hw + g, t - hh - g),
                              (l - hw - g, b + hh + g), (r + hw + g, b + hh + g)]
                for x, y in spots:
                    text.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
                    cost = free(text, ref)
                    if cost is not None and (best is None or cost < best[0]):
                        best = (cost, size, ang, x, y)
                    if best and best[0] == 0:
                        break
                if best and best[0] == 0:
                    break
            if best:
                break
        if best:
            _, size, ang, x, y = best
            text.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
            text.SetTextThickness(mm(size * 0.15))
            text.SetTextAngleDegrees(ang)
            text.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
            obstacles.append((text.GetEffectiveShape(pcbnew.F_SilkS),
                              bbox_mm(text, pcbnew.F_SilkS)))
        else:
            text.SetLayer(pcbnew.F_Fab)
            print(f"reference on F.Fab: {ref}")


def pack(fps, region, refs, gap=0.3):
    x0, y0, x1, y1 = region
    cx = x0
    cy = y0
    shelf = 0.0
    for ref in refs:
        fp = fps[ref]
        best = None
        for r in (0, 90):
            place(fp, 0, 0, r)
            l, t, rr, b = courtyard(fp)
            w = rr - l
            h = b - t
            fits = cx + w <= x1
            if best is None or (fits and not best[0]) or (fits == best[0] and w < best[2]):
                best = (fits, r, w, h, l, t)
        fits, r, w, h, l, t = best
        if not fits:
            cx = x0
            cy += shelf + gap
            shelf = 0.0
        place(fp, cx - l, cy - t, r)
        if cy + h > y1:
            print(f"overflow: {ref} in region {region}")
        cx += w + gap
        shelf = max(shelf, h)


def main(netfile, out):
    # Deterministic UUIDs, so regenerating gives identical files.
    pcbnew.KIID.SeedGenerator(1)
    comps, pins = load_netlist(netfile)
    board = pcbnew.CreateEmptyBoard()
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(4)
    board.SetCopperLayerCount(4)
    board.SetLayerName(pcbnew.In1_Cu, "In1.GND")
    board.SetLayerName(pcbnew.In2_Cu, "In2.VBAT")
    board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
    board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
    # JLCPCB capabilities with margin.
    ds.m_TrackMinWidth = mm(0.15)
    ds.m_MinClearance = mm(0.15)
    ds.m_ViasMinSize = mm(0.5)
    ds.m_MinThroughDrill = mm(0.3)
    ds.m_HoleToHoleMin = mm(0.25)
    ds.m_CopperEdgeClearance = mm(0.3)
    ns = ds.m_NetSettings
    dflt = ns.GetDefaultNetclass()
    dflt.SetTrackWidth(mm(0.25))
    dflt.SetClearance(mm(0.15))
    dflt.SetViaDiameter(mm(0.6))
    dflt.SetViaDrill(mm(0.3))
    for cname, (width, nets) in NET_CLASSES.items():
        nc = pcbnew.NETCLASS(cname)
        nc.SetTrackWidth(mm(width))
        nc.SetClearance(mm(0.15))
        nc.SetViaDiameter(mm(0.8))
        nc.SetViaDrill(mm(0.4))
        ns.SetNetclass(cname, nc)
        for n in nets:
            ns.SetNetclassPatternAssignment(n, cname)

    netinfo = {}
    for name in sorted(set(pins.values())):
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netinfo[name] = ni

    fps = {}
    for c in comps:
        fp = load_fp(c["fp"])
        fp.SetReference(c["ref"])
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH(c["path"]))
        if c["dnp"]:
            fp.SetDNP(True)
        fp.SetExcludedFromBOM(False)
        ref = fp.Reference()
        ref.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        ref.SetTextThickness(mm(0.12))
        for pad in fp.Pads():
            net = pins.get((c["ref"], pad.GetNumber()))
            if net:
                pad.SetNet(netinfo[net])
        board.Add(fp)
        fps[c["ref"]] = fp

    for ref, (x, y, r) in MANUAL.items():
        place(fps[ref], x, y, r)
    for region, refs in TP_ROWS + REGIONS:
        pack(fps, region, refs)
    placed = set(MANUAL) | {r for _, refs in TP_ROWS + REGIONS for r in refs}
    missing = sorted(set(fps) - placed)
    if missing:
        print("not placed:", missing)

    # Outline with rounded corners left to the fab: plain rectangle.
    edge = pcbnew.PCB_SHAPE(board)
    edge.SetShape(pcbnew.SHAPE_T_RECT)
    edge.SetStart(pt(0, 0))
    edge.SetEnd(pt(BW, BH))
    edge.SetLayer(pcbnew.Edge_Cuts)
    edge.SetWidth(mm(0.1))
    board.Add(edge)
    # Hot-plate zone marker on the silkscreen.
    zm = pcbnew.PCB_SHAPE(board)
    zm.SetShape(pcbnew.SHAPE_T_RECT)
    zm.SetStart(pt(ZONE[0] + 0.2, ZONE[1]))
    zm.SetEnd(pt(ZONE[2], ZONE[3]))
    zm.SetLayer(pcbnew.User_1)
    zm.SetWidth(mm(0.15))
    board.Add(zm)

    # GND plane on In1, VBAT plane on In2, GND pours on the outer layers.
    for layer, net in ((pcbnew.F_Cu, "GND"), (pcbnew.B_Cu, "GND"),
                       (pcbnew.In1_Cu, "GND"), (pcbnew.In2_Cu, "VBAT")):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(netinfo[net])
        z.SetLocalClearance(mm(0.25))
        z.SetMinThickness(mm(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.3))
        z.SetThermalReliefSpokeWidth(mm(0.5))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        poly = z.Outline()
        poly.NewOutline()
        for x, y in ((0.3, 0.3), (BW - 0.3, 0.3), (BW - 0.3, BH - 0.3), (0.3, BH - 0.3)):
            poly.Append(mm(OX + x), mm(OY + y))
        board.Add(z)

    t = pcbnew.PCB_TEXT(board)
    t.SetText("SMD zone 50x50 (hot plate)")
    t.SetPosition(pt(25.0, 70.5))
    t.SetLayer(pcbnew.User_1)
    board.Add(t)

    place_refs(board, fps)
    board.Save(out)
    write_netclasses(os.path.splitext(out)[0] + ".kicad_pro")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
