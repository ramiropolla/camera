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
H1x2 = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
H1x3 = "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"
H2x2 = "Connector_PinHeader_2.54mm:PinHeader_2x02_P2.54mm_Vertical"
H2x3 = "Connector_PinHeader_2.54mm:PinHeader_2x03_P2.54mm_Vertical"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
L4020 = "Inductor_SMD:L_Coilcraft_XxL4020"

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
sh.block("VBAT current sense (optional). Without U1: fit R as 0R.", [
    R("R1", "BAT_IN", "VBAT", "20m 1%", "Resistor_SMD:R_2512_6332Metric"),
    Part("U1", "Amplifier_Current:INA181", "INA181A2", "Package_TO_SOT_SMD:SOT-23-6",
         {1: "I_BAT", 2: "GND", 3: "BAT_IN", 4: "VBAT", 5: "INA_REF", 6: "3V3_FIX"}),
    C("C1", "3V3_FIX", "100n"),
    R("R2", "INA_REF", "GND", "0R"),
    R("R3", "3V3_FIX", "INA_REF", "10k", dnp=True),
    R("R4", "I_BAT", "I_BAT_ADC", "1k"),
    C("C2", "I_BAT_ADC", "1n"),
    TP("TP4", "I_BAT"), TP("TP5", "VBAT"),
    PWRFLAG("VBAT"),
])
sh.block("MCU supply: jumper selects VBAT, VM or the 3.0 V LDO", [
    Part("U2", "Regulator_Linear:TLV75530PDBV", "TLV75530PDBV",
         "Package_TO_SOT_SMD:SOT-23-5", {1: "VBAT", 2: "GND", 3: "VBAT", 5: "V3V0_MCU"}),
    C("C3", "VBAT", "1u"), C("C4", "V3V0_MCU", "1u"),
    HDR2("J3", ["VBAT", "VMCU", "VM", "VMCU", "V3V0_MCU", "VMCU"], "MCU supply", H2x3),
    TP("TP6", "VMCU"), PWRFLAG("VMCU"),
])
sheets.append(sh)

# --------------------------------------------------------------------------
# VM sources and selection relays
# --------------------------------------------------------------------------
sh = Sheet("vm_sources", "VM sources and relays", lib)
sh.block("TPS63020 buck-boost, 3.0 V (VINA tied to VIN)", [
    Part("U3", "drive_test:TPS63020", "TPS63020DSJ", "drive_test:TI_DSJ_VSON-14_3x4mm_P0.5mm",
         {"VIN": "VBAT", "VINA": "VBAT", "EN": "EN_TPS", "PS/SYNC": "PS_TPS",
          "L1": "LX1_TPS", "L2": "LX2_TPS", "VOUT": "SRC_TPS", "FB": "FB_TPS",
          "GND": "GND", "PGND": "GND"}),
    Part("L1", "Device:L", "1.5u XFL4020-152", L4020, {1: "LX1_TPS", 2: "LX2_TPS"}),
    C("C5", "VBAT", "10u"), C("C6", "VBAT", "10u"), C("C7", "VBAT", "100n"),
    C("C8", "SRC_TPS", "22u"), C("C9", "SRC_TPS", "22u"), C("C10", "SRC_TPS", "22u"),
    R("R5", "SRC_TPS", "FB_TPS", "909k 1%"), R("R6", "FB_TPS", "GND", "180k 1%"),
    HDR("J4", ["ENF_TPS", "EN_TPS", "VBAT"], "EN fix/on", H1x3), R("R7", "EN_TPS", "GND", "1M"),
    HDR("J5", ["VBAT", "PS_TPS", "GND"], "FPWM/PSAVE", H1x3), R("R8", "PS_TPS", "GND", "1M"),
    TP("TP7", "SRC_TPS"),
])
sh.block("AP61300 buck, 3.0 V. EN: jumper 1-2 = PFM, 2-3 = forced PWM switched by the fixture", [
    Part("U4", "drive_test:AP61300", "AP61300Z6", "Package_TO_SOT_SMD:SOT-563",
         {"VIN": "VBAT", "EN": "EN_AP61", "SW": "LX_AP61", "OUT": "SRC_AP61",
          "FB": "FB_AP61", "GND": "GND"}),
    Part("L2", "Device:L", "1u XFL4020-102", L4020, {1: "LX_AP61", 2: "SRC_AP61"}),
    C("C11", "VBAT", "22u"),
    C("C12", "SRC_AP61", "22u"), C("C13", "SRC_AP61", "22u"), C("C14", "SRC_AP61", "22u"),
    C("C15", "SRC_AP61", "100u", fp=C1206),
    R("R9", "SRC_AP61", "FB_AP61", "200k 1%"), R("R10", "FB_AP61", "GND", "49.9k 1%"),
    HDR("J6", ["VBAT", "EN_AP61", "EN_AP61_DIV"], "PFM/FPWM", H1x3), R("R11", "EN_AP61", "GND", "1M"),
    R("R12", "FIX_EN_AP61", "EN_AP61_DIV", "100k"), R("R13", "EN_AP61_DIV", "GND", "200k"),
    TP("TP8", "SRC_AP61"),
])
sh.block("AP7362 LDO, 3.04 V", [
    Part("U5", "drive_test:AP7362-ADJ", "AP7362-SP-13",
         "Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.62x3.51mm",
         {"IN": "VBAT", "EN": "EN_AP73", "OUT": "SRC_AP73", "ADJ": "FB_AP73",
          "GND": "GND", "EP": "GND"}),
    C("C16", "VBAT", "10u"), C("C17", "SRC_AP73", "10u"), C("C18", "SRC_AP73", "22u"),
    R("R14", "SRC_AP73", "FB_AP73", "40.2k 1%"), R("R15", "FB_AP73", "GND", "10k 1%"),
    HDR("J7", ["ENF_AP73", "EN_AP73", "VBAT"], "EN fix/on", H1x3), R("R16", "EN_AP73", "GND", "1M"),
    TP("TP9", "SRC_AP73"),
])
sh.block("MCP1727 LDO, 3.0 V fixed", [
    Part("U6", "Regulator_Linear:MCP1727-3002xSN", "MCP1727-3002E/SN",
         "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
         {1: "VBAT", 3: "EN_MCP", 4: "GND", 7: "SRC_MCP", 8: "SRC_MCP"}),
    C("C19", "VBAT", "10u"), C("C20", "SRC_MCP", "10u"), C("C21", "SRC_MCP", "22u"),
    HDR("J8", ["ENF_MCP", "EN_MCP", "VBAT"], "EN fix/on", H1x3), R("R17", "EN_MCP", "GND", "1M"),
    TP("TP10", "SRC_MCP"),
])
relay_parts = []
for i, (src, bypass) in enumerate([("SRC_TPS", "J9"), ("SRC_AP61", "J10"), ("SRC_AP73", "J11"),
                                   ("SRC_MCP", "J12"), ("VBAT", "J13"), ("SRC_802", "J24")], 1):
    relay_parts += [
        Part(f"K{i}", "drive_test:HK4100F", "HK4100F-DC5V-SHG",
             "Relay_THT:Relay_SPDT_HJR-4102",
             {"COM": src, "NO": "VM", "COIL+": "5V_USB", "COIL-": f"RLY{i}_N"}),
        HDR(bypass, [src, "VM"], "bypass", H1x2),
    ]
sh.block("Selection relays (K1 TPS63020, K2 AP61300, K3 AP7362, K4 MCP1727, K5 VBAT "
         "direct, K6 TPS63802). Bypass jumpers for manual mode. Relay NO/NC pins unverified.",
         relay_parts + [PWRFLAG("VM")])
sh.block("TPS63802 buck-boost, 3.0 V (EN, MODE must not float)", [
    Part("U10", "drive_test:TPS63802", "TPS63802DLA",
         "drive_test:TI_DLA_VSON-HR-10_2x3mm_P0.5mm",
         {"VIN": "VBAT", "EN": "EN_802", "MODE": "MODE_802", "L1": "LX1_802",
          "L2": "LX2_802", "VOUT": "SRC_802", "FB": "FB_802", "AGND": "GND", "GND": "GND"}),
    Part("L3", "Device:L", "0.47u XFL4020-471", L4020, {1: "LX1_802", 2: "LX2_802"}),
    C("C46", "VBAT", "10u"), C("C47", "SRC_802", "22u"), C("C48", "SRC_802", "22u"),
    R("R48", "SRC_802", "FB_802", "499k 1%"), R("R49", "FB_802", "GND", "100k 1%"),
    HDR("J22", ["ENF_802", "EN_802", "VBAT"], "EN fix/on", H1x3), R("R50", "EN_802", "GND", "1M"),
    HDR("J23", ["VBAT", "MODE_802", "GND"], "FPWM/PSAVE", H1x3),
    R("R51", "MODE_802", "GND", "1M"),
    TP("TP28", "SRC_802"),
])
sheets.append(sh)

# --------------------------------------------------------------------------
# DRV8411A, current sense, camera connectors
# --------------------------------------------------------------------------
sh = Sheet("drive", "Motor/solenoid driver and camera connectors", lib)
sh.block("DRV8411A: bridge A = motor, bridge B = solenoid", [
    Part("U7", "drive_test:DRV8411A", "DRV8411APWPR",
         "Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm",
         {"AIN1": "AIN1", "AIN2": "AIN2", "BIN1": "BIN1", "BIN2": "BIN2", "VREF": "VREF",
          "nFAULT": "NFAULT", "AOUT1": "AOUT1", "AOUT2": "AOUT2", "BOUT1": "BOUT1",
          "BOUT2": "BOUT2", "AIPROPI": "IPROPI_A", "BIPROPI": "IPROPI_B", "VM": "VM",
          "GND": "GND", "PGNDA": "GND", "PGNDB": "GND", "PAD": "GND"}),
    C("C22", "VM", "100n"), C("C23", "VM", "10u"), C("C24", "VM", "100u", fp=C1206),
    R("R18", "NFAULT", "VMCU", "10k"),
    TP("TP11", "VM", "VM at DRV"), TP("TP12", "GND"),
    R("R19", "VM", "VM_ADC", "100k 1%"), R("R20", "VM_ADC", "GND", "27k 1%"), C("C25", "VM_ADC", "100n"),
])
for br, (r1, j, r2, r3, c, tp) in (("A", ("R21", "J14", "R22", "R23", "C26", "TP13")),
                                   ("B", ("R24", "J15", "R25", "R26", "C27", "TP14"))):
    n = f"IPROPI_{br}"
    sh.block(f"RIPROPI bridge {br}: 10k fitted, jumpers add 6.8k / 3.3k in parallel "
             "(10k, 4.05k, 2.48k, 2.0k)", [
                 R(r1, n, "GND", "10k 1%"),
                 HDR2(j, [n, f"IP{br}_R2", n, f"IP{br}_R3"], f"RIPROPI {br}", H2x2),
                 R(r2, f"IP{br}_R2", "GND", "6.8k 1%"), R(r3, f"IP{br}_R3", "GND", "3.3k 1%"),
                 C(c, n, "10n", dnp=True),
                 TP(tp, n),
             ])
sh.block("VREF: jumper selects trimmer, filtered MCU PWM, or VM", [
    Part("RV1", "Device:R_Potentiometer_Trim", "10k",
         "Potentiometer_SMD:Potentiometer_Bourns_3314J_Vertical",
         {1: "VM", 2: "VREF_TRIM", 3: "GND"}),
    R("R27", "VREF_PWM", "VREF_PWM_RC", "10k"), C("C28", "VREF_PWM_RC", "100n"),
    HDR2("J16", ["VREF_TRIM", "VREF", "VREF_PWM_RC", "VREF", "VM", "VREF"], "VREF select", H2x3),
    R("R28", "VREF", "GND", "100k"), C("C29", "VREF", "100n"),
    TP("TP15", "VREF"),
])
sh.block("Camera connectors", [
    XH("J17", "AOUT1", "AOUT2", "Motor"), TP("TP16", "AOUT1"), TP("TP17", "AOUT2"),
    XH("J18", "BOUT1", "BOUT2", "Solenoid"),
    XH("J19", "FILM_IN", "GND", "Film sensor"),
    R("R29", "FILM_IN", "VMCU", "10k"), R("R30", "FILM_IN", "FILM", "1k"), C("C30", "FILM", "10n", dnp=True),
    TP("TP18", "FILM"),
    XH("J20", "FLASH", "GND", "Flash trigger"), TP("TP19", "FLASH"),
])
sh.block("Terminal back-EMF dividers (may be left unpopulated)", [
    R("R31", "AOUT1", "BEMF1", "22k"), R("R32", "BEMF1", "GND", "10k"), C("C31", "BEMF1", "10n"),
    Part("D1", "Device:D_Schottky", "BAT54WS", "Diode_SMD:D_SOD-323",
         {1: "VMCU", 2: "BEMF1"}),
    R("R33", "AOUT2", "BEMF2", "22k"), R("R34", "BEMF2", "GND", "10k"), C("C32", "BEMF2", "10n"),
    Part("D2", "Device:D_Schottky", "BAT54WS", "Diode_SMD:D_SOD-323",
         {1: "VMCU", 2: "BEMF2"}),
    TP("TP20", "BEMF1"), TP("TP21", "BEMF2"),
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
          "PD0": "DUT_RXD", "PD1": "DUT_TXD", "PD2": "NFAULT", "PD3": "VREF_PWM",
          "PD4": "FLASH", "PD5": "AIN2", "PD6": "AIN1", "PD7": "TRIG",
          "PB0": "FILM", "PB1": "BIN1", "PB2": "BIN2", "PB3": "MOSI", "PB4": "MISO",
          "PB5": "SCK", "PC0": "IPROPI_A", "PC1": "IPROPI_B", "PC2": "VBAT_ADC",
          "PC3": "VM_ADC", "PC4": "SPARE_PC4", "PC5": "SPARE_PC5",
          "~{RESET}/PC6": "RESET", "ADC6": "BEMF1", "ADC7": "BEMF2"}),
    C("C33", "VMCU", "100n"), C("C34", "VMCU", "100n"), C("C35", "VMCU", "100n"), C("C36", "VMCU", "10u"),
    C("C37", "AREF", "100n"),
    Part("Y1", "Device:Crystal_GND24", "8MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
         {1: "XTAL1", 3: "XTAL2", 2: "GND", 4: "GND"}),
    C("C38", "XTAL1", "15p"), C("C39", "XTAL2", "15p"),
    R("R35", "RESET", "VMCU", "10k"),
])
sh.block("ISP header (programmer must not drive 5 V), dividers, test points", [
    HDR2("J21", ["MISO", "VMCU", "SCK", "MOSI", "RESET", "GND"], "ISP", H2x3),
    R("R36", "VBAT", "VBAT_ADC", "100k 1%"), R("R37", "VBAT_ADC", "GND", "27k 1%"), C("C40", "VBAT_ADC", "100n"),
    TP("TP22", "TRIG", "TRIG marker"), TP("TP23", "SPARE_PC4"), TP("TP24", "SPARE_PC5"), TP("TP25", "GND"),
])
sheets.append(sh)

# --------------------------------------------------------------------------
# Fixture: RP2040-Zero
# --------------------------------------------------------------------------
sh = Sheet("fixture", "Fixture (RP2040-Zero)", lib)
sh.block("RP2040-Zero on 1x9 + 1x9 + 1x5 female headers. 3.3 V logic: series resistors to the DUT.", [
    Part("A1", "drive_test:RP2040-Zero", "RP2040-Zero", "drive_test:RP2040-Zero_Socket_BottomRow",
         {"5V": "5V_USB", "GND": "GND", "3V3": "3V3_FIX", "GP29": "RLYG6",
          "GP28": "I_BAT_ADC", "GP27": "FIX_VM_ADC", "GP26": "FIX_VBAT_ADC",
          "GP15": "RLYG5", "GP14": "RLYG4", "GP0": "FIX_TX", "GP1": "FIX_RX",
          "GP2": "FIX_SCK", "GP3": "FIX_MOSI", "GP4": "FIX_MISO", "GP5": "FIX_RST",
          "GP6": "RLYG1", "GP7": "RLYG2", "GP8": "RLYG3",
          "GP9": "FIX_EN_TPS", "GP10": "FIX_EN_AP61", "GP11": "FIX_EN_AP73",
          "GP12": "FIX_EN_MCP", "GP13": "FIX_EN_802"}),
    C("C41", "5V_USB", "10u"), C("C42", "3V3_FIX", "100n"),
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
          **{17 - i: f"RLY{i}_N" for i in range(1, 7)}}),
    C("C43", "5V_USB", "100n"),
])
sh.block("VBAT / VM cross-check dividers (max 2.9 V at 4.2 V)", [
    R("R44", "VBAT", "FIX_VBAT_ADC", "100k 1%"), R("R45", "FIX_VBAT_ADC", "GND", "220k 1%"),
    C("C44", "FIX_VBAT_ADC", "100n"),
    R("R46", "VM", "FIX_VM_ADC", "100k 1%"), R("R47", "FIX_VM_ADC", "GND", "220k 1%"),
    C("C45", "FIX_VM_ADC", "100n"),
])
sh.block("Converter enables to the EN jumpers (100k limits the current into EN clamps "
         "while VBAT is absent; the AP61300 goes through its R12/R13 divider)", [
    R("R52", "FIX_EN_TPS", "ENF_TPS", "100k"),
    R("R53", "FIX_EN_AP73", "ENF_AP73", "100k"),
    R("R54", "FIX_EN_MCP", "ENF_MCP", "100k"),
    R("R55", "FIX_EN_802", "ENF_802", "100k"),
])
sheets.append(sh)

NOTES = [
    "Drive & power test board. Spec: ai/docs/handoff.md. Generated by gen/design.py: edit that, not the sheets.",
    "Nets connect by global label name across sheets.",
]

build(PRJ, sheets, lib, "drive_test", NOTES)
parts = [p for sh in sheets for _, ps in sh.blocks for p in ps if not p.ref.startswith("#")]
print("parts:", len(parts))
