# Écoute simulée et proposition : la HM-2 après le préampli

Ce dossier fait deux choses : il fait passer un signal de guitare dans toute la chaîne simulée (TS808, HM-2, mélangeur, tête
complète, charge haut-parleur), et il s'en sert pour évaluer une proposition qui **n'est pas dans le schéma 0.3**.

## La proposition

Aujourd'hui les deux chemins de l'entrée se mélangent avant la grille de V1B : tout ce qui sort de la HM-2 repasse par le
préampli saturé. L'idée est de pouvoir envoyer le chemin B **après le préampli**, entre les masters et le déphaseur, pour
superposer deux sons au lieu de les fondre dans la même saturation, comme on le ferait avec deux amplis.

Ce qu'il faudrait ajouter :

- un relais K504 (G6K-2, un contact) qui envoie le courant de sortie de la cellule B de U802 soit sur `MIX_SUM` comme
  aujourd'hui, soit sur la moitié libre de U803, montée en convertisseur courant-tension (15 kΩ ∥ 180 pF, +6 dB à 0 V de
  commande) ;
- un câble blindé jusqu'à la carte du gate, puis 30 kΩ (et 500 Ω + 560 pF) vers la cellule 2 de U808, inutilisée
  aujourd'hui : sortie sur `GV_SUM`, commande reliée à `CV_G`, pour que le gate coupe le retour comme le reste ;
- un canal libre d'ULN2803 et une sortie libre de U707 pour la bobine.

Aucun circuit intégré ni aucune voie de CNA de plus ; la polarité du chemin B se choisit déjà par K503. Le retour arrive
après les masters : le logiciel doit faire suivre son niveau à la position du master. Un preset « scie seule » a le master à
zéro, donc aucun souffle de préampli.

## Ce que dit la simulation

Riff de synthèse (`riff.py` : mi grave étouffé en doubles croches à 150 à la noire, accents en accord de mi, puis l'accord
tenu). Tête : canal OD, gain 6, treble 6, mid 4,5, bass 4,5, presence 6, depth 5, clipper 10 k, découplages réduits, liaison
2,2 nF, master à 2,5 (11,4 V efficaces et 34 V crête sur la prise 4 Ω). Pédales : TS808 drive en position 1 et tone en
position 2, HM-2 Dist en position 12 et Color Mix à fond. On compare la tension au haut-parleur par bandes d'une octave ;
écarts par rapport à la TS808 seule dans le préampli (`out/analyse_result.txt`) :

| Cas | Notes étouffées, 80 à 100 Hz | 630 Hz à 1 kHz | Au-dessus de 4 kHz | Accord tenu, 80 Hz |
|---|---|---|---|---|
| Mélange avant le préampli, réglage de départ (VCA B à −46 dB) | +2,3 dB | +0,2 dB | 0 dB | 0 dB |
| Mélange avant le préampli, niveaux égaux (VCA B à −17 dB) | +6,5 dB | +2,5 à +4,3 dB | 0 dB | +2,9 dB |
| HM-2 seule avant le préampli | +7 dB | +2,7 à +5,8 dB | −0,3 à −1,3 dB | +4,1 dB |
| HM-2 seule après le préampli | +2 dB | +5,3 à +6,9 dB | −7 à −12 dB | +10,1 dB |
| Mélange après le préampli, niveaux égaux | −2 à −2,4 dB | +4,5 à +5,3 dB | −1 à −2,8 dB | +6,9 dB |

![Tension au haut-parleur selon l'endroit où entre la HM-2](out/retour_hm2.png)

*Tension au haut-parleur sur les notes étouffées et les accents du riff, par bandes d'une octave. a : chaque chemin seul.
b : écart au SLO seul quand on ajoute la HM-2. Un seul extrait de deux secondes, guitare de synthèse, sans réponse de
baffle.*

Lecture :

- Avant le préampli, la HM-2 garde l'aigu du SLO, et dès qu'elle arrive au niveau de la TS elle prend la main : le mélange
  à niveaux égaux est à 2 dB près la HM-2 seule, avec 6 à 7 dB de grave en plus sur les notes étouffées.
- Après le préampli, elle garde sa voix (bosse autour de 800 Hz, aigu 7 à 12 dB plus bas) et s'ajoute au son du SLO sans
  le remplacer : les médiums montent de 5 dB, le grave des notes étouffées ne gonfle pas, l'accord tenu gagne 7 dB à 80 Hz.
- La polarité compte : dans ce sens les deux chemins s'ajoutent de 250 Hz à 5 kHz et se retranchent en partie sous 200 Hz.
  Retour inversé, le niveau total baisse de 2,4 dB, le grave des notes étouffées remonte de 4 dB et tout ce qui est entre
  250 Hz et 4 kHz baisse de 2 à 6 dB. Ce sont deux voicings, au choix par preset.

Limites : la guitare est une synthèse additive, pas un enregistrement ; il n'y a pas de réponse de baffle ; la phase entre
les deux chemins dépend des notes jouées. La simulation compare des spectres, elle ne dit pas ce qui sonne bien.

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
