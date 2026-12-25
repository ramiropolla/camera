#!/usr/bin/env python3
"""drive_test schematic: drive & power test board (see ai/docs/handoff.md)."""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from schgen import Library, Part, Sheet, build, stable_number  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
lib = Library(os.path.join(PRJ, "drive_test.kicad_sym"))

R0805 = "Resistor_SMD:R_0805_2012Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
TPFP = "TestPoint:TestPoint_Keystone_5005-5009_Compact"
XH2 = "Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical"
H1x3 = "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"
H2x2 = "Connector_PinHeader_2.54mm:PinHeader_2x02_P2.54mm_Vertical"
H2x3 = "Connector_PinHeader_2.54mm:PinHeader_2x03_P2.54mm_Vertical"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
L4040 = "drive_test:L_Cjiang_FTC4040"

def R(ref, a, b, value, fp=R0805, dnp=False):
    return Part(ref, "Device:R", value, fp, {1: a, 2: b}, dnp)


def C(ref, a, value, b="GND", fp=C0805, dnp=False):
    return Part(ref, "Device:C", value, fp, {1: a, 2: b}, dnp)


def TP(ref, net, value=None):
    return Part(ref, "Connector:TestPoint", value or net, TPFP, {1: net})


def PWRFLAG(net):
    return Part(f"#FLG{stable_number(net)}", "power:PWR_FLAG", "PWR_FLAG", "", {1: net})


def HDR(ref, nets, value, fp):
    n = len(nets)
    sym = {2: "Connector_Generic:Conn_01x02", 3: "Connector_Generic:Conn_01x03"}[n]
    return Part(ref, sym, value, fp, {i + 1: x for i, x in enumerate(nets)})


def HDR2(ref, nets, value, fp):
    n = len(nets)
    sym = {4: "Connector_Generic:Conn_02x02_Odd_Even",
           6: "Connector_Generic:Conn_02x03_Odd_Even"}[n]
    return Part(ref, sym, value, fp, {i + 1: x for i, x in enumerate(nets)})


def XH(ref, a, b, value):
    return Part(ref, "Connector_Generic:Conn_01x02", value, XH2, {1: a, 2: b})


sheets = []

# --------------------------------------------------------------------------
# Power input, battery current sense, MCU supply
# --------------------------------------------------------------------------
sh = Sheet("power", "Power input and MCU supply", lib)
sh.block("Battery input (14500 pigtail or bench supply). No reverse protection: check polarity.", [
    Part("J1", "Connector_Generic:Conn_01x02", "14500 cell",
         "Connector_Wire:SolderWire-0.5sqmm_1x02_P4.6mm_D0.9mm_OD2.1mm",
         {1: "BAT_IN", 2: "GND"}),
    XH("J2", "BAT_IN", "GND", "Bench supply"),
    PWRFLAG("BAT_IN"), PWRFLAG("GND"),
    TP("TP1", "BAT_IN"), TP("TP2", "GND"), TP("TP3", "GND"),
])
sh.block("VBAT current sense, 1 V/A", [
    R("R1", "BAT_IN", "VBAT", "10m 1%", "Resistor_SMD:R_2512_6332Metric"),
    Part("U1", "Amplifier_Current:INA180A3", "INA180A3", "Package_TO_SOT_SMD:SOT-23-5",
         {1: "I_BAT", 2: "GND", 3: "BAT_IN", 4: "VBAT", 5: "V3V0_MCU"}),
    C("C1", "V3V0_MCU", "100n"),
    R("R4", "I_BAT", "I_BAT_ADC", "1k"),
    C("C2", "I_BAT_ADC", "1n"),
    TP("TP4", "I_BAT"), TP("TP5", "VBAT"),
    PWRFLAG("VBAT"),
])
sh.block("MCU supply: jumper selects VBAT, VM or the 3.0 V LDO", [
    Part("U2", "Regulator_Linear:TLV75530PDBV", "TLV75530PDBV",
         "Package_TO_SOT_SMD:SOT-23-5", {1: "VBAT", 2: "GND", 3: "VBAT", 5: "V3V0_MCU"}),
    C("C3", "VBAT", "1u"), C("C4", "V3V0_MCU", "1u"),
    HDR2("J3", ["VBAT", "VMCU", "V3V0_MCU", "VMCU", "VM", "VMCU"], "MCU supply", H2x3),
    TP("TP6", "VMCU"), PWRFLAG("VMCU"),
    TP("TP35", "V3V0_MCU"), TP("TP36", "GND"),
])
sh.block("Mounting holes (M3, not connected)", [
    Part(f"H{i}", "Mechanical:MountingHole", "MountingHole",
         "MountingHole:MountingHole_3.2mm_M3") for i in range(1, 5)
])
sheets.append(sh)

# --------------------------------------------------------------------------
# VM sources and selection relays
# --------------------------------------------------------------------------
sh = Sheet("vm_sources", "VM sources and relays", lib)
sh.block("TPS63020 buck-boost (VINA tied to VIN). VM jumpers (change with EN off): none 3.0 V, A 3.3 V, B 3.6 V, both 3.9 V", [
    Part("U3", "drive_test:TPS63020", "TPS63020DSJ", "drive_test:TI_DSJ_VSON-14_3x4mm_P0.5mm",
         {"VIN": "VBAT", "VINA": "VBAT", "EN": "EN_TPS", "PS/SYNC": "VBAT",
          "L1": "LX1_TPS", "L2": "LX2_TPS", "VOUT": "SRC_TPS", "FB": "FB_TPS",
          "GND": "GND", "PGND": "GND"}),
    Part("L1", "Device:L", "1.5u FTC404020S1R5", L4040, {1: "LX1_TPS", 2: "LX2_TPS"}),
    C("C5", "VBAT", "10u"), C("C6", "VBAT", "10u"), C("C7", "VBAT", "100n"),
    C("C8", "SRC_TPS", "22u"), C("C9", "SRC_TPS", "22u"), C("C10", "SRC_TPS", "22u"),
    R("R5", "SRC_TPS", "FB_TPS", "909k 1%"), R("R6", "FB_TPS", "GND", "180k 1%"),
    R("R56", "FB_TPS", "VSA_TPS", "1.65M 1%"), R("R57", "FB_TPS", "VSB_TPS", "787k 1%"),
    HDR2("J25", ["VSA_TPS", "GND", "VSB_TPS", "GND"], "VM TPS", H2x2),
    R("R7", "EN_TPS", "GND", "1M"),
    TP("TP7", "SRC_TPS"), TP("TP29", "GND"),
])
sh.block("AP61300 buck, forced PWM: the fixture drives EN through R12/R13 (2.2 V, "
         "below VIN - 0.2 V). VM jumpers (change with EN off): none 3.0 V, A 3.3 V, B 3.6 V, both 3.9 V", [
    Part("U4", "drive_test:AP61300", "AP61300Z6", "Package_TO_SOT_SMD:SOT-563",
         {"VIN": "VBAT", "EN": "EN_AP61", "SW": "LX_AP61", "OUT": "SRC_AP61",
          "FB": "FB_AP61", "GND": "GND"}),
    Part("L2", "Device:L", "1u FTC404020S1R0", L4040, {1: "LX_AP61", 2: "SRC_AP61"}),
    C("C11", "VBAT", "22u"),
    C("C12", "SRC_AP61", "22u"), C("C13", "SRC_AP61", "22u"), C("C14", "SRC_AP61", "22u"),
    C("C15", "SRC_AP61", "100u", fp=C1206),
    R("R9", "SRC_AP61", "FB_AP61", "200k 1%"), R("R10", "FB_AP61", "GND", "49.9k 1%"),
    R("R58", "FB_AP61", "VSA_AP61", "402k 1%"), R("R59", "FB_AP61", "VSB_AP61", "200k 1%"),
    HDR2("J26", ["VSA_AP61", "GND", "VSB_AP61", "GND"], "VM AP61", H2x2),
    R("R12", "FIX_EN_AP61", "EN_AP61", "100k"), R("R13", "EN_AP61", "GND", "200k"),
    TP("TP8", "SRC_AP61"), TP("TP30", "GND"),
])
sh.block("AP7362 LDO. VM jumpers (change with EN off): none 3.04 V, A 3.3 V, B 3.6 V, both 3.86 V", [
    Part("U5", "drive_test:AP7362-ADJ", "AP7362-HA-7",
         "drive_test:Diodes_U-DFN2030-8_2x3mm_P0.5mm_EP1.5x1.6mm",
         {"IN": "VBAT", "EN": "EN_AP73", "OUT": "SRC_AP73", "ADJ": "FB_AP73",
          "GND": "GND", "EP": "GND"}),
    C("C16", "VBAT", "10u"), C("C17", "SRC_AP73", "10u"), C("C18", "SRC_AP73", "22u"),
    R("R14", "SRC_AP73", "FB_AP73", "40.2k 1%"), R("R15", "FB_AP73", "GND", "10k 1%"),
    R("R60", "FB_AP73", "VSA_AP73", "93.1k 1%"), R("R61", "FB_AP73", "VSB_AP73", "43.2k 1%"),
    HDR2("J27", ["VSA_AP73", "GND", "VSB_AP73", "GND"], "VM AP73", H2x2),
    R("R16", "EN_AP73", "GND", "1M"),
    TP("TP9", "SRC_AP73"), TP("TP31", "GND"),
])
sh.block("MCP1727 LDO. VM jumpers (change with EN off): none 3.0 V, A 3.3 V, B 3.6 V, both 3.9 V", [
    Part("U6", "Regulator_Linear:MCP1727-ADJxSN", "MCP1727-ADJE/SN",
         "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
         {1: "VBAT", 3: "EN_MCP", 4: "GND", 7: "FB_MCP", 8: "SRC_MCP"}),
    R("R64", "SRC_MCP", "FB_MCP", "63.4k 1%"), R("R65", "FB_MCP", "GND", "10k 1%"),
    R("R66", "FB_MCP", "VSA_MCP", "88.7k 1%"), R("R67", "FB_MCP", "VSB_MCP", "44.2k 1%"),
    HDR2("J29", ["VSA_MCP", "GND", "VSB_MCP", "GND"], "VM MCP", H2x2),
    C("C19", "VBAT", "10u"), C("C20", "SRC_MCP", "10u"), C("C21", "SRC_MCP", "22u"),
    R("R17", "EN_MCP", "GND", "1M"),
    TP("TP10", "SRC_MCP"), TP("TP32", "GND"),
])
relay_parts = []
for i, src in enumerate(["SRC_TPS", "SRC_AP61", "SRC_AP73", "SRC_MCP", "VBAT", "SRC_802"], 1):
    # COM on one pad only: pads 1 and 12 are tied inside the relay.
    com = 12 if src == "VBAT" else 1
    relay_parts += [
        Part(f"K{i}", "drive_test:HK4100F", "HK4100F-DC5V-SHG",
             "Relay_THT:Relay_SPDT_HJR-4102",
             {com: src, "NO": "VM", "COIL+": "5V_USB", "COIL-": f"RLY{i}_N"}),
    ]
sh.block("Selection relays (K1 TPS63020, K2 AP61300, K3 AP7362, K4 MCP1727, K5 VBAT "
         "direct, K6 TPS63802). Relay NO/NC pins unverified.",
         relay_parts + [PWRFLAG("VM")])
sh.block("TPS63802 buck-boost (EN, MODE must not float). VM jumpers (change with EN off): none 3.0 V, A 3.3 V, B 3.6 V, both 3.9 V", [
    Part("U10", "drive_test:TPS63802", "TPS63802DLA",
         "drive_test:TI_DLA_VSON-HR-10_2x3mm_P0.5mm",
         {"VIN": "VBAT", "EN": "EN_802", "MODE": "VBAT", "L1": "LX1_802",
          "L2": "LX2_802", "VOUT": "SRC_802", "FB": "FB_802", "AGND": "GND", "GND": "GND"}),
    Part("L3", "Device:L", "0.47u FTC404020SR47", L4040, {1: "LX1_802", 2: "LX2_802"}),
    C("C46", "VBAT", "10u"), C("C47", "SRC_802", "22u"), C("C48", "SRC_802", "22u"),
    R("R48", "SRC_802", "FB_802", "499k 1%"), R("R49", "FB_802", "GND", "100k 1%"),
    R("R62", "FB_802", "VSA_802", "825k 1%"), R("R63", "FB_802", "VSB_802", "412k 1%"),
    HDR2("J28", ["VSA_802", "GND", "VSB_802", "GND"], "VM 802", H2x2),
    R("R50", "EN_802", "GND", "1M"),
    TP("TP28", "SRC_802"), TP("TP33", "GND"),
])
sheets.append(sh)

# --------------------------------------------------------------------------
# DRV8411A, current sense, camera connectors
# --------------------------------------------------------------------------
sh = Sheet("drive", "Motor/solenoid driver and camera connectors", lib)
sh.block("DRV8411A: bridge A = motor, bridge B = solenoid", [
    Part("U7", "drive_test:DRV8411A", "DRV8411APWPR",
         "Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm",
         {"AIN1": "AIN1", "AIN2": "AIN2", "BIN1": "BIN1", "BIN2": "BIN2", "VREF": "V3V0_MCU",
          "nFAULT": "NFAULT", "AOUT1": "AOUT1", "AOUT2": "AOUT2", "BOUT1": "BOUT1",
          "BOUT2": "BOUT2", "AIPROPI": "IPROPI_A", "BIPROPI": "IPROPI_B", "VM": "VM",
          "GND": "GND", "PGNDA": "GND", "PGNDB": "GND", "PAD": "GND"}),
    C("C22", "VM", "100n"), C("C23", "VM", "10u"), C("C24", "VM", "100u", fp=C1206),
    R("R18", "NFAULT", "V3V0_MCU", "10k"),
    TP("TP11", "VM", "VM at DRV"), TP("TP34", "GND"), TP("TP12", "GND"),
    R("R19", "VM", "VM_ADC", "100k 1%"), R("R20", "VM_ADC", "GND", "27k 1%"), C("C25", "VM_ADC", "100n"),
])
sh.block("RIPROPI 4.7k, VREF = V3V0_MCU: ITRIP 3.2 A, above every load current and "
         "below OCP (4 A min); 0.94 V/A on IPROPI", [
    R("R21", "IPROPI_A", "GND", "4.7k 1%"), C("C26", "IPROPI_A", "10n", dnp=True), TP("TP13", "IPROPI_A"), TP("TP41", "GND"),
    R("R24", "IPROPI_B", "GND", "4.7k 1%"), C("C27", "IPROPI_B", "10n", dnp=True), TP("TP14", "IPROPI_B"), TP("TP42", "GND"),
    C("C29", "V3V0_MCU", "100n"),
])
sh.block("Camera connectors", [
    XH("J17", "AOUT1", "AOUT2", "Motor"), TP("TP16", "AOUT1"), TP("TP17", "AOUT2"),
    XH("J18", "BOUT2", "BOUT1", "Solenoid"), TP("TP39", "BOUT1"), TP("TP40", "BOUT2"),
    XH("J19", "FILM_IN", "GND", "Film sensor"),
    R("R29", "FILM_IN", "V3V0_MCU", "10k"), R("R30", "FILM_IN", "FILM", "1k"), C("C30", "FILM", "10n", dnp=True),
    TP("TP18", "FILM_IN"), TP("TP38", "GND"),
    XH("J20", "FLASH", "GND", "Flash trigger"), TP("TP19", "FLASH"), TP("TP46", "GND"),
])
sh.block("Terminal back-EMF dividers (may be left unpopulated)", [
    R("R31", "AOUT1", "BEMF1", "22k"), R("R32", "BEMF1", "GND", "10k"), C("C31", "BEMF1", "10n"),
    Part("D1", "Device:D_Schottky", "BAT54WS", "Diode_SMD:D_SOD-323",
         {1: "VMCU", 2: "BEMF1"}),
    R("R33", "AOUT2", "BEMF2", "22k"), R("R34", "BEMF2", "GND", "10k"), C("C32", "BEMF2", "10n"),
    Part("D2", "Device:D_Schottky", "BAT54WS", "Diode_SMD:D_SOD-323",
         {1: "VMCU", 2: "BEMF2"}),
    TP("TP20", "BEMF1"), TP("TP43", "GND"), TP("TP21", "BEMF2"), TP("TP44", "GND"),
])
sheets.append(sh)

# --------------------------------------------------------------------------
# ATmega328P (device under test)
# --------------------------------------------------------------------------
sh = Sheet("mcu", "ATmega328P", lib)
sh.block("ATmega328P, 8 MHz. DRV inputs kept off PB3-PB5 (ISP).", [
    Part("U8", "MCU_Microchip_ATmega:ATmega328P-A", "ATmega328P-AU",
         "Package_QFP:TQFP-32_7x7mm_P0.8mm",
         {"VCC": "VMCU", "AVCC": "VMCU", "GND": "GND", "AREF": "AREF",
          "XTAL1/PB6": "XTAL1", "XTAL2/PB7": "XTAL2",
          "PD0": "DUT_RXD", "PD1": "DUT_TXD", "PD2": "SPARE_PD2", "PD3": "SPARE_PD3",
          "PD4": "FILM", "PD5": "AIN1", "PD6": "AIN2", "PD7": "NFAULT",
          "PB0": "FLASH", "PB1": "BIN2", "PB2": "BIN1", "PB3": "MOSI", "PB4": "MISO",
          "PB5": "SCK", "PC0": "BEMF1", "PC1": "BEMF2", "PC2": "TRIG",
          "PC3": "SPARE_PC3", "PC4": "VM_ADC", "PC5": "VBAT_ADC",
          "~{RESET}/PC6": "RESET", "ADC6": "IPROPI_A", "ADC7": "IPROPI_B"}),
    C("C33", "VMCU", "100n"), C("C34", "VMCU", "100n"), C("C35", "VMCU", "100n"), C("C36", "VMCU", "10u"),
    C("C37", "AREF", "100n"),
    Part("Y1", "Device:Crystal_GND24", "8MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
         {1: "XTAL1", 3: "XTAL2", 2: "GND", 4: "GND"}),
    C("C38", "XTAL1", "15p"), C("C39", "XTAL2", "15p"),
    R("R35", "RESET", "VMCU", "10k"),
])
sh.block("Dividers, test points", [
    R("R36", "VBAT", "VBAT_ADC", "100k 1%"), R("R37", "VBAT_ADC", "GND", "27k 1%"), C("C40", "VBAT_ADC", "100n"),
    TP("TP22", "TRIG", "TRIG marker"), TP("TP45", "GND"), TP("TP23", "SPARE_PD2"), TP("TP24", "SPARE_PC3"), TP("TP37", "SPARE_PD3"), TP("TP25", "GND"),
])
sheets.append(sh)

# --------------------------------------------------------------------------
# Fixture: RP2040-Zero
# --------------------------------------------------------------------------
sh = Sheet("fixture", "Fixture (RP2040-Zero)", lib)
sh.block("RP2040-Zero on 1x9 + 1x9 + 1x5 female headers. 3.3 V logic: series resistors to the DUT.", [
    Part("A1", "drive_test:RP2040-Zero", "RP2040-Zero", "drive_test:RP2040-Zero_Socket_BottomRow",
         {"5V": "5V_USB", "GND": "GND", "GP29": "RLYG6",
          "GP28": "I_BAT_ADC", "GP27": "FIX_VM_ADC", "GP26": "FIX_VBAT_ADC",
          "GP15": "RLYG5", "GP14": "RLYG4", "GP0": "FIX_MISO", "GP1": "FIX_RST",
          "GP2": "FIX_SCK", "GP3": "FIX_MOSI", "GP4": "FIX_TX", "GP5": "FIX_RX",
          "GP6": "RLYG1", "GP7": "RLYG2", "GP8": "RLYG3",
          "GP9": "FIX_EN_MCP", "GP10": "FIX_EN_AP61", "GP11": "FIX_EN_AP73",
          "GP12": "FIX_EN_802", "GP13": "FIX_EN_TPS"}),
    C("C41", "5V_USB", "10u"),
    R("R38", "FIX_TX", "DUT_RXD", "4.7k"), R("R39", "DUT_TXD", "FIX_RX", "4.7k"),
    R("R40", "FIX_SCK", "SCK", "1k"), R("R41", "FIX_MOSI", "MOSI", "1k"), R("R42", "MISO", "FIX_MISO", "4.7k"),
    Part("Q1", "Transistor_FET:BSS138", "BSS138", SOT23,
         {1: "FIX_RST", 2: "GND", 3: "RESET"}),
    R("R43", "FIX_RST", "GND", "100k"),
    TP("TP27", "GND"),
])
sh.block("Relay coil drivers (coils from the module's 5V pin; flyback diodes and "
         "input pull-downs inside the ULN2003LV)", [
    Part("U9", "Transistor_Array:ULN2003A", "ULN2003LV",
         "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm",
         {**{i: f"RLYG{i}" for i in range(1, 7)}, 8: "GND", 9: "5V_USB",
          11: "RLY5_N", 12: "RLY1_N", 13: "RLY6_N", 14: "RLY3_N", 15: "RLY2_N",
          16: "RLY4_N"}),
    C("C43", "5V_USB", "100n"),
])
sh.block("VBAT / VM cross-check dividers (max 2.9 V at 4.2 V)", [
    R("R44", "VBAT", "FIX_VBAT_ADC", "100k 1%"), R("R45", "FIX_VBAT_ADC", "GND", "220k 1%"),
    C("C44", "FIX_VBAT_ADC", "100n"),
    R("R46", "VM", "FIX_VM_ADC", "100k 1%"), R("R47", "FIX_VM_ADC", "GND", "220k 1%"),
    C("C45", "FIX_VM_ADC", "100n"),
])
sh.block("Converter enables (100k limits the current into EN clamps while VBAT is "
         "absent; the AP61300 goes through its R12/R13 divider).", [
    R("R52", "FIX_EN_TPS", "EN_TPS", "100k"),
    R("R53", "FIX_EN_AP73", "EN_AP73", "100k"),
    R("R54", "FIX_EN_MCP", "EN_MCP", "100k"),
    R("R55", "FIX_EN_802", "EN_802", "100k"),
])
sheets.append(sh)

NOTES = [
    "Drive & power test board. Spec: ai/docs/handoff.md. Generated by gen/design.py: edit that, not the sheets.",
    "Nets connect by global label name across sheets.",
]

build(PRJ, sheets, lib, "drive_test", NOTES)
parts = [p for sh in sheets for _, ps in sh.blocks for p in ps if not p.ref.startswith("#")]
print("parts:", len(parts))
