"""Checks the KiCad schematic against itself and against the SPICE model.

python3 check_sch.py <project dir>   (needs kicad-cli on the PATH)

1. Structure: every unit of every multi-unit part placed exactly once, one value per reference,
   labels used only once (likely typos), power rails present.
2. SPICE: every element of spice/slo.py (variant "mod", real supply, individual bias) must find its
   counterpart in the exported netlist: same nets (through NETMAP) and same value, within the
   tolerance of the standard series. Pots, LDRs and relay contacts are matched by function.
3. Input box: every element of the pedal models (spice/ts.py, spice/hm2.py, with the values compensated
   for the multiplexers as in spice/steps.py) must be on the sheet "Boîtier d'entrée", and each resistor
   ladder of the sheet "Commandes de l'entrée" must sit between the nodes of the pot it replaces, with
   the increments of spice/steps.json.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "spice"))
sys.path.insert(0, HERE)

NETMAP = {
    "0": "GND", "in": "IN_V1",
    "g1b": "V1B_G", "p1b": "V1B_P", "k1b": "V1B_K", "kbx1": "V1B_KX",
    "g6a": "V6A_G", "gbt": "V6A_GB", "k6a": "V6A_K", "c0": "DIV_IN", "odt": "OD_TOP", "odw": "OD_W",
    "cn1": "NRM_MID", "cnt": "NRM_TOP", "cr2": "NRM_CL", "brn": "NRM_BR", "cnw": "NRM_W",
    "p1a": "V1A_P", "k1a": "V1A_K", "c1a": "V1A_OUT", "jx": "CLN_MIX",
    "g2a": "V2A_G", "p2a": "V2A_P", "k2a": "V2A_K", "kbx2": "V2A_KX",
    "n20": "CC20", "n22": "CC2N2", "dsel": "CC_SEL",
    "ex0": "EX_IN", "g6b": "V6B_G", "p6b": "V6B_P", "k6b": "V6B_K", "e1": "EX_OUT",
    "a1": "CLIP_IN", "g2b": "V2B_G", "p2b": "V2B_P", "k2b": "V2B_K", "kc1": "V2B_K10", "kc2": "V2B_K4", "o3": "OD_OUT",
    "jn": "JN", "g3b": "V3B_G", "p3b": "V3B_P", "k3b": "V3B_K", "k3a": "V3A_K",
    "wx": "ATT_SRC", "w0": "ATT_IN", "w1": "ATT_OUT", "gw": "WCF_G", "pw1": "WCF_PA", "ts": "WCF_OUT", "gw2": "WCF_GB", "kw2": "WCF_KB",
    "tt": "STK_TT", "ta": "STK_TA", "tb": "STK_TB", "tm": "STK_TM", "tmw": "STK_TMW", "tw": "STK_TW",
    "mw": "MOD_W", "mnw": "MN_W", "piin": "PI_IN", "gin": "GV_IN", "gvb": "GV_BUF", "gfb": "GV_FB", "gx": "GV_FBC",
    "pidr": "PI_DRV",
    "g5b": "PI_GB", "g5a": "PI_GA", "pt": "PI_TAIL", "pk": "PI_K", "p5b": "PI_PB", "p5a": "PI_PA",
    "nfb": "NFB", "pr": "PRES", "nx": "NFB_X", "nd": "DEPTH_X", "sec": "SPK_4R",
    "b1": "B+1", "b2": "B+2", "b3": "B+3", "b4": "B+4", "b5": "B+5", "bf": "B+BUF", "bw": "B+WCF", "bx": "B+EXT",
    "pa": "OT_PA", "pb": "OT_PB", "b2x": "B+2",
}
for side, tubes in (("a", ("V7", "V8")), ("b", ("V9", "V10"))):
    for n, t in enumerate(tubes, start=1):
        NETMAP.update({f"gl{side}{n}": f"{t}_GL", f"g{side}{n}": f"{t}_G1", f"s{side}{n}": f"{t}_G2",
                       f"ks{side}{n}": f"{t}_K", f"bias{side}{n}": f"BIAS_{t}"})

TS_MAP = {"b0": "BUF_OUT", "x1": "TS_X1", "vb": "TS_VB", "nf": "TS_NF", "o1": "TS_O1", "nd": "TS_ND", "ng": "TS_NG",
          "ta": "TS_TA", "tw": "TS_TW", "tc": "TS_TC", "tn": "TS_TN", "o2": "TS_O2", "vo": "TS_OUT"}
HM_MAP = {"0": "GND", "in": "BUF_OUT", "vcc": "+9V_HM", "vb": "HM_VB", "s": "HM_S", "n6": "HM_N6", "b6": "HM_B6",
          "c6": "HM_C6", "e6": "HM_E6", "n49": "HM_N49", "p7": "HM_P7", "p10": "HM_P10", "n11": "HM_N11", "b7": "HM_B7",
          "c7": "HM_C7", "e7": "HM_E7", "n1m": "HM_NM", "o1b": "HM_O1B", "n45": "HM_D45", "n22": "HM_N22",
          "n12": "HM_N12", "n23": "HM_N23", "n30": "HM_N30", "n16": "HM_N16", "n1a": "HM_N1A", "o1a": "HM_O1A",
          "p14": "HM_P14", "p13": "HM_P13", "o3a": "HM_O3A", "wl": "HM_WL", "wh": "HM_WH",
          "x1": "HM_X1", "g1": "HM_G1", "o3b": "HM_O1", "x2": "HM_X2", "g2": "HM_G2", "o2a": "HM_O2",
          "x3": "HM_X3", "g3": "HM_G3", "o2b": "HM_O3", "n34": "HM_N34", "lv3": "HM_LV", "out": "HM_LV"}
# elements of the pedal models with no part of their own: sources, ideal buffer, pots (ladders or fixed at maximum), load
PEDAL_SKIP = re.compile(r"^(V|E|Rdrv$|Rtp\d$|Rlv\d$|Rload$|RD\d\d$|RL\d\d$|RH\d\d$|RV32$)")
# ladder of spice/steps.json -> (first node, last node or None for a rheostat, node of the multiplexer output)
LADDERS = {"ts_drive": ("TS_ND", None, "TS_NF"), "ts_tone": ("TS_TN", "TS_TA", "TS_TW"), "hm_dist": ("HM_P7", "HM_P10", "GND"),
           "hm_low": ("HM_P14", "HM_P13", "HM_WL"), "hm_high": ("HM_P14", "HM_P13", "HM_WH"),
           "release": ("GATE_CAP", None, "REL_X")}

LDRS = {"cr1", "cr2", "br", "ldrx", "dir", "ext", "ldr1", "cl1", "cl2", "ldr2", "push", "ldr3", "ldr4", "mute"}
RELAYS = {"bp1", "bp2", "cc20", "cc22"}
# elements of the model with no part of their own: sources, op-amp and VCA of the gate stage (U807, U808),
# transformer and choke internals, load
MODEL_ONLY = re.compile(r"^(V|E|B|K\d|L[123]$|R[123]w$|Rw\d|Lw\d|Rlw\d|Rct$|Cot\d|Rload|Rch$|Rga$|Cga$|Dg[pn]$)")
# deliberate differences, each justified (see README)
KNOWN = {
    "Rmdu": "Mid : 10 k log + 3,3 k en parallèle au lieu d'un 2,5 k introuvable en motorisé (≤ 1 dB, mid_test.py)",
    "Rmdd": "idem",
    "Rtru": "Treble : 100 k lin + 24,9 k entre les extrémités, le 20 k lin n'est plus fabriqué (forme à 0,13 dB, niveau "
            "rattrapé par le master, treble_presence_test.py)",
    "Rtrd": "idem",
    "Rpres": "Presence : 100 k lin + 24,9 k en parallèle, mêmes résistances que le 20 k (0 à 19,9 k)",
    "Cb1": "2 × 470 µF 350 V en série (235 µF) pour 200 µF simulés",
    "Cb2": "2 × 220 µF 350 V en série (110 µF) pour 100 µF simulés",
    "Rbl": "2 × 220 k en série (équilibrage des condensateurs en série)",
}


# ------------------------------------------------------------------------------------------------
def sexp(s):
    tok = re.findall(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+', s)
    stack, cur = [], []
    for t in tok:
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done = cur
            cur = stack.pop()
            cur.append(done)
        else:
            cur.append(t[1:-1].replace('\\"', '"') if t.startswith('"') else t)
    return cur[0]


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def kicad_netlist(proj):
    out = os.path.join(proj, "slo-pilote.net")
    r = subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", out,
                        os.path.join(proj, "slo-pilote.kicad_sch")], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)
    tree = sexp(open(out).read())
    comps = {}
    for c in find(find(tree, "components")[0], "comp"):
        ref = find(c, "ref")[0][1]
        comps[ref] = {"value": find(c, "value")[0][1], "lib": find(c, "libsource")[0][2][1], "pins": {}}
    nets = {}
    for n in find(find(tree, "nets")[0], "net"):
        name = find(n, "name")[0][1]
        short = name.split("/")[-1] if not name.startswith("unconnected-") else name
        nodes = [(find(nd, "ref")[0][1], find(nd, "pin")[0][1]) for nd in find(n, "node")]
        nets[short] = nets.get(short, []) + nodes
        for ref, pin in nodes:
            if ref in comps:
                comps[ref]["pins"][pin] = short
    os.remove(out)
    return comps, nets


# ------------------------------------------------------------------------------------------------
UNIT = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9}


def val(s):
    """'4.7k 1 W' -> 4700 ; '0.47µ 630 V' -> 4.7e-7 ; '1Meg' -> 1e6 ; '2.2M' -> 2.2e6."""
    s = s.strip().split()[0].replace(",", ".")
    m = re.match(r"^([0-9.]+(?:e[+-]?\d+)?)(Meg|meg|[fpnuµmkKMG])?", s)
    if not m:
        return None
    v = float(m.group(1))
    u = m.group(2)
    if u in ("Meg", "meg"):
        return v * 1e6
    return v * UNIT.get(u, 1.0) if u else v


def spice_elements(net):
    els = []
    for line in net.splitlines():
        if not line or line[0] in "*.+" or line.startswith((".", "*")):
            continue
        p = line.split()
        els.append(p)
    return els


def main(proj):
    import slo
    import slo_sch
    P = slo_sch.P
    report = {"structure": [], "spice_ok": 0, "spice_tol": [], "spice_bad": [], "known": [], "model_only": [],
              "kicad_extra": []}

    # ---- 1. structure ----------------------------------------------------------------------
    placed = {}
    for sh in P.sheets:
        for p in sh.parts:
            placed.setdefault(p.ref, []).append((p.sym, p.unit, p.value, sh.name))
    for ref, lst in sorted(placed.items()):
        sym = P.lib[lst[0][0]]
        if sym.power:
            continue
        units = sorted(u for _, u, _, _ in lst)
        if units != list(range(1, len(sym.units) + 1)):
            report["structure"].append(f"{ref} ({sym.name}) : unités placées {units}, attendu 1..{len(sym.units)}")
        if len({v for _, _, v, _ in lst}) > 1:
            report["structure"].append(f"{ref} : valeurs différentes selon l'unité {sorted({v for _, _, v, _ in lst})}")
    comps, nets = kicad_netlist(proj)
    for n, nodes in sorted(nets.items()):
        if len(nodes) == 1 and not n.startswith("unconnected-"):
            report["structure"].append(f"réseau {n} : une seule broche ({nodes[0][0]}.{nodes[0][1]})")
    for rail in P.POWER:
        if len(nets.get(rail, [])) < 2:
            report["structure"].append(f"rail {rail} absent ou isolé")
    report["n_parts"], report["n_nets"] = len(comps), len(nets)
    report["global_nets"] = sorted(P.global_nets())

    # ---- 2. against the SPICE model --------------------------------------------------------------
    net = slo.netlist("mod", psu="real", bias_offsets={"a1": 0, "a2": 0, "b1": 0, "b2": 0}, depth=0.5, depth_net="lin100k")
    els = spice_elements(net)
    # closed fuses and switches in the HT path are not in the model: merge their nets
    alias = {"HT_RECT": "B+1", "HT_F": "B+1"}
    kn = lambda s: alias.get(NETMAP.get(s, "?" + s), NETMAP.get(s, "?" + s))
    used = set()

    def two_term(ref, a, b):
        c = comps[ref]
        nets_ = set(c["pins"].values())
        return {a, b} == nets_ if a != b else False

    def pair_nets(ref, p1, p2):
        pins = comps[ref]["pins"]
        return {pins.get(p1), pins.get(p2)}

    for p in els:
        name = p[0]
        if MODEL_ONLY.match(name):
            report["model_only"].append(name)
            continue
        if name in KNOWN:
            report["known"].append(f"{name} : {KNOWN[name]}")
            continue
        typ = name[0]
        if typ == "X":
            nodes, model = p[1:-1], p[-1]
            want = [kn(n) for n in nodes]
            if model == "6L6GC":
                keys = ("3", "4", "5", "8")
            else:
                keys = None
            hit = None
            for ref, c in comps.items():
                if c["lib"] != model:
                    continue
                pins = c["pins"]
                tri = [("1", "2", "3"), ("6", "7", "8")] if keys is None else [keys]
                for k in tri:
                    if [pins.get(x) for x in k] == want:
                        hit = f"{ref}({'/'.join(k)})"
            if hit:
                report["spice_ok"] += 1
                used.add(hit)
            else:
                report["spice_bad"].append(f"{name} {model} {want} : lampe introuvable")
            continue
        if typ == "D":
            report["model_only"].append(name + " (redresseur : voir D101-D104)")
            continue
        a, b, v = kn(p[1]), kn(p[2]), p[3]
        base = name[1:]
        if typ == "R" and base in LDRS:
            hit = [r for r, c in comps.items() if c["lib"] == "VTL5C1" and pair_nets(r, "3", "4") == {a, b}]
            (report["spice_bad"].append(f"{name} {a}-{b} : LDR introuvable") if not hit else None)
            report["spice_ok"] += bool(hit)
            continue
        if typ == "R" and base in RELAYS:
            closed = float(v) < 1
            hit = [r for r, c in comps.items() if c["lib"] == "RELAY_2C" and any(
                pair_nets(r, cc, x) == {a, b} for cc, x in ((("1", "2"), ("4", "5")) if closed else (("1", "3"), ("4", "6"))))]
            (report["spice_bad"].append(f"{name} {a}-{b} : contact de relais ({'repos' if closed else 'travail'}) introuvable")
             if not hit else None)
            report["spice_ok"] += bool(hit)
            continue
        if typ == "R" and re.match(r"R(god|gn|tr|mod|mn|md)[ud]$", name):
            # potentiometer half: u = top-wiper (pins 3-2), d = wiper-bottom (2-1)
            half = ("3", "2") if name.endswith("u") else ("2", "1")
            hit = [r for r, c in comps.items() if c["lib"].startswith(("ALPS", "POT")) and pair_nets(r, *half) == {a, b}]
            if hit:
                other = name[:-1] + ("d" if name.endswith("u") else "u")
                vo = next(float(q[3]) for q in els if q[0] == other)
                total = float(v) + vo
                kv = val(comps[hit[0]]["value"])
                if abs(total - kv) / kv > 0.02:
                    report["spice_bad"].append(f"{name} : potentiomètre {hit[0]} {comps[hit[0]]['value']} pour {total:.4g} Ω")
                else:
                    report["spice_ok"] += 1
            else:
                report["spice_bad"].append(f"{name} {a}-{b} : moitié de potentiomètre introuvable")
            continue
        if name in ("Rbs", "Rpres", "Rdep"):
            # rheostats: bass and depth between pin 1 and the wiper (grow clockwise), presence between 3 and wiper
            half = ("3", "2") if name == "Rpres" else ("1", "2")
            hit = [r for r, c in comps.items() if c["lib"].startswith("ALPS") and pair_nets(r, *half) == {a, b}]
            (report["spice_bad"].append(f"{name} {a}-{b} : rhéostat introuvable ou monté à l'envers") if not hit else None)
            report["spice_ok"] += bool(hit)
            continue
        kinds = {"R": ("R",), "C": ("C",), "L": ("L",)}[typ]
        hit = []
        for ref, c in comps.items():
            if re.match(r"^[RCL]\d", ref) and ref[0] in kinds and c["lib"] in ("R", "C", "CP", "L") and two_term(ref, a, b):
                hit.append(ref)
        if not hit:
            report["spice_bad"].append(f"{name} {a}-{b} {v} : aucun composant entre ces nœuds")
            continue
        sv = val(v)
        best = min(hit, key=lambda r: abs(val(comps[r]["value"]) - sv) / sv)
        kv = val(comps[best]["value"])
        used.add(best)
        err = (kv - sv) / sv
        if abs(err) <= 0.01:
            report["spice_ok"] += 1
        elif abs(err) <= (0.25 if typ == "C" and comps[best]["lib"] == "CP" else 0.08):
            report["spice_tol"].append(f"{name} {v} → {best} {comps[best]['value']} ({err * 100:+.0f} %)")
            report["spice_ok"] += 1
        else:
            report["spice_bad"].append(f"{name} {v} → {best} {comps[best]['value']} ({err * 100:+.0f} %)")
    # ---- 3. input box against the pedal models and the ladders ------------------------------------
    import hm2
    import steps
    import ts
    report.update(box_ok=0, box_tol=[], box_bad=[], ladders_ok=0)

    def pedal(net, nmap, label):
        for p in spice_elements(net):
            name = p[0]
            if PEDAL_SKIP.match(name) or name in ("Rin", "Bgm", "R1", "C1", "Bhi", "Blo", "Eo", "Ro"):
                continue
            k = lambda n: nmap.get(n, "?" + n)
            if name[0] == "X":
                want = [k(n) for n in p[1:4]]
                hit = [r for r, c in comps.items() if c["lib"] == "NJM4558" and any(
                    [c["pins"].get(x) for x in tri] == want for tri in (("3", "2", "1"), ("5", "6", "7")))]
            elif name[0] == "Q":
                want = [k(n) for n in p[1:4]]
                lib = "Q_NPN" if "2SC" in p[4] else "Q_PNP"
                hit = [r for r, c in comps.items() if c["lib"] == lib and [c["pins"].get(x) for x in "123"] == want]
            elif name[0] == "D":
                want = [k(p[1]), k(p[2])]
                hit = [r for r, c in comps.items() if c["lib"] == "D" and [c["pins"].get("1"), c["pins"].get("2")] == want]
            else:
                a, b = k(p[1]), k(p[2])
                hit = [r for r, c in comps.items() if re.match(r"^[RC]5\d\d$", r) and r[0] == name[0] and two_term(r, a, b)]
                if hit:
                    sv = val(p[3])
                    best = min(hit, key=lambda r: abs(val(comps[r]["value"]) - sv) / sv)
                    err = (val(comps[best]["value"]) - sv) / sv
                    used.add(best)
                    if abs(err) > 0.08:
                        report["box_bad"].append(f"{label} {name} {p[3]} → {best} {comps[best]['value']} ({err * 100:+.0f} %)")
                        continue
                    if abs(err) > 0.01:
                        report["box_tol"].append(f"{label} {name} {p[3]} → {best} {comps[best]['value']} ({err * 100:+.0f} %)")
            if hit:
                report["box_ok"] += 1
                used.update(hit[:1])
            else:
                report["box_bad"].append(f"{label} {' '.join(p[:4])} : introuvable sur la feuille Boîtier d'entrée")

    pedal(ts.netlist(version="ts808", r8=steps.R8), TS_MAP, "TS")
    pedal(hm2.netlist(rgyr=270.0, r49=steps.R49, kb=330.0 / 270.0), HM_MAP, "HM-2")
    table = json.load(open(os.path.join(HERE, "..", "spice", "steps.json")))
    for key, (first, last, wiper) in LADDERS.items():
        inc = table[key]["inc"]
        mux = next((r for r, c in comps.items() if c["lib"] in ("ADG406", "ADG408")
                    and c["pins"].get("28" if c["lib"] == "ADG406" else "8") == wiper
                    and first in c["pins"].values() and (last is None or last in c["pins"].values())), None)
        if mux is None:
            report["box_bad"].append(f"échelle {key} : multiplexeur introuvable entre {first} et {wiper}")
            continue
        spins = ([str(19 + i) if i < 8 else str(11 - (i - 8)) for i in range(16)] if comps[mux]["lib"] == "ADG406"
                 else ["4", "5", "6", "7", "12", "11", "10", "9"])
        taps = [comps[mux]["pins"][x] for x in spins][:len(inc) + 1]
        ok = taps[0] == first and (last is None or taps[-1] == last) and len(set(taps)) == len(taps)
        for i, v in enumerate(inc):
            r = [x for x, c in comps.items() if re.match(r"^R9\d\d$", x) and two_term(x, taps[i], taps[i + 1])]
            if len(r) != 1 or abs(val(comps[r[0]]["value"]) - v) / v > 0.005:
                ok = False
                report["box_bad"].append(f"échelle {key}, pas {i} : {v:g} Ω attendu entre {taps[i]} et {taps[i + 1]}, "
                                         f"trouvé {[comps[x]['value'] for x in r]}")
            else:
                used.add(r[0])
        report["ladders_ok"] += ok
    # schematic parts with no counterpart in the model (input box, control, bias, heaters, ...)
    matched_refs = set()
    for r in used:
        matched_refs.add(r.split("(")[0])
    report["kicad_extra_count"] = len([r for r in comps if r not in matched_refs])
    return report


if __name__ == "__main__":
    rep = main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "slo-pilote"))
    print(f"{rep['n_parts']} composants, {rep['n_nets']} réseaux, {len(rep['global_nets'])} étiquettes globales")
    print("Structure :", "aucun problème" if not rep["structure"] else "")
    for s in rep["structure"]:
        print("  -", s)
    print(f"SPICE : {rep['spice_ok']} éléments retrouvés, {len(rep['spice_bad'])} en défaut, "
          f"{len(rep['known'])} écarts voulus, {len(rep['model_only'])} propres au modèle")
    for s in rep["spice_tol"]:
        print("  ~", s)
    for s in rep["known"]:
        print("  =", s)
    for s in rep["spice_bad"]:
        print("  ✗", s)
    print(f"Boîtier d'entrée : {rep['box_ok']} éléments des modèles TS808 et HM-2 retrouvés, {len(rep['box_bad'])} en défaut ; "
          f"{rep['ladders_ok']} échelles sur 6 conformes à spice/steps.json")
    for s in rep["box_tol"]:
        print("  ~", s)
    for s in rep["box_bad"]:
        print("  ✗", s)
    json.dump(rep, open(os.path.join(HERE, "check_result.json"), "w"), indent=1, ensure_ascii=False)
