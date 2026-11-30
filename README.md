# esp32s3-can-board

**A small ESP32-S3 CAN-bus node, designed entirely as code: SKiDL schematic → KiCad netlist →
scripted placement → Freerouting autoroute → KiCad DRC.**

> ⚠️ **Unfabricated prototype.** This board has never been ordered, assembled, powered or tested.
> It passes ERC and DRC, but the pinouts have not been checked against datasheets by a second person.
> Read [What is verified, and what isn't](#what-is-verified-and-what-isnt) before you order anything.

| Top | Bottom | Angled |
|---|---|---|
| ![top](docs/render_top.png) | ![bottom](docs/render_bottom.png) | ![angled](docs/render_angled.png) |

*Raytraced with `kicad-cli pcb render` from `esp32s3_can.kicad_pcb` (KiCad 10.0.8).*

## What it is
A 45 × 30 mm two-layer board for putting an ESP32-S3 on a CAN bus (robot joints, sensors, vehicle-style
networks). USB-C provides power, flashing and a console through the S3's native USB, so no USB-UART
chip is needed.

| Block | Parts | Notes |
|---|---|---|
| USB-C | J1 GCT USB4105-GF-A, R1/R2 5.1k, F1 500 mA PTC, U1 USBLC6-2SC6 | USB 2.0 sink. The 5.1k CC pull-downs ask any USB-C source for 5 V. Shield tied to GND |
| 3.3 V | U2 AP2112K-3.3 (600 mA), C1-C4 | Always on (EN tied to +5V). Power LED D1 + R3 |
| MCU | U3 ESP32-S3-WROOM-1-N16R8, C5 22 µF, C6 100 nF | Native USB on IO19 (D-) / IO20 (D+). Antenna overhangs the board edge |
| Reset/boot | R4 + C7 (EN RC), SW1 RESET, R5 + SW2 BOOT (IO0) | Hold BOOT, tap RESET → download mode |
| UART | J2 1×4 header: 3V3, TXD0, RXD0, GND | Backup console / programming |
| CAN | U4 SN65HVD230 (3.3 V), C8, R6 0R on Rs | TWAI TX = IO4, RX = IO5. Rs = 0R: high-speed mode; 10k-100k for slope control |
| CAN bus | JP1 + R7 120R termination, D2 PESD2CAN, J3 JST-GH 3-pin (CANH, CANL, GND) | Bridge JP1 only on the two end nodes of the bus. Not isolated |

Board: 2 layers, 0.15 mm track / 0.15 mm clearance, 0.6/0.3 mm vias (JLCPCB standard process rules),
GND pours on both layers with stitching vias, four M2.5 mounting holes (2.7 mm).
Full BOM with MPNs for the active parts: [`out/esp32s3_can_bom.csv`](out/esp32s3_can_bom.csv).

## Pipeline
```
esp32s3_can.py (SKiDL) ──ERC──► out/esp32s3_can.net + out/esp32s3_can_bom.csv
        │
build_pcb.py place  ──► esp32s3_can.kicad_pcb (outline, holes, placement, rules, silk) + .dsn
        │
route.sh (Freerouting, headless) ──► esp32s3_can.ses
        │
build_pcb.py finish ──► import routes, GND pours both layers, stitching vias, zone refill
        │
kicad-cli pcb drc / render
```
Symbols are defined inline in SKiDL (`tool=SKIDL`), so no KiCad symbol-library paths are needed.
There is **no `.kicad_sch` schematic**; the Python file is the schematic.

## How to run
Needs KiCad 10 (for `kicad-cli` and its `pcbnew` Python module), Python with `skidl`, and Java for Freerouting (routed here with OpenJDK 25).
All commands run from the repository root.

```bash
# 1. Schematic -> netlist + BOM (runs SKiDL ERC)
python esp32s3_can.py

# 2. Check every footprint exists and every pin number matches a pad (KiCad's system python)
/usr/bin/python3 check_footprints.py out/esp32s3_can.net

# 3. Layout (only if you change the circuit or placement; the routed board is committed)
/usr/bin/python3 build_pcb.py place
FREEROUTING_JAR=/path/to/freerouting.jar bash route.sh      # https://github.com/freerouting/freerouting/releases
/usr/bin/python3 build_pcb.py finish

# 4. Design-rule check
kicad-cli pcb drc --severity-all -o drc.json esp32s3_can.kicad_pcb

# 5. 3D renders (fetch the 15 STEP models this board uses first)
bash tools/fetch_3d.sh
kicad-cli pcb render -D KICAD10_3DMODEL_DIR="$PWD/3dmodels" --side top    --quality high -o docs/render_top.png    esp32s3_can.kicad_pcb
kicad-cli pcb render -D KICAD10_3DMODEL_DIR="$PWD/3dmodels" --side bottom --quality high -o docs/render_bottom.png esp32s3_can.kicad_pcb
kicad-cli pcb render -D KICAD10_3DMODEL_DIR="$PWD/3dmodels" --rotate "-50,0,-35" --perspective --floor \
    --quality high --zoom 0.9 -o docs/render_angled.png esp32s3_can.kicad_pcb

# 6. Gerbers + drill files (not committed)
mkdir -p gerbers
kicad-cli pcb export gerbers -o gerbers/ esp32s3_can.kicad_pcb
kicad-cli pcb export drill   -o gerbers/ esp32s3_can.kicad_pcb
```

`tools/` holds small helper scripts used while designing (footprint and pad inspection, drill
summary, DRC summary, a pcbnew API probe).

## Tech stack
SKiDL (schematic as code) · KiCad 10 (`pcbnew` Python API, `kicad-cli` for DRC, render, fab export) ·
Freerouting (Specctra DSN/SES autorouter) · Python 3 · KiCad stock footprint and 3D-model libraries.

## What is verified, and what isn't
**Verified (by tools, in software only)**
- SKiDL ERC: no errors or warnings. The netlist regenerates identically from `esp32s3_can.py` (apart from the timestamp).
- `check_footprints.py`: all 28 parts use footprints that exist in the KiCad 10 stock library, and every
  pin number used in the netlist exists as a pad on its footprint.
- KiCad 10.0.8 DRC: **0 errors, 0 unconnected items**. One warning remains: U3's footprint differs from the
  library copy, because `build_pcb.py` deliberately trims the module silkscreen that hangs off the board edge
  with the antenna. See [`drc.json`](drc.json).
- The 3D renders load the correct models for all footprints.

**Not verified**
- **Never fabricated, assembled, powered or tested.** No bring-up, no firmware, no CAN traffic.
- **Pinouts were entered from memory of the datasheets** and not yet checked against them. Before ordering,
  check at least the ESP32-S3-WROOM-1 pad map, the USBLC6-2SC6, PESD2CAN, AP2112K and SN65HVD230 pinouts.
  The footprint check proves pads exist, not that the functions are right.
- **SW1/SW2:** the footprint is `SW_SPST_TL3342`, but the BOM lists a C&K PTS526 part. Confirm the footprint
  and part match, or change one of them.
- No signal-integrity, impedance, thermal or current-capacity analysis. The USB D+/D- pair is autorouted,
  not length-matched or impedance-controlled (fine for USB full speed in practice, but unchecked).
- Antenna keep-out: the module antenna overhangs the board edge, but RF performance was not evaluated.
- No schematic parity check in KiCad (there is no `.kicad_sch`; the netlist is the source of truth).
- Passives have no MPNs. Pick them from your fab's basic-parts list (X5R/X7R, ≥ 10 V for the 10 µF and 22 µF).
- Design notes to keep in mind: on the N16R8 module IO35-IO37 are used by the octal PSRAM; IO3, IO45 and IO46 are
  strapping pins. Unused GPIOs are not broken out.

## License
MIT, see [LICENSE](LICENSE). KiCad footprints and 3D models are from the KiCad libraries
(CC-BY-SA 4.0 with the KiCad library exception); the 3D models are downloaded, not redistributed here.
