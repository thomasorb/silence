"""Les grilles de l'utilisateur, gardées dans ~/.local/share/silence/grilles.json."""
import json
import os
from pathlib import Path

from .grille import ErreurGrille, exemples, lire_ireal, lire_texte


def vers_dict(grille):
    """De quoi relire la grille plus tard : son lien iReal, ou son texte."""
    return {"titre": grille.titre, "style": grille.style, "tempo": grille.tempo, "source": grille.source,
            "temps": grille.mesures[0].temps}


def depuis_dict(d):
    try:
        if d["source"].startswith("irealb"):
            return lire_ireal(d["source"])[0]
        return lire_texte(d["source"], d["titre"], d.get("style", ""), int(d.get("tempo", 0)), int(d.get("temps", 4)))
    except (KeyError, TypeError, AttributeError, ValueError) as e:
        raise ErreurGrille("Cette grille enregistrée est illisible.") from e


class Bibliotheque:
    def __init__(self, chemin=None):
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
        self.chemin = Path(chemin or base / "silence" / "grilles.json")
        try:
            lu = json.loads(self.chemin.read_text())
            self.fiches = [f for f in lu if isinstance(f, dict) and isinstance(f.get("titre"), str)
                           and isinstance(f.get("source"), str)]
        except (OSError, ValueError, TypeError):
            self.fiches = [vers_dict(g) for g in exemples()]

    def ajouter(self, grilles):
        """Ajoute des grilles. Une grille du même titre est remplacée."""
        neuves = {g.titre: vers_dict(g) for g in grilles}
        self.fiches = [f for f in self.fiches if f["titre"] not in neuves] + list(neuves.values())
        self.fiches.sort(key=lambda f: f["titre"].casefold())
        self.enregistrer()

    def retirer(self, titre):
        self.fiches = [f for f in self.fiches if f["titre"] != titre]
        self.enregistrer()

    def enregistrer(self):
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        temporaire = self.chemin.with_suffix(".tmp")
        temporaire.write_text(json.dumps(self.fiches, ensure_ascii=False))
        temporaire.replace(self.chemin)
