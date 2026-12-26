"""Order list for the head, deliverable to Switzerland: every part of the schematic plus the parts that are not
drawn (tubes sockets, chassis, hardware...), with a supplier that ships to Switzerland, a manufacturer reference
when there is a reliable one, and a link.

python3 build_commande.py   ->  commande_suisse.xlsx (summary, full list, one sheet per supplier, baffle, robot)
                                mouser_import.csv     (manufacturer references and quantities for Mouser's BOM tool)

Quantities come from kicad/nomenclature_kicad.csv (exact count on the schematic). "À commander" adds a small
margin on cheap passives (10 %, at least one). Links are product pages where one is known, otherwise a search
on the supplier's site for the reference or the value; manufacturer references marked "proposée" were chosen
by naming rule and are to be confirmed in the cart (the Mouser BOM tool flags any that does not exist).
"""
import csv
import math
import os
from collections import OrderedDict
from urllib.parse import quote, quote_plus

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
KICAD_CSV = os.path.join(HERE, "..", "kicad", "nomenclature_kicad.csv")

MOUSER = "Mouser (mouser.ch)"
TT = "Tube-Town (DE)"
TAD = "Tube Amp Doctor (DE)"
POLOLU = "Pololu (US)"
ED = "Electric Druid (UK)"
CONRAD = "Conrad (conrad.ch)"
AUDIO = "Audiophonics (FR)"
DIGIKEY = "DigiKey (digikey.ch)"
DIGITEC = "Digitec (digitec.ch)"
WAVE = "Waveshare (waveshare.com)"
XOMETRY = "Xometry (xometry.eu) ou atelier local"
LOCAL = "Atelier ou magasin local"
THOMANN = "Thomann (thomannmusic.ch)"
ALI = "AliExpress"

SUPPLIERS = [  # name, what, Swiss delivery, site
    (MOUSER, "Composants électroniques courants : résistances, condensateurs, semi-conducteurs, connecteurs, fusibles, "
             "relais, module secteur", "Prix en CHF, droits et frais de douane compris (DDP) sur les envois standard, "
             "port offert dès 70 CHF ; 2 à 4 jours", "https://www.mouser.ch/"),
    (TT, "Transformateurs, self, lampes, supports, condensateurs HT, jacks, plaques à turrets, quincaillerie d'ampli",
     "Livre en Suisse (port calculé au panier, TVA allemande déduite) ; TVA suisse et frais de dédouanement à l'arrivée",
     "https://www.tubetown.net/ttstore/en/"),
    (TAD, "Électrolytiques 550 V", "« We ship worldwide » ; TVA suisse à l'arrivée", "https://www.tubeampdoctor.com/en/"),
    (POLOLU, "Motoron M2T256, régulateur D36V28F5", "Expédition mondiale (DHL, USPS) ; TVA suisse à l'arrivée",
     "https://www.pololu.com/"),
    (ED, "Optocoupleurs Xvive VTL5C1, VCA AS2164", "Boutique britannique, expédition internationale ; TVA suisse à "
         "l'arrivée (prix affichés hors TVA)", "https://electricdruid.net/"),
    (CONRAD, "Pot motorisé ALPS RK16812MG 10 k log", "Suisse, port offert dès 200 CHF", "https://www.conrad.ch/"),
    (AUDIO, "Pot motorisé ALPS RK16812MG 100 k log (derniers exemplaires)", "Livre à l'international (Colissimo, UPS, "
            "DPD) ; vérifier la Suisse au panier", "https://www.audiophonics.fr/en/"),
    (DIGIKEY, "Pot motorisé ALPS RK16812MG 100 k lin (stock restant)", "Prix en CHF, envoi depuis les États-Unis ; "
              "conditions au panier", "https://www.digikey.ch/"),
    (DIGITEC, "Raspberry Pi 4, carte microSD, module abaisseur LM2596", "Suisse", "https://www.digitec.ch/"),
    (WAVE, "HAT CAN RS485, écran 2,4\" ST7789", "Expédition mondiale ; aussi chez BerryBase (DE)",
     "https://www.waveshare.com/"),
    (XOMETRY, "Châssis, capot, fond et grilles d'après les DXF (découpe laser et pliage)", "Livre en Suisse ; devis en "
              "ligne à partir des fichiers mech/out/dxf/", "https://www.xometry.eu/"),
    (LOCAL, "Thermolaquage, bois du baffle", "—", ""),
    (THOMANN, "HP du baffle", "Boutique suisse de Thomann", "https://www.thomannmusic.ch/"),
    (ALI, "Pièces mécaniques et servos du robot de micro", "Livre en Suisse, TVA perçue à la commande",
     "https://www.aliexpress.com/"),
]


def mouser(q):
    return f"https://www.mouser.ch/c/?q={quote(q)}"


def tt(q):
    return f"https://www.tubetown.net/ttstore/en/advanced_search_result.php?keywords={quote_plus(q)}"


def digitec(q):
    return f"https://www.digitec.ch/en/search?q={quote(q)}"


def ali(q):
    return "https://www.aliexpress.com/w/wholesale-" + quote(q.replace(" ", "-")) + ".html"


# ---- naming rules -------------------------------------------------------------------------------------------------
def yageo(v):
    """'1.27k' -> '1K27', '51.1' -> '51R1', '1.5M' -> '1M5', '10' -> '10R' (Yageo MFR codes)."""
    s = v.strip()
    mult = s[-1] if s[-1] in "kM" else "R"
    num = s[:-1] if mult != "R" else s
    letter = {"k": "K", "M": "M", "R": "R"}[mult]
    if "." in num:
        a, b = num.split(".")
        return f"{a}{letter}{b}"
    return f"{num}{letter}"


def spare(q):
    return q + max(1, math.ceil(0.1 * q))


# ---- schematic parts ----------------------------------------------------------------------------------------------
def read_kicad():
    rows = list(csv.DictReader(open(KICAD_CSV, encoding="utf-8"), delimiter=";"))
    merged = OrderedDict()
    for r in rows:
        key = (r["Catégorie"], r["Valeur"])
        m = merged.setdefault(key, {"cat": r["Catégorie"], "value": r["Valeur"], "qty": 0, "refs": [], "sets": []})
        m["qty"] += int(r["Quantité"])
        m["refs"] += r["Repères"].split()
        if r["Ensemble"] not in m["sets"]:
            m["sets"].append(r["Ensemble"])
    return list(merged.values())


CER = {"100n": ("C320C104K5R5TA", "céramique X7R 50 V, pas 5,08 mm (découplage)"),
       "10n": ("C320C103K5R5TA", "céramique X7R 50 V"),
       "100p": ("C315C101J1G5TA", "céramique C0G 100 V"), "51p": ("C315C510J1G5TA", "céramique C0G 100 V"),
       "180p": ("C315C181J1G5TA", "céramique C0G 100 V"),
       "390p": ("C315C391J1G5TA", "céramique C0G 100 V"), "470p": ("C315C471J1G5TA", "céramique C0G 100 V"),
       "560p": ("C315C561J1G5TA", "céramique C0G 100 V"), "1n": ("C315C102J1G5TA", "céramique C0G 100 V")}
FILM_LV = {"100n film": "ECQ-E1104KF", "1µ film": "ECQ-E1105KF", "2.2µ film": "ECQ-E1225KF", "220n": "ECQ-E1224KF",
           "220n film": "ECQ-E1224KF", "330n": "ECQ-E1334KF", "4.7n film": "ECQ-E1472KF", "47n": "ECQ-E1473KF",
           "47n film": "ECQ-E1473KF", "6.8n film": "ECQ-E1682KF", "68n film": "ECQ-E1683KF",
           "0.12µ 63 V": "ECQ-E1124KF", "0.1µ 63 V": "ECQ-E1104KF", "0.47µ 63 V": "ECQ-E1474KF",
           "0.68µ 63 V": "ECQ-E1684KF", "1µ 63 V": "ECQ-E1105KF"}
FILM_HV = {"0.1µ 630 V": "ECQ-E6104KF", "0.47µ 400 V": "ECQ-E4474KF", "0.47µ 630 V": "ECQ-E6474KF",
           "220n 630 V": "ECQ-E6224KF", "22n 630 V": "ECQ-E6223KF", "47n 630 V": "ECQ-E6473KF"}
MICA = {"47p": "CD15ED470JO3F", "120p": "CD15FD121JO3F", "1n": "CD15FD102JO3F"}
ELEC_LV = {"1000µ 35 V": "EEU-FR1V102", "10µ 10 V": "EEU-FR1H100", "10µ 16 V": "EEU-FR1H100", "10µ 25 V": "EEU-FR1H100",
           "1µ 50 V": "UVR1H010MDD", "2.2µ 35 V": "UVR1H2R2MDD", "220µ 10 V": "EEU-FR1A221", "22µ 25 V": "EEU-FR1H220",
           "470µ 10 V": "EEU-FR1A471", "470µ 35 V": "EEU-FR1V471", "47µ 16 V": "EEU-FR1H470", "220µ 25 V": "EEU-FR1E221"}
# gyrator capacitors of the HM-2 (electrolytics on the Boss board): they see no DC and set the Color Mix
# frequencies, so film parts are a better choice where the value exists
GYR_FILM = {"0.1µ 35 V": "ECQ-E1104KF", "0.15µ 35 V": "ECQ-E1154KF"}
IC = {"6N138": "6N138-000E", "74HC595N": "SN74HC595N", "78L09": "L78L09ACZ", "LM7815": "L7815CV", "LM7915": "L7915CV",
      "ADG406BNZ": "ADG406BNZ", "ADG408BNZ": "ADG408BNZ", "DS18B20": "DS18B20+", "LM393": "LM393P",
      "MCP23017-E/SP": "MCP23017-E/SP", "MCP3208-CI/P": "MCP3208-CI/P", "MCP4822-E/P": "MCP4822-E/P",
      "MCP6004-I/P": "MCP6004-I/P", "NJM4558D": "NJM4558D", "OPA2134": "OPA2134PA", "TL074": "TL074CN",
      "ULN2803A": "ULN2803AN", "BC550C": "BC550CBU", "BC560C": "BC560CBU", "1N4148": "1N4148-TAP", "1N914": "1N914",
      "1N4007": "1N4007-E3/54", "UF4007": "UF4007-E3/54", "BAT85": "BAT85-TR", "G6K-2 5 V": "G6K-2P-Y DC5",
      "100k ×8": "4609X-101-104LF", "25k trim": "3296W-1-253LF", "IRM-60-24ST": "IRM-60-24ST",
      "EC11": "PEC11R-4215F-S0024", "T1 A": "0218001.MXP", "T3,15 A": "02183.15MXP", "PTC 2,5 A": "RXEF250"}
TT_LINK = {
    "TT-SLO100 PT": "https://www.tubetown.net/ttstore/en/tt-slo100-soldano-style-powertransformer.html",
    "TT-SLO100 OT": "https://tubetown.net/ttstore/en/tt-slo100-soldano-slo-100-watt-output-transformer.html",
    "TT-CK10": "https://tubetown.net/ttstore/en/tt-ck10-choke-10-h.html",
    "220µ 350 V": "https://www.tubetown.net/ttstore/en/f-t-220-f-350-volt-axial.html",
    "47µ 100 V": "https://www.tubetown.net/ttstore/en/elektrolyt-47-f-100-v.html",
}
POTS = {  # value -> supplier, reference, link, note
    "10k log (Mid)": (CONRAD, "ALPS RK16812MG 10KDX2 (Conrad 442056)",
                      "https://www.conrad.ch/de/p/alps-rk16812mg-10kdx2-motor-potentiometer-staubdicht-stereo-0-05-w-10-k-1-st-442056.html",
                      "16,60 CHF, 42 en stock relevés ; avec 3,3 k en parallèle (voir schéma)"),
    "10k log (Blend)": (CONRAD, "ALPS RK16812MG 10KDX2 (Conrad 442056)",
                        "https://www.conrad.ch/de/p/alps-rk16812mg-10kdx2-motor-potentiometer-staubdicht-stereo-0-05-w-10-k-1-st-442056.html",
                        "Le Blend ne porte pas d'audio, seule sa piste capteur sert : le logiciel l'étalonne "
                        "(le 10 k lin RK16812MG09T est épuisé)"),
    "100k log": (AUDIO, "ALPS RK16812MG 100KDX2 (D-log)",
                 "https://www.audiophonics.fr/en/potentiometres-potentiometre-alps/alps-rk16812mg-2-way-motorized-potentiometer-d-log-100k-p-5028.html",
                 "Produit arrêté, « derniers exemplaires » ; autre source : Mouser 688-RK16812MG0A104 (100 k, fin de vie, loi "
                 "à confirmer)"),
    "100k lin": (DIGIKEY, "ALPS RK16812MG099",
                 "https://www.digikey.ch/en/products/detail/alps-alpine/RK16812MG099/21721526",
                 "Obsolète, stock restant (10 pièces relevées pour 5 nécessaires) ; aussi sur mouser.ch. Treble et presence : "
                 "avec 24,9 k en parallèle (R318, R319) à la place du 20 k lin qui n'existe plus"),
}


def map_part(p):
    cat, v = p["cat"], p["value"]
    out = dict(supplier=MOUSER, mpn="", link="", note="", exact=True, order=p["qty"])
    if cat.startswith("Résistance 1/4 W"):
        val, note = (v, "")
        if v == "500":
            val, note = "499", "499 Ω (500 Ω n'existe pas en E96)"
        out.update(mpn=f"MFR-25FBF52-{yageo(val)}", note=("couche métal 1 % 0,25 W, axiale. " + note).strip(),
                   order=spare(p["qty"]))
        if v == "10.5k":   # R853 : chez Mouser, c'est la version en bande qui est tenue en stock pour cette valeur
            out.update(mpn="MFR-25FRF52-10K5", note="couche métal 1 % 0,25 W, axiale, en bande coupée (603-MFR-25FRF5210K5)")
    elif cat.startswith("Résistance couche métal 1/2 W"):
        val = "1" if v.startswith("1 1 %") else v
        out.update(mpn=f"MFR-50FBF52-{yageo(val)}", note="couche métal 1 % 0,5 W (350 V), axiale", order=spare(p["qty"]))
    elif cat.startswith("Résistance 1 à 3 W"):
        r, w = v.split()[0], v.split()[1]
        series = {"1": "PR01", "2": "PR02", "3": "PR03"}[w]
        out.update(mpn="", link=mouser(f"{series} {r.upper()}"), exact=False, order=spare(p["qty"]),
                   note=f"Vishay {series} ({w} W, couche métal) ; 330 k : PR03 obligatoirement (750 V)"
                   if r == "330k" else f"Vishay {series} ({w} W, couche métal), choisir 5 % ou 1 %")
    elif cat == "Ajustable":
        out.update(mpn=IC[v], note="multitour Bourns 3296W (polarisation)", order=spare(p["qty"]))
    elif cat.startswith("Condensateur céramique / film"):
        if v in CER:
            out.update(mpn=CER[v][0], note=CER[v][1] + " (référence proposée)", order=spare(p["qty"]))
        else:
            out.update(mpn=FILM_LV[v], note="polyester 100 V, pas 5 mm (référence proposée)", order=spare(p["qty"]))
    elif cat.startswith("Condensateur film 63 V"):
        out.update(mpn=FILM_LV[v], note="polyester 100 V (référence proposée)", order=spare(p["qty"]))
    elif cat.startswith("Condensateur film HT"):
        if v in FILM_HV:
            out.update(mpn=FILM_HV[v], note="polyester radial (référence proposée) ; Tube-Town a des axiales pour turrets",
                       order=spare(p["qty"]))
        elif v == "10µ 630 V film":
            out.update(mpn="", link=mouser("10uF 630VDC film"), exact=False,
                       note="Aucun électrolytique 10 µF ≥ 550 V trouvé : film polypropylène 10 µF 630 V radial (MKP), ou "
                            "TAD 20 µF 550 V (V-20550AL) si l'on accepte de doubler la capacité de ces cellules")
        else:
            cap = v.split()[0]
            alt = " ; à défaut 22 nF" if cap == "20n" else ""
            out.update(supplier=TT, mpn="", link=tt(cap.replace("n", " nF") + " 630V"), exact=False,
                       order=spare(p["qty"]), note=f"film axial 630 V{alt}")
    elif cat.startswith("Condensateur mica"):
        if v in MICA:
            out.update(mpn=MICA[v], note="mica argenté 500 V (référence proposée)", order=spare(p["qty"]))
        else:
            out.update(supplier=TT, link=tt(v.replace("n", " nF") + " 1kV"), exact=False, order=spare(p["qty"]),
                       note="céramique disque 1 kV (ou mica 500 V)")
    elif cat.startswith("Électrolytique (tête)"):
        if v == "47µ 550 V":
            out.update(supplier=TAD, mpn="MECAP47-550", link="https://www.tubeampdoctor.com/en/electrolytic-capacitor-for-marshall-47uf-at-550v-pcb-mount",
                       note="TAD Blue Cap 47 µF 550 V (pointe 600 V), radial à picots, 12,60 €")
        elif v in TT_LINK:
            out.update(supplier=TT, link=TT_LINK[v], note="F&T axial" if "350" in v else "")
        elif v in ELEC_LV:
            out.update(mpn=ELEC_LV[v], note="électrolytique 105 °C (référence proposée)")
        else:
            out.update(supplier=TT, link=tt(v.replace("µ", " µF").replace(" V", "V")), exact=False,
                       note="électrolytique haute tension")
    elif cat.startswith("Électrolytique basse tension"):
        if v in GYR_FILM:
            out.update(mpn=GYR_FILM[v], order=spare(p["qty"]),
                       note="gyrateur du Color Mix : film polyester 100 V, non polarisé, à la place de l'électrolytique "
                            "d'origine (référence proposée)")
        elif v in ELEC_LV:
            out.update(mpn=ELEC_LV[v], note="électrolytique 105 °C, tension égale ou supérieure (référence proposée)",
                       order=spare(p["qty"]))
        else:
            out.update(mpn="", link=mouser(v.replace("µ", "uF").replace(" V", "V").replace(" ", " ") + " electrolytic radial"),
                       exact=False, order=spare(p["qty"]), note="électrolytique radial (ou film polyester, non polarisé)")
    elif cat.startswith("Diode"):
        if v == "1N34A":
            out.update(mpn="", link=mouser("1N34A"), exact=False, order=p["qty"] + 2,
                       note="germanium ; si Mouser n'en a pas : Tayda https://www.taydaelectronics.com/1n34a-1n34-germanium-diode-do-7.html")
        else:
            out.update(mpn=IC[v], order=spare(p["qty"]))
    elif cat in ("Q_NPN", "Q_PNP"):
        out.update(mpn=IC[v], order=p["qty"] + 1, note="remplace 2SC2240 / 2SA970")
    elif cat.startswith("Relais"):
        out.update(mpn=IC[v], note="Omron G6K-2P-Y, bobine 5 V, traversant")
    elif cat == "RN_SIP9":
        out.update(mpn=IC[v], note="réseau 8 × 100 k à point commun, SIP-9")
    elif cat == "AS2164":
        out.update(supplier=ED, mpn="Alfa AS2164", link="https://electricdruid.net/product/as2164-quad-vca/",
                   note="aussi chez Thonk (https://www.thonk.co.uk/shop/as2164/)")
    elif cat == "LDR VTL5C1":
        out.update(supplier=ED, mpn="Xvive VTL5C1", link="https://electricdruid.net/product/xvive-vtl5c1/",
                   order=p["qty"] + 2, note="4,95 £ hors TVA ; 2 de réserve")
    elif cat.startswith("Pot motorisé"):
        key = v if v in POTS else " ".join(v.split()[:2])
        sup, ref, link, note = POTS[key]
        out.update(supplier=sup, mpn=ref, link=link, note=note, exact=sup != "À trouver")
    elif cat.startswith("Lampe"):
        name = {"ECC83": "JJ ECC83S", "ECC82": "JJ ECC82", "6L6GC": "6L6GC quartet appairé"}[v]
        out.update(supplier=TT, mpn=name, link=tt(name.replace(" appairé", " matched")), exact=False,
                   note="6L6GC : un quartet appairé (aussi Engl chez Thomann)" if v == "6L6GC" else "")
    elif cat == "PT_SLO":
        out.update(supplier=TT, mpn="TT-Slo100 (tt-pwSLO100)", link=TT_LINK["TT-SLO100 PT"], note="139 €")
    elif cat == "OT_SLO":
        out.update(supplier=TT, mpn="TT-Slo100 (tt-otSLO100)", link=TT_LINK["TT-SLO100 OT"], note="119 €")
    elif cat == "L":
        out.update(supplier=TT, mpn="TT-CK10", link=TT_LINK["TT-CK10"], note="36,20 €")
    elif cat == "T_LV":
        out.update(link=mouser("toroidal transformer 10VA 2x15V"), exact=False, note="torique 2 × 15 V, 10 VA, primaire 230 V")
    elif cat in IC or v in IC:
        out.update(mpn=IC.get(v, IC.get(cat)))
        if out["mpn"] in ("0218001.MXP", "02183.15MXP"):
            out.update(order=p["qty"] + 3, note="fusible 5 × 20 mm temporisé ; prévoir des rechanges")
        if v == "EC11":
            out["note"] = "Bourns PEC11R, 24 crans, poussoir ; même brochage que l'ALPS EC11"
    elif cat in ("OPA2134", "NJM4558", "TL074", "LM393", "MCP23017", "MCP3208", "MCP4822", "MCP6004", "ULN2803A",
                 "74HC595", "78L09", "78XX", "79XX", "ADG406", "ADG408", "6N138", "DS18B20"):
        out.update(mpn=IC[v])
    elif cat == "BUCK_MOD":
        if "Pololu" in v:
            out.update(supplier=POLOLU, mpn="Pololu D36V28F5 (#3782)", link="https://www.pololu.com/product/3782")
        else:
            out.update(supplier=DIGITEC, mpn="Purecrea 5V 3A LM2596 Step-Down",
                       link="https://www.digitec.ch/en/s1/product/purecrea-5v-3a-lm2596-dc-dc-step-down-with-usb-development-boards-kits-32985403",
                       exact=False, note="module LM2596 fixe 5 V 3 A ; ou un second Pololu D36V28F5")
    elif cat == "MOTORON_M2T":
        out.update(supplier=POLOLU, mpn="Pololu Motoron M2T256, picots soudés (#5064)",
                   link="https://www.pololu.com/product/5064", note="22,95 $ pièce par 5")
    elif cat == "RPI4_40P":
        out.update(supplier=DIGITEC, mpn="Raspberry Pi 4 Model B 2 Go",
                   link="https://www.digitec.ch/en/s1/product/raspberry-pi-4-2g-model-b-armv8-development-boards-kits-11267870")
    elif cat == "CAN_HAT":
        out.update(supplier=WAVE, mpn="Waveshare RS485 CAN HAT (14882)", link="https://www.waveshare.com/rs485-can-hat.htm",
                   note="aussi chez BerryBase : https://www.berrybase.de/en/rs485-can-hat-for-raspberry-pi")
    elif cat == "TFT_ST7789":
        out.update(supplier=WAVE, mpn="Waveshare 2.4inch LCD Module (18366)", link="https://www.waveshare.com/2.4inch-lcd-module.htm",
                   note="ST7789, 240 × 320, SPI")
    elif cat == "SMPS_MOD":
        out.update(mpn="IRM-60-24ST")
    elif cat == "IEC":
        out.update(link=mouser("IEC C14 inlet fuseholder"), exact=False, note="embase C14 à porte-fusible 5 × 20 intégré")
    elif cat == "FUSE":
        out.update(mpn=IC[v], order=p["qty"] + (3 if v != "PTC 2,5 A" else 0),
                   note="fusible 5 × 20 mm temporisé, plus des rechanges" if v != "PTC 2,5 A" else "fusible réarmable")
    elif cat.startswith("JACK"):
        links = {"JACK_TSN": (MOUSER, "NMJ4HC-S", "", "Neutrik, contact de coupure (TN)"),
                 "JACK_TS": (TT, "Cliff S2 (1160)", "https://tubetown.net/ttstore/en/components-10662/jacks-plugs/jacks-6-3", "jack mono châssis"),
                 "JACK_TRS": (TT, "Cliff 1220", "https://tubetown.net/ttstore/en/components-10662/jacks-plugs/jacks-6-3", "jack stéréo châssis")}
        sup, ref, link, note = links[cat]
        out.update(supplier=sup, mpn=ref, link=link or mouser(ref), note=note, exact=sup == MOUSER)
    elif cat == "DIN5":
        out.update(link=mouser("DIN 5 pin female panel mount 180"), exact=False, note="embase DIN 5 broches 180°, châssis")
    elif cat == "M12_5":
        out.update(link=mouser("M12 A-coded 5 pin female panel mount"), exact=False, note="embase M12 code A, 5 points, femelle")
    elif cat == "HDR_2x13":
        out.update(link=mouser("box header 26 pin 2.54mm"), exact=False, note="embase IDC 2 × 13 détrompée")
    elif cat.startswith("SW_"):
        q = {"SW_DPST": "toggle switch DPST", "SW_SPST": "toggle switch SPST", "SW_1P3T": "impedance selector"}[cat]
        out.update(supplier=TT, link=tt(q), exact=False,
                   note={"SW_DPST": "interrupteur bipolaire 250 V AC", "SW_SPST": "interrupteur 250 V AC (standby, HT continue)",
                         "SW_1P3T": "sélecteur d'impédance 1 circuit, 3 positions, 2 A"}[cat])
    elif cat == "BOLT":
        out.update(supplier=TT, link=tt("solder lug"), exact=False, note="cosse à souder + vis M4, rondelle éventail")
    else:
        out.update(supplier="?", note="non classé")
    if out["supplier"] == MOUSER and out["mpn"] and not out["link"]:
        out["link"] = mouser(out["mpn"])
    return out


# ---- parts that are not on the schematic ---------------------------------------------------------------------------
def sockets(parts):
    count = {"DIP-8": 0, "DIP-14": 0, "DIP-16": 0, "DIP-18": 0, "DIP-28 étroit (7,62 mm)": 0, "DIP-28 large (15,24 mm)": 0}
    pins = {"6N138": "DIP-8", "MCP4822": "DIP-8", "NJM4558": "DIP-8", "OPA2134": "DIP-8", "LM393": "DIP-8",
            "TL074": "DIP-14", "MCP6004": "DIP-14", "74HC595": "DIP-16", "ADG408": "DIP-16", "AS2164": "DIP-16",
            "MCP3208": "DIP-16", "ULN2803A": "DIP-18", "MCP23017": "DIP-28 étroit (7,62 mm)",
            "ADG406": "DIP-28 large (15,24 mm)"}
    for p in parts:
        if p["cat"] in pins:
            count[pins[p["cat"]]] += p["qty"]
    out = []
    for k, q in count.items():
        n = k.split()[0].split("-")[1]
        out.append(dict(section="Supports de CI", refs="", des=f"Support tulipe {k}", value="", qty=q, order=q,
                        supplier=MOUSER, mpn="", link=mouser(f"DIP socket {n} pin machined" + (" 0.6" if "large" in k else "")),
                        note="ADG406 : boîtier large, à vérifier sur la fiche" if "large" in k else "", exact=False))
    return out


EXTRA = [  # section, designation, qty, supplier, reference, link, note
    ("Lampes et supports", "Support noval châssis", 6, TT, "Belton VT9-ST-C",
     "https://tubetown.net/ttstore/en/socket-noval-belton-vt9-st-c-chassis.html", ""),
    ("Lampes et supports", "Support octal châssis", 4, TT, "Belton VT8",
     "https://tubetown.net/ttstore/en/socket-octal-belton-chassis-vt8.html", ""),
    ("Lampes et supports", "Maintien de lampe de puissance", 4, TT, "", tt("tube retainer"), "ressort ou étrier pour 6L6GC"),
    ("Montage", "Plaque à turrets 300 × 60, 2 × 30 turrets", 2, TT, "TT EZ-Board tbez-005",
     "https://tubetown.net/ttstore/en/components-10662/parts-for-amps/turret", ""),
    ("Montage", "Plaque à turrets 140 × 47, 2 × 15 turrets", 1, TT, "TT EZ-Board tbez-032-sw",
     "https://tubetown.net/ttstore/en/components-10662/parts-for-amps/turret", ""),
    ("Montage", "Plaques à pastilles : carte d'interface, trois cartes du compartiment d'entrée (TS et HM-2, échelles, VCA et "
     "détection du gate), carte de la VCA du gate", 5, DIGITEC, "",
     digitec("Lochrasterplatine 160x100"), "160 × 100 mm, pastilles isolées ; celles de l'entrée recoupées à 160 × 90, la "
     "cinquième recoupée pour la VCA du gate"),
    ("Montage", "Nappe 26 fils et 2 connecteurs IDC femelles 26 points", 1, MOUSER, "", mouser("IDC socket 26 pin ribbon"),
     "entre la carte d'interface et le boîtier d'entrée"),
    ("Montage", "Embase 2 × 20 à longues broches (stacking header) : le HAT CAN s'enfiche dessus, les broches dépassent", 1,
     MOUSER, "", mouser("stacking header 2x20 extra tall Raspberry Pi"), "par exemple Adafruit 2223 ; sans elle, le HAT masque le port GPIO"),
    ("Montage", "Nappe 40 fils, 2 connecteurs IDC femelles 2 × 20 et embase 2 × 20 pour la carte d'interface", 1, MOUSER, "",
     mouser("IDC socket 40 pin ribbon"), "du port GPIO du Pi (au-dessus du HAT) à la carte d'interface"),
    ("Montage", "Barrettes sécables mâles et femelles 2,54 mm, borniers à vis 2 et 3 points", 1, MOUSER, "",
     mouser("pin header 2.54mm 40 position breakaway"), "lot : départs des pots (moteur et piste capteur), Motoron, alimentations"),
    ("Montage", "Plateau de pilotage, cloison en L et couvercle du compartiment d'entrée : acier 1 mm plié", 1, XOMETRY, "",
     "https://www.xometry.eu/", "pas encore de fichier de découpe : à dessiner cartes en main, d'après la feuille F6 des plans "
     "(mech/geometry.py)"),
    ("Montage", "Carte microSD d'endurance 16 à 32 Go", 1, DIGITEC, "", digitec("SanDisk High Endurance microSD"), ""),
    ("Montage", "Porte-fusibles châssis 5 × 20 (HT et module secteur)", 2, MOUSER, "0031.8201", mouser("0031.8201"),
     "Schurter FEU (référence proposée)"),
    ("Façade et connectique", "Traversée Ethernet format D", 1, MOUSER, "NE8FDP", mouser("NE8FDP"), "Neutrik"),
    ("Façade et connectique", "Traversée USB format D", 1, MOUSER, "NAUSB-W", mouser("NAUSB-W"), "Neutrik"),
    ("Façade et connectique", "Cordons courts du Pi aux traversées : RJ45 0,25 m et USB-A mâle-mâle 0,3 m", 1, DIGITEC, "",
     digitec("Patchkabel 0.25m"), "un de chaque"),
    ("Façade et connectique", "Boutons aluminium, axe 6 mm méplat (10 pots et encodeur)", 11, TT, "", tt("knob"), ""),
    ("Mécanique", "Châssis acier 1,5 mm, découpe et 6 plis", 1, XOMETRY, "chassis_developpe.dxf", "https://www.xometry.eu/",
     "fichiers dans mech/out/dxf/"),
    ("Mécanique", "Capot aluminium 2 mm en U et fond", 1, XOMETRY, "capot_developpe.dxf, fond.dxf", "https://www.xometry.eu/", ""),
    ("Mécanique", "Tôle perforée noire, 2 panneaux", 1, XOMETRY, "grille_x2.dxf", "https://www.xometry.eu/", ""),
    ("Mécanique", "Thermolaquage noir (châssis et capot)", 1, LOCAL, "", "", "atelier de thermolaquage proche"),
    ("Mécanique", "Entretoises, vis, écrous à sertir, rivets", 1, TT, "", tt("standoff"), "lot"),
    ("Mécanique", "Poignée, pieds, équerres", 1, TT, "", tt("handle"), ""),
    ("Câblage", "Fil de câblage isolé (plusieurs couleurs), câble blindé, gaine thermo, soudure", 1, TT, "",
     tt("hook-up wire"), "lot"),
]
CAB = [
    ("Baffle 4×12", "HP 12\" Eminence Karnivore, 60 W, 16 Ω", 4, THOMANN, "The Karnivore-16",
     "https://www.thomannmusic.ch/eminence_the_karnivore_16.htm", "198 € pièce relevés sur thomann.fr ; variante 2 Karnivore + 2 Vintage 30"),
    ("Baffle 4×12", "Multiplis bouleau 18 mm", 1, LOCAL, "", "", "découpe en magasin de bricolage"),
    ("Baffle 4×12", "Tolex, tissu de façade, coins, poignées, plaque à jack", 1, TT, "", tt("tolex"), ""),
]
ROBOT = [
    ("Robot de micro", "Servo pas à pas MKS SERVO42D CAN avec moteur NEMA 17 de 40 mm", 3, ALI, "Makerbase MKS SERVO42D",
     ali("MKS SERVO42D CAN"), "boutique officielle Makerbase"),
    ("Robot de micro", "Profilé 2020, 260 et 250 mm", 2, ALI, "", ali("2020 aluminium profile"), "ou 3DJake (Suisse)"),
    ("Robot de micro", "Rail MGN12 250 mm et chariot MGN12H", 2, ALI, "", ali("MGN12H 250mm"), ""),
    ("Robot de micro", "Vis trapézoïdale T8 pas 2 mm, 300 mm, écrou POM anti-jeu", 2, ALI, "", ali("T8 lead screw 300mm anti backlash"), ""),
    ("Robot de micro", "Accouplement 5 × 8 mm et roulement 608ZZ", 2, ALI, "", ali("coupling 5x8"), "2 de chaque"),
    ("Robot de micro", "Roues V mini en POM avec entretoise excentrique", 3, ALI, "", ali("mini V wheel eccentric spacer"), ""),
    ("Robot de micro", "Fins de course", 3, ALI, "", ali("limit switch 3d printer"), ""),
    ("Robot de micro", "Câble M12 code A 5 points blindé, 3 m (mâle-femelle)", 1, MOUSER, "", mouser("M12 A-coded 5 pole cable 3m shielded"), ""),
    ("Robot de micro", "Bornier de répartition CAN, câbles, visserie, filament PETG et TPU", 1, LOCAL, "", "", "lot"),
]


# ---- workbook --------------------------------------------------------------------------------------------------------
HEAD = ["Ensemble", "Repères", "Désignation", "Valeur", "Qté schéma", "À commander", "Fournisseur",
        "Référence fabricant / article", "Lien", "Remarque"]
WID = [16, 30, 34, 16, 9, 10, 22, 30, 60, 60]
BOLD = Font(bold=True)
HFILL = PatternFill("solid", fgColor="DDE4EE")
WARN = PatternFill("solid", fgColor="F9EEDA")
THIN = Border(bottom=Side(style="thin", color="BBBBBB"))


def sheet(wb, title, rows, note=None):
    ws = wb.create_sheet(title[:31])
    r0 = 1
    if note:
        ws.cell(1, 1, note).font = Font(italic=True)
        r0 = 3
    for j, h in enumerate(HEAD, 1):
        c = ws.cell(r0, j, h)
        c.font, c.fill = BOLD, HFILL
        ws.column_dimensions[get_column_letter(j)].width = WID[j - 1]
    for i, r in enumerate(rows, r0 + 1):
        vals = [r["section"], r["refs"], r["des"], r["value"], r["qty"], r["order"], r["supplier"], r["mpn"], r["link"], r["note"]]
        for j, v in enumerate(vals, 1):
            c = ws.cell(i, j, v)
            c.alignment = Alignment(vertical="top", wrap_text=j in (2, 3, 10))
            c.border = THIN
            if j == 9 and v:
                c.hyperlink = v
                c.font = Font(color="1F5FBF", underline="single")
        if r["supplier"] == "À trouver" or "Introuvable" in r["note"] or "Aucun" in r["note"]:
            for j in range(1, len(HEAD) + 1):
                ws.cell(i, j).fill = WARN
    ws.freeze_panes = ws.cell(r0 + 1, 3)
    ws.auto_filter.ref = f"A{r0}:{get_column_letter(len(HEAD))}{r0 + len(rows)}"
    return ws


def designation(p):
    cat = p["cat"]
    short = {"Q_NPN": "Transistor NPN", "Q_PNP": "Transistor PNP", "RN_SIP9": "Réseau de résistances",
             "HDR_2x13": "Embase IDC 2 × 13", "DIN5": "Embase DIN 5 (MIDI)", "M12_5": "Embase M12 (robot)",
             "IEC": "Embase secteur", "FUSE": "Fusible", "BOLT": "Point de masse", "SW_DPST": "Interrupteur Power",
             "SW_SPST": "Interrupteur Standby", "SW_1P3T": "Sélecteur d'impédance", "PT_SLO": "Transfo d'alimentation",
             "OT_SLO": "Transfo de sortie", "L": "Self de filtrage", "T_LV": "Transfo basse tension",
             "BUCK_MOD": "Module abaisseur", "SMPS_MOD": "Module secteur 24 V 60 W", "MOTORON_M2T": "Contrôleur de moteurs",
             "RPI4_40P": "Ordinateur", "CAN_HAT": "HAT CAN", "TFT_ST7789": "Écran", "JACK_TSN": "Jack entrée",
             "JACK_TS": "Jack mono", "JACK_TRS": "Jack stéréo", "EC11": "Encodeur rotatif", "Ajustable": "Ajustable multitour"}
    return short.get(cat, cat)


def main():
    parts = read_kicad()
    rows = []
    for p in parts:
        m = map_part(p)
        rows.append(dict(section=", ".join(p["sets"]), refs=" ".join(p["refs"]), des=designation(p), value=p["value"],
                         qty=p["qty"], order=m["order"], supplier=m["supplier"], mpn=m["mpn"], link=m["link"],
                         note=m["note"], exact=m["exact"] and bool(m["mpn"])))
    rows += sockets(parts)
    for sec, des, q, sup, ref, link, note in EXTRA:
        rows.append(dict(section=sec, refs="", des=des, value="", qty=q, order=q, supplier=sup, mpn=ref, link=link,
                         note=note, exact=False))
    assert all(r["supplier"] != "?" for r in rows), [r for r in rows if r["supplier"] == "?"]
    tot_sch = sum(p["qty"] for p in parts)

    wb = Workbook()
    ws = wb.active
    ws.title = "Lisez-moi"
    lines = [
        ("Commande de la tête 100 W pilotable, livraison en Suisse", True),
        (f"{len(parts)} valeurs distinctes du schéma ({tot_sch} composants repérés), plus les pièces qui n'y figurent pas "
         "(supports, mécanique, câblage). Quantités : kicad/nomenclature_kicad.csv ; « À commander » ajoute 10 % "
         "(au moins une pièce) sur les passifs bon marché.", False),
        ("Feuille « Tout » : la liste complète ; une feuille par fournisseur pour remplir les paniers ; baffle et robot à "
         "part. mouser_import.csv se charge tel quel dans l'outil BOM de Mouser (Outils > BOM Import).", False),
        ("Références : celles des circuits intégrés, semi-conducteurs et modules sont exactes ; celles des passifs "
         "(résistances Yageo MFR, condensateurs Panasonic ECQ-E, KEMET, Cornell Dubilier, électrolytiques Panasonic FR, "
         "Nichicon UVR) suivent la règle de nommage du fabricant et sont marquées « proposée » : l'import Mouser signale "
         "celles qui n'existeraient pas, à remplacer par l'équivalent proposé. Sans référence, le lien ouvre une recherche "
         "sur le site du fournisseur.", False),
        ("À traiter avant de commander (lignes surlignées) :", True),
        ("1. Les potentiomètres motorisés ALPS RK16812MG sont arrêtés : stock restant chez Conrad (10 k log), Audiophonics "
         "(100 k log, derniers exemplaires), DigiKey et Mouser (100 k lin, fin de vie). Le 20 k lin du treble et du presence "
         "n'existant plus, ce sont des 100 k lin avec 24,9 k en parallèle (spice/treble_presence_test.py). À commander sans "
         "tarder.", False),
        ("2. Pas d'électrolytique 10 µF ≥ 550 V au catalogue : film 10 µF 630 V, ou 20 µF 550 V de TAD si l'on accepte la "
         "valeur double.", False),
        ("3. 1N34A : à vérifier chez Mouser, sinon Tayda.", False),
        ("", False),
        ("Fournisseurs", True),
    ]
    r = 1
    for text, bold in lines:
        c = ws.cell(r, 1, text)
        c.font = Font(bold=bold, size=13 if r == 1 else 11)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
        ws.row_dimensions[r].height = 18 if len(text) < 110 else 15 * math.ceil(len(text) / 110)
        r += 1
    for j, h in enumerate(["Fournisseur", "Pour", "Livraison en Suisse", "Site", "Lignes"], 1):
        c = ws.cell(r, j, h)
        c.font, c.fill = BOLD, HFILL
    for name, what, ship, site in SUPPLIERS:
        r += 1
        n = sum(1 for x in rows + [dict(supplier=s[3]) for s in CAB + ROBOT] if x["supplier"] == name)
        for j, v in enumerate([name, what, ship, site, n], 1):
            c = ws.cell(r, j, v)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if j == 4 and v:
                c.hyperlink = v
                c.font = Font(color="1F5FBF", underline="single")
    for j, w in enumerate([26, 60, 60, 34, 8], 1):
        ws.column_dimensions[get_column_letter(j)].width = w

    sheet(wb, "Tout", rows)
    order = [MOUSER, TT, TAD, POLOLU, ED, CONRAD, AUDIO, DIGIKEY, DIGITEC, WAVE, XOMETRY, LOCAL, "À trouver"]
    names = {MOUSER: "Mouser", TT: "Tube-Town", TAD: "TAD", POLOLU: "Pololu", ED: "Electric Druid", CONRAD: "Conrad",
             AUDIO: "Audiophonics", DIGIKEY: "DigiKey", DIGITEC: "Digitec", WAVE: "Waveshare", XOMETRY: "Mécanique",
             LOCAL: "Local", "À trouver": "À trouver"}
    for sup in order:
        sub = [x for x in rows if x["supplier"] == sup]
        if sub:
            sheet(wb, names[sup], sub, note=dict((s[0], s[2]) for s in SUPPLIERS).get(sup))
    for title, items in (("Baffle (option)", CAB), ("Robot (option)", ROBOT)):
        sheet(wb, title, [dict(section=s, refs="", des=d, value="", qty=q, order=q, supplier=sup, mpn=ref, link=l, note=n)
                          for s, d, q, sup, ref, l, n in items])
    out = os.path.join(HERE, "commande_suisse.xlsx")
    wb.save(out)

    # Mouser BOM import: one line per manufacturer reference, quantities summed
    agg = OrderedDict()
    for x in rows:
        if x["supplier"] == MOUSER and x["mpn"]:
            a = agg.setdefault(x["mpn"], [0, []])
            a[0] += x["order"]
            a[1] += x["refs"].split()
    with open(os.path.join(HERE, "mouser_import.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Mfr Part Number", "Quantity", "Customer Part Number"])
        for mpn, (q, refs) in agg.items():
            label = " ".join(refs)
            w.writerow([mpn, q, label if len(label) <= 60 else label[:57] + "..."])
    n_search = sum(1 for x in rows if not x["mpn"])
    print(out, len(rows), "lignes ;", len(agg), "références Mouser à importer ;", n_search, "lignes par recherche ;",
          tot_sch, "composants au schéma")


if __name__ == "__main__":
    main()
