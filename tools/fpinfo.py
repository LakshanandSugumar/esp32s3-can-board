"""Print footprint bounding boxes, pad positions and keepouts (planning aid).

    /usr/bin/python3 tools/fpinfo.py [lib:name ...]
"""
import sys

import pcbnew

ROOT = "/usr/share/kicad/footprints"
mm = pcbnew.ToMM
for full in sys.argv[1:]:
    lib, name = full.split(":")
    fp = pcbnew.FootprintLoad(f"{ROOT}/{lib}.pretty", name)
    cy = fp.GetCourtyard(pcbnew.F_CrtYd) if hasattr(fp, "GetCourtyard") else None
    bb = fp.GetBoundingBox(False)
    print(f"== {full}")
    print(f"   bbox x[{mm(bb.GetLeft()):.2f},{mm(bb.GetRight()):.2f}] "
          f"y[{mm(bb.GetTop()):.2f},{mm(bb.GetBottom()):.2f}]")
    if cy is not None and cy.OutlineCount():
        cb = cy.BBox()
        print(f"   courtyard x[{mm(cb.GetLeft()):.2f},{mm(cb.GetRight()):.2f}] "
              f"y[{mm(cb.GetTop()):.2f},{mm(cb.GetBottom()):.2f}]")
    if "-v" in sys.argv[0:1] or len(fp.Pads()) <= 60:
        for p in fp.Pads():
            pos = p.GetPosition()
            sz = p.GetSize()
            print(f"   pad {p.GetNumber():>4} ({mm(pos.x):7.2f},{mm(pos.y):7.2f}) "
                  f"{mm(sz.x):.2f}x{mm(sz.y):.2f} {p.GetAttribute()}")
    for z in fp.Zones():
        b = z.GetBoundingBox()
        print(f"   ZONE keepout={z.GetIsRuleArea()} layers={z.GetLayerSet().Seq().size() if hasattr(z.GetLayerSet().Seq(),'size') else '?'} "
              f"x[{mm(b.GetLeft()):.2f},{mm(b.GetRight()):.2f}] y[{mm(b.GetTop()):.2f},{mm(b.GetBottom()):.2f}]")
