"""Summarise a kicad-cli DRC JSON report.

    /usr/bin/python3 tools/drc_summary.py report.json [--all]
"""
import collections
import json
import sys

rep = json.load(open(sys.argv[1]))
show_all = "--all" in sys.argv
for section in ("violations", "unconnected_items", "schematic_parity"):
    items = rep.get(section, [])
    cnt = collections.Counter((i["severity"], i["type"]) for i in items)
    print(f"== {section}: {len(items)}")
    for (sev, typ), n in sorted(cnt.items()):
        print(f"   {sev:8} {typ:32} {n}")
    if show_all or section != "violations" or len(items) < 40:
        for i in items:
            descs = " | ".join(f"{it['description']} @({it['pos']['x']:.2f},{it['pos']['y']:.2f})"
                               for it in i.get("items", []))
            print(f"   - [{i['severity']}] {i['type']}: {descs}")
