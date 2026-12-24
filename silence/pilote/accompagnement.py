"""Batterie, basse et piano écrits à partir d'une grille.

Un style est une description : ajouter un style, c'est ajouter une entrée à
STYLES. Les positions sont en temps dans la mesure. Une croche « en l'air »
s'écrit .5 : le swing la retarde ensuite.
"""
import random
import re
from dataclasses import dataclass, field

from .grille import Mesure
from .harmonie import voicing

CANAL_PIANO, CANAL_BASSE, CANAL_BATTERIE = 1, 2, 10
PARTIES = {"Piano": CANAL_PIANO, "Basse": CANAL_BASSE, "Batterie": CANAL_BATTERIE}

(CAISSE, GROSSE_CAISSE, RIMSHOT, CHARLESTON, PIED, OUVERTE, RIDE, CLOCHE, CRASH, TOM_BAS, TOM_MEDIUM, TOM_AIGU) = (
    38, 36, 37, 42, 44, 46, 51, 53, 49, 41, 45, 48)
_BASSE_MIN, _BASSE_MAX = 28, 50  # du mi grave au ré au-dessus de la portée


@dataclass(frozen=True)
class Note:
    debut: float  # en temps depuis le début du tour
    duree: float
    canal: int
    note: int
    level: float


@dataclass(frozen=True)
class Style:
    nom: str
    temps: int = 4
    tempo: int = 120
    swing: float = 0.5  # place de la croche en l'air : 0.5 droite, 0.67 ternaire
    # Pour chaque son, une ou plusieurs mesures de (position, level).
    batterie: dict = field(default_factory=dict)
    basse: str = "marche"  # marche, deux, ou une liste de (position, degré, durée)
    piano: tuple = ()  # une mesure tirée au sort parmi (position, durée)
    fantomes: float = 0.0  # chance d'une ponctuation de caisse claire par croche en l'air
    level: float = 1.0


def _tous(positions, level):
    return tuple((p, level) for p in positions)


_ACCORDS_SWING = (
    ((0, 1.3), (1.5, 0.4)), ((0.5, 0.4), (2.5, 0.9)), ((1.5, 1.2),), ((0, 0.4), (2.5, 1.2)), ((1, 0.4), (2.5, 0.4)),
    ((0, 2.8),), ((1.5, 0.4), (3.5, 0.9)), ((3.5, 0.9),),
)

STYLES = {
    "swing": Style(
        "Swing", tempo=140, swing=0.66, basse="marche", piano=_ACCORDS_SWING, fantomes=0.16,
        batterie={
            RIDE: (((0, .62), (1, .78), (1.5, .5), (2, .62), (3, .78), (3.5, .5)),),
            PIED: (_tous((1, 3), .6),), GROSSE_CAISSE: (_tous((0, 1, 2, 3), .2),)}),
    "ballade": Style(
        "Ballade", tempo=66, swing=0.62, basse="deux", level=0.8, fantomes=0.04,
        piano=(((0, 3.8),), ((0, 1.9), (2, 1.9)), ((0, 2.4), (2.5, 1.4)), ((0.5, 3.3),)),
        batterie={
            RIDE: (((0, .5), (1, .55), (2, .5), (3, .55)), ((0, .5), (1, .55), (1.5, .3), (2, .5), (3, .55), (3.5, .3))),
            PIED: (_tous((1, 3), .5),), GROSSE_CAISSE: (((0, .22),),)}),
    "bossa": Style(
        "Bossa nova", tempo=130, basse=((0, "f", 1.4), (1.5, "q", .45), (2, "q", 1.4), (3.5, "f", .45)),
        piano=(((0, .9), (1.5, .9), (3, .7)), ((0.5, .9), (2, .4), (3.5, .9)), ((0, 1.4), (2.5, 1.2)), ((1, .4), (2.5, .9))),
        batterie={
            CHARLESTON: (((0, .6), (.5, .35), (1, .5), (1.5, .35), (2, .6), (2.5, .35), (3, .5), (3.5, .35)),),
            GROSSE_CAISSE: (((0, .6), (1.5, .4), (2, .6), (3.5, .4)),),
            RIMSHOT: (_tous((0, 1.5, 3), .6), _tous((1, 2.5), .6)), PIED: (_tous((1, 3), .4),)}),
    "valse": Style(
        "Valse jazz", temps=3, tempo=150, swing=0.65, basse="marche", fantomes=0.1,
        piano=(((0, 1.4), (1.5, .9)), ((1, .4), (2, .4)), ((0, 2.7),), ((1.5, 1.2),), ((0.5, .4), (2, .7))),
        batterie={
            RIDE: (((0, .72), (1, .6), (1.5, .42), (2, .6)), ((0, .72), (1, .6), (2, .6), (2.5, .42))),
            PIED: (((1, .55),),), GROSSE_CAISSE: (((0, .4),),)}),
    "rock": Style(
        "Croches droites", tempo=110, basse=((0, "f", 1.4), (1.5, "f", .45), (2, "f", 1.4), (3.5, "q", .45)),
        piano=(((0, 1.9), (2, 1.9)), ((0, 1.4), (1.5, 2.3)), ((0, 3.8),)),
        batterie={
            CHARLESTON: (((0, .6), (.5, .4), (1, .6), (1.5, .4), (2, .6), (2.5, .4), (3, .6), (3.5, .4)),),
            GROSSE_CAISSE: (((0, .8), (2, .7), (2.5, .6)), ((0, .8), (1.5, .55), (2, .7))),
            CAISSE: (_tous((1, 3), .7),)}),
}


def style_pour(grille):
    """Style le plus proche de celui qui est écrit sur la grille."""
    nom = grille.style.lower()
    trois = sum(m.temps in (3, 6) for m in grille.mesures) * 2 > len(grille.mesures)
    if trois or "waltz" in nom or "valse" in nom:
        return "valse"
    for motif, style in (("ballad", "ballade"), (r"swing|bop|blues|jazz", "swing"),
                         ("bossa|samba|latin|afro|afoxe|bolero|cha|rumba|mambo|calypso", "bossa"),
                         ("rock|pop|funk|even|soul|r ?& ?b|country|reggae|hip|slow", "rock")):
        if re.search(motif, nom):
            return style
    return "swing"


def tempo_pour(grille):
    if grille.tempo:
        return grille.tempo
    nom = grille.style.lower()
    if "ballad" not in nom:
        for motif, tempo in (("up tempo|fast", 210), ("medium up", 170), ("medium slow|slow", 100)):
            if re.search(motif, nom):
                return tempo
    return STYLES[style_pour(grille)].tempo


def _croches(motif, temps, style):
    """Adapte un motif à une mesure plus courte ou plus longue."""
    for tour in range(0, temps, style.temps):
        for p, *reste in motif:
            if p + tour < temps:
                yield p + tour, *reste


class Musiciens:
    """Écrit les notes tour après tour. La même graine redonne les mêmes notes."""

    def __init__(self, grille, style, graine=1, tempo=120):
        self.grille = grille
        self.style = STYLES[style] if isinstance(style, str) else style
        self._hasard = random.Random(graine)
        self._basse = 40
        self._voicing = None
        # Plus c'est rapide, plus les croches s'égalisent.
        self.regler_tempo(tempo)

    def regler_tempo(self, tempo):
        s = self.style.swing
        self._swing = 0.5 + (s - 0.5) * max(0.25, min(1.0, 1.5 - tempo / 280)) if s > 0.5 else 0.5

    def tour(self, dernier=False):
        """Un tour de grille. Renvoie (notes, départs), avec un départ (temps, mesure) par mesure jouée."""
        forme = self.grille.forme(dernier)
        mesures = [self.grille.mesures[i] for i in forme]
        if dernier:
            finale = self._accord_final(mesures)
            mesures.append(Mesure(temps=mesures[-1].temps, accords=[(0, finale)]))
            forme.append(forme[-1])
        departs, t = [], 0
        for i, m in zip(forme, mesures):
            departs.append((t, i))
            t += m.temps
        self.duree = t
        fin = departs[-1][0] if dernier else t
        accords = self._accords(mesures, departs)
        notes = [*self._jouer_batterie(mesures, departs, fin), *self._jouer_basse(accords, fin),
                 *self._jouer_piano(mesures, departs, accords, fin)]
        if dernier:
            notes += self._final(fin, mesures[-1].temps, finale)
        notes = [n for n in notes if n.level > 0]
        notes.sort(key=lambda n: n.debut)
        return notes, departs

    def _accord_final(self, mesures):
        """Une grille qui finit sur une dominante se résout sur son premier accord."""
        premier = next((a for m in mesures for _, a in m.accords if a), None)
        dernier = next((a for m in reversed(mesures) for _, a in reversed(m.accords) if a), None)
        if dernier and dernier.intervalles[0] == 4 and dernier.intervalles[2] == 10:
            return premier
        return dernier

    def _swinguer(self, t):
        entier = t // 1
        f = t - entier
        return entier + (f * 2 * self._swing if f < 0.5 else self._swing + (f - 0.5) * 2 * (1 - self._swing))

    def _note(self, debut, duree, canal, note, level, flou=0.008):
        h = self._hasard
        place = self._swinguer(debut)
        fin = self._swinguer(debut + duree)
        level = level * self.style.level * h.uniform(0.92, 1.08)
        return Note(max(0.0, place + h.uniform(-flou, flou)), max(0.05, fin - place), canal, note, min(1.0, level))

    @staticmethod
    def _accords(mesures, departs):
        """Fusionne les mesures : liste de (début, fin, accord), sans répéter un accord tenu."""
        suite = []
        for m, (t, _) in zip(mesures, departs):
            for k, (p, a) in enumerate(m.accords):
                fin = m.accords[k + 1][0] if k + 1 < len(m.accords) else m.temps
                suite.append((t + p, t + fin, a))
        return suite

    # Batterie

    def _jouer_batterie(self, mesures, departs, fin):
        style, h = self.style, self._hasard
        for n, (m, (t, _)) in enumerate(zip(mesures, departs)):
            if t >= fin:
                return
            if n == 0:
                yield self._note(t, 1, CANAL_BATTERIE, CRASH, 0.45)
            suivante = mesures[n + 1] if n + 1 < len(mesures) else None
            relance = m.temps >= 3 and (suivante is None or suivante.section or departs[n + 1][0] >= fin or n % 8 == 7)
            coupure = m.temps - 1.5 if relance and style.level >= 1 else m.temps
            for son, motifs in style.batterie.items():
                for p, level in _croches(motifs[n % len(motifs)], m.temps, style):
                    if p < coupure or son in (PIED, GROSSE_CAISSE):
                        yield self._note(t + p, 0.25, CANAL_BATTERIE, son, level)
            if coupure < m.temps:
                sons = h.choice(((CAISSE, CAISSE, CAISSE), (CAISSE, TOM_AIGU, TOM_BAS), (TOM_AIGU, TOM_MEDIUM, TOM_BAS)))
                for k, son in enumerate(sons):
                    yield self._note(t + coupure + 0.5 * k, 0.25, CANAL_BATTERIE, son, 0.42 + 0.1 * k)
                continue
            for demi in range(m.temps):
                if h.random() < style.fantomes:
                    son = CAISSE if h.random() < 0.75 else GROSSE_CAISSE
                    yield self._note(t + demi + 0.5, 0.25, CANAL_BATTERIE, son, h.uniform(0.18, 0.5))

    # Basse

    @staticmethod
    def _proche(classe, voisin):
        """La note de cette classe la plus proche de `voisin`, dans l'étendue de la basse."""
        return min((n for n in range(_BASSE_MIN, _BASSE_MAX + 1) if n % 12 == classe % 12), key=lambda n: abs(n - voisin))

    def _jouer_basse(self, accords, fin):
        accords = [a for a in accords if a[0] < fin]
        for k, (debut, arrivee, accord) in enumerate(accords):
            if accord is None:
                continue
            suivant = next((a for _, _, a in accords[k + 1:] if a), accords[0][2] or accord)
            motif = self.style.basse
            if motif == "marche":
                yield from self._marcher(debut, int(arrivee - debut), accord, suivant, k and accords[k - 1][2] == accord)
            elif motif == "deux":
                yield from self._deux(debut, int(arrivee - debut), accord, suivant)
            else:
                for p, degre, duree in _croches(motif, int(arrivee - debut), self.style):
                    quinte = accord.fondamentale + accord.intervalles[1]
                    n = self._proche(accord.basse if degre == "f" else quinte, 38 if degre == "f" else self._basse)
                    self._basse = n
                    yield self._note(debut + p, min(duree, arrivee - debut - p), CANAL_BASSE, n, 0.75 if p % 2 == 0 else 0.62)

    def _marcher(self, debut, temps, accord, suivant, tenu):
        h = self._hasard
        cible = self._proche(suivant.basse, self._basse)
        classes = {(accord.fondamentale + i) % 12 for i in accord.guides}
        gamme = {(accord.fondamentale + i) % 12 for i in accord.gamme}
        for b in range(temps):
            if b == 0 and not tenu:
                centre = self._basse if 31 <= self._basse <= 46 else 38
                n = self._proche(accord.basse, centre)
                cible = self._proche(suivant.basse, n)
            elif b == temps - 1 and suivant != accord:
                # La dernière note amène l'accord suivant, par demi-ton, par ton ou par sa quinte.
                choix = [cible - 1, cible + 1, cible - 1, cible + 1]
                choix += [x for x in (cible - 2, cible + 2) if x % 12 in gamme]
                choix.append(cible + 7 if cible < 40 else cible - 5)
                possibles = [x for x in choix if _BASSE_MIN <= x <= _BASSE_MAX and x != self._basse]
                n = min(possibles, key=lambda x: abs(x - self._basse) * 0.35 + h.uniform(0, 2.2))
            else:
                reste = max(1, temps - 1 - b)
                vise = self._basse + (cible - self._basse) / (reste + 1) + h.choice((-4, -2, 2, 4))

                def cout(x):
                    c = abs(x - vise) + h.uniform(0, 1.5)
                    c += 0 if x % 12 in classes else 1.2 if b % 2 else 4
                    return c + (9 if x == self._basse else 0) + max(0, abs(x - self._basse) - 7)

                n = min((x for x in range(_BASSE_MIN, _BASSE_MAX + 1) if x % 12 in gamme | classes), key=cout)
            yield self._note(debut + b, 0.92, CANAL_BASSE, n, 0.8 if b % 2 == 0 else 0.74)
            if h.random() < 0.06 and self.style.swing > 0.5:  # une croche étouffée relance la ligne
                yield self._note(debut + b + 0.5, 0.25, CANAL_BASSE, n, 0.42)
            self._basse = n

    def _deux(self, debut, temps, accord, suivant):
        h = self._hasard
        for b in range(0, temps, 2):
            if b % 4 == 0:
                n = self._proche(accord.basse, 38 if abs(self._basse - 38) > 7 else self._basse)
            else:
                n = self._proche(accord.fondamentale + accord.intervalles[1], self._basse)
            self._basse = n
            duree = min(2, temps - b)
            liaison = duree == 2 and b + 2 >= temps and suivant != accord and h.random() < 0.4
            yield self._note(debut + b, 1.4 if liaison else duree * 0.95, CANAL_BASSE, n, 0.75)
            if liaison:
                voisin = max(_BASSE_MIN, self._proche(suivant.basse, n) + h.choice((-1, 1)))
                yield self._note(debut + b + 1.5, 0.45, CANAL_BASSE, voisin, 0.6)

    # Piano

    def _jouer_piano(self, mesures, departs, accords, fin):
        h = self._hasard
        for m, (t, _) in zip(mesures, departs):
            if t >= fin:
                return
            motif = list(_croches(h.choice(self.style.piano), m.temps, self.style))
            joues = {self._accord_a(accords, t + p) for p, _ in motif}
            # Aucun accord de la grille ne doit passer inaperçu.
            motif += [(p, 0.9) for p, a in m.accords if a and a not in joues]
            motif.sort()
            for k, (p, duree) in enumerate(motif):
                accord = self._accord_a(accords, t + p)
                if accord is None or t + p >= fin:
                    continue
                if k + 1 < len(motif):
                    duree = min(duree, motif[k + 1][0] - p - 0.05)
                duree = min(duree, max(0.3, fin - t - p))
                self._voicing = voicing(accord, self._voicing)
                level = h.uniform(0.42, 0.58)
                debut = h.uniform(-0.008, 0.008)
                for i, n in enumerate(self._voicing):
                    x = self._note(t + p, duree, CANAL_PIANO, n, level * (1.12 if i == len(self._voicing) - 1 else 0.95), 0.004)
                    yield Note(max(0.0, x.debut + debut), x.duree, x.canal, x.note, x.level)

    @staticmethod
    def _accord_a(accords, t):
        """Accord à jouer au temps t. Une croche en l'air anticipe l'accord du temps suivant."""
        t = t + 0.5 if t % 1 else t
        for debut, fin, a in accords:
            if debut <= t < fin:
                return a
        return accords[-1][2]

    def _final(self, t, temps, accord):
        yield self._note(t, temps, CANAL_BATTERIE, CRASH, 0.6)
        yield self._note(t, temps, CANAL_BATTERIE, GROSSE_CAISSE, 0.6)
        if accord:
            yield self._note(t, temps, CANAL_BASSE, self._proche(accord.basse, 34), 0.8)
            for n in voicing(accord, self._voicing):
                yield self._note(t, temps, CANAL_PIANO, n, 0.5)
