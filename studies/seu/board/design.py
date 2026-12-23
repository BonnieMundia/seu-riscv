"""The board in one place: every part, its connections and its position. make_sch.py draws the
schematic from it, make_pcb.py places the parts; the wiring of the PCB is then read back from the
schematic, so drawing and board cannot disagree. Positions in mm from the board's top-left corner."""

BOARD = (130, 94)
GND, V5, V33, V18 = "GND", "+5V", "+3V3", "+1V8"
POWER = (GND, V5, V33, V18)

# ---- U1: our core in a 144-pin package. It holds soc.v without the RAM (CPU, address decoder, output
# strobe, DONE/ERROR), plus pads that join the core's separate read and write data into one bus.
# The pin order is our own choice, made so that the board is easy to route.
_bottom = [GND] + [f"D{i}" for i in range(31, 23, -1)] + [GND] + [f"D{i}" for i in range(23, 15, -1)] \
    + [GND] + [f"D{i}" for i in range(15, 7, -1)] + [GND] + [f"D{i}" for i in range(7, -1, -1)]
_right = [V33, "~{WE}", "~{BE0}", "~{BE1}", GND, "~{BE2}", "~{BE3}", "~{OE}", "~{CE}", V33, None, "A2", "A3", "A4", "A5",
          GND, None, "A6", "A7", "A8", "A9", V33, None, "A10", "A11", "A12", "A13", GND, None, "A14", "A15", None, V33,
          None, None, GND]
_top = [None, None, "ERROR", None, "TRAP", None, "DONE", None, None, GND, None, V33, None, None, V18, None, GND, None,
        V18, None, None, GND, None, V33, None, None, V18, None, GND, None, "CLK", None, GND, None, "~{RESET}", None]
_left = [None, GND, None, V33, None, None, V18, None, GND, None, None, V18, None, None, GND, None, V33, None, None,
         V18, None, GND, None, None, V18, None, None, GND, None, V33, None, None, V18, None, "STROBE", None]
U1 = dict(enumerate(_left + _bottom + _right + _top, 1))
assert len(U1) == 144 and sum(str(n).startswith("D") and n[1:].isdigit() for n in U1.values() if n) == 32

# ---- SRAM pins: ISSI IS61WV6416BLL datasheet (April 2019), "Pin Configurations", 44-pin TSOP-II.
_sram = ("A15 A14 A13 A12 A11 ~{CE} IO0 IO1 IO2 IO3 VDD GND IO4 IO5 IO6 IO7 ~{WE} A10 A9 A8 A7 NC NC A6 A5 A4 A3 NC "
         "IO8 IO9 IO10 IO11 VDD GND IO12 IO13 IO14 IO15 ~{LB} ~{UB} ~{OE} A2 A1 A0").split()
SRAM_PINS = dict(enumerate(_sram, 1))
# ---- Display pins: TI TIL311 datasheet SODS001D. Data bit weights: A = 1, B = 2, C = 4, D = 8.
HEX_PINS = {1: "VLED", 2: "B", 3: "A", 4: "DPL", 5: "STB", 7: "GND", 8: "BI", 10: "DPR", 12: "D", 13: "C", 14: "VCC"}


def sram(low):
    """64K x 16 SRAM number 0 or 1 of the 32-bit word. The bus counts bytes, so SRAM A0 is bus A2; the
    program needs 16K words, so the two highest SRAM address pins are tied to GND."""
    nets = {}
    for pin, name in SRAM_PINS.items():
        if name[0] == "A":
            n = int(name[1:])
            nets[pin] = f"A{n + 2}" if n < 14 else GND
        elif name[:2] == "IO":
            nets[pin] = f"D{16 * low + int(name[2:])}"
        else:
            nets[pin] = {"VDD": V33, "GND": GND, "NC": None, "~{LB}": f"~{{BE{2 * low}}}", "~{UB}": f"~{{BE{2 * low + 1}}}"}.get(name, name)
    return nets


def digit(i):
    """Display i, counted from the left: digit 0 shows bits 31..28."""
    b = 28 - 4 * i
    by = {"VLED": V5, "VCC": V5, "GND": GND, "BI": GND, "STB": "LATCH", "A": f"D{b}", "B": f"D{b + 1}", "C": f"D{b + 2}", "D": f"D{b + 3}"}
    return {p: by.get(n) for p, n in HEX_PINS.items()}


R, C, CP = "Device:R", "Device:C", "Device:C_Polarized"
F0805R, F0805C = "Resistor_SMD:R_0805_2012Metric", "Capacitor_SMD:C_0805_2012Metric"
ELEC, F0603C = "Capacitor_SMD:CP_Elec_6.3x5.4", "Capacitor_SMD:C_0603_1608Metric"
SOT223, SOT235 = "Package_TO_SOT_SMD:SOT-223-3_TabPin2", "Package_TO_SOT_SMD:SOT-23-5"
LED = "LED_SMD:LED_1206_3216Metric"

# ref: (symbol, value, footprint, {pin: net}, (x, y, rotation), schematic block)
PARTS = {
    "U1": ("seu:SEU_CPU", "PicoRV32 SKY130", "seu:CERAMIC-144_20x20mm_P0.5mm", U1, (44.05, 38.05, 0), "cpu"),
    "U2": ("seu:IS61WV6416BLL", "IS61WV6416BLL-12TLI", "Package_SO:TSOP-II-44_10.16x18.41mm_P0.8mm", sram(0), (82, 25, 0), "ram"),
    "U3": ("seu:IS61WV6416BLL", "IS61WV6416BLL-12TLI", "Package_SO:TSOP-II-44_10.16x18.41mm_P0.8mm", sram(1), (82, 50, 0), "ram"),
    "J1": ("Connector:USB_C_Receptacle_PowerOnly_6P", "USB-C 5V 3A", "Connector_USB:USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal",
           {"A5": "CC1", "B5": "CC2", "A9": V5, "B9": V5, "A12": GND, "B12": GND, "SH": GND}, (3.4, 14, 270), "power"),
    "R1": (R, "5.1k", F0805R, {1: "CC1", 2: GND}, (10, 9.5, 0), "power"),
    "R2": (R, "5.1k", F0805R, {1: "CC2", 2: GND}, (10, 18.5, 0), "power"),
    "C1": (CP, "100u", ELEC, {1: V5, 2: GND}, (11, 26, 270), "power"),
    "C2": (C, "10u", F0805C, {1: V5, 2: GND}, (5, 26, 270), "power"),
    "U4": ("Regulator_Linear:AMS1117-3.3", "AMS1117-3.3", SOT223, {1: GND, 2: V33, 3: V5}, (21, 11, 0), "power"),
    "C3": (C, "10u", F0805C, {1: V33, 2: GND}, (28, 11, 270), "power"),
    "U5": ("Regulator_Linear:AMS1117-1.8", "AMS1117-1.8", SOT223, {1: GND, 2: V18, 3: V5}, (17, 38, 0), "power"),
    "C4": (C, "10u", F0805C, {1: V18, 2: GND}, (24, 34, 270), "power"),
    "C5": (CP, "100u", ELEC, {1: V5, 2: GND}, (7.5, 56, 270), "power"),
    "D4": ("Device:LED", "POWER", LED, {1: "LED_P", 2: V33}, (122, 57, 0), "ctl"),
    "R8": (R, "680", F0805R, {1: "LED_P", 2: GND}, (114.5, 57, 180), "ctl"),
    "X1": ("Oscillator:CXO_DIP14", "10 MHz", "Oscillator:Oscillator_DIP-14", {1: V33, 7: GND, 8: "CLK_X", 14: V33}, (40, 12, 90), "ctl"),
    "R3": (R, "33", F0805R, {1: "CLK_X", 2: "CLK"}, (31, 20, 270), "ctl"),
    "SW1": ("Switch:SW_Push", "RESET", "Button_Switch_SMD:SW_SPST_B3S-1000", {1: "RST_RC", 2: GND}, (119, 13, 0), "ctl"),
    "R4": (R, "10k", F0805R, {1: V33, 2: "RST_RC"}, (109, 10, 270), "ctl"),
    "C6": (C, "1u", F0805C, {1: "RST_RC", 2: GND}, (105, 10, 270), "ctl"),
    "U6": ("74xGxx:74LVC1G17", "74LVC1G17", SOT235, {1: None, 2: "RST_RC", 3: GND, 4: "~{RESET}", 5: V33}, (99, 8, 180), "ctl"),
    "U7": ("74xGxx:74LVC1G17", "74LVC1G17", SOT235, {1: None, 2: "STROBE", 3: GND, 4: "LATCH", 5: V33}, (24, 57, 270), "ctl"),
    "D1": ("Device:LED", "DONE", LED, {1: "LED_D", 2: "DONE"}, (122, 33, 0), "ctl"),
    "D2": ("Device:LED", "TRAP", LED, {1: "LED_T", 2: "TRAP"}, (122, 41, 0), "ctl"),
    "D3": ("Device:LED", "ERROR", LED, {1: "LED_E", 2: "ERROR"}, (122, 49, 0), "ctl"),
    "R5": (R, "680", F0805R, {1: "LED_D", 2: GND}, (114.5, 33, 180), "ctl"),
    "R6": (R, "680", F0805R, {1: "LED_T", 2: GND}, (114.5, 41, 180), "ctl"),
    "R7": (R, "680", F0805R, {1: "LED_E", 2: GND}, (114.5, 49, 180), "ctl"),
}
for _i in range(8):
    PARTS[f"DS{_i + 1}"] = ("seu:TIL311", "TIL311", "seu:TIL311", digit(_i), (17 + 13.5 * _i, 78, 0), "display")
_caps = [(V33, 27, 26), (V18, 27, 30.5), (V18, 27, 43), (V33, 27, 47.5), (V33, 54, 22), (V18, 48, 22), (V18, 41, 24.2), (V33, 60.5, 27),
         (V33, 73, 13.5), (V33, 91, 13.5), (V33, 73, 63), (V33, 91, 63), (V33, 53, 12), (V33, 99, 13), (V33, 20, 57),
         (V5, 23.75, 91.3), (V5, 50.75, 91.3), (V5, 77.75, 91.3), (V5, 104.75, 91.3)]
for _i, (_v, _x, _y) in enumerate(_caps):
    _rot = 0 if _i in (0, 1, 2, 3, 6, 15, 16, 17, 18, 8, 9, 10, 11, 13) else 270
    PARTS[f"C{7 + _i}"] = (C, "100n", F0603C, {1: _v, 2: GND}, (_x, _y, _rot), "caps")
for _i, (_x, _y) in enumerate([(4, 4), (126, 4), (4, 90), (126, 90)]):
    PARTS[f"H{_i + 1}"] = ("Mechanical:MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3", {}, (_x, _y, 0), "mech")
