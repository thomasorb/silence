"""Écrit les morceaux d'exemple.

    python -m silence.exemples.ecrire

Les temps sont en noires. Une note s'écrit (début, durée, hauteur, force).
"""
from ..catalogue import Catalogue
from ..pilote.composition import PAR_TEMPS, Clip, Composition, Morceau, NoteBoucle, _numero
from ..rack import Rack
from . import TITRES, chemin


class Ouvrage:
    """Un morceau en train de s'écrire, et le rack qui le joue."""

    def __init__(self, nom, tempo, temps=4, armure=0):
        self.nom, self.tempo, self.temps = nom, float(tempo), temps
        self.m = Morceau(temps=temps, armure=armure)
        self.rack = Rack(Catalogue())
        self.pistes, self.boucles = {}, {}

    # Rack

    def monter(self, voix, echo, reverb):
        """Branche chaque voix au mélangeur. Celles qui ont `echo` y passent d'abord, toutes ensemble.

        `voix` : (piste, clé, type, nom, réglages, niveau, envoi, passe par l'écho).
        """
        r = self.rack
        appareils = []
        for i, (piste, cle, type_, nom, reglages, *_) in enumerate(voix, 1):
            a = r.ajouter(type_, nom)
            a.canal = i
            self._regler(a, reglages)
            appareils.append(a)
            self.m, self.pistes[piste] = self.m.ajouter_piste(piste, i, cle)
        delay = r.ajouter("delay", "Écho")
        melangeur, vide, sortie = r.ajouter("melangeur"), r.ajouter("reverb", "Grand vide"), r.ajouter("sortie")
        self._regler(delay, echo)
        self._regler(vide, {**reverb, "mix": 1.0})
        par_echo = False
        for i, (a, (*_, niveau, envoi, vers_echo)) in enumerate(zip(appareils, voix), 1):
            for cote in ("gauche", "droite"):
                prise = f"sortie_{cote}" if any(s.cle == f"sortie_{cote}" for s in a.classe.sorties) else "sortie"
                if vers_echo:
                    r.relier(a.id, prise, delay.id, f"entree_{cote}")
                    if not par_echo:
                        r.relier(delay.id, f"sortie_{cote}", melangeur.id, f"entree_{cote}_{i}")
                else:
                    r.relier(a.id, prise, melangeur.id, f"entree_{cote}_{i}")
            par_echo |= vers_echo
            self._regler(melangeur, {f"volume_{i}": niveau, f"envoi_{i}": envoi})
        for cote in ("gauche", "droite"):
            r.relier(melangeur.id, f"sortie_{cote}", sortie.id, f"entree_{cote}")
            r.relier(melangeur.id, f"sortie_envoi_{cote}", vide.id, f"entree_{cote}")
            r.relier(vide.id, f"sortie_{cote}", sortie.id, f"entree_{cote}")

    @staticmethod
    def _regler(appareil, reglages):
        for cle, valeur in reglages.items():
            appareil.regler(cle, valeur)
        appareil.positions[:] = appareil.cibles

    # Musique

    def boucle(self, piste, nom, places, mesures, notes):
        """Pose une boucle à chaque mesure de `places`. Le même nom, sur la même piste, reprend la même boucle."""
        duree = round(mesures * self.temps * PAR_TEMPS)
        places = [round(p * self.temps * PAR_TEMPS) for p in places]
        ident = self.boucles.get((piste, nom))
        if ident is None:
            self.m, clip = self.m.nouvelle_boucle(self.pistes[piste], places.pop(0), duree)
            ident = self.boucles[piste, nom] = self.m.clip(clip).boucle
            self.m = self.m.changer_boucle(ident, nom=nom).changer_notes(ident, neuves=[
                NoteBoucle(round(t * PAR_TEMPS), round(d * PAR_TEMPS), n, v) for t, d, n, v in notes])
        if places:
            self.m = self.m.poser([Clip(_numero(), self.pistes[piste], ident, p, duree) for p in places])

    def accords(self, mesure, suite):
        self.m, _ = self.m.ecrire_accords(mesure * self.temps * PAR_TEMPS, suite)

    def enregistrer(self):
        c = Composition()
        c.ouvrir(self.m, self.tempo)
        self.rack.enregistrer(chemin(self.nom), {
            "pilote": {"grille": None, "tempo": self.tempo, "style": "swing", "tours": 0, "niveaux": {}, "volume": 80},
            "composition": c.vers_dict(), "mode": "boucles"})


def ouvrir_du_grave(hauteurs, duree, ecart, force=0.62):
    """Un accord qui s'ouvre du grave vers l'aigu, une note tous les `ecart` temps. La plus haute ressort un peu."""
    return [(ecart * i, duree - ecart * i, n, force + 0.04 * (i == len(hauteurs) - 1)) for i, n in enumerate(hauteurs)]


def derive_orbitale():
    """32 mesures à 60. Des accords lydiens qui montent par tierces mineures."""
    o = Ouvrage("derive-orbitale", 60, armure=2)
    o.monter((
        ("Nappe", "piano", "nappe", None, dict(volume=0.7), 0.8, 0.55, False),
        ("Basse", "fa", "synthe", "Basse profonde", dict(onde=1, attaque=2.0, declin=6, soutien=0.75, relache=3.0, volume=0.6), 0.65, 0.12, False),
        ("Cloches", "sol", "cloches", None, dict(volume=0.55), 0.7, 0.8, True),
        ("Signal", "sol", "signal", None, dict(volume=0.45), 0.38, 0.9, False),
        ("Souffle", "sol", "souffle", None, dict(volume=0.75), 0.95, 0.6, False),
    ), echo=dict(temps=0.75, retour=0.55, mix=0.42), reverb=dict(taille=0.93, amortissement=0.5))
    for tour in (0, 16):
        o.accords(tour, "D^7#11 | D^7#11 | F^7#11 | F^7#11 | Ab^7#11 | Ab^7#11 | E-9 | A7sus | "
                        "Bb^7#11 | Bb^7#11 | G-9 | G-9 | Eb^7#11 | Eb^7#11 | A7sus | A7sus")
    for nom, p, n, hauteurs in (
            ("Ré lydien", 0, 2, (54, 57, 61, 64, 68)), ("Fa lydien", 2, 2, (55, 57, 60, 64, 71)), ("La♭ lydien", 4, 2, (55, 58, 60, 63, 74)),
            ("Mi mineur", 6, 1, (55, 59, 62, 66, 74)), ("La suspendu", 7, 1, (55, 57, 62, 64, 71)), ("Si♭ lydien", 8, 2, (53, 57, 62, 64, 72)),
            ("Sol mineur", 10, 2, (53, 58, 62, 65, 69)), ("Mi♭ lydien", 12, 2, (55, 58, 62, 65, 69)), ("Retour", 14, 2, (55, 59, 62, 64, 69))):
        o.boucle("Nappe", nom, (p, p + 16), n, ouvrir_du_grave(hauteurs, 4 * n, 0.25 * n))
    for nom, places, n, note, force in (
            ("Ré tenu", (0, 16), 4, 38, 0.7), ("La♭", (4, 20), 2, 32, 0.7), ("Mi", (6, 22), 1, 40, 0.6), ("La court", (7, 23), 1, 33, 0.7),
            ("Si♭", (24,), 2, 34, 0.7), ("Sol", (10, 26), 2, 31, 0.7), ("Mi♭", (12, 28), 2, 39, 0.7), ("La", (14, 30), 2, 33, 0.7)):
        o.boucle("Basse", nom, places, n, [(0, 4 * n, note, force)])
    for nom, p, n, notes in (
            ("Étoiles ré", 0, 2, ((1.5, 80, 0.6), (2.25, 85, 0.4), (5, 88, 0.5))), ("Étoiles fa", 2, 2, ((1, 83, 0.6), (2.5, 88, 0.4), (5.5, 79, 0.45))),
            ("Étoiles la♭", 4, 2, ((1.5, 86, 0.6), (3, 84, 0.45), (6, 79, 0.4))), ("Étoiles mi", 6, 1, ((1, 90, 0.4), (2.5, 83, 0.5))),
            ("Étoiles la", 7, 1, ((1, 88, 0.5), (3, 86, 0.35))), ("Étoiles si♭", 8, 2, ((4.5, 88, 0.5), (5.25, 84, 0.35))),
            ("Étoiles sol", 10, 2, ((2, 81, 0.5), (6.5, 77, 0.4))), ("Étoiles mi♭", 12, 2, ((1, 81, 0.5), (1.75, 86, 0.4), (5.5, 89, 0.5))),
            ("Étoiles retour", 14, 2, ((1, 88, 0.45), (3.5, 83, 0.4), (6, 81, 0.3)))):
        o.boucle("Cloches", nom, (p, p + 16), n, [(t, 1, h, f) for t, h, f in notes])
    # Premier tour : les notes communes. Second tour : un thème, qui monte lui aussi par tierces mineures.
    o.boucle("Signal", "Fil commun", (1,), 7, [(0, 10, 69, 0.5), (10, 9, 72, 0.5), (19, 7, 67, 0.5)])
    for nom, p, (a, b, c, d) in (("Thème ré", 16, (69, 76, 73, 68)), ("Thème fa", 18, (72, 79, 76, 71)), ("Thème la♭", 20, (75, 82, 79, 74))):
        o.boucle("Signal", nom, (p,), 2, [(0, 1.5, a, 0.5), (1.5, 3.5, b, 0.62), (5, 1, c, 0.55), (6, 2, d, 0.5)])
    o.boucle("Signal", "Sommet", (22,), 2, [(0, 2.5, 78, 0.6), (2.5, 1.5, 74, 0.5), (4, 3.5, 76, 0.5)])
    o.boucle("Signal", "Chute", (24,), 8, [
        (1, 2, 72, 0.45), (3, 4.5, 76, 0.5), (8, 2, 74, 0.5), (10, 5, 69, 0.5), (16, 1.5, 70, 0.5), (17.5, 4, 77, 0.55), (21.5, 2, 74, 0.5),
        (24, 3, 76, 0.45), (27, 3.5, 71, 0.4)])
    o.boucle("Souffle", "Vent", (6, 22), 5, [(0, 16, 60, 0.6)])
    o.boucle("Souffle", "Brume", (0, 16), 3, [(0, 8, 60, 0.35)])
    return o


def les_anneaux():
    """120 mesures à trois temps, à 72 : cinq minutes. Des perles tournent, chaque accord dure deux mesures."""
    o = Ouvrage("les-anneaux", 72, temps=3, armure=1)
    o.monter((
        ("Nappe", "piano", "nappe", None, dict(volume=0.7, brillance=750, attaque=2.2, relache=4), 0.8, 0.5, False),
        ("Basse", "fa", "synthe", "Basse profonde", dict(onde=1, attaque=0.9, declin=5, soutien=0.7, relache=2.0, volume=0.6), 0.6, 0.1, False),
        ("Perles", "sol", "perles", None, dict(volume=0.85), 0.95, 0.6, True),
        ("Cloches", "sol", "cloches", None, dict(volume=0.6), 0.95, 0.6, True),
        ("Signal", "sol", "signal", None, dict(volume=0.45, attaque=0.7), 0.36, 0.85, False),
        ("Chœur", "sol", "choeur", None, dict(volume=0.75), 0.75, 0.7, False),
        ("Souffle", "sol", "souffle", None, dict(volume=0.6, couleur=700), 0.8, 0.6, False),
    ), echo=dict(temps=0.625, retour=0.45, mix=0.35), reverb=dict(taille=0.88, amortissement=0.45))
    # nom : (symbole, basse, nappe, perles du grave vers l'aigu, cloches)
    A = {
        "Mi mineur": ("E-9", 40, (55, 59, 62, 66, 71), (64, 67, 71, 74, 78, 79, 83), (90, 83)),
        "Do lydien": ("C^7#11", 36, (55, 59, 64, 66, 71), (64, 67, 71, 74, 76, 78, 83), (90, 86)),
        "Sol majeur": ("G^9", 43, (54, 59, 62, 66, 69), (62, 67, 69, 71, 74, 78, 83), (93, 86)),
        "Ré sur fa♯": ("D69/F#", 42, (54, 57, 59, 64, 69), (62, 66, 69, 71, 74, 76, 81), (88, 81)),
        "La mineur": ("A-9", 45, (55, 60, 64, 67, 71), (64, 67, 71, 72, 76, 79, 83), (91, 84)),
        "Si suspendu": ("B7sus", 35, (54, 57, 59, 64, 69), (64, 66, 69, 71, 76, 78, 81), (88, 83)),
        "La♭ lydien": ("Ab^7#11", 32, (55, 58, 60, 63, 74), (63, 67, 70, 72, 74, 79, 82), (91, 86)),
        "Mi♭ majeur": ("Eb^9", 39, (55, 58, 62, 65, 74), (62, 65, 67, 70, 74, 77, 82), (89, 86)),
        "Do mineur": ("C-9", 36, (55, 58, 62, 63, 70), (63, 67, 70, 72, 74, 79, 82), (91, 84)),
        "Ré suspendu": ("D7sus", 38, (55, 57, 60, 62, 69), (62, 67, 69, 72, 74, 79, 81), (93, 86)),
        "Si mineur": ("B-9", 35, (54, 57, 61, 62, 69), (62, 66, 69, 71, 73, 78, 81), (90, 85)),
        "Do mineur sixte": ("C-69", 36, (55, 57, 60, 63, 74), (63, 67, 69, 72, 74, 79, 81), (91, 87)),
    }
    couplet = ("Mi mineur", "Do lydien", "Sol majeur", "Ré sur fa♯")
    reponse = ("Mi mineur", "Do lydien", "La mineur", "Si suspendu")
    ailleurs = ("La♭ lydien", "Mi♭ majeur", "Do mineur", "Ré suspendu")
    envol = ("Sol majeur", "Si mineur", "Do lydien", "La mineur")
    sommet = ("Mi mineur", "Ré sur fa♯", "Do lydien", "Do mineur sixte")
    vide = ("Do lydien", "Do lydien", "Si suspendu", "Si suspendu")
    formes = (couplet, couplet, reponse, couplet, reponse, ailleurs, ailleurs, vide, couplet, envol, sommet, ailleurs, couplet, reponse, vide)
    # Ce que jouent les perles dans chaque section : rien, quelques gouttes, l'anneau, l'anneau haut.
    perles = "gouttes anneau anneau anneau anneau gouttes anneau rien gouttes haut haut anneau anneau gouttes gouttes".split()
    # Douze croches par accord, en groupes de cinq : l'accent ne retombe jamais au même endroit.
    motifs = {"anneau": (0, 2, 4, 1, 3, 5, 2, 4, 6, 3, 5, 4), "haut": (0, 3, 5, 2, 4, 6, 3, 5, 6, 4, 2, 5)}
    for s, forme in enumerate(formes):
        o.accords(8 * s, " | ".join(f"{A[x][0]} | %" for x in forme))
        for k, nom in enumerate(forme):
            _, basse, nappe, tour, cloches = A[nom]
            p = (8 * s + 2 * k,)
            if s:
                o.boucle("Nappe", nom, p, 2, ouvrir_du_grave(nappe, 6, 0.25))
            if s >= 2 and formes[s] is not vide and s != 13:
                o.boucle("Basse", nom, p, 2, [(0, 5.75, basse, 0.7)])
            if perles[s] == "gouttes":
                o.boucle("Perles", f"Gouttes, {nom}", p, 2, [(t, 0.5, tour[i], f) for t, i, f in ((0, 1, 0.5), (1.5, 4, 0.4), (4, 6, 0.32))])
            elif perles[s] != "rien":
                o.boucle("Perles", f"{perles[s].capitalize()}, {nom}", p, 2, [
                    (0.5 * j, 0.45, tour[i], 0.58 if j % 5 == 0 else 0.36 + 0.04 * (j % 3)) for j, i in enumerate(motifs[perles[s]])])
            if s in (2, 4, 5, 7, 9, 11, 13, 14):
                o.boucle("Cloches", nom, p, 2, [(1, 1, cloches[0], 0.45), (3.5, 1, cloches[1], 0.35)])
            if s in (5, 6, 9, 10, 11):
                o.boucle("Chœur", nom, p, 2, ouvrir_du_grave([n + 12 if n < 60 else n for n in nappe[-3:]], 6, 0, 0.5))
    # Le thème : une quinte qui s'ouvre, puis redescend.
    theme = [(0, 2, 71, 0.5), (2, 4, 78, 0.6), (6, 3, 76, 0.55), (9, 3, 71, 0.45), (12, 2, 74, 0.5), (14, 4, 81, 0.62), (18, 3, 78, 0.55), (21, 2.5, 76, 0.45)]
    suite = [(0, 2, 71, 0.5), (2, 4, 78, 0.6), (6, 2, 79, 0.58), (8, 4, 78, 0.55), (12, 3, 76, 0.5), (15, 3, 72, 0.5), (18, 5, 76, 0.5)]
    o.boucle("Signal", "Thème", (24, 96), 8, theme)
    o.boucle("Signal", "Réponse", (32,), 8, suite)
    o.boucle("Signal", "Ailleurs", (48, 88), 8, [
        (0, 3, 75, 0.5), (3, 3, 74, 0.45), (6, 4, 77, 0.58), (10, 2, 74, 0.5), (12, 3, 75, 0.5), (15, 3, 79, 0.58), (18, 4, 81, 0.6), (22, 2, 79, 0.5)])
    o.boucle("Signal", "Envol", (72,), 8, [
        (0, 2, 74, 0.55), (2, 4, 83, 0.66), (6, 3, 81, 0.6), (9, 3, 78, 0.52), (12, 2, 79, 0.55), (14, 4, 78, 0.58), (18, 3, 76, 0.5), (21, 3, 83, 0.62)])
    o.boucle("Signal", "Sommet", (80,), 8, [
        (0, 4, 83, 0.66), (4, 2, 78, 0.55), (6, 3, 81, 0.6), (9, 3, 76, 0.52), (12, 3, 74, 0.52), (15, 3, 78, 0.56), (18, 6, 75, 0.55)])
    o.boucle("Souffle", "Vent", (0, 54, 106), 10, [(0, 26, 60, 0.6)])
    return o


def ocean_sous_la_glace():
    """60 mesures à 48 : cinq minutes. Un sonar, un battement, des voix, et une lumière au milieu."""
    o = Ouvrage("ocean-sous-la-glace", 48, armure=-1)
    o.monter((
        ("Nappe", "piano", "nappe", None, dict(volume=0.62, brillance=420, attaque=4, relache=5, mouvement=0.8), 0.75, 0.5, False),
        ("Basse", "fa", "synthe", "Basse profonde", dict(onde=1, attaque=2.5, declin=6, soutien=0.8, relache=3.0, volume=0.6), 0.6, 0.1, False),
        ("Battement", "fa", "synthe", "Battement", dict(onde=2, attaque=0.012, declin=0.5, soutien=0, relache=0.3, volume=1.0), 0.9, 0.2, False),
        ("Sonar", "sol", "cloches", "Sonar", dict(volume=0.6, eclat=0.08, largeur=0.4), 0.8, 0.8, True),
        ("Bulles", "sol", "perles", "Bulles", dict(volume=0.55, brillance=1300, grain=0.1, largeur=1.0), 0.8, 0.8, True),
        ("Baleine", "sol", "signal", "Baleine", dict(volume=0.5, glisse=0.38, vibrato=0.22, attaque=1.4), 0.34, 0.9, False),
        ("Chœur", "sol", "choeur", None, dict(volume=0.65, voyelle=0.2, mouvement=0.6, attaque=3.5), 0.75, 0.75, False),
        ("Souffle", "sol", "souffle", None, dict(volume=0.7, couleur=260, derive=0.03), 0.95, 0.5, False),
    ), echo=dict(temps=1.25, retour=0.6, mix=0.45), reverb=dict(taille=0.96, amortissement=0.55))
    A = {
        "Ré mineur": ("D-9", 38, (53, 57, 60, 64, 69), (69, 72, 76, 77, 81)),
        "Si♭ lydien": ("Bb^7#11", 34, (53, 57, 62, 64, 72), (69, 72, 74, 76, 81)),
        "Sol mineur": ("G-9", 31, (53, 58, 62, 65, 69), (70, 74, 77, 81, 82)),
        "Mi♭ lydien": ("Eb^7#11", 39, (55, 58, 62, 65, 69), (70, 74, 77, 79, 81)),
        "Fa majeur": ("F^9", 41, (55, 57, 60, 64, 72), (69, 72, 76, 79, 84)),
        "La suspendu": ("A9sus", 33, (55, 57, 62, 64, 71), (69, 74, 76, 79, 83)),
        "Sol♭ lydien": ("Gb^7#11", 30, (53, 58, 60, 61, 68), (68, 70, 72, 77, 80)),
        "Ré♭ majeur": ("Db^9", 37, (53, 56, 60, 63, 68), (68, 72, 75, 77, 80)),
        "Si♭ mineur": ("Bb-9", 34, (53, 56, 60, 61, 68), (68, 72, 73, 77, 80)),
        "Do suspendu": ("C7sus", 36, (53, 55, 58, 62, 70), (70, 74, 77, 79, 82)),
        "Do majeur": ("C69", 36, (55, 57, 62, 64, 72), (67, 69, 74, 76, 79)),
    }
    abysse = ("Ré mineur", "Si♭ lydien", "Sol mineur", "Mi♭ lydien")
    courant = ("Ré mineur", "Fa majeur", "Sol mineur", "La suspendu")
    faille = ("Sol♭ lydien", "Ré♭ majeur", "Si♭ mineur", "Do suspendu")
    lumiere = ("Fa majeur", "Ré mineur", "Si♭ lydien", "Do majeur")
    fond = ("Ré mineur", "Si♭ lydien", "Ré mineur", "La suspendu")
    p = 0
    for s, forme in enumerate((("Ré mineur", "Ré mineur"), abysse, courant, abysse, faille, lumiere, courant, fond)):
        o.accords(p, " | ".join(f"{A[x][0]} | %" for x in forme))
        for nom in forme:
            _, basse, nappe, bulles = A[nom]
            if s:
                o.boucle("Nappe", nom, (p,), 2, ouvrir_du_grave(nappe, 8, 0.5))
            if s and not (s == 7 and p >= 56):
                o.boucle("Basse", nom, (p,), 2, [(0, 7.75, basse, 0.7)])
            if 1 <= s <= 6 and s != 4:
                o.boucle("Battement", nom, (p,), 2, [(t, 0.3, basse + 12 if basse < 36 else basse, f)
                                                     for t, f in ((0, 0.7), (0.75, 0.45), (4, 0.62), (4.75, 0.4))])
            if s in (2, 4, 5, 6):
                o.boucle("Chœur", nom, (p,), 2, ouvrir_du_grave([n + 12 if n < 60 else n for n in nappe[1:4]], 8, 0, 0.5))
            if s in (1, 3, 5, 6):  # une grappe de bulles qui remonte
                o.boucle("Bulles", nom, (p,), 2, [(5 + 0.25 * i, 0.25, n, 0.5 - 0.07 * i) for i, n in enumerate(bulles)])
            p += 2
    o.boucle("Sonar", "Écho lointain", (0, 2, 4, 8, 12, 16, 20, 24, 52, 54, 56, 58), 2, [(1, 1, 81, 0.6)])
    o.boucle("Sonar", "Lueurs", (36, 40), 4, [(1, 1, 84, 0.5), (3.5, 1, 91, 0.35), (9, 1, 86, 0.5), (11.5, 1, 88, 0.35)])
    o.boucle("Baleine", "Appel", (20,), 8, [
        (2, 3, 69, 0.55), (5, 4, 76, 0.62), (10, 3, 74, 0.55), (13, 3, 72, 0.5), (17, 3, 70, 0.52), (20, 4, 77, 0.62), (25, 3, 74, 0.5), (28, 3, 69, 0.45)])
    o.boucle("Baleine", "Faille", (28,), 8, [
        (0, 3, 70, 0.5), (3, 5, 77, 0.6), (8, 3, 75, 0.55), (11, 4, 72, 0.5), (16, 3, 73, 0.52), (19, 4, 80, 0.62), (24, 3, 79, 0.58), (27, 5, 74, 0.5)])
    o.boucle("Baleine", "Lumière", (36,), 8, [
        (0, 3, 72, 0.55), (3, 5, 79, 0.65), (8, 3, 76, 0.55), (11, 4, 81, 0.66), (16, 2, 84, 0.66), (18, 3, 81, 0.6), (21, 3, 76, 0.52),
        (24, 3, 79, 0.55), (27, 4, 74, 0.5)])
    o.boucle("Baleine", "Redescente", (44,), 8, [
        (0, 4, 77, 0.55), (4, 3, 76, 0.5), (8, 4, 72, 0.5), (12, 3, 69, 0.45), (16, 3, 70, 0.48), (19, 4, 74, 0.52), (24, 4, 76, 0.5), (28, 3, 69, 0.42)])
    o.boucle("Baleine", "Seule", (55,), 3, [(0, 3, 69, 0.4), (3, 5, 64, 0.38)])
    o.boucle("Souffle", "Courant", (0, 26, 50), 8, [(0, 22, 60, 0.6)])
    return o


ECRITS = {"derive-orbitale": derive_orbitale, "les-anneaux": les_anneaux, "ocean-sous-la-glace": ocean_sous_la_glace}

if __name__ == "__main__":
    for nom in TITRES:
        ECRITS[nom]().enregistrer()
