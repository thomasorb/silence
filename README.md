# Silence

Un DAW modulaire pour Linux, inspiré d'iReal Pro, de Reason et de Reaktor.

- **Le pilote** lit une grille d'accords iReal Pro et la joue en trio : piano,
  basse et batterie, chacun sur son canal MIDI.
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
| `silence/pilote` | Grilles, accords, accompagnement, transport |
| `silence/rack.py`, `silence/instrument.py` | Le rack et la classe de base |
| `silence/editeur` | Micro-modules et traduction d'un schéma en classe Python |
| `silence/instruments` | Instruments fournis, écrits par `python -m silence.editeur.usine` |
| `silence/interface` | Fenêtres PyQt6 |

## Tests

`pytest`, dans l'environnement conda.
