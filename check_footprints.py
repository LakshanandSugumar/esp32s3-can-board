"""Verify every footprint in the netlist exists in KiCad's stock library and
that each part's pin numbers match the footprint's pad names.

Run with the system python that has KiCad's pcbnew module:
    /usr/bin/python3 check_footprints.py out/esp32s3_can.net
"""
import os
import re
import sys

import pcbnew

net = open(os.path.expanduser(sys.argv[1])).read()
root = os.environ.get("KICAD_FP_DIR", "/usr/share/kicad/footprints")

# ref -> footprint, ref -> set of pins used in nets
comps = dict(re.findall(r'\(comp\s+\(ref "([^"]+)"\).*?\(footprint "([^"]+)"\)', net, re.S))
used = {}
for ref, pin in re.findall(r'\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', net):
    used.setdefault(ref, set()).add(pin)

bad = 0
cache = {}
for ref, fp in sorted(comps.items()):
    if fp not in cache:
        lib, name = fp.split(":")
        m = pcbnew.FootprintLoad(f"{root}/{lib}.pretty", name)
        cache[fp] = {p.GetNumber() for p in m.Pads()} if m else None
    pads = cache[fp]
    if pads is None:
        print(f"MISSING footprint  {ref}: {fp}")
        bad += 1
        continue
    missing = used.get(ref, set()) - pads
    if missing:
        print(f"PAD MISMATCH       {ref}: {fp} lacks pads {sorted(missing)}")
        bad += 1
    else:
        print(f"OK                 {ref}: {fp}")
print(f"\n{bad} problem(s)")
sys.exit(1 if bad else 0)
