"""Parametric geometry of the pilotable SLO head: chassis tray, walls, shell and grilles.

Units: mm. Chassis frame: x from left to right (seen from the front), y from front to rear
(on the top plate), z from the bottom edge of a wall upward (on the walls).
Every hole carries a `verify` flag when its geometry depends on a part not yet in hand.
"""
from dataclasses import dataclass, field

# --- sheet metal -------------------------------------------------------------------
T_CH = 1.5      # chassis: DC01 steel, 1.5 mm
R_IN = 1.5      # inner bend radius
K = 0.42        # K-factor (to be matched to the bender's tooling)
BD = 2 * (R_IN + T_CH) - 3.141592653589793 / 2 * (R_IN + K * T_CH)  # bend deduction

# --- chassis outer dimensions ---------------------------------------------------------
W, D, H = 600.0, 250.0, 90.0     # top plate W x D, wall height H
RET = 15.0                       # inward return flange at the bottom of the side walls

# --- shell (aluminium 5754, 2 mm, powder coated) ----------------------------------------
T_SH = 2.0
SH_W, SH_H, SH_D = 612.0, 262.0, 282.0   # outer
CH_SETBACK = 12.0                         # chassis front wall behind the shell front edge


@dataclass
class Hole:
    x: float
    y: float
    d: float = 0.0            # round hole diameter
    w: float = 0.0            # rectangle width (if d == 0)
    h: float = 0.0            # rectangle height
    label: str = ""
    verify: bool = False


@dataclass
class Part:
    name: str
    holes: list = field(default_factory=list)
    zones: list = field(default_factory=list)   # (x0, y0, x1, y1, label) not cut, layout only

    def round(self, x, y, d, label="", verify=False):
        self.holes.append(Hole(x, y, d=d, label=label, verify=verify))

    def rect(self, x, y, w, h, label="", verify=False):
        self.holes.append(Hole(x, y, w=w, h=h, label=label, verify=verify))


# ---------------------------------------------------------------------------------------
# Tube sockets (Belton chassis mount): noval 18.5 mm, screws 28 mm c-c; octal 31 mm, 40 mm c-c
NOVAL_D, NOVAL_CC = 18.5, 28.0
OCTAL_D, OCTAL_CC = 30.5, 40.0
SCREW_D = 3.5

PREAMP_Y = 70.0
PREAMP = [  # (label, x) right to left from the input
    ("V1 12AX7", 550.0), ("V6 12AU7", 495.0), ("V2 12AX7", 440.0),
    ("V3 12AX7", 385.0), ("V4 12AU7", 330.0), ("V5 12AX7", 275.0),
]
POWER_Y = 112.0
POWER = [("V7 6L6GC", 48.0), ("V8 6L6GC", 108.0), ("V9 6L6GC", 168.0), ("V10 6L6GC", 228.0)]

# magnetics footprints (x0, y0, x1, y1) and assumed mounting patterns (to verify on the parts)
PT_BOX = (15.0, 145.0, 140.0, 248.0)     # Tube-Town TT-Slo100 PT, 125 x 103
PT_HOLES = (75.0, 80.0)                  # datasheet D/E, axis assignment assumed
OT_BOX = (250.0, 160.0, 350.0, 242.0)    # Tube-Town TT-Slo100 OT, 100 x 82
OT_HOLES = (70.0, 68.0)
CH_BOX = (160.0, 172.0, 230.0, 242.0)    # choke placeholder (part not chosen)
OT_WIRE_DY = 27.0                        # wire hole of the OT, behind the footprint centre: clear of the board under it
CH_WIRE = (240.0, 201.0, 12.5)           # wire hole of the choke, between its footprint and the OT: clear of the capacitors

# --- under-chassis layout (not cut): boards on standoffs drilled at assembly ---------------------------------
# (x0, y0, x1, y1, label, level) in top-plate coordinates. Level 1: against the top plate, down to TRAY_Z.
# Level 2: on the removable steel tray, between TRAY_Z and the bottom. Level 0: both (full height).
# Sizes assumed for the parts not yet in hand: filter cans 35 x 50 and axial 25 x 56 lying down, 10 VA toroid
# 55 x 30, IRM-60-24ST 109 x 52 x 33.5, Raspberry Pi 4 with its HAT 85 x 56 x 30, Motoron M2T256 15 x 20.
# A label with a diameter is a round part: its zone is the square around it. The nuts of the power transformer
# stand 10 mm under the plate: the supply board sits on 15 mm standoffs, the toroid and the capacitors between them.
TRAY_Z = 46.0                            # top face of the tray, below the top plate
UNDER = [
    (4.0, 4.0, 596.0, 52.0, "pots motorisés (45 mm de profondeur), écran, encodeur", 0),
    (100.0, 56.0, 250.0, 88.0, "barrette : 5 Motoron, 2 abaisseurs 5 V", 1),
    (50.0, 127.5, 105.0, 182.5, "transfo ±15 V torique Ø 55", 1),
    (107.0, 136.0, 247.0, 183.0, "alimentation HT, polarisation : turrets 140 × 47", 1),
    (107.0, 186.0, 247.0, 246.0, "filtrage HT : 2 × 470 µF, 2 × 220 µF couchés", 1),
    (252.0, 88.0, 288.0, 148.0, "VCA du gate", 1),
    (292.0, 88.0, 592.0, 148.0, "préampli : turrets 300 × 60 (V1, V6, V2, V3, V4)", 1),
    (252.0, 152.0, 425.0, 212.0, "tone stack, déphaseur, contre-réaction : turrets 173 × 60", 1),
    (430.0, 152.0, 596.0, 246.0, "compartiment d'entrée blindé : 3 cartes 160 × 90 superposées", 0),
    (4.0, 56.0, 250.0, 246.0, "plateau de pilotage", 2),
]
# what hangs under the tray (level 2), for the fit check: (x0, y0, x1, y1, label, height)
TRAY_PARTS = [
    (6.0, 58.0, 166.0, 158.0, "carte d'interface 160 × 100", 22.0),
    (170.0, 58.0, 226.0, 143.0, "Raspberry Pi 4 + HAT CAN", 30.0),
    (170.0, 143.0, 226.0, 183.0, "fiches du Pi (USB, Ethernet)", 20.0),
    (6.0, 162.0, 115.0, 214.0, "module 24 V 60 W", 33.5),
]
# input compartment: three perfboards, parts towards the bottom; depth of each board below the top plate
STACK_Z = (6.0, 24.0, 42.0)

# --- rear panel: (x, z, kind, label). z from the bottom edge. The mains inlet and the HT fuse sit in the upper row,
# at the height of the supply (level 1); everything else in the lower row, at the height of the tray (level 2).
Z_UP, Z_LOW = 60.0, 22.0
REAR = [
    (45.0, Z_UP, "iec", "Embase IEC + fusible secteur"),
    (95.0, Z_UP, "fuse", "Fusible HT (porte-fusible M12)"),
    # the two feed-throughs, which take a plug inside, on either side of the Raspberry Pi and of its own plugs
    (140.0, Z_LOW, "dthru", "Ethernet (Neutrik NE8FDP, format D)"),
    (172.0, Z_LOW, "m12", "Robot : embase M12 code A 5 points (CAN + 24 V)"),
    (202.0, Z_LOW, "d", "MIDI IN (embase D Neutrik)"),
    (240.0, Z_LOW, "dthru", "USB (Neutrik NAUSB-W, format D)"),
    (270.0, Z_LOW, "d", "MIDI THRU (embase D Neutrik)"),
    (330.0, Z_LOW, "jack", "HP 1"),
    (358.0, Z_LOW, "jack", "HP 2"),
    (386.0, Z_LOW, "sw", "Sélecteur 4 / 8 / 16 Ω"),
    (414.0, Z_LOW, "jack", "Pédalier (jack TRS)"),
    (535.0, Z_LOW, "jack", "Insert send (HM-2)"),
    (568.0, Z_LOW, "jack", "Insert return (HM-2)"),
]
# room taken inside, per kind: (half width, half height, depth behind the panel with its plug or its lugs)
REAR_BODY = {"iec": (24.0, 14.0, 45.0), "fuse": (9.0, 9.0, 42.0), "m12": (11.0, 11.0, 35.0),
             "dthru": (13.0, 15.5, 70.0), "d": (13.0, 15.5, 30.0), "jack": (10.0, 10.0, 32.0), "sw": (13.0, 13.0, 40.0)}


def rear_boxes():
    """Room taken inside by each rear connector: (x0, y0, x1, y1, d0, d1, label), d = depth below the top plate."""
    out = []
    for x, z, kind, lab in REAR:
        hw, hh, dep = REAR_BODY[kind]
        dmid = H - T_CH - z
        out.append((x - hw, D - T_CH - dep, x + hw, D - T_CH, dmid - hh, dmid + hh, lab))
    return out


def top_plate():
    p = Part("Dessus du châssis")
    for lab, x in PREAMP:
        p.round(x, PREAMP_Y, NOVAL_D, lab)
        p.round(x - NOVAL_CC / 2, PREAMP_Y, SCREW_D)
        p.round(x + NOVAL_CC / 2, PREAMP_Y, SCREW_D)
    for lab, x in POWER:
        p.round(x, POWER_Y, OCTAL_D, lab)
        p.round(x - OCTAL_CC / 2, POWER_Y, SCREW_D)
        p.round(x + OCTAL_CC / 2, POWER_Y, SCREW_D)
    for box, holes, lab, pass_d, wire_dy in ((PT_BOX, PT_HOLES, "Transfo d'alimentation", 25.0, 0.0),
                                             (OT_BOX, OT_HOLES, "Transfo de sortie", 22.0, OT_WIRE_DY)):
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        p.round(cx, cy + wire_dy, pass_d, lab + " : passage fils (passe-fil)")
        hx, hy = holes
        for sx in (-1, 1):
            for sy in (-1, 1):
                p.round(cx + sx * hx / 2, cy + sy * hy / 2, 5.5, verify=True)
        p.zones.append((*box, lab))
    p.round(CH_WIRE[0], CH_WIRE[1], CH_WIRE[2], "Self : passage fils")
    p.zones.append((*CH_BOX, "Self (perçages selon la pièce)"))
    # under-chassis layout zones (not cut): boards fixed on standoffs drilled at assembly
    p.zones += [(x0, y0, x1, y1, ("Dessous, niveau bas : " if lvl == 2 else "Dessous : ") + lab)
                for x0, y0, x1, y1, lab, lvl in UNDER]
    return p


FRONT_Z = 48.0
# ten motorised pots: the nine of the amplifier and the Blend of the input box, next to the input jack
KNOBS = ["Depth", "Presence", "Master OD", "Master Normal", "Treble", "Mid", "Bass",
         "Gain OD", "Gain Normal", "Blend"]
KNOB_X0, KNOB_PITCH = 212.0, 37.0
INPUT_X = 584.0


def front_wall():
    p = Part("Façade (paroi avant)")
    p.round(24.0, FRONT_Z, 12.2, "Power (interrupteur M12)")
    p.round(58.0, FRONT_Z, 12.2, "Standby (interrupteur M12)")
    p.rect(118.0, FRONT_Z, 52.0, 40.0, "Fenêtre écran 2,4\"", verify=True)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.round(118.0 + sx * 30.0, FRONT_Z + sz * 23.0, 3.2, verify=True)
    p.round(172.0, FRONT_Z, 7.2, "Encodeur presets (M7)")
    for i, lab in enumerate(KNOBS):
        p.round(KNOB_X0 + i * KNOB_PITCH, FRONT_Z, 9.5, lab + " (ALPS RK168, M9)")
    p.round(INPUT_X, FRONT_Z, 9.5, "Entrée guitare (jack 6,35)")
    return p


def rear_wall():
    """Positions in chassis x (seen from the front); mirrored when drawn from behind."""
    p = Part("Panneau arrière (paroi arrière, vue de l'arrière)")
    for x, z, kind, lab in REAR:
        if kind == "iec":
            # IEC inlet with fuse drawer near the PT
            p.rect(x, z, 28.0, 20.0, lab, verify=True)
            p.round(x - 20.0, z, 3.2, verify=True)
            p.round(x + 20.0, z, 3.2, verify=True)
        elif kind == "fuse":
            p.round(x, z, 12.5, lab)
        elif kind == "m12":
            p.round(x, z, 16.2, lab, verify=True)
        elif kind in ("d", "dthru"):
            p.round(x, z, 24.0, lab)
            p.round(x - 9.5, z + 12.0, 3.2)
            p.round(x + 9.5, z - 12.0, 3.2)
        else:
            p.round(x, z, 9.5, lab)
    return p


def side_wall(left=True):
    p = Part("Joue " + ("gauche" if left else "droite"))
    # ventilation slots on the left cheek (power side), none on the right (preamp side)
    if left:
        for i in range(6):
            p.rect(40.0 + i * 34.0, 55.0, 6.0, 40.0, "fente" if i == 0 else "")
    return p


def shell_parts():
    top = Part("Capot : dessus")
    # vent slots above the power tubes, in shell-top coordinates (x from left, y from front)
    ox = (SH_W - W) / 2
    oy = CH_SETBACK
    for _, x in POWER:
        for k in range(-1, 2):
            top.rect(ox + x + k * 14.0, oy + POWER_Y, 6.0, 70.0)
    top.round(SH_W / 2 - 130.0, 185.0, 8.5, "Poignée (M8)")
    top.round(SH_W / 2 + 130.0, 185.0, 8.5, "Poignée (M8)")
    bottom = Part("Capot : fond")
    for fx in (40.0, SH_W - 40.0):
        for fy in (35.0, SH_D - 35.0):
            bottom.round(fx, fy, 6.5, "Pied (M6)")
    # chassis fixing through the side-wall return flanges
    for x in (ox + RET / 2, ox + W - RET / 2):
        for y in (oy + 50.0, oy + D - 50.0):
            bottom.round(x, y, 4.5, "Fixation châssis (M4)")
    # vent slots under the power board zone
    for i in range(8):
        bottom.rect(ox + 40.0 + i * 25.0, oy + 80.0, 6.0, 50.0)
    return top, bottom


def clearance_checks():
    """Return a list of human-readable problems (empty = ok)."""
    issues = []
    tp = top_plate()
    circles = [(h.x, h.y, h.d / 2) for h in tp.holes if h.d]
    for i, (x1, y1, r1) in enumerate(circles):
        for x2, y2, r2 in circles[i + 1:]:
            gap = ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5 - r1 - r2
            if gap < 2.5:
                issues.append(f"trous trop proches ({x1:.0f},{y1:.0f}) / ({x2:.0f},{y2:.0f}) : {gap:.1f} mm")
    for x, y, r in circles:
        if x - r < 8 or x + r > W - 8 or y - r < 8 or y + r > D - 4:
            issues.append(f"trou trop près du bord ({x:.0f},{y:.0f})")
    # tube envelopes vs magnetics (6L6GC ~ 40 mm, noval ~ 22 mm)
    env = [(x, POWER_Y, 20.5) for _, x in POWER] + [(x, PREAMP_Y, 11.5) for _, x in PREAMP]
    for bx in (PT_BOX, OT_BOX, CH_BOX):
        for x, y, r in env:
            dx = max(bx[0] - x, 0, x - bx[2])
            dy = max(bx[1] - y, 0, y - bx[3])
            if (dx * dx + dy * dy) ** 0.5 < r + 5:
                issues.append(f"lampe ({x:.0f},{y:.0f}) trop près d'un transfo {bx}")
    for (x1, y1, r1) in env:
        for (x2, y2, r2) in env:
            if (x1, y1) < (x2, y2):
                if ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5 < r1 + r2 + 8:
                    issues.append(f"lampes trop serrées ({x1:.0f},{y1:.0f}) / ({x2:.0f},{y2:.0f})")
    # front: knob 30 mm, pot body 25 mm
    fw = front_wall()
    xs = sorted(h.x for h in fw.holes if h.d >= 9)
    for a, b in zip(xs, xs[1:]):
        if b - a < 30:
            issues.append(f"façade : éléments à {b - a:.0f} mm ({a:.0f}/{b:.0f})")
    # rear: connectors side by side (D-size flange 26 mm, jack nuts 14 mm, M12 nut 22 mm)
    rw = sorted((h.x, h.d) for h in rear_wall().holes if h.d >= 9)
    for (xa, da), (xb, db) in zip(rw, rw[1:]):
        wa, wb = (26.0 if da >= 20 else da + 6.0), (26.0 if db >= 20 else db + 6.0)
        if xb - xa < (wa + wb) / 2 + 3.0:
            issues.append(f"arrière : embases trop proches ({xa:.0f}/{xb:.0f})")
    # under-chassis layout: zones inside the chassis, no overlap on a level, level-1 boards clear of the sockets
    # and of the wire holes they are not meant to receive
    inner = (T_CH + 2.0, T_CH + 2.0, W - T_CH - 2.0, D - T_CH - 2.0)
    lv1, lv2 = (0.0, TRAY_Z), (TRAY_Z + 1.0, H - T_CH)          # depth ranges below the top plate

    def overlap(a, b, tol=0.5):
        return min(a[2], b[2]) - max(a[0], b[0]) > tol and min(a[3], b[3]) - max(a[1], b[1]) > tol

    def near(z, x, y, r):
        dx, dy = max(z[0] - x, 0, x - z[2]), max(z[1] - y, 0, y - z[3])
        return (dx * dx + dy * dy) ** 0.5 < r

    for i, a in enumerate(UNDER):
        if a[0] < inner[0] or a[1] < inner[1] or a[2] > inner[2] or a[3] > inner[3]:
            issues.append(f"dessous : « {a[4]} » sort du châssis")
        for b in UNDER[i + 1:]:
            if a[5] and b[5] and a[5] != b[5]:
                continue                                    # different levels
            if overlap(a, b):
                issues.append(f"dessous : « {a[4]} » et « {b[4]} » se recouvrent")
    wires = [(h.x, h.y, h.d / 2, h.label) for h in tp.holes if "passage fils" in h.label]
    # nuts of the power transformer under the plate (the output transformer and the choke are over boards on standoffs)
    pcx, pcy = (PT_BOX[0] + PT_BOX[2]) / 2, (PT_BOX[1] + PT_BOX[3]) / 2
    nuts = [(pcx + sx * PT_HOLES[0] / 2, pcy + sy * PT_HOLES[1] / 2) for sx in (-1, 1) for sy in (-1, 1)]
    for z in UNDER:
        if z[5] != 1:
            continue
        if "Ø" in z[4]:
            cx, cy, rz = (z[0] + z[2]) / 2, (z[1] + z[3]) / 2, (z[2] - z[0]) / 2
            close = lambda x, y, r: ((cx - x) ** 2 + (cy - y) ** 2) ** 0.5 < rz + r
        else:
            close = lambda x, y, r: near(z, x, y, r)
        for x, y, r in env:
            if close(x, y, r + 3.0):
                issues.append(f"dessous : « {z[4]} » touche le support de lampe ({x:.0f},{y:.0f})")
        for x, y, r, lab in wires:
            if close(x, y, r + 1.0) and not (z[4].startswith("filtrage") and lab.startswith("Self")):
                issues.append(f"dessous : « {z[4]} » couvre le passage de fils ({x:.0f},{y:.0f})")
        if "Ø" in z[4]:
            for x, y in nuts:
                if close(x, y, 8.0):
                    issues.append(f"dessous : « {z[4]} » est sur un écrou du transfo d'alimentation ({x:.0f},{y:.0f})")
    tray = next(z for z in UNDER if z[5] == 2)
    for i, a in enumerate(TRAY_PARTS):
        if a[0] < tray[0] or a[1] < tray[1] or a[2] > tray[2] or a[3] > tray[3]:
            issues.append(f"plateau : « {a[4]} » dépasse")
        if a[5] > lv2[1] - lv2[0] - 3.0:
            issues.append(f"plateau : « {a[4]} » ({a[5]:g} mm) ne tient pas sous le plateau ({lv2[1] - lv2[0]:.1f} mm)")
        for b in TRAY_PARTS[i + 1:]:
            if overlap(a, b):
                issues.append(f"plateau : « {a[4]} » et « {b[4]} » se recouvrent")
    # rear connectors: the room they take inside, with their plugs, against what stands on the same level
    for bx in rear_boxes():
        lab = bx[6].split(" (")[0].split(" : ")[0]
        for lo, hi, things in ((lv1[0], lv1[1], [z for z in UNDER if z[5] == 1]),
                               (lv2[0], lv2[1], [t for t in TRAY_PARTS])):
            if bx[5] <= lo or bx[4] >= hi:
                continue                                    # not at that height
            for t in things:
                if overlap(bx, t, 0.0):
                    issues.append(f"arrière : « {lab} » bute sur « {t[4]} »")
        if bx[4] < TRAY_Z + 1.0 and bx[5] > TRAY_Z and overlap(bx, tray, 0.0):
            issues.append(f"arrière : « {lab} » traverse le plateau")
        for z in (z for z in UNDER if z[5] == 0 and overlap(bx, z, 0.0)):
            if not (lab.startswith("Insert") and z[4].startswith("compartiment")):
                issues.append(f"arrière : « {lab} » bute sur « {z[4]} »")
    # input compartment: the insert jacks pass under the lowest board (parts towards the bottom: none there)
    for bx in (b for b in rear_boxes() if b[6].startswith("Insert")):
        if bx[4] < STACK_Z[-1] + 1.6 + 3.0:
            issues.append(f"compartiment d'entrée : « {bx[6]} » touche la carte du fond")
    if STACK_Z[1] - STACK_Z[0] < 17.0 or STACK_Z[2] - STACK_Z[1] < 17.0:
        issues.append("compartiment d'entrée : moins de 15 mm pour les composants entre deux cartes")
    # interior height: tallest part (PT 123 mm) under the shell top
    inner_h = SH_H - 2 * T_SH - H - 6.0   # 6 mm feet clearance inside? chassis sits on bottom
    if inner_h - 123.0 < 25.0:
        issues.append(f"dégagement au-dessus du transfo d'alim : {inner_h - 123:.0f} mm")
    return issues


if __name__ == "__main__":
    print("BD =", round(BD, 3))
    for i in clearance_checks():
        print(" -", i)
    print("checks done")
