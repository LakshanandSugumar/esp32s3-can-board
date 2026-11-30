"""Print a footprint's graphic items and pads (planning aid).

    /usr/bin/python3 tools/fp_graphics.py Lib:Name [...]
"""
import sys

import pcbnew

mm = pcbnew.ToMM
for full in sys.argv[1:]:
    lib, name = full.split(":")
    fp = pcbnew.FootprintLoad(f"/usr/share/kicad/footprints/{lib}.pretty", name)
    print("==", full)
    for g in fp.GraphicalItems():
        b = g.GetBoundingBox()
        txt = g.GetText() if hasattr(g, "GetText") else ""
        if g.GetLayerName() in ("F.Courtyard",):
            continue
        print(f"  {g.GetLayerName():12} x[{mm(b.GetLeft()):6.2f},{mm(b.GetRight()):6.2f}] "
              f"y[{mm(b.GetTop()):6.2f},{mm(b.GetBottom()):6.2f}] {txt}")
    for p in fp.Pads():
        pos, sz = p.GetPosition(), p.GetSize()
        print(f"  pad {p.GetNumber():>4} ({mm(pos.x):6.2f},{mm(pos.y):6.2f}) {mm(sz.x):.2f}x{mm(sz.y):.2f}")
    for m in fp.Models():
        print("  3D", m.m_Filename)
