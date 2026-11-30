"""Print WROOM-1 footprint graphics, pads and keepout rules (planning aid)."""
import pcbnew

mm = pcbnew.ToMM
fp = pcbnew.FootprintLoad("/usr/share/kicad/footprints/RF_Module.pretty", "ESP32-S3-WROOM-1")
print(pcbnew.Version())
for g in fp.GraphicalItems():
    b = g.GetBoundingBox()
    txt = g.GetText() if hasattr(g, "GetText") else ""
    print(f"{g.GetLayerName():10} {g.GetClass():12} x[{mm(b.GetLeft()):.2f},{mm(b.GetRight()):.2f}] "
          f"y[{mm(b.GetTop()):.2f},{mm(b.GetBottom()):.2f}] {txt}")
for p in fp.Pads():
    if p.GetNumber() in ("1", "2", "3", "14", "15", "26", "27", "40", "41"):
        pos, sz = p.GetPosition(), p.GetSize()
        print(f"pad {p.GetNumber():>3} ({mm(pos.x):.2f},{mm(pos.y):.2f}) {mm(sz.x):.2f}x{mm(sz.y):.2f}")
print("pads total", len(fp.Pads()))
z = fp.Zones()[0]
print("keepout: tracks", z.GetDoNotAllowTracks(), "vias", z.GetDoNotAllowVias(),
      "pads", z.GetDoNotAllowPads(), "pour", z.GetDoNotAllowZoneFills(),
      "fp", z.GetDoNotAllowFootprints())
