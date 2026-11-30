#!/bin/bash
# Download only the KiCad 3D models this board uses (the kicad-packages3D
# package is not installed system-wide). Render/export with:
#   kicad-cli pcb render -D KICAD10_3DMODEL_DIR="$PWD/3dmodels" ...
# Models land in ./3dmodels/ (git-ignored; KiCad library license applies).
set -e
DEST="$(cd "$(dirname "$0")/.." && pwd)/3dmodels"
BASE="https://gitlab.com/kicad/libraries/kicad-packages3D/-/raw/master"
MODELS="
RF_Module.3dshapes/ESP32-S3-WROOM-1.step
Connector_USB.3dshapes/USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal.step
Connector_JST.3dshapes/JST_GH_SM03B-GHS-TB_1x03-1MP_P1.25mm_Horizontal.step
Connector_PinHeader_2.54mm.3dshapes/PinHeader_1x04_P2.54mm_Vertical.step
Button_Switch_SMD.3dshapes/SW_SPST_TL3342.step
Resistor_SMD.3dshapes/R_0402_1005Metric.step
Resistor_SMD.3dshapes/R_0603_1608Metric.step
Capacitor_SMD.3dshapes/C_0402_1005Metric.step
Capacitor_SMD.3dshapes/C_0805_2012Metric.step
Fuse.3dshapes/Fuse_1206_3216Metric.step
LED_SMD.3dshapes/LED_0603_1608Metric.step
Package_TO_SOT_SMD.3dshapes/SOT-23.step
Package_TO_SOT_SMD.3dshapes/SOT-23-5.step
Package_TO_SOT_SMD.3dshapes/SOT-23-6.step
Package_SO.3dshapes/SOIC-8_3.9x4.9mm_P1.27mm.step
"
for m in $MODELS; do
  mkdir -p "$DEST/$(dirname "$m")"
  [ -s "$DEST/$m" ] && continue
  curl -fsSL --retry 2 -o "$DEST/$m" "$BASE/$m" && echo "ok   $m" || echo "FAIL $m"
done
