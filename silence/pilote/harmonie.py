"""Accords de jazz : lecture des symboles et choix des notes."""
import re
from dataclasses import dataclass
from functools import lru_cache

NOTES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
QUALITE = r"(?:\*[^*]*\*|(?:sus|alt|add\d|[-+^ho]|[b#]?\d+)*)"
MOTIF = re.compile(rf"([A-GW])([b#]?)({QUALITE})(?:/([A-G])([b#]?))?")
# Écritures courantes, ramenées à celles d'iReal Pro
_ECRITURES = (("maj", "^"), ("Maj", "^"), ("M", "^"), ("Δ", "^"), ("min", "-"), ("mi", "-"), ("ø", "h"), ("°", "o"),
              ("dim", "o"), ("aug", "+"), ("♭", "b"), ("♯", "#"))


@dataclass(frozen=True)
class Accord:
    fondamentale: int  # 0 = do … 11 = si
    qualite: str
    basse: int
    texte: str

    @property
    def intervalles(self):
        """Tierce, quinte, septième et extension, en demi-tons depuis la fondamentale."""
        return _intervalles(self.qualite)

    @property
    def gamme(self):
        """Notes de passage permises, en demi-tons depuis la fondamentale."""
        return _gamme(self.qualite)

    @property
    def guides(self):
        """Notes de l'accord sans extension : fondamentale, tierce, quinte, septième."""
        t, q, s, _ = self.intervalles
        return (0, t, q, s)


def lire_accord(texte):
    """« F-7/Bb » devient un Accord. Renvoie None si le symbole est inconnu."""
    propre = texte.strip()
    for a, b in _ECRITURES:
        propre = propre.replace(a, b)
    propre = re.sub(r"^([A-G][b#]?)m", r"\1-", propre)
    propre = re.sub(r"-7b5", "h7", propre).replace("(", "").replace(")", "")
    propre = re.sub(r"\^$", "^7", propre)
    trouve = MOTIF.fullmatch(propre)
    if not trouve or trouve[1] == "W":
        return None
    return accord_depuis(trouve)


def _hauteur(lettre, alteration):
    return (NOTES[lettre] + {"b": -1, "#": 1, "": 0}[alteration]) % 12


def accord_depuis(trouve, precedent=None):
    """Construit l'accord d'une correspondance de MOTIF. W reprend l'accord précédent."""
    basse = _hauteur(trouve[4], trouve[5]) if trouve[4] else None
    if trouve[1] == "W":
        if precedent is None or basse is None:
            return precedent
        lettre = f"{trouve[4]}{trouve[5]}"
        return Accord(precedent.fondamentale, precedent.qualite, basse, f"{precedent.texte.split('/')[0]}/{lettre}")
    f = _hauteur(trouve[1], trouve[2])
    return Accord(f, trouve[3].strip("*"), f if basse is None else basse, trouve[0].replace("*", ""))


@lru_cache(maxsize=None)
def _intervalles(q):
    mineur = q.startswith("-")
    if q.startswith("o"):
        return 3, 6, 9, 12
    if q.startswith("h") or "-7b5" in q:
        return 3, 6, 10, 12  # la neuvième sonnerait faux dans le mode : on double la fondamentale
    if q.startswith("2"):
        return 4, 7, 9, 14
    tierce = 3 if mineur else 5 if "sus" in q and "add3" not in q else 4
    quinte = 7
    if "+" in q or "#5" in q:
        quinte = 8
    elif "b13" in q or "b6" in q or "alt" in q:
        quinte = 8
    elif "b5" in q:
        quinte = 6
    if "^" in q:
        septieme = 11
    elif q in ("", "-", "+", "5", "add9") or "6" in q.replace("b6", ""):
        septieme = 9
    elif q == "-b6":
        septieme = 12
    else:
        septieme = 10
    neuvieme = 14
    if "#9" in q or "alt" in q:
        neuvieme = 15
    elif "b9" in q:
        neuvieme = 13
    elif "#11" in q:
        neuvieme = 18
    return tierce, quinte, septieme, neuvieme


@lru_cache(maxsize=None)
def _gamme(q):
    t, quinte, s, n = _intervalles(q)
    if q.startswith("o"):
        return 0, 2, 3, 5, 6, 8, 9, 11
    if t == 3 and quinte == 6:
        return 0, 1, 3, 5, 6, 8, 10
    if t == 3:
        return (0, 2, 3, 5, 7, 9, 11) if s == 11 else (0, 2, 3, 5, 7, 9, 10)
    if s == 10 and n in (13, 15):
        return 0, 1, 3, 4, 6, 8, 10
    quarte = 6 if s == 11 or "#11" in q else 5
    return tuple(sorted({0, 2, 4, quarte, quinte, 9, 10 if s == 10 else 11}))


def voicing(accord, precedent=None, bas=50, haut=76, centre=62):
    """Quatre notes sans fondamentale, au plus près du voicing précédent."""
    t, q, s, n = accord.intervalles
    if s == 10 and t == 4 and q == 7 and n == 14:
        q = 9  # sur un accord de dominante, la treizième remplace la quinte
    classes = []
    for i in (t, q, s, n):
        c = (accord.fondamentale + i) % 12
        if c not in classes:
            classes.append(c)
    if accord.qualite == "5":
        classes = [accord.fondamentale, (accord.fondamentale + 7) % 12]
    meilleur, moindre = None, 1e9
    for depart in range(bas, bas + 14):
        if depart % 12 not in classes:
            continue
        # Empile les notes de bas en haut, en position serrée.
        ordre = sorted(classes, key=lambda c: (c - depart) % 12)
        notes = [depart + (c - depart) % 12 for c in ordre]
        if notes[-1] > haut:
            continue
        cout = abs(sum(notes) / len(notes) - centre) * 0.6
        if precedent:
            cout += sum(min(abs(a - b) for b in precedent) for a in notes)
        cout += sum(3 for a, b in zip(notes, notes[1:]) if b - a == 1 and a == notes[0])  # frottement dans le grave
        if cout < moindre:
            meilleur, moindre = notes, cout
    return meilleur


# Couleurs : quelles notes montrer sous un accord

GAMMES = {
    "majeur": (0, 2, 4, 5, 7, 9, 11), "dorien": (0, 2, 3, 5, 7, 9, 10), "phrygien": (0, 1, 3, 5, 7, 8, 10),
    "lydien": (0, 2, 4, 6, 7, 9, 11), "mixolydien": (0, 2, 4, 5, 7, 9, 10), "mineur naturel": (0, 2, 3, 5, 7, 8, 10),
    "locrien": (0, 1, 3, 5, 6, 8, 10), "mineur harmonique": (0, 2, 3, 5, 7, 8, 11), "mineur mélodique": (0, 2, 3, 5, 7, 9, 11),
    "phrygien majeur": (0, 1, 4, 5, 7, 8, 10), "lydien dominant": (0, 2, 4, 6, 7, 9, 10), "altéré": (0, 1, 3, 4, 6, 8, 10),
    "demi-ton ton": (0, 1, 3, 4, 6, 7, 9, 10), "ton demi-ton": (0, 2, 3, 5, 6, 8, 9, 11), "par tons": (0, 2, 4, 6, 8, 10),
    "pentatonique majeur": (0, 2, 4, 7, 9), "pentatonique mineur": (0, 3, 5, 7, 10), "blues": (0, 3, 5, 6, 7, 10)}
_DEGRES = ("fondamentale", "neuvième bémol", "neuvième", "tierce mineure", "tierce majeure", "quarte", "quinte diminuée", "quinte",
           "quinte augmentée", "sixte", "septième mineure", "septième majeure")


@dataclass(frozen=True)
class Couleur:
    """Les notes d'un accord et de sa gamme, de 0 (do) à 11 (si)."""

    fondamentale: int
    accord: frozenset
    gamme: frozenset  # avec les notes de l'accord
    nom: str  # de la gamme, vide si elle n'en a pas

    def role(self, note):
        """2 : note de l'accord, 1 : note de la gamme, 0 : étrangère."""
        return 2 if note % 12 in self.accord else 1 if note % 12 in self.gamme else 0

    def degre(self, note):
        """« tierce majeure », « neuvième »… par rapport à l'accord."""
        i = (note - self.fondamentale) % 12
        if i == 3 and {(self.fondamentale + 3) % 12, (self.fondamentale + 4) % 12} <= self.accord:
            return "neuvième augmentée"
        if i == 9 and {(self.fondamentale + x) % 12 for x in (3, 6, 9)} <= self.accord:
            return "septième diminuée"
        return _DEGRES[i]


def notes_ecrites(q):
    """Ce que dit le symbole, sans rien ajouter : « C » n'a pas de septième."""
    if q == "5":
        return {0, 7}
    t, quinte, s, _ = _intervalles(q)
    if "alt" not in q and "+" not in q and "#5" not in q and quinte == 8:
        quinte = 7  # la treizième bémol s'ajoute à la quinte
    notes = {0, 2 if "sus2" in q else t, quinte}
    if q.startswith("2"):
        notes.add(2)
    septieme = q[:1] == "h" or "^" in q or "alt" in q
    for ajoute, alteration, nombre in re.findall(r"(add)?([b#]?)(69|\d+)", q):
        d = {"b": -1, "#": 1, "": 0}[alteration]
        if nombre in ("6", "69"):
            notes.add(9 + d)
        if nombre in ("9", "69", "13") and not (nombre == "13" and d):
            notes.add(2 + (d if nombre == "9" else 0))
        if nombre == "11":
            notes.add(5 + d)
        if nombre == "13":
            notes.add(9 + d)
        septieme |= not ajoute and not d and nombre in ("7", "9", "11", "13")
    return notes | {s} if septieme else notes


@lru_cache(maxsize=1024)
def couleur_de(texte, armure=0, choix=""):
    """La couleur d'un accord écrit, ou None. `choix` est une clé de GAMMES.

    Sans choix : la gamme du ton si l'accord en fait partie, sinon le mineur
    harmonique du ton relatif (le mi 7 d'un morceau en do), sinon la gamme
    habituelle de ce type d'accord.
    """
    a = lire_accord(texte)
    if a is None:
        return None
    f = a.fondamentale
    accord = frozenset((f + i) % 12 for i in notes_ecrites(a.qualite)) | {a.basse}
    if choix in GAMMES:
        gamme = {(f + i) % 12 for i in GAMMES[choix]}
    else:
        tonique = 7 * armure % 12
        tons = ({(tonique + i) % 12 for i in GAMMES["majeur"]}, {(tonique + 9 + i) % 12 for i in GAMMES["mineur harmonique"]})
        propre = GAMMES["demi-ton ton"] if "b9" in a.qualite and _intervalles(a.qualite)[1] == 7 else a.gamme
        gamme = next((g for g in tons if accord <= g), {(f + i) % 12 for i in propre})
    relative = tuple(sorted((n - f) % 12 for n in gamme))
    return Couleur(f, accord, frozenset(gamme) | accord, next((nom for nom, g in GAMMES.items() if g == relative), ""))
