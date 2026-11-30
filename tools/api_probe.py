"""Probe the pcbnew API of the installed KiCad (planning aid)."""
import pcbnew

print(pcbnew.Version())
for n in ["NewBoard", "CreateEmptyBoard", "ExportSpecctraDSN", "ImportSpecctraSES",
          "ZONE_FILLER", "NETCLASS", "PCB_VIA", "VIATYPE_THROUGH", "PCB_TEXT", "FOOTPRINT",
          "KIID_PATH", "WriteDRCReport", "SaveBoard", "PCB_SHAPE", "SHAPE_T_ARC"]:
    print(n, hasattr(pcbnew, n))
print(pcbnew.ExportSpecctraDSN.__doc__)
print(pcbnew.ImportSpecctraSES.__doc__)
import os
import tempfile

b = pcbnew.NewBoard(os.path.join(tempfile.mkdtemp(), "_probe.kicad_pcb"))
ds = b.GetDesignSettings()
ns = ds.m_NetSettings
print(type(ns), [m for m in dir(ns) if not m.startswith("_")])
dnc = ns.GetDefaultNetclass()
print([m for m in dir(dnc) if m.startswith("Set")])
print([m for m in dir(ds) if m.startswith("m_")])
