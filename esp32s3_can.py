#!/usr/bin/env python
"""
ESP32-S3 + USB-C + 3.3 V LDO + CAN transceiver board, described in SKiDL.

Outputs (written to ./out/):
  esp32s3_can.net      KiCad netlist (import into Pcbnew: File > Import > Netlist)
  esp32s3_can_bom.csv  Grouped bill of materials
  esp32s3_can_erc.txt  SKiDL ERC log

All symbols are defined inline (tool=SKIDL) so the script does not depend on
the KiCad symbol-library install path. Pin *numbers* match the pad names of
the referenced standard KiCad footprints.
"""
import csv
import os
import sys
from collections import OrderedDict

from skidl import (KICAD9, POWER, SKIDL, TEMPLATE, Net, Part, Pin, ERC,
                   generate_netlist, set_default_tool)
import builtins

default_circuit = builtins.default_circuit  # SKiDL 3 keeps it in builtins

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
NAME = "esp32s3_can"
os.makedirs(OUT, exist_ok=True)
set_default_tool(KICAD9)  # KiCad 6+ s-expression netlist; KiCad 10 reads it

P = Pin.types  # shorthand for pin electrical types


# ---------------------------------------------------------------------------
# Part templates
# ---------------------------------------------------------------------------
def tmpl(name, ref_prefix, footprint, pins, **fields):
    """Make a reusable part template from a list of (num, name, type)."""
    return Part(
        name=name, tool=SKIDL, dest=TEMPLATE, ref_prefix=ref_prefix,
        footprint=footprint,
        pins=[Pin(num=n, name=nm, func=t) for n, nm, t in pins],
        **fields,
    )


def two_pin(name, prefix, fp, t=P.PASSIVE):
    return tmpl(name, prefix, fp, [("1", "1", t), ("2", "2", t)])


R0402 = two_pin("R", "R", "Resistor_SMD:R_0402_1005Metric")
C0402 = two_pin("C", "C", "Capacitor_SMD:C_0402_1005Metric")
C0805 = two_pin("C", "C", "Capacitor_SMD:C_0805_2012Metric")
FUSE = two_pin("Polyfuse", "F", "Fuse:Fuse_1206_3216Metric")
LED = tmpl("LED", "D", "LED_SMD:LED_0603_1608Metric",
           [("1", "K", P.PASSIVE), ("2", "A", P.PASSIVE)])
BUTTON = tmpl("SW_Push", "SW", "Button_Switch_SMD:SW_SPST_TL3342",
              [("1", "1", P.PASSIVE), ("2", "2", P.PASSIVE)])
SJ = two_pin("SolderJumper_2_Open", "JP",
             "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm")

# ESP32-S3-WROOM-1 module (pads 1-40 + exposed pad 41)
WROOM_PINS = [
    ("1", "GND", P.PWRIN), ("2", "3V3", P.PWRIN), ("3", "EN", P.INPUT),
    ("4", "IO4", P.BIDIR), ("5", "IO5", P.BIDIR), ("6", "IO6", P.BIDIR),
    ("7", "IO7", P.BIDIR), ("8", "IO15", P.BIDIR), ("9", "IO16", P.BIDIR),
    ("10", "IO17", P.BIDIR), ("11", "IO18", P.BIDIR), ("12", "IO8", P.BIDIR),
    ("13", "IO19", P.BIDIR), ("14", "IO20", P.BIDIR), ("15", "IO3", P.BIDIR),
    ("16", "IO46", P.BIDIR), ("17", "IO9", P.BIDIR), ("18", "IO10", P.BIDIR),
    ("19", "IO11", P.BIDIR), ("20", "IO12", P.BIDIR), ("21", "IO13", P.BIDIR),
    ("22", "IO14", P.BIDIR), ("23", "IO21", P.BIDIR), ("24", "IO47", P.BIDIR),
    ("25", "IO48", P.BIDIR), ("26", "IO45", P.BIDIR), ("27", "IO0", P.BIDIR),
    ("28", "IO35", P.BIDIR), ("29", "IO36", P.BIDIR), ("30", "IO37", P.BIDIR),
    ("31", "IO38", P.BIDIR), ("32", "IO39", P.BIDIR), ("33", "IO40", P.BIDIR),
    ("34", "IO41", P.BIDIR), ("35", "IO42", P.BIDIR), ("36", "RXD0", P.BIDIR),
    ("37", "TXD0", P.BIDIR), ("38", "IO2", P.BIDIR), ("39", "IO1", P.BIDIR),
    ("40", "GND", P.PWRIN), ("41", "GND", P.PWRIN),
]
ESP32S3 = tmpl("ESP32-S3-WROOM-1", "U", "RF_Module:ESP32-S3-WROOM-1",
               WROOM_PINS)

# USB-C receptacle, USB 2.0 only (GCT USB4105 pad naming)
USBC = tmpl(
    "USB_C_Receptacle_USB2.0", "J",
    "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal",
    [("A1", "GND", P.PASSIVE), ("A12", "GND", P.PASSIVE),
     ("B1", "GND", P.PASSIVE), ("B12", "GND", P.PASSIVE),
     ("A4", "VBUS", P.PASSIVE), ("A9", "VBUS", P.PASSIVE),
     ("B4", "VBUS", P.PASSIVE), ("B9", "VBUS", P.PASSIVE),
     ("A5", "CC1", P.BIDIR), ("B5", "CC2", P.BIDIR),
     ("A6", "D+", P.BIDIR), ("B6", "D+", P.BIDIR),
     ("A7", "D-", P.BIDIR), ("B7", "D-", P.BIDIR),
     ("A8", "SBU1", P.BIDIR), ("B8", "SBU2", P.BIDIR),
     # The footprint has 4 THT shell pads, all named "SH" -> one pin covers all
     ("SH", "SHIELD", P.PASSIVE)],
)

# AP2112K-3.3 LDO, SOT-23-5
LDO = tmpl("AP2112K-3.3", "U", "Package_TO_SOT_SMD:SOT-23-5",
           [("1", "VIN", P.PWRIN), ("2", "GND", P.PWRIN), ("3", "EN", P.INPUT),
            ("4", "NC", P.NOCONNECT), ("5", "VOUT", P.PWROUT)])

# USBLC6-2SC6 USB ESD array, SOT-23-6
USBLC6 = tmpl("USBLC6-2SC6", "U", "Package_TO_SOT_SMD:SOT-23-6",
              [("1", "IO1", P.PASSIVE), ("2", "GND", P.PASSIVE),
               ("3", "IO2", P.PASSIVE), ("4", "IO2", P.PASSIVE),
               ("5", "VBUS", P.PASSIVE), ("6", "IO1", P.PASSIVE)])

# SN65HVD230 3.3 V CAN transceiver, SOIC-8
CANXCVR = tmpl("SN65HVD230", "U", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
               [("1", "D", P.INPUT), ("2", "GND", P.PWRIN),
                ("3", "VCC", P.PWRIN), ("4", "R", P.OUTPUT),
                ("5", "Vref", P.OUTPUT), ("6", "CANL", P.BIDIR),
                ("7", "CANH", P.BIDIR), ("8", "Rs", P.INPUT)])

# PESD2CAN CAN-bus ESD diode, SOT-23 (pins 1/2 = lines, 3 = common anode)
PESD2CAN = tmpl("PESD2CAN", "D", "Package_TO_SOT_SMD:SOT-23",
                [("1", "K1", P.PASSIVE), ("2", "K2", P.PASSIVE),
                 ("3", "A", P.PASSIVE)])

# 3-pin CAN connector (JST-GH, mounting pads tied to GND)
CANCONN = tmpl("Conn_CAN_3P", "J",
               "Connector_JST:JST_GH_SM03B-GHS-TB_1x03-1MP_P1.25mm_Horizontal",
               [("1", "CANH", P.PASSIVE), ("2", "CANL", P.PASSIVE),
                ("3", "GND", P.PASSIVE), ("MP", "MP", P.PASSIVE)])

# UART / programming header, 2.54 mm 1x4
UARTHDR = tmpl("Conn_01x04", "J",
               "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
               [(str(i), str(i), P.PASSIVE) for i in range(1, 5)])

# ---------------------------------------------------------------------------
# BOM metadata, keyed by (template name, value)
# ---------------------------------------------------------------------------
MPN = {
    "ESP32-S3-WROOM-1": ("Espressif", "ESP32-S3-WROOM-1-N16R8"),
    "USB_C_Receptacle_USB2.0": ("GCT", "USB4105-GF-A"),
    "AP2112K-3.3": ("Diodes Inc", "AP2112K-3.3TRG1"),
    "USBLC6-2SC6": ("STMicroelectronics", "USBLC6-2SC6"),
    "SN65HVD230": ("Texas Instruments", "SN65HVD230DR"),
    "PESD2CAN": ("Nexperia", "PESD2CAN,215"),
    "SW_Push": ("C&K", "PTS526 SM15 SMTR2 LFS"),
    "Conn_CAN_3P": ("JST", "SM03B-GHS-TB"),
}


_tag = iter(range(1, 10_000))


def mk(t, value, desc=""):
    # Stable tags -> stable KiCad timestamps, so re-running the script and
    # re-importing the netlist updates an existing PCB instead of replacing it.
    p = t(value=value, tag=f"p{next(_tag):03d}")
    p.fields["Description"] = desc
    return p


# ---------------------------------------------------------------------------
# Nets
# ---------------------------------------------------------------------------
gnd = Net("GND")
vbus = Net("VBUS")          # raw connector VBUS
v5 = Net("+5V")             # after polyfuse
v3 = Net("+3V3")
usb_dp, usb_dm = Net("USB_D+"), Net("USB_D-")
cc1, cc2 = Net("USB_CC1"), Net("USB_CC2")
en = Net("ESP_EN")
boot = Net("ESP_BOOT_IO0")
can_tx, can_rx = Net("CAN_TX"), Net("CAN_RX")
canh, canl = Net("CANH"), Net("CANL")
uart_tx, uart_rx = Net("UART0_TX"), Net("UART0_RX")
for n in (gnd, v3, v5, vbus):
    n.drive = POWER  # mark as power nets for ERC

# ---------------------------------------------------------------------------
# USB-C input
# ---------------------------------------------------------------------------
j_usb = mk(USBC, "USB-C", "USB-C receptacle, USB 2.0, 16-pin")
j_usb["GND"] += gnd
j_usb["SHIELD"] += gnd          # tie shield to GND (option: RC to GND)
j_usb["VBUS"] += vbus
j_usb["CC1"] += cc1
j_usb["CC2"] += cc2
j_usb["D+"] += usb_dp            # A6/B6 shorted
j_usb["D-"] += usb_dm            # A7/B7 shorted
# SBU1/SBU2 left unconnected
for p in (j_usb["SBU1"], j_usb["SBU2"]):
    p.do_erc = False

# 5.1k CC pull-downs: identify as UFP sink, get 5 V from any C source
for cc in (cc1, cc2):
    r = mk(R0402, "5.1k", "CC pull-down 1%")
    r[1, 2] += cc, gnd

# Polyfuse on VBUS
f1 = mk(FUSE, "500mA", "PTC resettable fuse, 500 mA hold, 6 V+")
f1[1, 2] += vbus, v5

# USB ESD protection
u_esd = mk(USBLC6, "USBLC6-2SC6", "USB 2.0 ESD protection")
u_esd["IO1"] += usb_dp
u_esd["IO2"] += usb_dm
u_esd["VBUS"] += v5
u_esd["GND"] += gnd

# ---------------------------------------------------------------------------
# 3.3 V LDO (AP2112K-3.3, 600 mA)
# ---------------------------------------------------------------------------
u_ldo = mk(LDO, "AP2112K-3.3", "3.3 V 600 mA LDO")
u_ldo["VIN"] += v5
u_ldo["EN"] += v5               # always on
u_ldo["GND"] += gnd
u_ldo["VOUT"] += v3
mk(C0805, "10uF", "LDO input bulk, X5R 10 V")[1, 2] += v5, gnd
mk(C0402, "1uF", "LDO input")[1, 2] += v5, gnd
mk(C0805, "10uF", "LDO output bulk, X5R 10 V")[1, 2] += v3, gnd
mk(C0402, "1uF", "LDO output")[1, 2] += v3, gnd

# Power LED
d_pwr = mk(LED, "Green", "Power LED")
r_led = mk(R0402, "1k", "Power LED current limit")
v3 & r_led & d_pwr["A K"] & gnd

# ---------------------------------------------------------------------------
# ESP32-S3-WROOM-1
# ---------------------------------------------------------------------------
u_mcu = mk(ESP32S3, "ESP32-S3-WROOM-1-N16R8", "ESP32-S3 module, 16MB flash, 8MB PSRAM")
u_mcu["GND"] += gnd
u_mcu["3V3"] += v3
mk(C0805, "22uF", "Module bulk decoupling, X5R 10 V")[1, 2] += v3, gnd
mk(C0402, "100nF", "Module decoupling")[1, 2] += v3, gnd

# EN (reset): RC delay + reset button
u_mcu["EN"] += en
mk(R0402, "10k", "EN pull-up")[1, 2] += v3, en
mk(C0402, "1uF", "EN RC delay")[1, 2] += en, gnd
mk(BUTTON, "RESET", "Reset button")[1, 2] += en, gnd

# BOOT strap: IO0
u_mcu["IO0"] += boot
mk(R0402, "10k", "IO0 boot strap pull-up")[1, 2] += v3, boot
mk(BUTTON, "BOOT", "Boot button")[1, 2] += boot, gnd

# Native USB (USB-Serial/JTAG + USB OTG): IO19 = D-, IO20 = D+
u_mcu["IO19"] += usb_dm
u_mcu["IO20"] += usb_dp

# UART0 header for backup programming / console
u_mcu["TXD0"] += uart_tx
u_mcu["RXD0"] += uart_rx
j_uart = mk(UARTHDR, "UART0", "UART0 header: 3V3, TX, RX, GND")
j_uart[1, 2, 3, 4] += v3, uart_tx, uart_rx, gnd

# TWAI (CAN controller) on IO4 / IO5
u_mcu["IO4"] += can_tx
u_mcu["IO5"] += can_rx

# Remaining GPIOs are left unconnected (break out as needed). Note: on
# N16R8 (octal PSRAM) IO35-IO37 are used internally and must stay free.
used = {"GND", "3V3", "EN", "IO0", "IO19", "IO20", "TXD0", "RXD0", "IO4", "IO5"}
for pin in u_mcu.pins:
    if pin.name not in used:
        pin.do_erc = False

# ---------------------------------------------------------------------------
# CAN transceiver (SN65HVD230, 3.3 V)
# ---------------------------------------------------------------------------
u_can = mk(CANXCVR, "SN65HVD230", "3.3 V CAN transceiver, 1 Mbps")
u_can["D"] += can_tx
u_can["R"] += can_rx
u_can["VCC"] += v3
u_can["GND"] += gnd
u_can["CANH"] += canh
u_can["CANL"] += canl
u_can["Vref"].do_erc = False    # Vref unused
# Rs -> GND through 0R: high-speed mode. Swap for 10k-100k for slope control.
mk(R0402, "0R", "Rs: 0R = high speed; 10k-100k = slope control")[1, 2] += u_can["Rs"], gnd
mk(C0402, "100nF", "CAN transceiver decoupling")[1, 2] += v3, gnd

# 120 R termination, enabled by bridging JP1
term_mid = Net("CAN_TERM")
jp_term = mk(SJ, "TERM", "Bridge to enable 120R CAN termination")
r_term = mk(R0402, "120R", "CAN termination 1%")
r_term.footprint = "Resistor_SMD:R_0603_1608Metric"
canh & jp_term & term_mid & r_term & canl

# CAN ESD protection
d_canesd = mk(PESD2CAN, "PESD2CAN", "CAN bus ESD protection")
d_canesd["K1"] += canh
d_canesd["K2"] += canl
d_canesd["A"] += gnd

# Bus connector
j_can = mk(CANCONN, "CAN", "CAN bus connector: CANH, CANL, GND")
j_can["CANH"] += canh
j_can["CANL"] += canl
j_can["GND"] += gnd
j_can["MP"] += gnd

# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------
def write_bom(path):
    groups = OrderedDict()
    for p in sorted(default_circuit.parts, key=lambda p: (p.ref_prefix, int(p.ref[len(p.ref_prefix):]))):
        key = (p.name, p.value, p.footprint)
        groups.setdefault(key, []).append(p)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Item", "Qty", "References", "Value", "Description",
                    "Footprint", "Manufacturer", "MPN"])
        for i, ((name, value, fp), parts) in enumerate(groups.items(), 1):
            mfr, mpn = MPN.get(name, ("", ""))
            desc = "; ".join(OrderedDict.fromkeys(p.fields.get("Description", "") for p in parts))
            w.writerow([i, len(parts), " ".join(p.ref for p in parts), value,
                        desc, fp.split(":")[-1], mfr, mpn])
    return len(groups)


if __name__ == "__main__":
    ERC()
    generate_netlist(file_=os.path.join(OUT, f"{NAME}.net"))
    n = write_bom(os.path.join(OUT, f"{NAME}_bom.csv"))
    print(f"{len(default_circuit.parts)} parts, {len(default_circuit.get_nets())} nets, {n} BOM lines")
