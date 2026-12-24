"""Chargement des sons, et batterie de synthèse fournie avec Silence."""
from functools import lru_cache
from pathlib import Path

import numpy as np

SR = 48000
PREFIXE = "silence:"  # un son fourni avec le logiciel, plutôt qu'un fichier
DUREE_MAX = 600  # secondes

# Nom, note General MIDI, groupe d'étouffement
BATTERIE = (
    ("grosse caisse", 36, 0), ("caisse claire", 38, 0), ("rimshot", 37, 0), ("charleston fermée", 42, 1),
    ("charleston au pied", 44, 1), ("charleston ouverte", 46, 1), ("ride", 51, 0), ("cloche de ride", 53, 0),
    ("crash", 49, 0), ("tom basse", 41, 0), ("tom médium", 45, 0), ("tom aigu", 48, 0),
)


@lru_cache(maxsize=64)
def _lire(chemin, _date):
    import soundfile

    infos = soundfile.info(chemin)
    if infos.duration > DUREE_MAX:
        raise ValueError(f"{Path(chemin).name} dépasse {DUREE_MAX // 60} minutes.")
    son, taux = soundfile.read(chemin, dtype="float64", always_2d=True)
    return son.mean(axis=1), float(taux)


def charger_son(chemin):
    """Renvoie (son mono, fréquence). Accepte WAV, MP3, FLAC et OGG."""
    if chemin.startswith(PREFIXE):
        return son_fourni(chemin[len(PREFIXE):]), float(SR)
    if not Path(chemin).is_file():
        raise ValueError(f"Fichier introuvable : {chemin}")
    return _lire(chemin, Path(chemin).stat().st_mtime)


def _metal(t, hasard, frequences, duree):
    """Cymbale : partiels inharmoniques et souffle aigu."""
    partiels = sum(np.sin(2 * np.pi * f * t + p) for f, p in zip(frequences, hasard.uniform(0, 6.28, len(frequences))))
    souffle = np.diff(np.diff(hasard.normal(size=len(t) + 2)))
    return (partiels / len(frequences) + 0.25 * souffle) * np.exp(-t / duree)


@lru_cache(maxsize=None)
def son_fourni(nom):
    """Fabrique un son de batterie. Le résultat est toujours le même."""
    rang = {b[0]: i for i, b in enumerate(BATTERIE)}
    if nom not in rang:
        raise ValueError(f"Son inconnu : {nom}")
    h = np.random.default_rng(100 + rang[nom])
    durees = {"ride": 2.2, "cloche de ride": 1.8, "crash": 2.5, "charleston ouverte": 1.0}
    t = np.arange(int(SR * durees.get(nom, 0.6))) / SR
    souffle = h.normal(size=len(t))

    def glisse(depart, arrivee, vitesse, duree):
        phase = arrivee * t + (depart - arrivee) * vitesse * (1 - np.exp(-t / vitesse))
        return np.sin(2 * np.pi * phase) * np.exp(-t / duree)

    aigus = np.sort(h.uniform(2800, 11000, 24))
    if nom == "grosse caisse":
        x = glisse(130, 52, 0.02, 0.14) + 0.15 * souffle * np.exp(-t / 0.004)
    elif nom == "caisse claire":
        x = 0.5 * glisse(260, 185, 0.01, 0.07) + 0.35 * np.diff(souffle, prepend=0) * np.exp(-t / 0.075)
    elif nom == "rimshot":
        x = (np.sin(2 * np.pi * 1720 * t) + 0.6 * np.sin(2 * np.pi * 620 * t)) * np.exp(-t / 0.012)
    elif nom == "charleston fermée":
        x = _metal(t, h, aigus, 0.03)
    elif nom == "charleston au pied":
        x = 0.7 * _metal(t, h, aigus * 0.85, 0.045)
    elif nom == "charleston ouverte":
        x = _metal(t, h, aigus, 0.3)
    elif nom == "ride":
        x = 0.7 * _metal(t, h, aigus * 0.7, 0.7) + 0.5 * np.sin(2 * np.pi * 3150 * t) * np.exp(-t / 0.05)
    elif nom == "cloche de ride":
        x = sum(np.sin(2 * np.pi * f * t) for f in (815, 1230, 2090, 3370)) / 4 * np.exp(-t / 0.5)
        x = x + 0.25 * _metal(t, h, aigus * 0.7, 0.4)
    elif nom == "crash":
        x = _metal(t, h, aigus * 0.8, 0.8) + 0.3 * np.diff(souffle, prepend=0) * np.exp(-t / 0.35)
    else:
        f = {"tom basse": 82, "tom médium": 118, "tom aigu": 165}[nom]
        x = glisse(f * 1.6, f, 0.03, 0.2) + 0.08 * souffle * np.exp(-t / 0.01)
    x[-480:] *= np.linspace(1, 0, 480)
    return 0.9 * x / np.abs(x).max()
