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


# Les instruments planants, pour les morceaux d'exemple.


def _enveloppe(d, note, attaque, declin, soutien, relache):
    """Quatre boutons et leur ADSR. Renvoie (enveloppe dosée par la force de la note, enveloppe seule)."""
    temps = lambda y, nom, v, mini: d("bouton", 0, y, nom=nom, defaut=v, mini=mini, maxi=20, unite="s", courbe="log",  # noqa: E731
                                      groupe="Enveloppe")
    boutons = [temps(6, "Attaque", attaque, 0.001), temps(7, "Déclin", declin, 0.01),
               d("bouton", 0, 8, nom="Soutien", defaut=soutien, groupe="Enveloppe"), temps(9, "Relâche", relache, 0.01)]
    env = d("adsr", 2, 6, porte=note("porte"), declenche=note("declenche"),
            **dict(zip(("attaque", "declin", "soutien", "relache"), (b() for b in boutons))))
    return d("multiplication", 3, 6, a=env(), b=note("level")), env


def _sortie_stereo(d, x, cotes, gain):
    volume = d("bouton", 0, 10, nom="Volume", defaut=0.6, cv=True)
    dose = d("multiplication", x, 10, a=volume(), b=gain)
    for i, (nom, voix) in enumerate(zip(("Gauche", "Droite"), cotes)):
        somme = d("somme_voix", x, i, entree=voix)
        final = d("multiplication", x + 1, i, a=somme(), b=dose())
        d("sortie_audio", x + 2, i, nom=nom, entree=final())


def _disperser(d, note, x, voix, largeur, hz):
    """Chaque note prend sa place entre la gauche et la droite au moment où elle part."""
    promenade = d("lfo", 1, 4, hz=hz, forme=1)
    pris = d("echantillonneur", 2, 4, entree=promenade(), horloge=note("porte"))
    centre = d("soustraction", 3, 4, a=pris(), b=0.5)
    ecart = d("multiplication", 4, 4, a=centre(), b=largeur())
    place = d("addition", 5, 4, a=ecart(), b=0.5)
    pan = d("panoramique", x, 0, entree=voix, position=place())
    return pan("gauche"), pan("droite")


def nappe():
    """Deux dents de scie qui s'écartent, un triangle au centre, et deux filtres qui respirent."""
    d = _Dessin("Nappe orbitale", "Instruments", mode="notes", nombre=16)
    bri = d("bouton", 0, 0, nom="Brillance", defaut=900, mini=100, maxi=8000, unite="Hz", courbe="log", cv=True)
    mouv = d("bouton", 0, 1, nom="Mouvement", defaut=0.6, cv=True)
    des = d("bouton", 0, 2, nom="Désaccord", defaut=0.06, mini=0, maxi=0.5, unite="demi-tons")
    corps = d("bouton", 0, 3, nom="Corps", defaut=0.5)
    note = d("note", 0, 5)
    ampli, env = _enveloppe(d, note, 3.5, 6, 0.8, 5)
    # Le filtre s'ouvre avec la note : l'attaque reste ronde.
    ouvre = d("plage", 3, 7, entree=env(), bas=0, haut=1, vers_bas=0.45, vers_haut=1)
    tri = d("oscillateur", 1, 3, hauteur=note("hauteur"), forme=1)
    centre = d("multiplication", 2, 3, a=tri(), b=corps())
    cotes = []
    for i, (signe, hz) in enumerate(((-1, 0.061), (1, 0.043))):
        onde = d("lfo", 1, i, hz=hz)
        amp = d("multiplication", 2, i + 8, a=onde(), b=mouv())
        cent = d("plage", 3, i + 8, entree=amp(), bas=0, haut=1, vers_bas=0.6, vers_haut=2.4)
        base = d("multiplication", 4, i + 8, a=bri(), b=cent())
        coup = d("multiplication", 4, i + 4, a=base(), b=ouvre())
        ec = d("multiplication", 1, i + 5, a=des(), b=signe)
        o = d("oscillateur", 2, i, hauteur=note("hauteur"), demi_tons=ec(), forme=3)
        f = d("filtre", 4, i, entree=[o(), centre()], coupure=coup(), resonance=0.22)
        cotes.append(d("multiplication", 5, i, a=f("grave"), b=ampli())())
    _sortie_stereo(d, 6, cotes, 0.16)
    return d.schema


def cloches():
    """Trois sinus : le corps, l'octave, et un éclat presque faux qui meurt tout de suite."""
    d = _Dessin("Cloches d'étoiles", "Instruments", mode="notes", nombre=10)
    eclat = d("bouton", 0, 0, nom="Éclat", defaut=0.35)
    largeur = d("bouton", 0, 1, nom="Largeur", defaut=0.8)
    note = d("note", 0, 5)
    ampli, _ = _enveloppe(d, note, 0.006, 6, 0, 3.5)
    court = d("adsr", 2, 8, porte=note("porte"), declenche=note("declenche"), attaque=0.002, declin=1.1, soutien=0, relache=0.6)
    part = d("multiplication", 3, 8, a=court(), b=eclat())
    o1 = d("oscillateur", 2, 0, hauteur=note("hauteur"), forme=2)
    o2 = d("oscillateur", 2, 1, hauteur=note("hauteur"), demi_tons=12.04, forme=2)
    o3 = d("oscillateur", 2, 2, hauteur=note("hauteur"), demi_tons=30.86, forme=2)
    m2 = d("multiplication", 3, 1, a=o2(), b=0.3)
    m3 = d("multiplication", 3, 2, a=o3(), b=part())
    voix = d("multiplication", 4, 0, a=[o1(), m2(), m3()], b=ampli())
    _sortie_stereo(d, 6, _disperser(d, note, 5, voix(), largeur, 0.37), 0.4)
    return d.schema


def signal():
    """Une seule voix qui glisse d'une note à l'autre, avec un vibrato qui arrive tard."""
    d = _Dessin("Signal lointain", "Instruments", mode="notes", nombre=1)
    gliss = d("bouton", 0, 0, nom="Glissé", defaut=0.12, mini=0.001, maxi=2, unite="s", courbe="log")
    vib = d("bouton", 0, 1, nom="Vibrato", defaut=0.14, mini=0, maxi=1, unite="demi-tons")
    air = d("bouton", 0, 2, nom="Air", defaut=0.15)
    note = d("note", 0, 5)
    ampli, env = _enveloppe(d, note, 1.1, 4, 0.75, 2.5)
    haut = d("lissage", 1, 0, entree=note("hauteur"), temps=gliss())
    onde = d("lfo", 1, 1, hz=4.6)
    c = d("plage", 2, 1, entree=onde(), bas=0, haut=1, vers_bas=-1, vers_haut=1)
    tard = d("lissage", 2, 4, entree=env(), temps=1.2)
    v = d("multiplication", 3, 1, a=c(), b=vib())
    vv = d("multiplication", 3, 4, a=v(), b=tard())
    o1 = d("oscillateur", 4, 0, hauteur=haut(), demi_tons=vv(), forme=2)
    o2 = d("oscillateur", 4, 1, hauteur=haut(), demi_tons=vv(), forme=1)
    m = d("melange", 5, 0, a=o1(), b=o2(), dosage=0.35)
    b = d("bruit", 4, 3)
    f = d("filtre", 5, 3, entree=b(), coupure=2200, resonance=0.5)
    fa = d("multiplication", 6, 3, a=f("bande"), b=air())
    voix = d("multiplication", 6, 0, a=[m(), fa()], b=ampli())
    _sortie_stereo(d, 7, (voix(), voix()), 0.4)
    return d.schema


def souffle():
    """Du bruit dans deux filtres très résonants qui se promènent lentement."""
    d = _Dessin("Souffle cosmique", "Instruments", mode="notes", nombre=3)
    coup = d("bouton", 0, 0, nom="Couleur", defaut=420, mini=60, maxi=6000, unite="Hz", courbe="log", cv=True)
    res = d("bouton", 0, 1, nom="Résonance", defaut=0.86)
    vit = d("bouton", 0, 2, nom="Dérive", defaut=0.05, mini=0.005, maxi=2, unite="Hz", courbe="log")
    note = d("note", 0, 5)
    ampli, _ = _enveloppe(d, note, 7, 5, 0.85, 8)
    cotes = []
    for i, r in enumerate((1, 1.37)):
        v = d("multiplication", 1, i, a=vit(), b=r)
        onde = d("lfo", 2, i, hz=v())
        k = d("plage", 3, i, entree=onde(), bas=0, haut=1, vers_bas=0.5, vers_haut=2.6)
        c = d("multiplication", 4, i, a=coup(), b=k())
        b = d("bruit", 3, i + 3)
        f = d("filtre", 5, i, entree=b(), coupure=c(), resonance=res())
        cotes.append(d("multiplication", 6, i, a=f("bande"), b=ampli())())
    _sortie_stereo(d, 7, cotes, 0.3)
    return d.schema


def perles():
    """Une corde pincée dans du verre : le filtre se referme aussitôt la note partie."""
    d = _Dessin("Perles de verre", "Instruments", mode="notes", nombre=16)
    brillance = d("bouton", 0, 0, nom="Brillance", defaut=1800, mini=200, maxi=9000, unite="Hz", courbe="log", cv=True)
    largeur = d("bouton", 0, 1, nom="Largeur", defaut=0.7)
    grain = d("bouton", 0, 2, nom="Grain", defaut=0.25)
    note = d("note", 0, 5)
    ampli, _ = _enveloppe(d, note, 0.004, 1.8, 0, 1.2)
    pince = d("adsr", 2, 8, porte=note("porte"), declenche=note("declenche"), attaque=0.003, declin=0.7, soutien=0, relache=0.5)
    force = d("multiplication", 3, 8, a=pince(), b=note("level"))
    ouvre = d("plage", 3, 9, entree=force(), bas=0, haut=1, vers_bas=0.25, vers_haut=2)
    coupure = d("multiplication", 4, 8, a=brillance(), b=ouvre())
    triangle = d("oscillateur", 1, 0, hauteur=note("hauteur"), forme=1)
    scie = d("oscillateur", 1, 1, hauteur=note("hauteur"), demi_tons=0.05, forme=3)
    corps = d("melange", 2, 0, a=triangle(), b=scie(), dosage=grain())
    filtre = d("filtre", 3, 0, entree=corps(), coupure=coupure(), resonance=0.3)
    voix = d("multiplication", 4, 0, a=filtre("grave"), b=ampli())
    _sortie_stereo(d, 6, _disperser(d, note, 5, voix(), largeur, 0.23), 0.65)
    return d.schema


def choeur():
    """Des voix sans paroles : trois filtres étroits imitent la bouche, qui va lentement de « ou » à « a »."""
    d = _Dessin("Chœur de glace", "Instruments", mode="notes", nombre=12)
    voyelle = d("bouton", 0, 0, nom="Voyelle", defaut=0.35, cv=True)
    mouvement = d("bouton", 0, 1, nom="Mouvement", defaut=0.4)
    vibrato = d("bouton", 0, 2, nom="Vibrato", defaut=0.1, mini=0, maxi=1, unite="demi-tons")
    largeur = d("bouton", 0, 3, nom="Largeur", defaut=0.9)
    note = d("note", 0, 5)
    ampli, _ = _enveloppe(d, note, 2.5, 5, 0.85, 4)
    lent = d("lfo", 1, 1, hz=0.057)
    part = d("multiplication", 2, 1, a=lent(), b=mouvement())
    bouche = d("addition", 3, 1, a=voyelle(), b=part())
    tremble = d("lfo", 1, 2, hz=5.1)
    centre = d("plage", 2, 2, entree=tremble(), bas=0, haut=1, vers_bas=-1, vers_haut=1)
    haut = d("multiplication", 3, 2, a=centre(), b=vibrato())
    bas = d("soustraction", 3, 3, a=-0.05, b=haut())  # deux chanteurs qui ne tremblent pas ensemble
    source = [d("oscillateur", 4, 2 + i, hauteur=note("hauteur"), demi_tons=x(), forme=3)() for i, x in enumerate((haut, bas))]
    formants = []
    for i, (ou, a, force) in enumerate(((320, 720, 0.5), (780, 1150, 0.35), (2300, 2700, 0.1))):
        place = d("plage", 4, 6 + i, entree=bouche(), bas=0, haut=1, vers_bas=ou, vers_haut=a)
        f = d("filtre", 5, 6 + i, entree=source, coupure=place(), resonance=0.88)
        formants.append(d("multiplication", 6, 6 + i, a=f("bande"), b=force)())
    voix = d("multiplication", 7, 0, a=formants, b=ampli())
    _sortie_stereo(d, 9, _disperser(d, note, 8, voix(), largeur, 0.31), 0.12)
    return d.schema


FABRIQUES = {"synthe": synthe, "sampleur": sampleur, "delay": delay, "reverb": reverb, "melangeur": melangeur,
             "nappe": nappe, "cloches": cloches, "signal": signal, "souffle": souffle, "perles": perles, "choeur": choeur}
DOSSIER = Path(__file__).parent.parent / "instruments"


def ecrire():
    for nom, fabrique in FABRIQUES.items():
        (DOSSIER / f"{nom}.py").write_text(generer(fabrique()))


if __name__ == "__main__":
    ecrire()
