"""De la musique aux signes d'une partition : durées, silences, altérations, ligatures.

Une portée porte une seule voix. Quand deux notes se chevauchent, la plus longue
est découpée en notes liées : ce qui est écrit reste exactement ce qui est joué.
Aucun code d'interface ici.
"""
from dataclasses import dataclass

from .composition import PAR_TEMPS

_NATURELLES = (0, 2, 4, 5, 7, 9, 11)
_QUINTES = (3, 0, 4, 1, 5, 2, 6)  # fa do sol ré la mi si, en rang de lettre
SOL_BAS, FA_BAS = 37, 25  # pas de la ligne du bas : mi en clé de sol, sol en clé de fa

# Sons de batterie : pas sur la portée (lue comme en clé de sol) et forme de la tête.
PERCUSSION = {
    36: (38, "noire"), 35: (38, "noire"), 38: (42, "noire"), 40: (42, "noire"), 37: (42, "croix"), 42: (46, "croix"),
    46: (46, "cercle"), 44: (36, "croix"), 51: (45, "croix"), 53: (45, "losange"), 49: (47, "croix"),
    41: (40, "noire"), 45: (43, "noire"), 48: (44, "noire")}
_PERCUSSION_USUELLE = {36: 44, 38: 36, 40: 41, 42: 38, 43: 45, 44: 48, 45: 51, 46: 42, 47: 49}


@dataclass(frozen=True)
class Tete:
    source: object  # ce que l'appelant a donné avec la note
    pas: int  # place sur la portée : sept par octave, do = 0
    alteration: int
    signe: bool  # l'altération s'écrit devant la note
    forme: str = "noire"
    liee: bool = False  # se prolonge dans la figure suivante
    suite: bool = False  # prolonge la figure précédente


@dataclass(frozen=True)
class Figure:
    debut: int  # en tics depuis la barre de mesure
    duree: int
    valeur: int  # 1 ronde, 2 blanche, 4 noire, 8 croche… 0 pour une mesure de silence
    points: int = 0
    triolet: bool = False
    tetes: tuple = ()  # vide pour un silence


def alteration_a_la_cle(lettre, armure):
    i = _QUINTES.index(lettre)
    return 1 if i < armure else -1 if i >= 7 + armure else 0


def epeler(hauteur, armure=0):
    """(pas, altération) d'une note MIDI, écrite de la façon la plus courante dans ce ton."""
    q = (hauteur * 7) % 12  # rang dans le cycle des quintes, do = 0
    while q < armure - 3:
        q += 12
    while q > armure + 8:
        q -= 12
    lettre, alteration = _QUINTES[(q + 1) % 7], (q + 1) // 7
    return 7 * ((hauteur - alteration - _NATURELLES[lettre]) // 12) + lettre, alteration


def hauteur_de(pas, armure=0):
    """Note MIDI d'une ligne ou d'un interligne, avec l'altération de l'armure."""
    octave, lettre = divmod(pas, 7)
    return max(0, min(127, 12 * octave + _NATURELLES[lettre] + alteration_a_la_cle(lettre, armure)))


def son_de_batterie(pas):
    """Le son le plus courant à cette hauteur de la portée de batterie."""
    return _PERCUSSION_USUELLE[max(36, min(47, pas if pas in _PERCUSSION_USUELLE else pas + 1))]


# Rythme


def _temps_ternaires(notes, a, b):
    """Un temps est en triolets si ses notes tombent mieux sur des tiers que sur des quarts."""
    ecarts = {}
    for debut, fin, _ in notes:
        for x, poids in ((debut, 2), (fin, 1)):
            if a < x < b and (x - a) % PAR_TEMPS:
                k, p = divmod(x - a, PAR_TEMPS)
                binaire, ternaire = ecarts.get(k, (0, 0))
                pas = 12 if p % 12 == 0 else 24
                ecarts[k] = (binaire + poids * abs(p - round(p / pas) * pas), ternaire + poids * abs(p - round(p / 16) * 16))
    return {k for k, (binaire, ternaire) in ecarts.items() if ternaire < binaire}


def _caler(x, a, ternaires):
    k, p = divmod(x - a, PAR_TEMPS)
    pas = 16 if k in ternaires else 12 if p % 12 == 0 else 24
    return k * PAR_TEMPS + round(p / pas) * pas


_BINAIRES = {384: (1, 0), 288: (2, 1), 192: (2, 0), 144: (4, 1), 96: (4, 0), 72: (8, 1), 48: (8, 0), 36: (16, 1), 24: (16, 0), 12: (32, 0)}
_TERNAIRES = {64: 4, 32: 8, 16: 16}


def _decouper(x, y, ternaires, silence):
    """Découpe une durée en figures qui laissent voir les temps. Donne (début, durée, valeur, points, triolet)."""
    while x < y:
        k, p = divmod(x, PAR_TEMPS)
        if k in ternaires and (p or y < (k + 1) * PAR_TEMPS):
            reste = min(y, (k + 1) * PAR_TEMPS) - x
            d = next((d for d in _TERNAIRES if d <= reste and p % 32 % d == 0), 16)
            yield x, d, _TERNAIRES[d], 0, True
        else:
            butoir = next((t * PAR_TEMPS for t in sorted(ternaires) if x < t * PAR_TEMPS < y), y)
            if silence:
                permis = [d for d in (384, 192, 96, 48, 24, 12) if x % d == 0]
            elif p == 0:
                permis = list(_BINAIRES)
            elif p == 48:
                permis = [96, 48, 24, 12]  # la noire syncopée
            elif p == 24:
                permis = [72, 48, 24, 12]
            else:
                permis = [24, 12] if p % 24 == 0 else [12]
            d = next((d for d in permis if d <= butoir - x), 12)
            valeur, points = _BINAIRES[d]
            yield x, d, valeur, points, False
        x += d


def graver(notes, a, b, armure=0, batterie=False):
    """Les figures d'une mesure [a, b[ pour une portée.

    `notes` est une liste de (début, fin, hauteur, source), en tics du morceau.
    """
    notes = [n for n in notes if n[0] < b and n[1] > a]
    if batterie:
        notes = _frappes(notes, a, b)
    ternaires = _temps_ternaires([n[:3] for n in notes], a, b)
    longueur, tenues = b - a, []
    for debut, fin, hauteur, source in notes:
        x = _caler(max(debut, a), a, ternaires)
        y = longueur if fin >= b else _caler(fin, a, ternaires)
        if x >= longueur:  # jouée juste avant la barre : elle s'écrit au tout dernier moment
            x = longueur - (16 if longueur // PAR_TEMPS - 1 in ternaires else 24)
        tenues.append((x, max(y, x + (16 if x // PAR_TEMPS in ternaires else 12 if x % 24 else 24)), hauteur, source, debut < a, fin > b))
    bornes = sorted({0, longueur, *(min(v, longueur) for t in tenues for v in t[:2])})
    figures, cle = [], {}
    for x, y in zip(bornes, bornes[1:]):
        la = [t for t in tenues if t[0] <= x and t[1] >= y]
        if not la and x == 0 and y == longueur:
            return [Figure(0, longueur, 0)]
        for debut, duree, valeur, points, triolet in _decouper(x, y, ternaires, not la):
            tetes = []
            for x0, y0, hauteur, source, venue, repart in sorted(la, key=lambda t: t[2]):
                suite = debut > x0 or venue
                forme, signe = "noire", False
                if batterie:
                    pas, forme = PERCUSSION.get(hauteur, (42, "losange"))
                    alteration = 0
                else:
                    pas, alteration = epeler(hauteur, armure)
                    if not suite or debut == 0:
                        signe = alteration != cle.get(pas, alteration_a_la_cle(pas % 7, armure)) and not suite
                        cle[pas] = alteration
                fin = debut + duree
                tetes.append(Tete(source, pas, alteration, signe, forme, y0 > fin or (repart and fin == longueur), suite))
            figures.append(Figure(debut, duree, valeur, points, triolet, tuple(sorted(tetes, key=lambda t: t.pas))))
    return figures


def _frappes(notes, a, b):
    """Une frappe s'écrit jusqu'à la suivante, ou jusqu'au prochain temps : sa durée ne veut rien dire."""
    debuts = sorted({n[0] for n in notes if n[0] >= a})
    fins = {d: min(suivant, a + ((d - a) // PAR_TEMPS + 1) * PAR_TEMPS) for d, suivant in zip(debuts, [*debuts[1:], b])}
    return [(d, fins[d], h, s) for d, _, h, s in notes if d in fins]


def ligatures(figures, temps=4):
    """Groupes de croches reliées par une barre : des listes de rangs dans `figures`."""
    par_temps = {}
    for i, f in enumerate(figures):
        k = f.debut // PAR_TEMPS
        groupes = par_temps.setdefault(k, [[]])
        if f.tetes and f.valeur >= 8:
            groupes[-1].append(i)
        elif groupes[-1]:
            groupes.append([])
    if temps % 2 == 0:  # quatre croches de suite se lisent mieux ensemble
        for k in range(0, temps, 2):
            deux = [g for t in (k, k + 1) for g in par_temps.get(t, []) if g]
            simples = [i for g in deux for i in g]
            if len(deux) == 2 and len(simples) == 4 and all(figures[i].duree == PAR_TEMPS // 2 for i in simples):
                par_temps[k], par_temps[k + 1] = [simples], []
    return [g for k in sorted(par_temps) for g in par_temps[k] if len(g) > 1]

