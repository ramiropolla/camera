"""Generate KiCad 10 hierarchical schematics from a netlist-style description.

Every pin gets a global label with its net name (GND gets a power symbol), so
the drawing is a readable netlist. Unconnected pins get no-connect flags.
"""
import copy
import os
import uuid
import zlib

from sexp import Str, dump, find, find1, parse

KICAD_SYM = os.environ["KICAD10_SYMBOL_DIR"]
G = 2.54
PROJECT = "drive_test"


_NS = uuid.UUID("6f1c2a4e-9a53-4d2b-8e3c-0d7a5b1e2f10")


def uid(seed):
    """UUID derived from a name (sheet, reference, pin), so an edit to one
    part only changes that part's lines and the schematic-PCB links hold."""
    return str(uuid.uuid5(_NS, seed))


_numbers = {}


def stable_number(key):
    """Reference number for power symbols and flags, derived from key."""
    n = zlib.crc32(key.encode()) % 100000
    if _numbers.setdefault(n, key) != key:
        raise ValueError(f"reference number clash: {key} / {_numbers[n]}")
    return f"{n:05d}"


def snap(v):
    return round(v / 1.27) * 1.27


class Library:
    def __init__(self, project_lib):
        self.files = {}
        self.project_lib = project_lib
        self.cache = {}

    def _lib(self, name):
        if name not in self.files:
            if name == PROJECT:
                paths = [self.project_lib]
            else:
                # Stock libraries are directories with one file per symbol.
                d = os.path.join(KICAD_SYM, name + ".kicad_symdir")
                paths = [os.path.join(d, f) for f in sorted(os.listdir(d))]
            syms = {}
            for path in paths:
                with open(path) as f:
                    tree = parse(f.read())[0]
                syms.update({x[1]: x for x in find(tree, "symbol")})
            self.files[name] = syms
        return self.files[name]

    def get(self, lib_id):
        """Flattened symbol (extends resolved), named lib_id."""
        if lib_id in self.cache:
            return self.cache[lib_id]
        lib, name = lib_id.split(":")
        syms = self._lib(lib)
        sym = copy.deepcopy(syms[name])
        ext = find1(sym, "extends")
        if ext:
            parent = copy.deepcopy(self.get(f"{lib}:{ext[1]}"))
            pname = ext[1]
            # Child properties override the parent's.
            props = {p[1]: p for p in find(sym, "property")}
            out = [Str(lib_id)]
            for x in parent[2:]:
                if isinstance(x, list) and x[0] == "property" and x[1] in props:
                    out.append(props.pop(x[1]))
                elif isinstance(x, list) and x[0] == "symbol":
                    x[1] = Str(x[1].replace(pname.split(":")[-1], name, 1))
                    out.append(x)
                else:
                    out.append(x)
            # Remaining child-only properties go before the unit symbols.
            idx = next(i for i, x in enumerate(out) if isinstance(x, list) and x[0] == "symbol")
            for p in props.values():
                out.insert(idx, p)
            sym = ["symbol"] + out
        else:
            sym[1] = Str(lib_id)
        self.cache[lib_id] = sym
        return sym

    def pins(self, lib_id, unit=1):
        sym = self.get(lib_id)
        res = []
        for sub in find(sym, "symbol"):
            parts = sub[1].rsplit("_", 2)
            u = int(parts[1])
            style = int(parts[2])
            if u not in (0, unit) or style not in (0, 1):
                continue
            for p in find(sub, "pin"):
                at = find1(p, "at")
                res.append({
                    "type": p[1],
                    "x": float(at[1]),
                    "y": float(at[2]),
                    "angle": float(at[3]) if len(at) > 3 else 0.0,
                    "name": find1(p, "name")[1],
                    "number": find1(p, "number")[1],
                    "hidden": any(x == "hide" for x in p) or bool(find1(p, "hide")),
                })
        return res

    def body(self, lib_id):
        """Bounding box of the body rectangles in schematic orientation (y down)."""
        xs = []
        ys = []
        for sub in find(self.get(lib_id), "symbol"):
            for r in find(sub, "rectangle"):
                for k in ("start", "end"):
                    pt = find1(r, k)
                    xs.append(float(pt[1]))
                    ys.append(-float(pt[2]))
        if not xs:
            return None
        return min(xs), max(xs), min(ys), max(ys)

    def is_power(self, lib_id):
        return bool(find1(self.get(lib_id), "power"))


class Part:
    def __init__(self, ref, lib_id, value, footprint="", nets=None, dnp=False,
                 props=None):
        self.ref = ref
        self.lib_id = lib_id
        self.value = value
        self.footprint = footprint
        self.nets = nets or {}
        self.dnp = dnp
        self.props = props or {}


def label_len(name):
    return 1.0 * len(name) + 3.0


def rot(x, y, r):
    """Library (y up) offset to schematic (y down) offset for rotation r."""
    sx, sy = x, -y
    for _ in range(int(r // 90) % 4):
        sx, sy = sy, -sx
    return sx, sy


class Sheet:
    def __init__(self, name, title, lib):
        self.name = name
        self.title = title
        self.lib = lib
        self.blocks = []
        self.uuid = uid(f"sheet-file/{name}")
        self.sheet_uuid = uid(f"sheet/{name}")  # uuid of the sheet symbol in the root

    def block(self, title, parts):
        self.blocks.append((title, parts))

    # --- geometry -------------------------------------------------------
    def _resolve(self, part):
        pins = self.lib.pins(part.lib_id)
        assigned = {}
        for key, net in part.nets.items():
            key = str(key)
            match = [p for p in pins if p["number"] == key]
            if not match:
                match = [p for p in pins if p["name"] == key]
            if not match:
                raise KeyError(f"{part.ref}: no pin {key} in {part.lib_id}")
            for p in match:
                assigned[p["number"]] = net
        return pins, assigned

    def _extent(self, part):
        pins, assigned = self._resolve(part)
        xs = [p["x"] for p in pins] + [0]
        ys = [-p["y"] for p in pins] + [0]
        l, r, t, b = min(xs), max(xs), min(ys), max(ys)
        txt = 1.0 * max(len(part.ref), len(part.value)) + 3.0
        if len(pins) <= 2:
            r = max(r, txt)
        else:
            body = self.lib.body(part.lib_id)
            if body:
                t = min(t, body[2] - 6.35)
        for p in pins:
            net = assigned.get(p["number"])
            ln = 5.0 if net == "GND" else (label_len(net) if net else 1.0)
            a = p["angle"]
            if a == 0:
                l = min(l, p["x"] - ln)
            elif a == 180:
                r = max(r, p["x"] + ln)
            elif a == 270:
                t = min(t, -p["y"] - ln)
            else:
                b = max(b, -p["y"] + ln)
        return l, r, t, b

    # --- output -----------------------------------------------------------
    def render(self, root_uuid):
        items = []
        lib_ids = []
        path = f"/{root_uuid}/{self.sheet_uuid}"
        y = 25.4
        x_max = 400
        for title, parts in self.blocks:
            items.append(text_item(title, 15.24, y, 2.0, f"{self.name}/text/{title}"))
            y += 7.62
            x = 20.32
            row_b = 0
            for part in parts:
                l, r, t, b = self._extent(part)
                if x - l + r > x_max and x > 20.32:
                    x = 20.32
                    y += row_b + 7.62
                    row_b = 0
                px = snap(x - l)
                py = snap(y - t)
                items += self._place(part, px, py, path, lib_ids)
                x = px + r + 7.62
                row_b = max(row_b, b - t)
            y += row_b + 12.7
        return items, lib_ids, y

    def _place(self, part, px, py, path, lib_ids):
        out = []
        if part.lib_id not in lib_ids:
            lib_ids.append(part.lib_id)
        pins, assigned = self._resolve(part)
        power = self.lib.is_power(part.lib_id)
        in_bom = not power and find1(self.lib.get(part.lib_id), "in_bom")[1] == "yes"
        sym = ["symbol", ["lib_id", Str(part.lib_id)], ["at", px, py, 0], ["unit", 1],
               ["exclude_from_sim", "no"], ["in_bom", "yes" if in_bom else "no"],
               ["on_board", "yes"], ["dnp", "yes" if part.dnp else "no"],
               ["uuid", Str(uid(f"{self.name}/{part.ref}"))]]
        ys = [-p["y"] for p in pins] + [0]
        xs = [p["x"] for p in pins] + [0]
        top = min(ys)
        right = max(xs)
        if len(pins) <= 2 and not power:
            ref_at = (px + 2.54, py - 1.27)
            val_at = (px + 2.54, py + 1.27)
            just = ["justify", "left"]
        else:
            body = self.lib.body(part.lib_id)
            bl, bt = (body[0], body[2]) if body else (min(xs), top)
            ref_at = (px + bl, py + bt - 3.81)
            val_at = (px + bl, py + bt - 1.27)
            just = ["justify", "left"]
        hide_ref = power
        sym.append(prop("Reference", part.ref, ref_at, just, hide_ref))
        sym.append(prop("Value", part.value, val_at, just, part.lib_id == "power:GND"))
        sym.append(prop("Footprint", part.footprint, (px, py), None, True))
        sym.append(prop("Datasheet", "~", (px, py), None, True))
        for k, v in part.props.items():
            sym.append(prop(k, v, (px, py), None, True))
        for p in pins:
            sym.append(["pin", Str(p["number"]),
                        ["uuid", Str(uid(f"{self.name}/{part.ref}/{p['number']}"))]])
        sym.append(["instances", ["project", Str(PROJECT),
                                  ["path", Str(path), ["reference", Str(part.ref)],
                                   ["unit", 1]]]])
        out.append(sym)
        if part.lib_id == "power:GND":
            return out
        done = set()
        for p in pins:
            ex = snap(px + p["x"])
            ey = snap(py - p["y"])
            if (ex, ey) in done:
                continue
            net = assigned.get(p["number"])
            if net is None:
                if p["type"] in ("no_connect",) or p["hidden"]:
                    continue
                out.append(["no_connect", ["at", ex, ey],
                            ["uuid", Str(uid(f"{self.name}/{part.ref}/{p['number']}/nc"))]])
                done.add((ex, ey))
                continue
            done.add((ex, ey))
            a = p["angle"]
            if net == "GND":
                r = {0: 270, 180: 90, 270: 180, 90: 0}[a]
                key = f"{self.name}/{part.ref}/{p['number']}"
                out += self._place(Part(f"#PWR{stable_number(key)}", "power:GND", "GND"),
                                   ex, ey, path, lib_ids)
                out[-1][2] = ["at", ex, ey, r]
                continue
            la = {0: 180, 180: 0, 270: 90, 90: 270}[a]
            out.append(glabel(net, ex, ey, la, f"{self.name}/{part.ref}/{p['number']}"))
        return out


def font(size=1.27):
    return ["font", ["size", size, size]]


def prop(name, value, at, just, hide):
    eff = ["effects", font()]
    if just:
        eff.append(just)
    if hide:
        eff.append(["hide", "yes"])
    return ["property", Str(name), Str(value), ["at", round(at[0], 2), round(at[1], 2), 0], eff]


def glabel(net, x, y, angle, key):
    just = "right" if angle in (180, 270) else "left"
    return ["global_label", Str(net), ["shape", "passive"], ["at", x, y, angle],
            ["fields_autoplaced", "yes"],
            ["effects", font(), ["justify", just]], ["uuid", Str(uid(f"{key}/label"))],
            ["property", Str("Intersheetrefs"), Str("${INTERSHEET_REFS}"), ["at", x, y, 0],
             ["effects", font(), ["hide", "yes"]]]]


def text_item(s, x, y, size, key):
    return ["text", Str(s), ["exclude_from_sim", "no"], ["at", x, y, 0],
            ["effects", font(size), ["justify", "left", "bottom"]], ["uuid", Str(uid(key))]]


def write_sheet(path, sheet_uuid, items, lib, lib_ids, paper, title):
    libsyms = ["lib_symbols"] + [lib.get(i) for i in lib_ids]
    tree = ["kicad_sch", ["version", 20260306], ["generator", Str("eeschema")],
            ["generator_version", Str("10.0")], ["uuid", Str(sheet_uuid)],
            ["paper", Str(paper)],
            ["title_block", ["title", Str(title)]],
            libsyms] + items + [["embedded_fonts", "no"]]
    with open(path, "w") as f:
        f.write(dump(tree) + "\n")


def build(outdir, sheets, lib, root_title, notes=()):
    refs = [p.ref for sh in sheets for _, ps in sh.blocks for p in ps]
    dup = sorted({r for r in refs if refs.count(r) > 1})
    if dup:
        raise ValueError(f"duplicate references: {dup}")
    root_uuid = uid("root")
    root_items = []
    for i, sh in enumerate(sheets):
        items, lib_ids, height = sh.render(root_uuid)
        paper = "A3" if height < 280 else "A2"
        fname = f"{sh.name}.kicad_sch"
        write_sheet(os.path.join(outdir, fname), sh.uuid, items, lib, lib_ids, paper, sh.title)
        x = 25.4 + (i % 3) * 63.5
        y = 38.1 + (i // 3) * 45.72
        root_items.append(
            ["sheet", ["at", x, y], ["size", 50.8, 25.4], ["fields_autoplaced", "yes"],
             ["stroke", ["width", 0.1524], ["type", "solid"]],
             ["fill", ["color", 0, 0, 0, 0.0]], ["uuid", Str(sh.sheet_uuid)],
             ["property", Str("Sheetname"), Str(sh.title), ["at", x, y - 0.7, 0],
              ["effects", font(), ["justify", "left", "bottom"]]],
             ["property", Str("Sheetfile"), Str(fname), ["at", x, y + 26.0, 0],
              ["effects", font(), ["justify", "left", "top"]]],
             ["instances", ["project", Str(PROJECT),
                            ["path", Str(f"/{root_uuid}"), ["page", Str(str(i + 2))]]]]])
    ny = 140
    for n in notes:
        root_items.append(text_item(n, 25.4, ny, 1.27, f"root/text/{n}"))
        ny += 4.5
    tree = ["kicad_sch", ["version", 20260306], ["generator", Str("eeschema")],
            ["generator_version", Str("10.0")], ["uuid", Str(root_uuid)],
            ["paper", Str("A3")], ["title_block", ["title", Str(root_title)]],
            ["lib_symbols"]] + root_items + [
        ["sheet_instances", ["path", Str("/"), ["page", Str("1")]]],
        ["embedded_fonts", "no"]]
    with open(os.path.join(outdir, f"{PROJECT}.kicad_sch"), "w") as f:
        f.write(dump(tree) + "\n")
