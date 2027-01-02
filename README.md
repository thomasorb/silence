# Silence

Un DAW modulaire pour Linux, inspiré d'iReal Pro, de Reason et de Reaktor.

- **Le pilote** lit une grille d'accords iReal Pro et la joue en trio : piano,
  basse et batterie, chacun sur son canal MIDI. Il joue aussi ce que tu composes,
  avec des boucles ou sur une partition.
- **Le rack** contient les instruments et les effets. La touche Tab montre leur
  dos, où se branchent les câbles.
- **L'éditeur** ouvre n'importe quel instrument du rack et le modifie avec des
  micro-modules. Il écrit une classe Python.

Le son est calculé par du code compilé avec Numba et envoyé directement à ALSA,
sans JACK et sans passer par l'interpréteur Python.

## Installer

```bash
git clone https://github.com/thomasorb/silence ~/silence
cd ~/silence
conda create -n silence python=3.13 pip
conda activate silence
pip install -e ".[dev]"
```

## Lancer

```bash
silence
```

La commande existe dans l'environnement conda `silence`. Pour l'avoir partout,
sans activer l'environnement :

```bash
mkdir -p ~/.local/bin
ln -s "$(which silence)" ~/.local/bin/silence
```

La toute première ouverture compile les instruments, ce qui prend de 10 à 30
secondes. Les suivantes sont presque immédiates. `silence projet.silence` ouvre un
projet, et `silence --audio` ouvre seulement les réglages audio et MIDI.

## Les exemples

Trois morceaux planants s'ouvrent dans Fichier, Exemples :

| Morceau | Durée | Caractère |
|---|---|---|
| Dérive orbitale | 2 min 08 | Accords lydiens qui montent par tierces mineures |
| Les anneaux | 5 min | À trois temps, des perles de verre qui tournent par groupes de cinq |
| Océan sous la glace | 5 min | Très lent : un sonar, un battement, un chœur, une lumière au milieu |

Un exemple s'ouvre comme une copie : l'enregistrer demande un nouveau nom. Leurs
instruments sont dans le menu Ajouter du rack : nappe, cloches, signal, souffle,
perles et chœur.

## Jouer une grille

La barre d'espace lance et arrête la lecture. Le bouton « Ajouter » sous la grille
importe un fichier exporté par iReal Pro ou un lien `irealb://`, ou ouvre une page
pour écrire une grille au clavier :

```
[A]
| D-7 | G7 | C^7 | % |
```

Le style vient de la grille (swing, ballade, bossa nova, valse, croches droites) et
peut être changé en haut de la fenêtre. Le piano joue sur le canal 1, la basse sur
le 2 et la batterie sur le 10. Pour envoyer ces notes à un synthé externe : menu
Audio, Réglages audio et MIDI.

## Composer

Les boutons Grille, Boucles et Partition, en haut à gauche, changent de mode
(Ctrl+1, 2, 3). Boucles et Partition montrent la même musique : ce qui est écrit
d'un côté apparaît de l'autre. Tout s'annule avec Ctrl+Z, tout s'entend pendant
la lecture, et tout s'enregistre dans le projet. La ligne du bas rappelle les
gestes possibles sous la souris.

### Les boucles

Double-clique dans une piste : une boucle d'une mesure apparaît et s'ouvre dans
l'éditeur, en dessous.

| Geste dans l'arrangement | Effet |
|---|---|
| Tirer le bord droit au-delà de la boucle | Elle se répète |
| Tirer le bord droit en deçà | Elle joue moins de temps |
| Tirer le bord gauche | Enlève ou remet le début |
| Glisser, Maj+glisser | Déplace, copie |
| Ctrl+C, X, V, D | Copier, couper, coller, dupliquer à la suite |
| Glisser dans le vide | Choisit plusieurs clips |
| Clic droit | Rendre une copie indépendante, couper, renommer… |
| Règle : clic, glisser, double-clic | Lire d'ici, faire tourner un passage, tout rejouer |

Une copie reste liée à l'original : corriger une boucle la corrige partout où elle
est jouée, jusqu'à « Rendre cette copie indépendante ».

| Geste dans le piano roll | Effet |
|---|---|
| Clic, et glisser | Ajoute une note, et l'allonge |
| Glisser une note, ou son bord droit | La déplace, change sa durée |
| Clic droit | Efface |
| Ctrl+glisser | Choisit plusieurs notes |
| 1 à 6, `.`, T | Ronde à triple croche, pointée, triolet |
| ↑ ↓, avec Maj | Un demi-ton, une octave |
| Tirer le repère orange de la règle | Change la longueur de la boucle |

Sur une piste de batterie, chaque ligne est un son du sampleur : un clic ajoute ou
enlève une frappe, et glisser en peint plusieurs.

### La partition

Clique sur une portée pour écrire une note de la valeur choisie, tire-la pour la
déplacer, efface-la d'un clic droit. Après un clic, les lettres A à G écrivent la
suite au clavier (C = do) et R laisse un silence. Écrire à la suite d'une phrase
l'allonge. Écrire dans une boucle répétée change toutes ses répétitions, qui sont
dessinées en gris.

La clé de chaque piste se choisit dans l'arrangement : clic droit sur son nom,
Écriture. Une portée porte une seule voix : quand deux notes se chevauchent, la
plus longue s'écrit en notes liées.

Les boucles se manient aussi sur la partition, avec les mêmes gestes que dans
l'arrangement : leur trait de couleur, au-dessus de chaque piste, se glisse, se
copie avec Maj, et son bout droit se tire pour répéter la boucle. Une boucle
répétée est écrite entre deux barres de reprise. « Faire une boucle » (Ctrl+B) en
crée une avec les mesures des notes choisies, sans rien changer à ce qui s'entend.
En passant d'un mode à l'autre, on reste au même endroit, sur la même boucle.

### Les accords

Clique dans la ligne des accords, au-dessus de la musique, dans n'importe quelle
vue. Un accord dure jusqu'au suivant.

| Saisie | Effet |
|---|---|
| `D-7`, `Dm7`, `C^7`, `Bh7`, `G7b9`, `F/A` | Un accord, écrit comme dans une grille |
| `D-7 G7` | Deux accords qui se partagent la mesure |
| `D-7 \| G7 \| C^7 \| %` | Une suite, mesure par mesure |
| `NC` | Plus d'accord |
| Entrée, Tab | Valide, et passe à la mesure suivante |

Les notes de l'accord sont en vert et les autres notes de sa gamme en bleu, dans le
piano roll, autour des notes de la partition et sur le clavier à l'écran. La ligne
du bas donne le rôle de la note sous la souris. Le bouton Gammes montre ou cache
ces couleurs. La gamme est celle de l'armure quand l'accord en fait partie, sinon
celle qui va d'habitude avec l'accord. Un clic droit sur l'accord en choisit une
autre, ou reprend tous les accords de la grille du pilote.

Une boucle répétée passe parfois sous plusieurs accords : clique sur le passage
voulu dans l'arrangement, l'éditeur montre les siens.

### Enregistrer au clavier

En mode Boucles ou Partition, le clavier MIDI et le clavier à l'écran jouent la
piste choisie, sans changer de canal. Le clavier MIDI se choisit dans Audio,
Réglages audio et MIDI.

| Geste | Effet |
|---|---|
| ● Enregistrer (Ctrl+E) à l'arrêt | Lance la lecture, et écrit ce que tu joues |
| ● Enregistrer pendant la lecture | Commence ou termine la prise sans rien arrêter |
| Avec une boucle choisie | Elle tourne, et chaque tour s'ajoute au précédent |
| Sans boucle choisie | Enregistre à la suite, depuis le début de lecture ou le repère de la partition |
| Ctrl+Z | Retire toute la prise |

Le menu ▾ règle la grille où se posent les notes (la double croche au départ),
ou garde exactement ce qui est joué, et coupe le métronome. La touche Q pose après
coup les notes choisies sur la grille de la valeur courante. La latence de la carte
est compensée, et la pédale allonge les notes.

Pour écrire sans jouer en mesure, enfonce « Écrire au clavier MIDI » au-dessus
d'une portée : à l'arrêt, chaque note ou accord s'écrit au repère orange, de la
valeur choisie. R laisse un silence et Retour arrière efface le dernier accord.

## Le rack

| Geste | Effet |
|---|---|
| Tab | Montre la façade ou le dos |
| Glisser un bouton | Le règle. Avec Maj, plus finement |
| Double-clic sur un bouton | Remet la valeur de départ |
| Clic droit sur un bouton | Saisir une valeur |
| Au dos, tirer depuis une sortie | Ajoute un câble |
| Au dos, tirer depuis une entrée branchée | Déplace ou débranche son câble |
| Au dos, clic droit sur une prise | Liste ses câbles |
| Bouton ⋯ d'un appareil | Éditer, renommer, dupliquer, déplacer, supprimer |

L'audio va de -1 à 1, et le CV de 0 à 1. Ce sont les mêmes signaux : une sortie
audio peut aller dans une entrée CV, et l'inverse. Plusieurs câbles sur une entrée
s'additionnent.

## L'éditeur

Glisse un micro-module de la liste vers la toile, puis tire un fil d'une prise à
une autre. Le micro-module choisi montre ses valeurs à droite. Une erreur
l'entoure en rouge et s'explique en haut. Ctrl+S compile l'instrument et met à
jour le rack, même pendant la lecture. Un instrument fourni n'est jamais modifié :
l'éditeur en fait une copie.

Un projet emporte les instruments personnels dont il se sert. Ouvert sur un autre
ordinateur, il ajoute ceux qui manquent, sans jamais remplacer ceux qui y sont déjà.

Les classes écrites sont dans `~/.local/share/silence/instruments`. On peut aussi
en écrire une à la main et la poser dans ce dossier :

```python
from silence.instrument import EntreeAudio, Instrument, Param, SortieAudio, noyau


class Gain(Instrument):
    nom = "Gain"
    famille = "Effets"
    entree = EntreeAudio("Entrée")
    sortie = SortieAudio("Sortie")
    volume = Param("Volume", 0.5, cv=True)

    @noyau
    def calcule(e, s, p, z, m, ev, n, sr):
        for i in range(n):
            s[0, i] = e[0, i] * p[0]
```

Une ligne `Param` de plus donne un bouton de plus, sans écrire d'interface.

## Les deux modes de sortie

- **Accès direct** (`hw:`) : latence minimale. La carte est réservée à Silence
  tant que le son est allumé.
- **Partagée** : le son passe par PipeWire, vers la sortie choisie dans le
  bureau. Le compteur peut manquer des coupures dans ce mode.

## Organisation

| Dossier | Rôle |
|---|---|
| `silence/audio` | Boucle compilée (`noyau.py`), carte son, MIDI |
| `silence/pilote` | Grilles, accords, accompagnement, composition, gravure, transport |
| `silence/rack.py`, `silence/instrument.py` | Le rack et la classe de base |
| `silence/editeur` | Micro-modules et traduction d'un schéma en classe Python |
| `silence/instruments` | Instruments fournis, écrits par `python -m silence.editeur.usine` |
| `silence/exemples` | Morceaux fournis, écrits par `python -m silence.exemples.ecrire` |
| `silence/interface` | Fenêtres PyQt6 |

La police des signes de musique est un sous-ensemble de Bravura (Steinberg), sous
licence OFL : voir `silence/interface/polices`.

## Tests

`pytest`, dans l'environnement conda.
