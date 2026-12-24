"""Les micro-modules de l'éditeur.

Chaque micro-module décrit ses prises, ses réglages et la ligne de code qu'il
devient. Dans un modèle de code, {entree} est remplacé par la valeur de
l'entrée, {sortie} par le nom de la variable à remplir, et {z} par l'endroit où
ranger son état.
"""
from dataclasses import dataclass, field

FORMES = ("Carré", "Triangle", "Sinus", "Dent de scie")


@dataclass(frozen=True)
class Entree:
    cle: str
    titre: str
    defaut: float = 0.0
    choix: tuple = ()


@dataclass(frozen=True)
class Reglage:
    """Un réglage fixé dans l'éditeur, et non un bouton du rack."""

    cle: str
    titre: str
    genre: str = "nombre"  # nombre, texte, oui_non, choix
    defaut: object = 0.0
    choix: tuple = ()


@dataclass(frozen=True)
class Micro:
    type: str
    titre: str
    famille: str
    aide: str
    entrees: tuple = ()
    sorties: tuple = ()  # (clé, titre)
    reglages: tuple = ()
    etat: int = 0
    code: tuple = ()
    # Ces entrées ne sont lues qu'après le calcul : elles permettent les boucles.
    differees: tuple = ()
    code_apres: tuple = ()
    memoire: str = ""  # nombre d'échantillons à réserver
    special: str = ""


_S = (("sortie", "Sortie"),)
_NOM = Reglage("nom", "Nom", "texte", "")
_PAR_VOIX = Reglage("par_voix", "Un par voix", "oui_non", False)

LISTE = (
    # Prises
    Micro("entree_audio", "Entrée audio", "Prises", "Une prise audio à l'arrière de l'appareil.",
          sorties=_S, reglages=(_NOM, _PAR_VOIX), special="entree"),
    Micro("entree_cv", "Entrée CV", "Prises", "Une prise CV à l'arrière de l'appareil.",
          sorties=_S, reglages=(_NOM, _PAR_VOIX), special="entree"),
    Micro("sortie_audio", "Sortie audio", "Prises", "Ce qui sort de l'appareil, entre -1 et 1.",
          entrees=(Entree("entree", "Entrée"),), reglages=(_NOM,), special="sortie"),
    Micro("sortie_cv", "Sortie CV", "Prises", "Un CV qui sort de l'appareil, entre 0 et 1.",
          entrees=(Entree("entree", "Entrée"),), reglages=(_NOM,), special="sortie"),
    Micro("bouton", "Bouton", "Prises", "Un bouton en façade. Il donne directement sa valeur.", sorties=_S, reglages=(
        _NOM, Reglage("defaut", "Valeur de départ", defaut=0.5), Reglage("mini", "Minimum", defaut=0.0),
        Reglage("maxi", "Maximum", defaut=1.0), Reglage("unite", "Unité", "texte", ""),
        Reglage("courbe", "Courbe", "choix", "lin", ("lin", "log", "entier")),
        Reglage("cv", "Prise CV à l'arrière", "oui_non", False), _PAR_VOIX,
        Reglage("groupe", "Groupe", "texte", "")), special="bouton"),
    Micro("choix", "Liste de choix", "Prises", "Un sélecteur en façade. Il donne le numéro du choix, à partir de 0.",
          sorties=_S, reglages=(_NOM, Reglage("choix", "Choix, séparés par des virgules", "texte", "Oui, Non"),
                                Reglage("defaut", "Choix de départ", defaut=0), _PAR_VOIX,
                                Reglage("groupe", "Groupe", "texte", "")), special="bouton"),
    # Voix
    Micro("note", "Note", "Voix", "La note jouée. Tout ce qui en dépend est calculé une fois par voix.",
          sorties=(("hauteur", "Hauteur"), ("porte", "Porte"), ("level", "Level"), ("declenche", "Déclenche")),
          special="note"),
    Micro("somme_voix", "Somme des voix", "Voix", "Réunit les voix en un seul signal.",
          entrees=(Entree("entree", "Entrée"),), sorties=_S, special="somme"),
    # Sources
    Micro("oscillateur", "Oscillateur", "Sources", "Une onde entre -1 et 1, à la hauteur demandée.",
          (Entree("hauteur", "Hauteur", 0.575), Entree("demi_tons", "Demi-tons"),
           Entree("forme", "Forme", 0, FORMES)), _S, etat=1,
          code=("{sortie} = dsp.oscillateur(z, {z}, dsp.hauteur_vers_hz({hauteur} + {demi_tons} / 120.0), {forme}, sr)",)),
    Micro("bruit", "Bruit", "Sources", "Bruit blanc entre -1 et 1.", (), _S, etat=1,
          code=("{sortie} = dsp.bruit(z, {z})",)),
    Micro("lecteur", "Lecteur de son", "Sources", "Joue un fichier WAV ou MP3 à chaque déclenchement.",
          (Entree("declenche", "Déclenche"), Entree("demi_tons", "Demi-tons")), _S,
          (_NOM, Reglage("fichier", "Son de départ", "texte", ""), _PAR_VOIX), etat=5, special="lecteur"),
    Micro("constante", "Constante", "Sources", "Une valeur fixe.", (), _S, (Reglage("valeur", "Valeur", defaut=1.0),),
          code=("{sortie} = {valeur}",)),
    # Contrôle
    Micro("adsr", "Enveloppe ADSR", "Contrôle", "Une enveloppe entre 0 et 1. Les temps sont en secondes.",
          (Entree("porte", "Porte"), Entree("declenche", "Déclenche"), Entree("attaque", "Attaque", 0.005),
           Entree("declin", "Déclin", 0.2), Entree("soutien", "Soutien", 0.7), Entree("relache", "Relâche", 0.1)),
          _S, etat=3, code=("{sortie} = dsp.adsr(z, {z}, {porte}, {declenche}, {attaque}, {declin}, {soutien}, {relache}, sr)",)),
    Micro("lfo", "LFO", "Contrôle", "Une oscillation lente entre 0 et 1.",
          (Entree("hz", "Fréquence (Hz)", 2.0), Entree("forme", "Forme", 2, FORMES)), _S, etat=1,
          code=("{sortie} = dsp.lfo(z, {z}, {hz}, {forme}, sr)",)),
    Micro("lissage", "Lissage", "Contrôle", "Adoucit les changements brusques.",
          (Entree("entree", "Entrée"), Entree("temps", "Temps (s)", 0.02)), _S, etat=1,
          code=("{sortie} = dsp.lissage(z, {z}, {entree}, {temps}, sr)",)),
    Micro("echantillonneur", "Échantillonneur-bloqueur", "Contrôle", "Garde l'entrée à chaque montée de l'horloge.",
          (Entree("entree", "Entrée"), Entree("horloge", "Horloge")), _S, etat=2,
          code=("{sortie} = dsp.echantillonneur(z, {z}, {entree}, {horloge})",)),
    # Filtres
    Micro("filtre", "Filtre", "Filtres", "Passe-bas, passe-bande et passe-haut en même temps.",
          (Entree("entree", "Entrée"), Entree("coupure", "Coupure (Hz)", 1000.0), Entree("resonance", "Résonance", 0.2)),
          (("grave", "Passe-bas"), ("bande", "Passe-bande"), ("aigu", "Passe-haut")), etat=2,
          code=("{grave}, {bande}, {aigu} = dsp.filtre(z, {z}, {entree}, {coupure}, {resonance}, sr)",)),
    # Calcul
    Micro("addition", "Addition", "Calcul", "A + B", (Entree("a", "A"), Entree("b", "B")), _S,
          code=("{sortie} = {a} + {b}",)),
    Micro("soustraction", "Soustraction", "Calcul", "A - B", (Entree("a", "A"), Entree("b", "B")), _S,
          code=("{sortie} = {a} - {b}",)),
    Micro("multiplication", "Multiplication", "Calcul", "A × B. Sert aussi de volume.",
          (Entree("a", "A", 1.0), Entree("b", "B", 1.0)), _S, code=("{sortie} = {a} * {b}",)),
    Micro("melange", "Mélange", "Calcul", "Passe de A (0) à B (1).",
          (Entree("a", "A"), Entree("b", "B"), Entree("dosage", "Dosage", 0.5)), _S,
          code=("{sortie} = {a} * (1.0 - {dosage}) + {b} * {dosage}",)),
    Micro("seuil", "Seuil", "Calcul", "Donne 1 au-dessus de la limite, sinon 0.",
          (Entree("entree", "Entrée"), Entree("limite", "Limite", 0.5)), _S, code=("{sortie} = dsp.seuil({entree}, {limite})",)),
    Micro("plage", "Conversion de plage", "Calcul", "Passe d'une plage à une autre, par exemple de 0..1 à -1..1.",
          (Entree("entree", "Entrée"), Entree("bas", "De", 0.0), Entree("haut", "à", 1.0),
           Entree("vers_bas", "Vers", -1.0), Entree("vers_haut", "à", 1.0)), _S,
          code=("{sortie} = dsp.convertir_plage({entree}, {bas}, {haut}, {vers_bas}, {vers_haut})",)),
    Micro("saturation", "Saturation", "Calcul", "Arrondit les crêtes, comme un ampli poussé.",
          (Entree("entree", "Entrée"), Entree("gain", "Gain", 1.0)), _S, code=("{sortie} = dsp.saturation({entree}, {gain})",)),
    Micro("panoramique", "Panoramique", "Calcul", "Place un signal entre la gauche (0) et la droite (1).",
          (Entree("entree", "Entrée"), Entree("position", "Position", 0.5)), (("gauche", "Gauche"), ("droite", "Droite")),
          code=("{gauche}, {droite} = dsp.panoramique({entree}, {position})",)),
    # Mémoire
    Micro("retard1", "Retard d'un échantillon", "Mémoire", "Indispensable pour fermer une boucle.",
          (Entree("entree", "Entrée"),), _S, etat=1, code=("{sortie} = z[{z}]",),
          differees=("entree",), code_apres=("z[{z}] = {entree}",)),
    Micro("ligne", "Ligne à retard", "Mémoire", "Répète l'entrée après un certain temps. Accepte les boucles.",
          (Entree("entree", "Entrée"), Entree("temps", "Temps (s)", 0.3)), _S,
          (Reglage("maximum", "Temps maximal (s)", defaut=2.0),), etat=1, memoire="int({maximum} * sr) + 4",
          code=("{sortie} = dsp.retard_lire(z, {z}, m, {m}, {longueur}, {temps}, sr)",),
          differees=("entree",), code_apres=("dsp.retard_ecrire(z, {z}, m, {m}, {longueur}, {entree})",)),
    Micro("peigne", "Peigne", "Mémoire", "Écho très court et amorti, pour les réverbérations.",
          (Entree("entree", "Entrée"), Entree("retour", "Retour", 0.8), Entree("amorti", "Amorti", 0.3)), _S,
          (Reglage("duree", "Durée (ms)", defaut=30.0),), etat=2, memoire="int({duree} * sr / 1000.0) + 1",
          code=("{sortie} = dsp.peigne(z, {z}, m, {m}, {longueur}, {entree}, {retour}, {amorti})",)),
    Micro("passe_tout", "Passe-tout", "Mémoire", "Étale le son sans changer son timbre, pour les réverbérations.",
          (Entree("entree", "Entrée"), Entree("retour", "Retour", 0.5)), _S,
          (Reglage("duree", "Durée (ms)", defaut=8.0),), etat=1, memoire="int({duree} * sr / 1000.0) + 1",
          code=("{sortie} = dsp.passe_tout(z, {z}, m, {m}, {longueur}, {entree}, {retour})",)),
)
MICROS = {m.type: m for m in LISTE}
FAMILLES = tuple(dict.fromkeys(m.famille for m in LISTE))
