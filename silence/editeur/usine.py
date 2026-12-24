"""Schémas des instruments fournis.

Les fichiers de silence/instruments/ en sont tirés par la commande :

    python -m silence.editeur.usine
"""
from pathlib import Path

from ..sons import BATTERIE, PREFIXE
from .generateur import generer
from .micro import FORMES


class _Dessin:
    """Petit assistant pour écrire un schéma à la main."""

    def __init__(self, nom, famille, **voix):
        self.schema = {"nom": nom, "famille": famille, "voix": voix or {"mode": "notes", "nombre": 8}, "noeuds": [], "fils": []}

    def __call__(self, type_, x, y, ident=None, **reglages):
        """Pose un micro-module. Une valeur (nœud, sortie) devient un fil."""
        ident = ident or f"n{len(self.schema['noeuds']) + 1}"
        fixes = {}
        for cle, valeur in reglages.items():
            sources = valeur if isinstance(valeur, list) and valeur and isinstance(valeur[0], tuple) else [valeur]
            if isinstance(sources[0], tuple):
                self.schema["fils"] += [[a, s, ident, cle] for a, s in sources]
            else:
                fixes[cle] = valeur
        self.schema["noeuds"].append({"id": ident, "type": type_, "x": 200 * x, "y": 110 * y, "reglages": fixes})
        return lambda sortie="sortie": (ident, sortie)


def synthe():
    d = _Dessin("Synthé polyphonique", "Instruments", mode="notes", nombre=8)
    forme = d("choix", 0, 0, nom="Onde", choix=", ".join(FORMES[:3]), defaut=1)
    boutons = [d("bouton", 0, 2 + i, nom=nom, defaut=v, mini=a, maxi=b, unite=u, courbe=c, groupe="Enveloppe")
               for i, (nom, v, a, b, u, c) in enumerate((
                   ("Attaque", 0.005, 0.001, 5, "s", "log"), ("Déclin", 0.6, 0.005, 10, "s", "log"),
                   ("Soutien", 0.4, 0, 1, "", "lin"), ("Relâche", 0.15, 0.005, 10, "s", "log")))]
    volume = d("bouton", 3, 3, nom="Volume", defaut=0.5, cv=True)
    note = d("note", 1, 1)
    osc = d("oscillateur", 2, 0, hauteur=note("hauteur"), forme=forme())
    env = d("adsr", 2, 2, porte=note("porte"), declenche=note("declenche"),
            **dict(zip(("attaque", "declin", "soutien", "relache"), (b() for b in boutons))))
    fort = d("multiplication", 3, 1, a=env(), b=note("level"))
    voix = d("multiplication", 4, 0, a=osc(), b=fort())
    somme = d("somme_voix", 5, 0, entree=voix())
    gain = d("multiplication", 5, 2, a=volume(), b=0.5)
    final = d("multiplication", 6, 0, a=somme(), b=gain())
    d("sortie_audio", 7, 0, nom="Sortie", entree=final())
    return d.schema


def sampleur():
    d = _Dessin("Sampleur de batterie", "Instruments", mode="sons", nombre=12, titre="Son",
                noms=[b[0].capitalize() for b in BATTERIE], notes=[b[1] for b in BATTERIE], groupes=[b[2] for b in BATTERIE])
    volume = d("bouton", 0, 0, nom="Volume", defaut=0.8, par_voix=True,
               defauts=[0.75, 0.75, 0.55, 0.35, 0.35, 0.35, 0.4, 0.45, 0.5, 0.75, 0.75, 0.75])
    hauteur = d("bouton", 0, 1, nom="Hauteur", defaut=0, mini=-24, maxi=24, unite="demi-tons", par_voix=True)
    pan = d("bouton", 0, 2, nom="Panoramique", defaut=0.5, par_voix=True,
            defauts=[0.5, 0.5, 0.45, 0.65, 0.65, 0.65, 0.35, 0.35, 0.7, 0.3, 0.5, 0.65])
    env = [d("bouton", 0, 3 + i, nom=nom, defaut=v, mini=a, maxi=b, unite=u, courbe=c, par_voix=True)
           for i, (nom, v, a, b, u, c) in enumerate((
               ("Attaque", 0.0005, 0.0005, 2, "s", "log"), ("Déclin", 0.5, 0.005, 10, "s", "log"),
               ("Soutien", 1, 0, 1, "", "lin"), ("Relâche", 0.06, 0.005, 5, "s", "log")))]
    general = d("bouton", 4, 4, nom="Volume général", defaut=0.8, cv=True)
    note = d("note", 1, 0)
    son = d("lecteur", 2, 0, nom="Fichier", par_voix=True, defauts=[PREFIXE + b[0] for b in BATTERIE],
            declenche=note("declenche"), demi_tons=hauteur())
    adsr = d("adsr", 2, 3, porte=note("porte"), declenche=note("declenche"),
             **dict(zip(("attaque", "declin", "soutien", "relache"), (b() for b in env))))
    fort = d("multiplication", 3, 2, a=adsr(), b=note("level"))
    dose = d("multiplication", 3, 1, a=fort(), b=volume())
    voix = d("multiplication", 4, 0, a=son(), b=dose())
    place = d("panoramique", 5, 0, entree=voix(), position=pan())
    for i, (cote, nom) in enumerate((("gauche", "Gauche"), ("droite", "Droite"))):
        somme = d("somme_voix", 6, i, entree=place(cote))
        final = d("multiplication", 7, i, a=somme(), b=general())
        d("sortie_audio", 8, i, nom=nom, entree=final())
    return d.schema


def delay():
    d = _Dessin("Delay", "Effets")
    temps = d("bouton", 0, 2, nom="Temps", defaut=0.35, mini=0.01, maxi=2, unite="s", courbe="log", cv=True)
    retour = d("bouton", 0, 3, nom="Retour", defaut=0.35, mini=0, maxi=0.95, cv=True)
    mix = d("bouton", 0, 4, nom="Mix", defaut=0.3, cv=True)
    doux = d("lissage", 1, 2, entree=temps(), temps=0.08)
    for i, (cote, autre) in enumerate((("Gauche", "d"), ("Droite", "g"))):
        moi = "gd"[i]
        entree = d("entree_audio", 0, i, nom=cote)
        # Le retour passe à l'autre côté : l'écho rebondit de gauche à droite.
        renvoi = d("multiplication", 2, 2 + i, f"renvoi_{moi}", a=(f"echo_{autre}", "sortie"), b=retour())
        echo = d("ligne", 3, i, f"echo_{moi}", entree=[entree(), renvoi()], temps=doux(), maximum=2.1)
        final = d("melange", 4, i, a=entree(), b=echo(), dosage=mix())
        d("sortie_audio", 5, i, nom=cote, entree=final())
    return d.schema


def reverb():
    d = _Dessin("Reverb", "Effets")
    taille = d("bouton", 0, 3, nom="Taille", defaut=0.6, cv=True)
    amorti = d("bouton", 0, 4, nom="Amortissement", defaut=0.35, cv=True)
    mix = d("bouton", 0, 5, nom="Mix", defaut=0.25, cv=True)
    retour = d("plage", 1, 3, entree=taille(), bas=0, haut=1, vers_bas=0.7, vers_haut=0.98)
    amortir = d("multiplication", 1, 4, a=amorti(), b=0.7)
    entrees = [d("entree_audio", 0, i, nom=cote) for i, cote in enumerate(("Gauche", "Droite"))]
    source = d("multiplication", 1, 0, a=[entrees[0](), entrees[1]()], b=0.03)
    for i, cote in enumerate(("Gauche", "Droite")):
        ecart = 0.52 * i  # les deux côtés ont des échos un peu différents
        peignes = [d("peigne", 2, 8 * i + j, entree=source(), retour=retour(), amorti=amortir(), duree=round(ms + ecart, 2))
                   for j, ms in enumerate((25.31, 26.94, 28.96, 30.75, 32.24, 33.81, 35.31, 36.67))]
        suite = [p() for p in peignes]
        for j, ms in enumerate((12.61, 10.0, 7.73, 5.1)):
            suite = d("passe_tout", 3 + j, i, entree=suite, retour=0.5, duree=round(ms + ecart, 2))()
        final = d("melange", 7, i, a=entrees[i](), b=suite, dosage=mix())
        d("sortie_audio", 8, i, nom=cote, entree=final())
    return d.schema


def melangeur():
    d = _Dessin("Mélangeur", "Effets", mode="pistes", nombre=8, titre="Piste")
    gauche = d("entree_audio", 0, 0, nom="Gauche", par_voix=True)
    droite = d("entree_audio", 0, 1, nom="Droite", par_voix=True)
    volume = d("bouton", 0, 2, nom="Volume", defaut=0.8, par_voix=True, cv=True)
    pan = d("bouton", 0, 3, nom="Panoramique", defaut=0.5, par_voix=True)
    envoi = d("bouton", 0, 4, nom="Envoi", defaut=0, par_voix=True)
    # Au centre, chaque côté passe sans changement. Sur le côté, l'autre baisse.
    inverse = d("soustraction", 1, 3, a=1, b=pan())
    bas = d("multiplication", 2, 2, a=inverse(), b=2)
    haut = d("multiplication", 2, 3, a=pan(), b=2)
    limites = [d("plage", 3, 2 + i, entree=x(), bas=0, haut=1, vers_bas=0, vers_haut=1) for i, x in enumerate((bas, haut))]
    for i, (entree, cote) in enumerate(((gauche, "Gauche"), (droite, "Droite"))):
        place = d("multiplication", 4, i, a=entree(), b=limites[i]())
        dose = d("multiplication", 5, i, a=place(), b=volume())
        somme = d("somme_voix", 6, i, entree=dose())
        d("sortie_audio", 7, i, nom=cote, entree=somme())
        part = d("multiplication", 6, 2 + i, a=dose(), b=envoi())
        envois = d("somme_voix", 7, 2 + i, entree=part())
        d("sortie_audio", 8, 2 + i, nom=f"Envoi {cote.lower()}", entree=envois())
    return d.schema


FABRIQUES = {"synthe": synthe, "sampleur": sampleur, "delay": delay, "reverb": reverb, "melangeur": melangeur}
DOSSIER = Path(__file__).parent.parent / "instruments"


def ecrire():
    for nom, fabrique in FABRIQUES.items():
        (DOSSIER / f"{nom}.py").write_text(generer(fabrique()))


if __name__ == "__main__":
    ecrire()
