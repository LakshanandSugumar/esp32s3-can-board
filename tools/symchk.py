"""Print pin maps of stock KiCad symbols, to cross-check the inline SKiDL pinouts.

    /usr/bin/python3 tools/symchk.py
"""
import glob
import re

NAMES = ["ESP32-S3-WROOM-1", "USBLC6-2SC6", "USBLC6-2P6", "SN65HVD230",
         "AP2112K-3.3", "AP2204K-1.5", "PESD1CAN", "PESD2CAN", "NUP2105L"]

for f in sorted(glob.glob("/usr/share/kicad/symbols/*.kicad_sym")):
    t = open(f).read()
    for n in NAMES:
        i = t.find(f'(symbol "{n}"')
        if i < 0:
            continue
        j = t.find('\n\t(symbol "', i + 10)
        blk = t[i:j if j > 0 else None]
        ext = re.search(r'\(extends "([^"]+)"', blk)
        pins = re.findall(r'\(pin \w+ \w+.*?\(name "([^"]*)".*?\(number "([^"]*)"', blk, re.S)
        pins = sorted(set(pins), key=lambda p: (len(p[1]), p[1]))
        print(f.split("/")[-1], n, ("extends=" + ext.group(1)) if ext else "")
        print("   ", " ".join(f"{num}={nm}" for nm, num in pins))
