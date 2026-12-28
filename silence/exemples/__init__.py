"""Les morceaux livrés avec Silence, dans le menu Fichier, Exemples.

Les fichiers .silence de ce dossier sont écrits par la commande :

    python -m silence.exemples.ecrire
"""
from pathlib import Path

DOSSIER = Path(__file__).parent
TITRES = {
    "derive-orbitale": "Dérive orbitale",
    "les-anneaux": "Les anneaux",
    "ocean-sous-la-glace": "Océan sous la glace",
}


def chemin(nom):
    return DOSSIER / f"{nom}.silence"
