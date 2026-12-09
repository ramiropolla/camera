#!/usr/bin/env python3
"""drive_test schematic: drive & power test board (see ai/docs/handoff.md)."""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from schgen import Library, Part, Sheet, build  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
lib = Library(os.path.join(PRJ, "drive_test.kicad_sym"))

R0805 = "Resistor_SMD:R_0805_2012Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
TPFP = "TestPoint:TestPoint_Keystone_5005-5009_Compact"
XH2 = "Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical"
H1x2 = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
H1x3 = "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"
H2x2 = "Connector_PinHeader_2.54mm:PinHeader_2x02_P2.54mm_Vertical"
H2x3 = "Connector_PinHeader_2.54mm:PinHeader_2x03_P2.54mm_Vertical"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
L4020 = "Inductor_SMD:L_Coilcraft_XxL4020"

_count = {}


def ref(prefix):
    _count[prefix] = _count.get(prefix, 0) + 1
    return f"{prefix}{_count[prefix]}"


def R(a, b, value, fp=R0805, dnp=False):
    return Part(ref("R"), "Device:R", value, fp, {1: a, 2: b}, dnp)


def C(a, value, b="GND", fp=C0805, dnp=False):
    return Part(ref("C"), "Device:C", value, fp, {1: a, 2: b}, dnp)


def TP(net, value=None):
    return Part(ref("TP"), "Connector:TestPoint", value or net, TPFP, {1: net})


_flags = [0]


def PWRFLAG(net):
    _flags[0] += 1
    return Part(f"#FLG{_flags[0]:02d}", "power:PWR_FLAG", "PWR_FLAG", "", {1: net})


def HDR(nets, value, fp):
    n = len(nets)
    sym = {2: "Connector_Generic:Conn_01x02", 3: "Connector_Generic:Conn_01x03"}[n]
    return Part(ref("J"), sym, value, fp, {i + 1: x for i, x in enumerate(nets)})


def HDR2(nets, value, fp):
    n = len(nets)
    sym = {4: "Connector_Generic:Conn_02x02_Odd_Even",
           6: "Connector_Generic:Conn_02x03_Odd_Even"}[n]
    return Part(ref("J"), sym, value, fp, {i + 1: x for i, x in enumerate(nets)})


def XH(a, b, value):
    return Part(ref("J"), "Connector_Generic:Conn_01x02", value, XH2, {1: a, 2: b})


sheets = []

# --------------------------------------------------------------------------
# Power input, battery current sense, MCU supply
# --------------------------------------------------------------------------
sh = Sheet("power", "Power input and MCU supply", lib)
sh.block("Battery input (14500 pigtail or bench supply). No reverse protection: check polarity.", [
    Part(ref("J"), "Connector_Generic:Conn_01x02", "14500 cell",
         "Connector_Wire:SolderWire-0.5sqmm_1x02_P4.6mm_D0.9mm_OD2.1mm",
         {1: "BAT_IN", 2: "GND"}),
    XH("BAT_IN", "GND", "Bench supply"),
    PWRFLAG("BAT_IN"), PWRFLAG("GND"),
    TP("BAT_IN"), TP("GND"), TP("GND"),
])
sh.block("VBAT current sense (optional). Without U1: fit R as 0R.", [
    R("BAT_IN", "VBAT", "20m 1%", "Resistor_SMD:R_2512_6332Metric"),
    Part(ref("U"), "Amplifier_Current:INA181", "INA181A2", "Package_TO_SOT_SMD:SOT-23-6",
         {1: "I_BAT", 2: "GND", 3: "BAT_IN", 4: "VBAT", 5: "INA_REF", 6: "3V3_FIX"}),
    C("3V3_FIX", "100n"),
    R("INA_REF", "GND", "0R"),
    R("3V3_FIX", "INA_REF", "10k", dnp=True),
    R("I_BAT", "I_BAT_ADC", "1k"),
    C("I_BAT_ADC", "1n"),
    TP("I_BAT"), TP("VBAT"),
    PWRFLAG("VBAT"),
])
sh.block("MCU supply: jumper selects VBAT, VM or the 3.0 V LDO", [
    Part(ref("U"), "Regulator_Linear:TLV75530PDBV", "TLV75530PDBV",
         "Package_TO_SOT_SMD:SOT-23-5", {1: "VBAT", 2: "GND", 3: "VBAT", 5: "V3V0_MCU"}),
    C("VBAT", "1u"), C("V3V0_MCU", "1u"),
    HDR2(["VBAT", "VMCU", "VM", "VMCU", "V3V0_MCU", "VMCU"], "MCU supply", H2x3),
    TP("VMCU"), PWRFLAG("VMCU"),
])
sheets.append(sh)

# --------------------------------------------------------------------------
# VM sources and selection relays
# --------------------------------------------------------------------------
sh = Sheet("vm_sources", "VM sources and relays", lib)
sh.block("TPS63020 buck-boost, 3.0 V (VINA tied to VIN)", [
    Part(ref("U"), "drive_test:TPS63020", "TPS63020DSJ", "drive_test:TI_DSJ_VSON-14_3x4mm_P0.5mm",
         {"VIN": "VBAT", "VINA": "VBAT", "EN": "EN_TPS", "PS/SYNC": "PS_TPS",
          "L1": "LX1_TPS", "L2": "LX2_TPS", "VOUT": "SRC_TPS", "FB": "FB_TPS",
          "GND": "GND", "PGND": "GND"}),
    Part(ref("L"), "Device:L", "1.5u XFL4020-152", L4020, {1: "LX1_TPS", 2: "LX2_TPS"}),
    C("VBAT", "10u"), C("VBAT", "10u"), C("VBAT", "100n"),
    C("SRC_TPS", "22u"), C("SRC_TPS", "22u"), C("SRC_TPS", "22u"),
    R("SRC_TPS", "FB_TPS", "909k 1%"), R("FB_TPS", "GND", "180k 1%"),
    HDR(["VBAT", "EN_TPS", "GND"], "EN on/off", H1x3), R("EN_TPS", "GND", "1M"),
    HDR(["VBAT", "PS_TPS", "GND"], "FPWM/PSAVE", H1x3), R("PS_TPS", "GND", "1M"),
    TP("SRC_TPS"),
])
sh.block("AP61300 buck, 3.0 V. EN: jumper 1-2 = PFM, 2-3 = forced PWM", [
    Part(ref("U"), "drive_test:AP61300", "AP61300Z6", "Package_TO_SOT_SMD:SOT-563",
         {"VIN": "VBAT", "EN": "EN_AP61", "SW": "LX_AP61", "OUT": "SRC_AP61",
          "FB": "FB_AP61", "GND": "GND"}),
    Part(ref("L"), "Device:L", "1u XFL4020-102", L4020, {1: "LX_AP61", 2: "SRC_AP61"}),
    C("VBAT", "22u"),
    C("SRC_AP61", "22u"), C("SRC_AP61", "22u"), C("SRC_AP61", "22u"),
    C("SRC_AP61", "100u", fp=C1206),
    R("SRC_AP61", "FB_AP61", "200k 1%"), R("FB_AP61", "GND", "49.9k 1%"),
    HDR(["VBAT", "EN_AP61", "EN_AP61_DIV"], "PFM/FPWM", H1x3), R("EN_AP61", "GND", "1M"),
    R("VBAT", "EN_AP61_DIV", "100k"), R("EN_AP61_DIV", "GND", "200k"),
    TP("SRC_AP61"),
])
sh.block("AP7362 LDO, 3.04 V", [
    Part(ref("U"), "drive_test:AP7362-ADJ", "AP7362-SP-13",
         "Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.62x3.51mm",
         {"IN": "VBAT", "EN": "EN_AP73", "OUT": "SRC_AP73", "ADJ": "FB_AP73",
          "GND": "GND", "EP": "GND"}),
    C("VBAT", "10u"), C("SRC_AP73", "10u"), C("SRC_AP73", "22u"),
    R("SRC_AP73", "FB_AP73", "40.2k 1%"), R("FB_AP73", "GND", "10k 1%"),
    HDR(["VBAT", "EN_AP73"], "EN", H1x2), R("EN_AP73", "GND", "1M"),
    TP("SRC_AP73"),
])
sh.block("MCP1727 LDO, 3.0 V fixed", [
    Part(ref("U"), "Regulator_Linear:MCP1727-3002xSN", "MCP1727-3002E/SN",
         "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
         {1: "VBAT", 3: "EN_MCP", 4: "GND", 7: "SRC_MCP", 8: "SRC_MCP"}),
    C("VBAT", "10u"), C("SRC_MCP", "10u"), C("SRC_MCP", "22u"),
    HDR(["VBAT", "EN_MCP"], "EN", H1x2), R("EN_MCP", "GND", "1M"),
    TP("SRC_MCP"),
])
relay_parts = []
for i, src in enumerate(["SRC_TPS", "SRC_AP61", "SRC_AP73", "SRC_MCP", "VBAT"], 1):
    relay_parts += [
        Part(ref("K"), "drive_test:HK4100F", "HK4100F-DC5V-SHG",
             "Relay_THT:Relay_SPDT_HJR-4102",
             {"COM": src, "NO": "VM", "COIL+": "5V_USB", "COIL-": f"RLY{i}_N"}),
        Part(ref("D"), "Diode:1N4148W", "1N4148W", "Diode_SMD:D_SOD-123",
             {1: "5V_USB", 2: f"RLY{i}_N"}),
        HDR([src, "VM"], "bypass", H1x2),
    ]
sh.block("Selection relays (K1 TPS63020, K2 AP61300, K3 AP7362, K4 MCP1727, K5 VBAT "
         "direct). Bypass jumpers for manual mode. Relay NO/NC pins unverified.",
         relay_parts + [PWRFLAG("VM")])
sheets.append(sh)

# --------------------------------------------------------------------------
# DRV8411A, current sense, camera connectors
# --------------------------------------------------------------------------
sh = Sheet("drive", "Motor/solenoid driver and camera connectors", lib)
sh.block("DRV8411A: bridge A = motor, bridge B = solenoid", [
    Part(ref("U"), "drive_test:DRV8411A", "DRV8411APWPR",
         "Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm_ThermalVias",
         {"AIN1": "AIN1", "AIN2": "AIN2", "BIN1": "BIN1", "BIN2": "BIN2", "VREF": "VREF",
          "nFAULT": "NFAULT", "AOUT1": "AOUT1", "AOUT2": "AOUT2", "BOUT1": "BOUT1",
          "BOUT2": "BOUT2", "AIPROPI": "IPROPI_A", "BIPROPI": "IPROPI_B", "VM": "VM",
          "GND": "GND", "PGNDA": "GND", "PGNDB": "GND", "PAD": "GND"}),
    C("VM", "100n"), C("VM", "10u"), C("VM", "100u", fp=C1206),
    R("NFAULT", "VMCU", "10k"),
    TP("VM", "VM at DRV"), TP("GND"),
    R("VM", "VM_ADC", "100k 1%"), R("VM_ADC", "GND", "27k 1%"), C("VM_ADC", "100n"),
])
for br in ("A", "B"):
    n = f"IPROPI_{br}"
    sh.block(f"RIPROPI bridge {br}: 10k fitted, jumpers add 6.8k / 3.3k in parallel "
             "(10k, 4.05k, 2.48k, 2.0k)", [
                 R(n, "GND", "10k 1%"),
                 HDR2([n, f"IP{br}_R2", n, f"IP{br}_R3"], f"RIPROPI {br}", H2x2),
                 R(f"IP{br}_R2", "GND", "6.8k 1%"), R(f"IP{br}_R3", "GND", "3.3k 1%"),
                 C(n, "10n", dnp=True),
                 TP(n),
             ])
sh.block("VREF: jumper selects trimmer, filtered MCU PWM, or VM", [
    Part(ref("RV"), "Device:R_Potentiometer_Trim", "10k",
         "Potentiometer_SMD:Potentiometer_Bourns_3314J_Vertical",
         {1: "VM", 2: "VREF_TRIM", 3: "GND"}),
    R("VREF_PWM", "VREF_PWM_RC", "10k"), C("VREF_PWM_RC", "100n"),
    HDR2(["VREF_TRIM", "VREF", "VREF_PWM_RC", "VREF", "VM", "VREF"], "VREF select", H2x3),
    R("VREF", "GND", "100k"), C("VREF", "100n"),
    TP("VREF"),
])
sh.block("Camera connectors", [
    XH("AOUT1", "AOUT2", "Motor"), TP("AOUT1"), TP("AOUT2"),
    XH("BOUT1", "BOUT2", "Solenoid"),
    XH("FILM_IN", "GND", "Film sensor"),
    R("FILM_IN", "VMCU", "10k"), R("FILM_IN", "FILM", "1k"), C("FILM", "10n", dnp=True),
    TP("FILM"),
    XH("FLASH", "GND", "Flash trigger"), TP("FLASH"),
])
sh.block("Terminal back-EMF dividers (may be left unpopulated)", [
    R("AOUT1", "BEMF1", "22k"), R("BEMF1", "GND", "10k"), C("BEMF1", "10n"),
    Part(ref("D"), "Device:D_Schottky", "BAT54WS", "Diode_SMD:D_SOD-323",
         {1: "VMCU", 2: "BEMF1"}),
    R("AOUT2", "BEMF2", "22k"), R("BEMF2", "GND", "10k"), C("BEMF2", "10n"),
    Part(ref("D"), "Device:D_Schottky", "BAT54WS", "Diode_SMD:D_SOD-323",
         {1: "VMCU", 2: "BEMF2"}),
    TP("BEMF1"), TP("BEMF2"),
])
sheets.append(sh)

# --------------------------------------------------------------------------
# ATmega328P (device under test)
# --------------------------------------------------------------------------
sh = Sheet("mcu", "ATmega328P", lib)
sh.block("ATmega328P, 8 MHz. DRV inputs kept off PB3-PB5 (ISP).", [
    Part(ref("U"), "MCU_Microchip_ATmega:ATmega328P-A", "ATmega328P-AU",
         "Package_QFP:TQFP-32_7x7mm_P0.8mm",
         {"VCC": "VMCU", "AVCC": "VMCU", "GND": "GND", "AREF": "AREF",
          "XTAL1/PB6": "XTAL1", "XTAL2/PB7": "XTAL2",
          "PD0": "DUT_RXD", "PD1": "DUT_TXD", "PD2": "NFAULT", "PD3": "VREF_PWM",
          "PD4": "FLASH", "PD5": "AIN2", "PD6": "AIN1", "PD7": "TRIG",
          "PB0": "FILM", "PB1": "BIN1", "PB2": "BIN2", "PB3": "MOSI", "PB4": "MISO",
          "PB5": "SCK", "PC0": "IPROPI_A", "PC1": "IPROPI_B", "PC2": "VBAT_ADC",
          "PC3": "VM_ADC", "PC4": "SPARE_PC4", "PC5": "SPARE_PC5",
          "~{RESET}/PC6": "RESET", "ADC6": "BEMF1", "ADC7": "BEMF2"}),
    C("VMCU", "100n"), C("VMCU", "100n"), C("VMCU", "100n"), C("VMCU", "10u"),
    C("AREF", "100n"),
    Part(ref("Y"), "Device:Crystal_GND24", "8MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
         {1: "XTAL1", 3: "XTAL2", 2: "GND", 4: "GND"}),
    C("XTAL1", "15p"), C("XTAL2", "15p"),
    R("RESET", "VMCU", "10k"),
])
sh.block("ISP header (programmer must not drive 5 V), dividers, test points", [
    HDR2(["MISO", "VMCU", "SCK", "MOSI", "RESET", "GND"], "ISP", H2x3),
    R("VBAT", "VBAT_ADC", "100k 1%"), R("VBAT_ADC", "GND", "27k 1%"), C("VBAT_ADC", "100n"),
    TP("TRIG", "TRIG marker"), TP("SPARE_PC4"), TP("SPARE_PC5"), TP("GND"),
])
sheets.append(sh)

# --------------------------------------------------------------------------
# Fixture: RP2040-Zero
# --------------------------------------------------------------------------
sh = Sheet("fixture", "Fixture (RP2040-Zero)", lib)
sh.block("RP2040-Zero on 2x 1x9 female headers. 3.3 V logic: series resistors to the DUT.", [
    Part(ref("A"), "drive_test:RP2040-Zero", "RP2040-Zero", "drive_test:RP2040-Zero_Socket",
         {"5V": "5V_USB", "GND": "GND", "3V3": "3V3_FIX", "GP29": "FIX_SPARE",
          "GP28": "I_BAT_ADC", "GP27": "FIX_VM_ADC", "GP26": "FIX_VBAT_ADC",
          "GP15": "RLYG5", "GP14": "RLYG4", "GP0": "FIX_TX", "GP1": "FIX_RX",
          "GP2": "FIX_SCK", "GP3": "FIX_MOSI", "GP4": "FIX_MISO", "GP5": "FIX_RST",
          "GP6": "RLYG1", "GP7": "RLYG2", "GP8": "RLYG3"}),
    C("5V_USB", "10u"), C("3V3_FIX", "100n"),
    R("FIX_TX", "DUT_RXD", "4.7k"), R("DUT_TXD", "FIX_RX", "4.7k"),
    R("FIX_SCK", "SCK", "1k"), R("FIX_MOSI", "MOSI", "1k"), R("MISO", "FIX_MISO", "4.7k"),
    Part(ref("Q"), "Transistor_FET:BSS138", "BSS138", SOT23,
         {1: "FIX_RST", 2: "GND", 3: "RESET"}),
    R("FIX_RST", "GND", "100k"),
    TP("FIX_SPARE"), TP("GND"),
])
drivers = []
for i in range(1, 6):
    drivers += [
        Part(ref("Q"), "Transistor_FET:AO3400A", "AO3400A", SOT23,
             {1: f"RLYG{i}", 2: "GND", 3: f"RLY{i}_N"}),
        R(f"RLYG{i}", "GND", "100k"),
    ]
sh.block("Relay coil drivers (coils from the module's 5V pin)", drivers)
sh.block("VBAT / VM cross-check dividers (max 2.9 V at 4.2 V)", [
    R("VBAT", "FIX_VBAT_ADC", "100k 1%"), R("FIX_VBAT_ADC", "GND", "220k 1%"),
    C("FIX_VBAT_ADC", "100n"),
    R("VM", "FIX_VM_ADC", "100k 1%"), R("FIX_VM_ADC", "GND", "220k 1%"),
    C("FIX_VM_ADC", "100n"),
])
sheets.append(sh)

NOTES = [
    "Drive & power test board. Spec: ai/docs/handoff.md. Generated by gen/design.py: edit that, not the sheets.",
    "Nets connect by global label name across sheets.",
]

build(PRJ, sheets, lib, "drive_test", NOTES)
print("parts:", {k: v for k, v in _count.items()})
