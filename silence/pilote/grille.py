"""Lecture des grilles : liens iReal Pro, fichiers exportés, ou texte tapé à la main."""
import html
import re
from dataclasses import dataclass, field
from urllib.parse import unquote

from .harmonie import MOTIF, accord_depuis, lire_accord

_PREFIXE = "1r34LbKcu7"
_MESURES_MAX = 2000


class ErreurGrille(Exception):
    """Erreur à montrer telle quelle dans l'interface."""


@dataclass
class Mesure:
    temps: int = 4
    accords: list = field(default_factory=list)  # (temps de départ, Accord ou None pour N.C.)
    section: str = ""
    ouvre: bool = False
    ferme: bool = False
    fin: int = 0  # numéro de la « maison » (1re fois, 2e fois…)
    segno: bool = False
    coda: str = ""  # "avant" ou "apres" : place du signe dans la mesure
    fine: bool = False
    texte: str = ""


@dataclass
class Grille:
    titre: str
    mesures: list
    compositeur: str = ""
    style: str = ""
    tonalite: str = ""
    tempo: int = 0
    source: str = ""

    def forme(self, derniere=False):
        """Numéros des mesures dans l'ordre où elles se jouent.

        Sans indication D.C. ou D.S., la coda n'est jouée qu'au dernier tour.
        """
        return _derouler(self.mesures, derniere)


def _remettre_en_ordre(s):
    """Défait le mélange de caractères des liens irealb://."""
    resultat = []
    while len(s) > 50:
        bloc, s = list(s[:50]), s[50:]
        if len(s) >= 2:
            for i in [*range(5), *range(10, 24)]:
                bloc[i], bloc[49 - i] = bloc[49 - i], bloc[i]
        resultat.append("".join(bloc))
    return "".join(resultat) + s


def lire_ireal(texte):
    """Trouve toutes les grilles dans un lien iReal Pro ou un fichier HTML exporté."""
    liens = re.findall(r"""irealb(?:ook)?://[^"'<>\s]+""", texte)
    if not liens and re.match(r"\s*irealb(ook)?://", texte):
        liens = [texte.strip()]
    if not liens:
        raise ErreurGrille("Aucun lien iReal Pro trouvé.")
    grilles, echecs = [], []
    for lien in liens:
        ancien = lien.startswith("irealbook")
        contenu = unquote(html.unescape(lien).split("://", 1)[1])
        for morceau in [contenu] if ancien else contenu.split("==="):
            champs = [c for c in re.split("=+", morceau) if c.strip()]
            try:
                g = _lire_ancien(champs) if ancien else _lire_morceau(champs)
            except ErreurGrille as e:
                echecs.append(str(e))
                continue
            if g:
                g.source = lien if ancien else f"irealb://{morceau}"
                grilles.append(g)
    if not grilles:
        raise ErreurGrille(echecs[0] if echecs else "Ce lien ne contient aucune grille.")
    return grilles


def _lire_morceau(champs):
    rang = next((i for i, c in enumerate(champs) if c.startswith(_PREFIXE)), None)
    if rang is None:
        return None  # nom de la liste, à la fin du lien
    titre = champs[0]
    musique = _remettre_en_ordre(champs[rang][len(_PREFIXE):])
    musique = musique.replace("Kcl", "| x").replace("LZ", " |").replace("XyQ", "   ")
    nombres = [int(c) for c in champs[rang + 1:] if c.isdigit()]
    return Grille(
        titre, _mesures(musique, titre), champs[1] if rang > 1 else "", champs[2] if rang > 2 else "",
        champs[3] if rang > 3 else "", nombres[0] if nombres and 30 <= nombres[0] <= 400 else 0)


def _lire_ancien(champs):
    if len(champs) < 5:
        raise ErreurGrille("Ce lien iReal est incomplet.")
    return Grille(champs[0], _mesures(champs[-1], champs[0]), champs[1], champs[2], champs[3])


_JETONS = re.compile(
    rf"(?P<texte><[^>]*>)|(?P<alt>\([^)]*\))|(?P<section>\*[A-Za-z])|(?P<mesure>T\d\d)|(?P<maison>N\d)"
    rf"|(?P<barre>[\[\]{{}}|Z])|(?P<accord>{MOTIF.pattern})|(?P<signe>[SQxrnpfUYsl])|(?P<vide>\s)|(?P<autre>.)", re.S)


def _mesures(musique, titre):
    mesures = []
    en_cours, cases = Mesure(), []
    temps, precedent = 4, None

    def fermer():
        nonlocal en_cours, cases, precedent
        contenu = [c for c in cases if c != " "]
        if not contenu:  # une barre sans rien derrière : garde les signes pour la suite
            return
        en_cours.temps = temps
        if contenu[0] == "x" or contenu[0] == "r":
            recul = 1 if contenu[0] == "x" else 2
            if len(mesures) < recul:
                raise ErreurGrille(f"« {titre} » commence par une reprise de mesure.")
            copies = [list(m.accords) for m in mesures[-recul:]]
            en_cours.accords = copies[0]
            mesures.append(en_cours)
            if recul == 2:
                mesures.append(Mesure(temps=temps, accords=copies[1]))
        else:
            en_cours.accords = _placer(cases, temps, precedent)
            mesures.append(en_cours)
        sonnants = [a for _, a in mesures[-1].accords if a]
        precedent = sonnants[-1] if sonnants else precedent
        en_cours, cases = Mesure(), []

    dernier = None
    for j in _JETONS.finditer(musique):
        genre, texte = j.lastgroup, j[0]
        # lastgroup donne un sous-groupe de MOTIF pour les accords
        if j["accord"] is not None:
            dernier = accord_depuis(MOTIF.match(texte), dernier)
            cases.append(dernier if dernier else "p")
        elif genre == "barre":
            ferme = texte in "}"
            avant = len(mesures)
            if ferme and any(c != " " for c in cases):
                en_cours.ferme = True
            fermer()
            if ferme and len(mesures) == avant and mesures:
                mesures[-1].ferme = True
            if texte == "{":
                en_cours.ouvre = True
        elif genre == "section":
            en_cours.section = {"i": "Intro", "v": "Couplet"}.get(texte[1], texte[1])
        elif genre == "mesure":
            temps = 12 if texte == "T12" else int(texte[1])
        elif genre == "maison":
            en_cours.fin = int(texte[1])
        elif genre == "texte":
            propre = re.sub(r"^\*\d\d", "", texte[1:-1]).strip()
            en_cours.texte = f"{en_cours.texte} {propre}".strip()
            if propre.lower().startswith("fine"):
                en_cours.fine = True
        elif genre == "signe":
            if texte == "S":
                en_cours.segno = True
            elif texte == "Q":
                en_cours.coda = "apres" if any(c != " " for c in cases) else "avant"
            elif texte in "xrnp":
                cases.append(texte)
        elif genre == "vide":
            cases.append(" ")
    fermer()
    if not mesures:
        raise ErreurGrille(f"« {titre} » ne contient aucune mesure lisible.")
    return mesures


def _placer(cases, temps, precedent):
    """Répartit les cases d'une mesure sur ses temps."""
    while len(cases) > temps and cases[-1] == " ":
        cases = cases[:-1]
    while len(cases) > temps and cases[0] == " ":
        cases = cases[1:]
    pleines = [c for c in cases if c != " "]
    if len(cases) != temps:
        if len(cases) < temps or len(cases) % temps:
            cases = pleines  # mesure resserrée : on partage également
    accords, occupe = [], set()
    for i, c in enumerate(cases):
        if c in (" ", "p"):
            continue
        t = i * temps // len(cases)
        while t in occupe and t < temps - 1:
            t += 1
        if t in occupe:
            continue
        occupe.add(t)
        accords.append((t, None if c == "n" else c))
    if not accords or accords[0][0] > 0:
        accords.insert(0, (0, precedent))
    return accords


def _derouler(mesures, derniere):
    texte = " ".join(m.texte for m in mesures).lower()
    saut = next((i for i, m in enumerate(mesures) if re.search(r"d\.? ?[cs]\.?", m.texte.lower())), None)
    codas = [i for i, m in enumerate(mesures) if m.coda]
    debut_coda = codas[1] if len(codas) > 1 else None
    segno = next((i for i, m in enumerate(mesures) if m.segno), 0)
    ordre, i, passe, debut, apres_saut = [], 0, 1, 0, False
    vers_coda = derniere and saut is None and debut_coda is not None
    maisons = _maisons(mesures)
    while i < len(mesures):
        if len(ordre) > _MESURES_MAX:
            raise ErreurGrille("Les reprises de cette grille ne se terminent jamais.")
        m = mesures[i]
        if debut_coda is not None and i == debut_coda and saut is None and not derniere:
            break
        if m.ouvre and i != debut:
            debut, passe = i, 1
        if m.fin:
            voulue = maisons[i][-1] if apres_saut else min(passe, maisons[i][-1])
            if m.fin != voulue:
                suivante = next((k for k in range(i + 1, len(mesures)) if mesures[k].fin == voulue), None)
                if suivante is not None:
                    i = suivante
                    continue
        dernier_tour = vers_coda and passe >= 2 or vers_coda and not any(x.ferme for x in mesures[debut:])
        part = codas and i == codas[0] and debut_coda is not None and (
            (apres_saut and "coda" in texte) or dernier_tour)
        if part and m.coda == "avant":
            i, part = debut_coda, False
            apres_saut, vers_coda, codas = True, False, []
            continue
        ordre.append(i)
        if part:
            i = debut_coda
            apres_saut, vers_coda, codas = True, False, []
            continue
        if apres_saut and m.fine:
            break
        if m.ferme and not apres_saut:
            fois = max(2, *(maisons.get(i, [2])))
            trouve = re.search(r"(\d)x", m.texte)
            fois = int(trouve[1]) if trouve else fois
            if passe < fois:
                passe += 1
                i = debut
                continue
            debut, passe = i + 1, 1
        if saut == i and not apres_saut:
            apres_saut = True
            i = segno if re.search(r"d\.? ?s", m.texte.lower()) else 0
            debut = i
            continue
        i += 1
    return ordre


def _maisons(mesures):
    """Pour chaque mesure, les numéros de maison de sa reprise."""
    resultat, groupe, membres = {}, [], []
    for i, m in enumerate(mesures):
        if m.ouvre or (m.fin and groupe and m.fin <= groupe[-1]):
            groupe, membres = [], []
        if m.fin:
            groupe.append(m.fin)
        membres.append(i)
        resultat[i] = groupe
    return {i: g for i, g in resultat.items() if g}


def lire_texte(texte, titre="Sans titre", style="", tempo=0, temps=4):
    """Lit une grille tapée à la main.

        [A]
        | F7 | Bb7 | F7 | C-7 F7 |
        | %  |

    `%` répète la mesure précédente, `/` tient l'accord un temps de plus.
    """
    mesures, section, precedent = [], "", None
    for ligne in texte.splitlines():
        ligne = ligne.strip()
        entete = re.fullmatch(r"\[(.{1,12})\]", ligne)
        if entete:
            section = entete[1]
            continue
        for morceau in ligne.split("|"):
            mots = morceau.split()
            if not mots:
                continue
            m = Mesure(temps=temps, section=section)
            section = ""
            if mots == ["%"]:
                if not mesures:
                    raise ErreurGrille("La première mesure ne peut pas être %.")
                m.accords = list(mesures[-1].accords)
            else:
                cases = []
                for mot in mots:
                    a = "p" if mot == "/" else "n" if mot.upper().replace(".", "") == "NC" else lire_accord(mot)
                    if a is None:
                        raise ErreurGrille(f"Accord inconnu : {mot}")
                    cases.append(a)
                m.accords = _placer(cases, temps, precedent)
            precedent = next((a for _, a in reversed(m.accords) if a), precedent)
            mesures.append(m)
    if not mesures:
        raise ErreurGrille("Cette grille est vide.")
    return Grille(titre, mesures, style=style, tempo=tempo, source=texte)


def exemples():
    """Suites d'accords du domaine commun, pour jouer dès le premier lancement."""
    return [
        lire_texte("[Blues]\n| F7 | Bb7 | F7 | C-7 F7 |\n| Bb7 | Bo7 | F7 | A-7 D7b9 |\n| G-7 | C7 | F7 D7 | G-7 C7 |",
                   "Blues en fa", "Medium Swing", 132),
        lire_texte("[A]\n| Bb^7 G7 | C-7 F7 | D-7 G7 | C-7 F7 |\n| F-7 Bb7 | Eb^7 Ab7 | Bb^7 G7 | C-7 F7 |\n"
                   "[A]\n| Bb^7 G7 | C-7 F7 | D-7 G7 | C-7 F7 |\n| F-7 Bb7 | Eb^7 Ab7 | C-7 F7 | Bb6 |\n"
                   "[B]\n| D7 | % | G7 | % |\n| C7 | % | F7 | % |\n"
                   "[A]\n| Bb^7 G7 | C-7 F7 | D-7 G7 | C-7 F7 |\n| F-7 Bb7 | Eb^7 Ab7 | C-7 F7 | Bb6 |",
                   "Anatole en si bémol", "Up Tempo Swing", 190),
        lire_texte("[A]\n| D-7 | % | Eh7 | A7b9 |\n| D-7 | % | A-7 | D7b9 |\n| G-7 | C7 | F^7 | Bb^7 |\n"
                   "| Eh7 | A7b9 | D-6 | Eh7 A7b9 |", "Bossa en ré mineur", "Bossa Nova", 126),
        lire_texte("[A]\n| G^7 | E-7 | A-7 | D7 |\n| B-7 | E7b9 | A-7 | D7 |\n| G7 | C^7 | C-6 | B-7 E7 |\n"
                   "| A-7 | D7 | G6 | A-7 D7 |", "Valse en sol", "Jazz Waltz", 150, temps=3),
        lire_texte("[A]\n| Eb^7 | C-7 | F-7 | Bb7 |\n| G-7 C7b9 | F-7 Bb7 | Eb6 | F-7 Bb7 |", "Ballade en mi bémol", "Ballad", 66),
    ]
