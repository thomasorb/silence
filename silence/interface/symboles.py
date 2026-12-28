"""Les noms des accords et des notes, comme on les écrit en musique."""
import re

from ..pilote.gravure import epeler

_NOMS = ("do", "ré", "mi", "fa", "sol", "la", "si")


def joli(texte):
    """Écrit un accord avec les signes habituels du jazz."""
    texte = re.sub(r"(?<=[A-G])b|b(?=\d)", "♭", texte)
    return texte.replace("^7", "Δ").replace("^", "Δ").replace("h7", "ø").replace("h", "ø").replace("o7", "°7").replace(
        "o", "°").replace("#", "♯").replace("-", "–")


def nom_de_note(hauteur, armure=0):
    pas, alteration = epeler(hauteur, armure)
    return _NOMS[pas % 7] + {-2: "𝄫", -1: "♭", 0: "", 1: "♯", 2: "𝄪"}[alteration] + str(pas // 7 - 2)


def place_dans_l_accord(hauteur, pose, armure):
    """« mi3 : tierce majeure de C7 ». Seulement le nom s'il n'y a pas d'accord."""
    nom, couleur = nom_de_note(hauteur, armure), pose and pose.couleur(armure)
    if not couleur:
        return nom
    hors = "" if couleur.role(hauteur) else ", hors de la gamme"
    return f"{nom} : {couleur.degre(hauteur)} de {joli(pose.texte)}{hors}"
