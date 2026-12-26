# Simulation SPICE de la tête 100 W pilotable

Prérequis : ngspice (≥ 42), Python 3 avec numpy. Chaque script se lance depuis ce dossier.

## Modèles

- `tubes.lib` : modèles de Koren (12AX7, 12AT7, 12AU7, 6L6GC) en sources comportementales ngspice.
- `slo.py` : générateur de netlist. `netlist("orig")` donne le SLO-100 d'origine, `netlist("mod")` la version
  pilotable. Options principales :
  - réglages : `gain_od`, `gain_n`, `treble`, `bass`, `mid`, `master`, `master_n`, `presence`, `depth` + `depth_net`
    (`orig`, `mod47`, `mod4n7`, `lin100k`, `scaled10`) ;
  - modes : `channel` (`od` / `normal`), `crunch`, `bright_n`, `clipper` (`39k` / `10k` / `4k4`, `clipper_mode`
    `dc` ou `ac`), `bypass` (`full` / `reduced`), `cc_v2a` (`20n` / `2n2`), `push`, `extra` ;
  - alimentation : `psu="ideal"` (509 V derrière 45 Ω) ou `psu="real"` (secondaire 2 × 538 V crête, 40 Ω et
    20 mH par demi-enroulement, deux diodes par branche ; 47 kΩ en parallèle sur chaque inductance de fuite, qui
    n'amortissent que la résonance numérique des fuites avec la capacité des diodes) ;
  - commutations dynamiques : `sw={"cl2": ("on", 0.3), "mute": ("seq", "off", [(0.295, "on"), (0.5, "off")])}`,
    LDR modélisées par une conductance exponentielle (2,5 ms à l'allumage, 35 ms jusqu'à 100 kΩ à l'extinction),
    relais en 0,3 ms ;
  - charge : `load="r"` (4 Ω) ou `load="spk"` (baffle équivalent, résonance 90 Hz, Q = 4) ;
  - `drive_pi=True` : la source attaque directement l'entrée du déphaseur ;
  - `noise_req=True` : résistances de bruit équivalentes (2,5/gm) dans les grilles, pour les analyses de bruit.
- `sim.py` : lancement de ngspice (transitoire, AC, bruit) et analyse harmonique.
- `ts.py` : Tube Screamer TS808 d'origine (9 V), retenu pour l'entrée, et l'ancienne version à potentiomètres numériques
  (±15 V, MCP41HV51), abandonnée.
- `hm2.py` : Boss HM-2 (MIJ) avec les valeurs du schéma Boss : préampli à transistors, Dist, écrêtage asymétrique,
  zone morte germanium, Color Mix à gyrateurs (84 Hz, 0,95 et 1,26 kHz : +20 à +22 dB à fond), sortie. Positions des
  potentiomètres en fraction de course, loi linéaire.
- `steps.py` : réglages pilotés de la TS et de la HM-2 et fermeture du gate. Chaque potentiomètre devient une échelle de
  résistances lue par un multiplexeur ADG406 (16 positions) ou ADG408 (8) ; les prises sont placées pour des paliers réguliers
  en dB, arrondies en E96 et resimulées avec 50 Ω de multiplexeur dans le curseur (`hm2.py` et `ts.py` ont les options
  `ron`, `r8`, `rgyr`, `kb`, `r49`, `rpots`, `rdrv`). Résultat dans `steps_result.txt`, prises dans `steps.json` (lu par le
  schéma).
- `preset_levels.py` : niveaux de la TS et de la HM-2 aux réglages du preset Line 6 de référence (TS Gain 0,10, Tone 0,90,
  Level 0,90 ; HM-2 Drive 0,55, entre les 0,60 et 0,50 des snapshots, Color Mix à fond, Level 0,60 ; chemin B à −30 dB), et
  rapport HM-2 / TS à l'entrée de l'ampli selon la note et l'attaque (`preset_levels_result.txt`). Point de départ obtenu :
  VCA A à −4 dB, VCA B à −46 dB. Dans `ts.py`, le paramètre `tone` va du plus brillant (0) au plus sombre (1) ; le Tone 0,90
  du preset est pris deux pas sous le plus brillant de l'échelle (la première version du script le plaçait par erreur du côté
  sombre, ce qui rendait la TS 4 dB trop faible à 1 kHz).
- `slo.py`, révision 0.4 du schéma, par défaut dans la version `mod` (`stack_att=True`) : le niveau est abaissé de
  17,5 dB avant la White CF (résistance série `rser`, 1 MΩ ; 390 kΩ dans l'atténuateur ; liaison d'entrée `cw0`, 22 nF) et
  rattrapé par le tampon de la VCA du noise gate, entre la sélection des masters (`piin`) et le condensateur de liaison du
  déphaseur (`pidr`). L'ampli op y est un intégrateur de 8 MHz de produit gain-bande, monté en non-inverseur de gain
  `gate_gain` (1 + 68 k / 10,5 k, avec 2,2 µF en pied) derrière 10 kΩ, et sa sortie est écrêtée à ±13 V. Avec
  `stack_att=False, gate_buf=True` on retrouve la révision 0.3 : atténuateur de 300 kΩ et tampon idéal de gain 1.

## Campagne de tests

| Script | Contenu | Résultats |
|---|---|---|
| `run.py od`, `clean_test.py`, `pa_test.py`, `loop.py` | première vérification (canal OD, crunch, attaque du déphaseur, stabilité) | `res_od.json`, `res_pa.json` |
| `psu_test.py <cas>` | alimentation réelle : tensions, ondulation par nœud, ronflette au HP, affaissement à pleine puissance | `res_psu_*.json` |
| `modes_test.py <test>` | chaque mode commutable : réponse petit signal au HP, niveau et distorsion à 100 Hz et 1 kHz | `res_modes_*.json` |
| `depth_test.py` | réseaux depth et presence, de l'entrée du déphaseur au HP sur charge de HP | `res_depth.json` |
| `treble_presence_test.py` | treble et presence sur un 100 k lin avec 24,9 k en parallèle (le 20 k lin n'est plus fabriqué) : forme, niveau, résolution | `treble_presence_result.txt` |
| `pops_test.py <cas>` | claquements de commutation, LDR et relais dynamiques, séquence de mute | `res_pops_*.json` |
| `noise_test.py` | bruit thermique et de grenaille, contributeurs principaux | `res_noise.json` |
| `ts_test.py` | Tube Screamer : réseau de gain, recalage du tone, grand signal | `res_ts.json` |
| `loop2.py` | gain de boucle de la contre-réaction avec le réseau depth, marges de stabilité | `res_loop2.json` |
| `commissioning.py` | tensions continues attendues à la mise en route, avec le redresseur réel et avec la source simplifiée | `commissioning_result.txt` |
| `pots_stress.py` | tension et charge des pistes des neuf pots motorisés de l'ampli (limites ALPS : 50 V AC, 0,05 W), modèle complet puis tone stack résolu harmonique par harmonique pour toutes les positions ; environ 35 minutes, ou `part preset` et `part poussé` côte à côte puis `merge` | `pots_stress.json`, `pots_stress_result.txt` ; révision 0.3 gardée dans `pots_stress_rev03.*` |
| `stack_level_test.py [Rser]` | remède adopté en révision 0.4 pour les pots du tone stack, comparé à la révision 0.3 : niveau au tone stack, réponse au HP, choix de la liaison C301, niveau et distorsion en grand signal, charge des pistes ; `510k` est la variante écartée | `stack_level_1Meg.txt`, `stack_level_510k.txt` |
| `summarize.py` | synthèse de tous les résultats | `summary.json` |

Toute la campagne a été rejouée le 26 décembre 2026 avec le code du dépôt, et les fichiers de résultats remplacés. Ce qui a
changé :

- `res_od.json` et `res_pa.json` dataient de la première campagne. La puissance « master au maximum » de `pa_test.py` et la
  puissance totale de `psu_test.py` sont maintenant des valeurs efficaces sur une grille régulière.
- Les tensions continues de `psu_test.py` et de `commissioning.py` sont des moyennes pondérées par le temps. La moyenne brute
  des échantillons, plus serrés pendant la conduction des diodes, lisait B+1 2 V trop haut au repos et près de 4 V trop haut
  en charge : 495 V au repos et 451 V à pleine puissance pour la version pilotable.
- `preset_levels.py` pondère de même sa valeur efficace (jusqu'à 0,6 dB sur la sortie écrêtée de la HM-2).
- `res_depth.json` : moins de 0,1 dB d'écart sous 5 kHz (0,4 dB presence au maximum). Presence au maximum, le modèle actuel
  du transformateur de sortie donne une résonance vers 17 kHz, dans l'original comme dans la version pilotable.
- Le pic de quelques commutations silencieuses baisse (25 mV au lieu de 26 pour le canal). L'ondulation à 100 Hz en sortie
  des essais d'affaissement vaut 0,01 à 0,04 V ; les 16 V publiés étaient une erreur de mesure.

Les autres fichiers sont identiques à 0,3 % près.

Révision 0.4 du schéma, même jour : la campagne a été rejouée une seconde fois, avec le tone stack abaissé de 17,5 dB et
l'étage de rattrapage. Par rapport à la révision 0.3 :

- Petit signal : inchangé à 0,05 dB près ; la poussée vaut +4,14 dB au lieu de +4,39.
- Grand signal : V3A et la White CF ne compriment plus, le niveau monte de 0,3 à 1,2 dB. Canal OD à 0,3 V : 11,5 V crête
  à 1 kHz et 16,9 V à 100 Hz au HP, contre 10,2 et 15,2 V ; l'original donne 11,5 et 18,0 V. Avec la poussée, 27 V à 100 Hz
  au lieu de 21 V.
- Claquements : les pics montent d'environ 1 dB (26 mV pour le canal, 12,8 V pour le cold clipper commuté sans mute, 17 mV
  sous mute). `pops_test.py` relève aussi le pic à l'entrée du déphaseur (`pidr_peak_V`).
- Bruit : à 0,1 dB près ; l'étage de rattrapage ajoute environ 0,2 mV au HP.
- Contre-réaction, charge de HP, presence à 0 : marge de phase de 40° au lieu de 38°. Ce n'est pas un effet de la
  révision : le déphaseur est maintenant attaqué par l'ampli op dans le modèle, alors que `loop.py` l'attaquait jusque-là
  par le curseur du master, sans la VCA du gate.
- `pots_stress.py` : toutes les pistes sont dans leurs limites, charge de 0,65 au plus dans le mode le plus poussé à 1 V
  crête sur la grille de V1B ; à 3 V le pot de gain OD sort toujours de ses limites (89 V, charge 1,6).
- `psu_test.py modf_sag` divergeait (B+1 à 848 V) : la résonance des 20 mH de fuite avec la capacité des diodes n'était
  amortie par rien, et un changement sans rapport dans la netlist suffisait à la déclencher. Les 47 kΩ en parallèle sur les
  inductances de fuite la suppriment ; les tensions, l'ondulation et la ronflette sont celles d'avant (495 V au repos, 451 V
  à pleine puissance, 130 W).
- `mid_test.py` écrit dans des fichiers temporaires privés, comme les autres scripts.

Limites : pas de bruit en 1/f des lampes, pas de microphonie, pas de couplage par le câblage ni par les filaments,
transfo de sortie idéalisé au-delà de ses fuites et capacités estimées. Les écarts entre l'original et la version
pilotable sont fiables ; les valeurs absolues sont à confirmer au prototype.
