# Silence

Un DAW modulaire pour Linux, inspiré d'iReal Pro, de Reason et de Reaktor.

Étape 0 : le socle audio. Le son est calculé par du code compilé avec Numba et
envoyé directement à ALSA, sans JACK et sans passer par l'interpréteur Python.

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

La première ouverture compile le moteur, ce qui prend environ 10 secondes. Les
suivantes sont presque immédiates.

## Les deux modes de sortie

- **Accès direct** (`hw:`) : latence minimale. La carte est réservée à Silence
  pendant la lecture, et les autres applications ne peuvent pas y jouer.
- **Partagée** : le son passe par PipeWire, vers la sortie choisie dans le
  bureau. Le compteur peut manquer des coupures dans ce mode.

## Organisation

| Fichier | Rôle |
|---|---|
| `silence/audio/noyau.py` | Boucle audio compilée |
| `silence/audio/moteur.py` | Démarrage, arrêt et mesures du fil audio |
| `silence/audio/alsa.py` | Liste et ouverture des sorties |
| `silence/audio/priorite.py` | Priorité temps réel |
| `silence/audio/essai.py` | Essais de stabilité |
| `silence/interface/config_audio.py` | Fenêtre de configuration |

Le signal audio va de -1 à 1, et le CV de 0 à 1. Les réglages sont dans
`~/.config/silence/audio.json`.

## Tests

`pytest`, dans l'environnement conda.
