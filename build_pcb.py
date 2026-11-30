#!/usr/bin/python3
"""Build the ESP32-S3 CAN board with the KiCad 10 pcbnew Python API.

Run with KiCad's system python:
    /usr/bin/python3 build_pcb.py place    # new board from the netlist: outline, holes,
                                           # placement, rules, silkscreen -> .kicad_pcb + .dsn
    bash route.sh                          # autoroute with Freerouting -> .ses
    /usr/bin/python3 build_pcb.py finish   # import .ses, GND pours both layers, stitching vias, refill

Board coordinates: the top-left corner of the board is (X0, Y0) = (100, 100) mm.
All placement below is given relative to that corner (x right, y down).
"""
import math
import os
import re
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "esp32s3_can"
PCB = os.path.join(HERE, f"{NAME}.kicad_pcb")
DSN = os.path.join(HERE, f"{NAME}.dsn")
SES = os.path.join(HERE, f"{NAME}.ses")
NETLIST = os.path.join(HERE, "out", f"{NAME}.net")
FPROOT = "/usr/share/kicad/footprints"

MM = pcbnew.FromMM
X0, Y0 = 100.0, 100.0
W, H, R_CORNER = 45.0, 30.0, 2.0


def P(x, y):
    """Board-relative mm -> internal units VECTOR2I."""
    return pcbnew.VECTOR2I(MM(X0 + x), MM(Y0 + y))


# ---------------------------------------------------------------------------
# Design rules (JLCPCB 2-layer standard process)
# ---------------------------------------------------------------------------
TRACK, CLEAR = 0.15, 0.15
VIA_D, VIA_DRILL = 0.6, 0.3
POWER_TRACK = 0.4
POWER_NETS = ["GND", "+3V3", "+5V", "VBUS"]
ROUTE_CLEAR = 0.2           # clearance given to the autorouter (see stage_place)
ZONE_CLEAR = 0.25           # pour-to-other-copper clearance (a bit above minimum)

# ---------------------------------------------------------------------------
# Placement: ref -> (x, y, rotation_deg, side)   (board-relative mm)
# Rotation follows KiCad: +90 turns local +y towards +x.
# ---------------------------------------------------------------------------
UX, UY = 23.5, 6.75          # module origin; local y=-6.75 (antenna boundary) = board top edge
PLACE = {
    # MCU module, antenna (local -y) overhangs the top edge
    "U3": (UX, UY, 0),
    # USB-C on the left short edge, mating face (local +y) towards -x, flush with the edge
    "J1": (3.67, 15.0, -90),
    "F1": (11.1, 10.9, 0),           # VBUS polyfuse, next to the upper VBUS pads
    "R1": (9.6, 14.0, 90),           # CC1 5.1k
    "R2": (11.1, 14.0, 90),          # CC2 5.1k
    "U1": (11.1, 17.3, 180),         # USBLC6 between connector and module USB pins (13/14)
    # 3.3 V LDO block, top-left, close to module pin 2 (3V3)
    "U2": (9.0, 7.6, 0),
    "C1": (4.0, 8.0, 0),             # LDO in 10u
    "C2": (6.35, 8.0, 90),           # LDO in 1u
    "C3": (7.6, 2.2, 90),            # LDO out 10u
    "C4": (9.3, 2.2, 90),            # LDO out 1u
    "C5": (11.0, 2.4, 90),           # module 22u at pin 2
    "C6": (12.9, 2.4, 90),           # module 100n at pins 1/2
    "R4": (12.9, 5.0, 90),           # EN pull-up, at pin 3
    "C7": (12.9, 7.1, 90),           # EN RC cap, at pin 3
    # Power LED under the USB connector
    "D1": (4.6, 21.8, 0),
    "R3": (8.3, 21.8, 0),
    # Buttons along the bottom edge
    "SW1": (11.0, 26.3, 0),          # RESET
    "SW2": (20.6, 26.3, 0),          # BOOT
    "R5": (29.4, 21.7, 0),           # IO0 pull-up
    # UART header, right of the module next to TXD0/RXD0 (pins 37/36)
    "J2": (35.2, 2.6, 0),
    # CAN group: transceiver bottom-right, protection + termination next to J3
    "U4": (34.6, 25.0, 0),
    "C8": (29.6, 25.6, 90),          # transceiver VCC decoupling, at pins 2/3
    "R6": (39.6, 21.8, 0),           # Rs -> GND
    "JP1": (35.6, 13.7, 0),
    "R7": (35.6, 16.3, 0),
    "D2": (35.6, 19.9, 0),
    "J3": (42.0, 15.0, 90),          # JST-GH on the right short edge, opening towards +x
}
HOLES = [(3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5)]

# Silkscreen function labels, anchored to a footprint (placed by the collision search)
LABELS = {
    "SW1": "RST", "SW2": "BOOT", "JP1": "TERM", "D1": "PWR",
    "J3": "CAN", "J2": "UART",
}
BACK_TEXT = [  # bottom silkscreen, board-relative centre, lines
    ((W / 2, 8.5), ["ESP32-S3 CAN NODE", "rev A  2026-11"], 1.2),
    ((W / 2, 15.0), ["J3 CAN: 1 CANH  2 CANL  3 GND",
                     "J2 UART: 1 3V3  2 TX  3 RX  4 GND",
                     "JP1 bridged = 120R bus termination",
                     "Download: hold BOOT, tap RST"], 0.9),
]
J2_PINLABELS = ["3V3", "TX", "RX", "GND"]
J3_PINLABELS = {"1": "H", "2": "L", "3": "G"}


# ---------------------------------------------------------------------------
# Netlist reader (KiCad s-expression netlist written by SKiDL)
# ---------------------------------------------------------------------------
def sexp(text):
    tokens = re.findall(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+', text)
    stack, cur = [], []
    for t in tokens:
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done, cur = cur, stack.pop()
            cur.append(done)
        else:
            cur.append(t[1:-1] if t.startswith('"') else t)
    return cur[0]


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def val(node, key, default=None):
    f = find(node, key)
    return f[0][1] if f and len(f[0]) > 1 else default


def read_netlist(path):
    root = sexp(open(path).read())
    comps = {}
    for c in find(find(root, "components")[0], "comp"):
        comps[val(c, "ref")] = dict(value=val(c, "value"), footprint=val(c, "footprint"),
                                    tstamp=val(c, "tstamps") or val(c, "tstamp"),
                                    desc=val(c, "description", ""))
    nets = {}
    for n in find(find(root, "nets")[0], "net"):
        nets[val(n, "name")] = [(val(nd, "ref"), val(nd, "pin")) for nd in find(n, "node")]
    return comps, nets


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def load_fp(fpid):
    lib, name = fpid.split(":")
    fp = pcbnew.FootprintLoad(f"{FPROOT}/{lib}.pretty", name)
    if fp is None:
        sys.exit(f"footprint not found: {fpid}")
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def add_outline(board):
    """Rounded-rectangle outline on Edge.Cuts."""
    r = R_CORNER
    lines = [((r, 0), (W - r, 0)), ((W, r), (W, H - r)),
             ((W - r, H), (r, H)), ((0, H - r), (0, r))]
    for a, b in lines:
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(*a)); s.SetEnd(P(*b))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
        board.Add(s)
    k = r * (1 - math.sqrt(0.5))
    arcs = [((0, r), (k, k), (r, 0)), ((W - r, 0), (W - k, k), (W, r)),
            ((W, H - r), (W - k, H - k), (W - r, H)), ((r, H), (k, H - k), (0, H - r))]
    for a, m, b in arcs:
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(P(*a), P(*m), P(*b))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
        board.Add(s)


def setup_rules(board):
    ds = board.GetDesignSettings()
    ds.m_TrackMinWidth = MM(TRACK)
    ds.m_MinClearance = MM(CLEAR)
    ds.m_ViasMinSize = MM(0.5)
    ds.m_MinThroughDrill = MM(0.3)
    ds.m_ViasMinAnnularWidth = MM(0.1)
    ds.m_HoleClearance = MM(0.2)
    ds.m_HoleToHoleMin = MM(0.5)
    ds.m_CopperEdgeClearance = MM(0.3)
    ds.m_MinSilkTextHeight = MM(0.8)
    ds.m_MinSilkTextThickness = MM(0.12)
    ds.m_SolderMaskMinWidth = MM(0.1)
    ds.SetBoardThickness(MM(1.6))

    ns = ds.m_NetSettings
    dnc = ns.GetDefaultNetclass()
    dnc.SetTrackWidth(MM(TRACK)); dnc.SetClearance(MM(CLEAR))
    dnc.SetViaDiameter(MM(VIA_D)); dnc.SetViaDrill(MM(VIA_DRILL))
    pwr = pcbnew.NETCLASS("Power")
    pwr.SetTrackWidth(MM(POWER_TRACK)); pwr.SetClearance(MM(CLEAR))
    pwr.SetViaDiameter(MM(VIA_D)); pwr.SetViaDrill(MM(VIA_DRILL))
    pwr.SetDescription("Power nets, 0.4 mm tracks")
    ns.SetNetclass("Power", pwr)
    for n in POWER_NETS:
        ns.SetNetclassPatternAssignment(n, "Power")
    # Track/via presets offered in the editor
    ds.m_TrackWidthList.append(MM(TRACK))
    ds.m_TrackWidthList.append(MM(POWER_TRACK))
    ds.m_ViasDimensionsList.append(pcbnew.VIA_DIMENSION(MM(VIA_D), MM(VIA_DRILL)))


def bbox_mm(b):
    return (pcbnew.ToMM(b.GetLeft()), pcbnew.ToMM(b.GetTop()),
            pcbnew.ToMM(b.GetRight()), pcbnew.ToMM(b.GetBottom()))


def overlap(a, b, m=0.0):
    return not (a[2] + m <= b[0] or b[2] + m <= a[0] or a[3] + m <= b[1] or b[3] + m <= a[1])


class SilkPlacer:
    """Place silkscreen text where it does not hit pads, silk, other text, holes or the edge."""

    def __init__(self, board, side=pcbnew.F_SilkS):
        self.board, self.side = board, side
        cu = pcbnew.F_Cu if side == pcbnew.F_SilkS else pcbnew.B_Cu
        crt = pcbnew.F_CrtYd if side == pcbnew.F_SilkS else pcbnew.B_CrtYd
        self.hard, self.soft = [], []
        for fp in board.GetFootprints():
            for p in fp.Pads():
                if p.IsOnLayer(cu) or p.GetDrillSizeX() > 0:
                    self.hard.append(bbox_mm(p.GetBoundingBox()))
            for g in fp.GraphicalItems():
                if g.GetLayer() == side and g.GetClass() == "PCB_SHAPE":
                    self.hard.append(bbox_mm(g.GetBoundingBox()))
            if fp.GetLayer() == pcbnew.F_Cu and side == pcbnew.F_SilkS:
                cy = fp.GetCourtyard(crt)
                if cy.OutlineCount():
                    self.soft.append((fp.GetReference(), bbox_mm(cy.BBox())))
        self.texts = []
        self.inner = (0.6, 0.6, W - 0.6, H - 0.6)  # stay 0.6 mm inside the board edge

    def ok(self, bb, owner, allow_bodies):
        x0, y0 = X0, Y0
        r = (bb[0] - x0, bb[1] - y0, bb[2] - x0, bb[3] - y0)
        if r[0] < self.inner[0] or r[1] < self.inner[1] or r[2] > self.inner[2] or r[3] > self.inner[3]:
            return False
        if any(overlap(bb, h, 0.15) for h in self.hard + self.texts):
            return False
        if not allow_bodies and any(overlap(bb, s, 0.0) for ref, s in self.soft if ref != owner):
            return False
        return True

    def place(self, text_item, fp, prefer=("top", "bottom", "left", "right")):
        """Try positions around fp's courtyard; return True if placed."""
        cy = fp.GetCourtyard(pcbnew.F_CrtYd if self.side == pcbnew.F_SilkS else pcbnew.B_CrtYd)
        cb = bbox_mm(cy.BBox()) if cy.OutlineCount() else bbox_mm(fp.GetBoundingBox(False))
        text_item.SetPosition(pcbnew.VECTOR2I(0, 0))
        tb = bbox_mm(text_item.GetBoundingBox())
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        cx, cyy = (cb[0] + cb[2]) / 2, (cb[1] + cb[3]) / 2
        cands = []
        for d in (0.1, 0.5, 1.0, 1.6):
            for side in prefer:
                for s in (0, -0.3, 0.3, -0.6, 0.6, -1.2, 1.2):
                    if side == "top":
                        cands.append((cx + s * tw, cb[1] - d - th / 2))
                    elif side == "bottom":
                        cands.append((cx + s * tw, cb[3] + d + th / 2))
                    elif side == "left":
                        cands.append((cb[0] - d - tw / 2, cyy + s * 2 * th))
                    elif side == "right":
                        cands.append((cb[2] + d + tw / 2, cyy + s * 2 * th))
        owner = fp.GetReference()
        for allow in (False, True):
            for x, y in cands:
                text_item.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
                bb = bbox_mm(text_item.GetBoundingBox())
                if self.ok(bb, owner, allow):
                    self.texts.append(bb)
                    return True
        return False

    def reserve(self, text_item):
        self.texts.append(bbox_mm(text_item.GetBoundingBox()))


def style_text(t, h=0.8, thick=0.15):
    t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h)))
    t.SetTextThickness(MM(thick))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
    t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    t.SetTextAngleDegrees(0)
    t.SetKeepUpright(True)


def board_text(board, txt, x, y, layer, h=0.8, thick=0.15):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(txt)
    t.SetLayer(layer)
    style_text(t, h, thick)
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    t.SetPosition(P(x, y))
    board.Add(t)
    return t


# ---------------------------------------------------------------------------
# Stage 1: placement
# ---------------------------------------------------------------------------
def stage_place():
    comps, nets = read_netlist(NETLIST)
    board = pcbnew.NewBoard(PCB)
    board.SetCopperLayerCount(2)
    setup_rules(board)
    add_outline(board)
    board.GetDesignSettings().SetAuxOrigin(P(0, H))   # bottom-left corner: drill/pos origin
    board.GetDesignSettings().SetGridOrigin(P(0, H))

    netinfo = {}
    for name in nets:
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netinfo[name] = ni
    pinnet = {(r, p): n for n, nodes in nets.items() for r, p in nodes}

    missing = set(comps) - set(PLACE)
    if missing:
        sys.exit(f"no placement for {sorted(missing)}")

    for ref, c in sorted(comps.items()):
        fp = load_fp(c["footprint"])
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        if c["tstamp"]:
            fp.SetPath(pcbnew.KIID_PATH(f"/{c['tstamp']}"))
        if c["desc"]:
            fp.SetField("Description", c["desc"]) if hasattr(fp, "SetField") else None
        x, y, rot = PLACE[ref]
        fp.SetPosition(P(x, y))
        fp.SetOrientationDegrees(rot)
        for pad in fp.Pads():
            n = pinnet.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(netinfo[n])
        if ref.startswith("JP"):
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
        board.Add(fp)

    # ESP32-S3-WROOM-1 EP thermal vias are 0.2 mm in the stock footprint; JLCPCB's
    # standard 2-layer process needs >= 0.3 mm, so open them up on this board.
    u3 = board.FindFootprintByReference("U3")
    for pad in u3.Pads():
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and pcbnew.ToMM(pad.GetDrillSizeX()) < 0.3:
            pad.SetDrillSize(pcbnew.VECTOR2I(MM(0.3), MM(0.3)))

    for i, (x, y) in enumerate(HOLES, 1):
        h = load_fp("MountingHole:MountingHole_2.7mm_M2.5")
        h.SetReference(f"H{i}")
        h.SetValue("M2.5")
        h.SetPosition(P(x, y))
        h.SetExcludedFromBOM(True)
        h.SetExcludedFromPosFiles(True)
        h.Reference().SetVisible(False)
        board.Add(h)

    # Keep F.Cu tracks out from under the module body (between its pad rows).
    # Vias and the GND pour are still allowed there (EP thermal path to B.Cu).
    ka = pcbnew.ZONE(board)
    ka.SetIsRuleArea(True)
    ka.SetLayer(pcbnew.F_Cu)
    ka.SetDoNotAllowTracks(True)
    ka.SetDoNotAllowVias(False)
    ka.SetDoNotAllowZoneFills(False)
    ka.SetDoNotAllowPads(False)
    ka.SetDoNotAllowFootprints(False)
    ka.SetZoneName("no_top_tracks_under_module")
    ol = ka.Outline()
    ol.NewOutline()
    for x, y in [(UX - 7.85, 0.3), (UX + 7.85, 0.3), (UX + 7.85, UY + 11.6), (UX - 7.85, UY + 11.6)]:
        ol.Append(MM(X0 + x), MM(Y0 + y))
    board.Add(ka)

    silk(board)

    # Sanity print of key pad positions (board-relative)
    for ref, pads in [("J1", ["A5", "B5", "A6", "A7", "A4", "A9", "SH"]), ("J3", ["1", "2", "3", "MP"]),
                      ("U3", ["1", "2", "3", "13", "14", "27", "36", "37"]), ("U1", ["1", "3", "5"]),
                      ("SW1", ["1", "2"]), ("J2", ["1", "4"])]:
        fp = board.FindFootprintByReference(ref)
        s = []
        for p in fp.Pads():
            if p.GetNumber() in pads:
                q = p.GetPosition()
                s.append(f"{p.GetNumber()}({pcbnew.ToMM(q.x) - X0:.2f},{pcbnew.ToMM(q.y) - Y0:.2f})")
        print(f"{ref:4}", " ".join(s))

    write_project_files(board)
    pcbnew.SaveBoard(PCB, board)
    # Freerouting does not check drill-to-drill spacing (0.5 mm), so route with a
    # 0.2 mm clearance: 0.6 mm vias then sit >= 0.8 mm apart (0.5 mm hole-to-hole).
    # The saved board keeps the 0.15 mm JLCPCB minimum.
    ns = board.GetDesignSettings().m_NetSettings
    for nc in (ns.GetDefaultNetclass(), ns.GetNetClassByName("Power")):
        nc.SetClearance(MM(ROUTE_CLEAR))
    ok = pcbnew.ExportSpecctraDSN(board, DSN)
    print(f"saved {PCB}\nDSN export {'ok' if ok else 'FAILED'}: {DSN}")


def write_project_files(board):
    """Project-local footprint library table (so DRC can compare against the stock
    libraries) and custom DRC rules."""
    libs = sorted({fp.GetFPID().GetLibNickname().wx_str() if hasattr(fp.GetFPID().GetLibNickname(), "wx_str")
                   else str(fp.GetFPID().GetLibNickname()) for fp in board.GetFootprints()})
    with open(os.path.join(HERE, "fp-lib-table"), "w") as f:
        f.write("(fp_lib_table\n  (version 7)\n")
        for lib in libs:
            f.write(f'  (lib (name "{lib}")(type "KiCad")(uri "{FPROOT}/{lib}.pretty")(options "")(descr ""))\n')
        f.write(")\n")
    with open(os.path.join(HERE, f"{NAME}.kicad_dru"), "w") as f:
        f.write("""(version 1)

# The stock GCT USB4105 footprint (manufacturer land pattern) puts the A1/B12 GND
# pads 0.18 mm from the NPTH plastic locating-peg holes. Allow that for J1 only.
(rule "USB-C locating pegs"
   (constraint hole_clearance (min 0.15mm))
   (condition "A.Parent == 'J1' && B.Parent == 'J1'"))
""")


def trim_offboard_silk(board, fp):
    """Remove footprint silkscreen that lies outside the board (antenna overhang)."""
    for g in list(fp.GraphicalItems()):
        if g.GetLayer() == pcbnew.F_SilkS and g.GetClass() == "PCB_SHAPE":
            bb = bbox_mm(g.GetBoundingBox())
            if bb[3] < Y0 + 0.3:
                fp.Remove(g)


def silk(board):
    trim_offboard_silk(board, board.FindFootprintByReference("U3"))
    sp = SilkPlacer(board)
    hidden = []
    # Big parts first, so they get the best spots
    order = sorted(board.GetFootprints(), key=lambda f: -f.GetArea() if hasattr(f, "GetArea") else 0)
    for fp in order:
        ref = fp.GetReference()
        if ref.startswith("H"):
            continue
        t = fp.Reference()
        t.SetLayer(pcbnew.F_SilkS)
        style_text(t, 0.8, 0.15)
        t.SetVisible(True)
        if ref == "U3":   # on the module body, below the antenna boundary
            t.SetPosition(P(UX, UY + 6.0))
            style_text(t, 1.0, 0.15)
            sp.reserve(t)
            continue
        if not sp.place(t, fp):
            t.SetVisible(False)
            hidden.append(ref)

    # Connector pin labels (fixed positions next to the pins)
    j2 = board.FindFootprintByReference("J2")
    for p in j2.Pads():
        q = p.GetPosition()
        t = board_text(board, J2_PINLABELS[int(p.GetNumber()) - 1],
                       pcbnew.ToMM(q.x) - X0 + 2.4, pcbnew.ToMM(q.y) - Y0, pcbnew.F_SilkS, 0.8, 0.15)
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        for dx in (1.6, 1.9, 2.2):
            t.SetPosition(pcbnew.VECTOR2I(q.x + MM(dx), q.y))
            if sp.ok(bbox_mm(t.GetBoundingBox()), "J2", True):
                sp.reserve(t)
                break
        else:
            board.Remove(t)
            print(f"  J2 pin label {p.GetNumber()} does not fit")

    for ref, label in LABELS.items():
        fp = board.FindFootprintByReference(ref)
        t = board_text(board, label, 0, 0, pcbnew.F_SilkS, 0.8, 0.15)
        if not sp.place(t, fp, prefer=("bottom", "top", "right", "left")):
            board.Remove(t)
            print(f"  label {label} for {ref} does not fit")

    # J3 pin letters
    j3 = board.FindFootprintByReference("J3")
    for p in j3.Pads():
        if p.GetNumber() in J3_PINLABELS:
            q = p.GetPosition()
            t = board_text(board, J3_PINLABELS[p.GetNumber()], 0, 0, pcbnew.F_SilkS, 0.8, 0.15)
            for dx in (1.4, 1.7, 2.0, 2.3):
                t.SetPosition(pcbnew.VECTOR2I(q.x - MM(dx), q.y))
                if sp.ok(bbox_mm(t.GetBoundingBox()), "J3", True):
                    sp.reserve(t)
                    break
            else:
                board.Remove(t)
                print(f"  J3 pin label {p.GetNumber()} does not fit")

    # Bottom side: title and connector pinouts
    for (x, y), lines, h in BACK_TEXT:
        for i, line in enumerate(lines):
            board_text(board, line, x, y + i * h * 1.6, pcbnew.B_SilkS, h, 0.15 if h < 1 else 0.2)
    if hidden:
        print("  reference text hidden (no room):", " ".join(hidden))


# ---------------------------------------------------------------------------
# Stage 2: import routing, pours, stitching
# ---------------------------------------------------------------------------
def make_zone(board, layer, net, prio):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(MM(ZONE_CLEAR))
    z.SetMinThickness(MM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.3))
    z.SetThermalReliefSpokeWidth(MM(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetZoneName(f"GND_{board.GetLayerName(layer)}")
    ol = z.Outline()
    ol.NewOutline()
    for x, y in [(0, 0), (W, 0), (W, H), (0, H)]:
        ol.Append(MM(X0 + x), MM(Y0 + y))
    board.Add(z)
    return z


def fill(board):
    filler = pcbnew.ZONE_FILLER(board)
    zones = board.Zones()
    filler.Fill(zones)


def stitch(board, pitch=2.5):
    """Add GND vias where both GND pours are solid, away from pads, holes and text."""
    gnd = board.FindNet("GND")
    zones = {z.GetLayer(): z for z in board.Zones() if not z.GetIsRuleArea()}
    margin = MM(VIA_D / 2 + 0.05)
    polys = {}
    for layer, z in zones.items():
        ps = pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(layer))
        ps.Deflate(margin, pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.01))
        polys[layer] = ps
    keep = []   # (x, y, r) exclusion circles in mm (board absolute)
    rects = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            rects.append(bbox_mm(p.GetBoundingBox()))
    for t in board.GetDrawings():
        if t.GetClass() == "PCB_TEXT":
            rects.append(bbox_mm(t.GetBoundingBox()))
    for fp in board.GetFootprints():
        for t in (fp.Reference(),):
            if t.IsVisible():
                rects.append(bbox_mm(t.GetBoundingBox()))
    for tr in board.GetTracks():
        if tr.GetClass() == "PCB_VIA":
            q = tr.GetPosition()
            keep.append((pcbnew.ToMM(q.x), pcbnew.ToMM(q.y), 1.0))
    added = 0
    n = 0
    y = 1.5
    while y < H - 1.0:
        x = 1.5
        while x < W - 1.0:
            ax, ay = X0 + x, Y0 + y
            pt = pcbnew.VECTOR2I(MM(ax), MM(ay))
            vb = (ax - 0.5, ay - 0.5, ax + 0.5, ay + 0.5)
            if (all(polys[l].Contains(pt) for l in (pcbnew.F_Cu, pcbnew.B_Cu))
                    and not any(overlap(vb, r, 0.1) for r in rects)
                    and all((ax - kx) ** 2 + (ay - ky) ** 2 >= kr ** 2 for kx, ky, kr in keep)):
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(pt)
                v.SetViaType(pcbnew.VIATYPE_THROUGH)
                v.SetWidth(MM(VIA_D))
                v.SetDrill(MM(VIA_DRILL))
                v.SetNet(gnd)
                board.Add(v)
                keep.append((ax, ay, pitch * 0.9))
                added += 1
            n += 1
            x += pitch
        y += pitch
    return added


def stage_finish():
    board = pcbnew.LoadBoard(PCB)
    for z in [z for z in board.Zones() if not z.GetIsRuleArea()]:
        board.Remove(z)
    if not pcbnew.ImportSpecctraSES(board, SES):
        sys.exit("SES import failed")
    ntr = sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_TRACK")
    nvia = sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_VIA")
    print(f"imported {ntr} track segments, {nvia} vias")
    gnd = board.FindNet("GND")
    make_zone(board, pcbnew.F_Cu, gnd, 0)
    make_zone(board, pcbnew.B_Cu, gnd, 0)
    fill(board)
    added = stitch(board)
    print(f"added {added} GND stitching vias")
    fill(board)
    pcbnew.SaveBoard(PCB, board)
    print(f"saved {PCB}")


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "place"
    {"place": stage_place, "finish": stage_finish}[stage]()
