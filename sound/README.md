# Écoute simulée : la HM-2 avant ou après le préampli

Ce dossier fait passer un signal de guitare dans toute la chaîne simulée (TS808, HM-2, mélangeur, tête complète, charge
haut-parleur) et compare deux façons d'ajouter la HM-2 au son du SLO : mélangée avant la grille de V1B, comme le fait le
bouton Blend, ou renvoyée après le préampli par le relais K801, qui est dans le schéma depuis la révision 0.4.

## Le retour après le préampli

Par défaut, les deux chemins de l'entrée se mélangent avant la grille de V1B : tout ce qui sort de la HM-2 repasse par le
préampli saturé. K801 envoie le chemin B **après le préampli**, entre les masters et le déphaseur, pour superposer deux
sons au lieu de les fondre dans la même saturation, comme on le ferait avec deux amplis.

Sur le schéma (feuille « VCA et noise gate ») :

- K801 (G6K-2) laisse le courant de sortie de la cellule B de U802 sur `MIX_SUM` au repos et l'envoie, excité, sur U803B,
  monté en convertisseur courant-tension (R858 15 kΩ ∥ C836 180 pF, +6 dB à 0 V de commande) ;
- un câble blindé va jusqu'à la carte du gate, puis R855 (30 kΩ, avec R856 500 Ω + C835 560 pF) entre dans la deuxième
  cellule de U808 : sortie sur `GV_SUM`, commande reliée à `CV_G`, pour que le gate coupe le retour comme le reste ;
- la bobine est sur la vingtième sortie de commande (DRV20).

Aucun circuit intégré ni aucune voie de CNA de plus ; la polarité du chemin B se choisit par K503. Le retour arrive après
les masters et après le gain qui rattrape l'atténuateur du tone stack : le logiciel doit faire suivre son niveau à la
position du master. Un preset « scie seule » a le master à zéro, donc aucun souffle de préampli.

## Ce que dit la simulation

Riff de synthèse (`riff.py` : mi grave étouffé en doubles croches à 150 à la noire, accents en accord de mi, puis l'accord
tenu). Tête : modèle de la révision 0.4, canal OD, gain 6, treble 6, mid 4,5, bass 4,5, presence 6, depth 5, clipper 10 k,
découplages réduits, liaison 2,2 nF, master à 2,5 (13,0 V efficaces et 37 V crête sur la prise 4 Ω). Pédales : TS808 drive
en position 1 et tone en position 2, HM-2 Dist en position 12 et Color Mix à fond. Pour égaler le chemin du préampli au
déphaseur, le retour demande +4,2 dB sur la sortie de la HM-2. On compare la tension au haut-parleur par bandes d'une
octave ; écarts par rapport à la TS808 seule dans le préampli (`out/analyse_result.txt`) :

| Cas | Notes étouffées, 80 à 100 Hz | 630 Hz à 1 kHz | Au-dessus de 4 kHz | Accord tenu, 80 Hz |
|---|---|---|---|---|
| Mélange avant le préampli, réglage de départ (VCA B à −46 dB) | +2 dB | +0,2 dB | 0 dB | 0 dB |
| Mélange avant le préampli, niveaux égaux (VCA B à −17 dB) | +6,0 à +6,4 dB | +2,4 à +4,2 dB | −0,3 à +0,1 dB | +2,7 dB |
| HM-2 seule avant le préampli | +6,6 à +6,9 dB | +2,6 à +5,6 dB | −0,5 à −1,3 dB | +4,1 dB |
| HM-2 seule après le préampli | +2,1 à +2,7 dB | +5,2 à +6,8 dB | −7 à −12 dB | +10,6 dB |
| Mélange après le préampli, niveaux égaux | −1,8 à −2,2 dB | +4,4 à +5,1 dB | −1 à −2,7 dB | +7,1 dB |

![Tension au haut-parleur selon l'endroit où entre la HM-2](out/retour_hm2.png)

*Tension au haut-parleur sur les notes étouffées et les accents du riff, par bandes d'une octave. a : chaque chemin seul.
b : écart au SLO seul quand on ajoute la HM-2. Un seul extrait de deux secondes, guitare de synthèse, sans réponse de
baffle.*

Lecture :

- Avant le préampli, la HM-2 garde l'aigu du SLO, et dès qu'elle arrive au niveau de la TS elle prend la main : le mélange
  à niveaux égaux est à 1,5 dB près la HM-2 seule, avec 6 dB de grave en plus sur les notes étouffées.
- Après le préampli, elle garde sa voix (bosse autour de 800 Hz, aigu 7 à 12 dB plus bas) et s'ajoute au son du SLO sans
  le remplacer : les médiums montent de 5 dB, le grave des notes étouffées ne gonfle pas, l'accord tenu gagne 7 dB à 80 Hz.
- La polarité compte : dans ce sens les deux chemins s'ajoutent de 250 Hz à 5 kHz et se retranchent en partie sous 200 Hz.
  Retour inversé, le niveau total baisse de 2,5 dB, le grave des notes étouffées remonte de 4,5 dB et tout ce qui est entre
  250 Hz et 4 kHz baisse de 2 à 6,5 dB. Ce sont deux voicings, au choix par preset.
- Par rapport à la révision 0.3, tous les niveaux montent d'environ 1 dB (le préampli ne comprime plus avant le tone
  stack) ; les écarts entre les cas ne bougent que de quelques dixièmes de dB.

Limites : la guitare est une synthèse additive, pas un enregistrement ; il n'y a pas de réponse de baffle ; la phase entre
les deux chemins dépend des notes jouées ; la commutation de K801 elle-même n'est pas simulée. La simulation compare des
spectres, elle ne dit pas ce qui sonne bien.

## Refaire les calculs

```
python3 pedals.py                 # riff -> sorties de la TS808 et de la HM-2 (1 minute)
python3 render.py [cas]           # tête complète, 2 s par cas : environ 7 minutes par cas sur un cœur
python3 analyse.py                # tableaux par bandes d'une octave -> out/analyse.json
python3 figure.py                 # out/retour_hm2.png
python3 master.py                 # fichiers à écouter -> out/wav/
```

`chain.py` enchaîne les modèles de `../spice/` ; le signal entre dans ngspice par une source XSPICE `filesource` (une
source PWL de quelques secondes est lue en recherche linéaire et prend des heures). La tête saturée coûte environ
250 fois le temps réel ; les tolérances sont un peu relâchées par rapport à la campagne de vérification (écart de −28 dB
efficaces sur la sortie).

Les fichiers audio ne sont pas dans le dépôt. `master.py` écrit pour chaque cas la tension au haut-parleur telle quelle
(`*_brut.wav`, 32 bits flottants, 1,0 = 60 V, à convoluer avec une vraie réponse de baffle) et une version passée dans une
courbe de 4×12 inventée, uniquement pour comparer les cas entre eux à l'oreille.
