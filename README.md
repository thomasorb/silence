# Silence

Un DAW modulaire pour Linux, inspiré d'iReal Pro, de Reason et de Reaktor.

Étape 0 : le socle audio. Le son est calculé par du code compilé avec Numba et
envoyé directement à ALSA, sans JACK et sans passer par l'interpréteur Python.

## Lancer

```bash
git clone https://github.com/thomasorb/silence
cd silence
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m silence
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

`.venv/bin/pytest`
