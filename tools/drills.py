"""List pads with drills (and courtyard sizes) for the board's footprints (planning aid)."""
import sys

import pcbnew

mm = pcbnew.ToMM
for full in sys.argv[1:]:
    lib, name = full.split(":")
    fp = pcbnew.FootprintLoad(f"/usr/share/kicad/footprints/{lib}.pretty", name)
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    cb = cy.BBox() if cy.OutlineCount() else None
    print("==", full, f"courtyard {mm(cb.GetWidth()):.2f} x {mm(cb.GetHeight()):.2f}" if cb else "no courtyard")
    seen = set()
    for p in fp.Pads():
        d = p.GetDrillSize()
        key = (p.GetNumber(), p.GetAttribute(), d.x, d.y)
        if d.x and key not in seen:
            seen.add(key)
            print(f"   pad '{p.GetNumber()}' attr={p.GetAttribute()} drill {mm(d.x):.2f}x{mm(d.y):.2f} "
                  f"size {mm(p.GetSize().x):.2f}x{mm(p.GetSize().y):.2f}")
