"""Appareils liés à la carte son et aux notes. Écrits à la main, sans schéma."""
from silence import dsp
from silence.dsp import EV_DECALAGE, EV_LEVEL, EV_NOTE, EV_TYPE, TAILLE_VOIX, V_DECLENCHE, V_LEVEL, V_NOTE, V_PORTE, Z_BEND
from silence.instrument import EntreeAudio, Instrument, Param, SortieAudio, SortieCV, noyau


class EntreeCarte(Instrument):
    nom = "Entrée audio"
    famille = "Prises"
    materiel = "entree"
    sortie_gauche = SortieAudio("Gauche")
    sortie_droite = SortieAudio("Droite")


class SortieCarte(Instrument):
    nom = "Sortie audio"
    famille = "Prises"
    materiel = "sortie"
    entree_gauche = EntreeAudio("Gauche")
    entree_droite = EntreeAudio("Droite")


class NotesVersCV(Instrument):
    """Transforme les notes d'un canal en CV, pour piloter n'importe quel appareil."""

    nom = "Notes vers CV"
    famille = "Prises"
    recoit_notes = True
    taille_etat = TAILLE_VOIX + 5
    hauteur = SortieCV("Hauteur")
    porte = SortieCV("Porte")
    level = SortieCV("Level")
    molette = SortieCV("Molette")
    glisse = Param("Glissement", 0.001, 0.001, 2, unite="s", courbe="log")

    @noyau
    def calcule(e, s, p, z, m, ev, n, sr):
        etat = TAILLE_VOIX + 2
        suivant = 0
        for i in range(n):
            while suivant < len(ev) and ev[suivant, EV_DECALAGE] <= i:
                genre, note, level = ev[suivant, EV_TYPE], ev[suivant, EV_NOTE], ev[suivant, EV_LEVEL]
                dsp.repartir(z, 1, genre, note, level)
                if genre == dsp.CONTROLEUR and note == 1:
                    z[etat + 1] = level
                suivant += 1
            s[0, i] = dsp.lissage(z, etat, dsp.note_vers_hauteur(z[V_NOTE]) + z[TAILLE_VOIX + Z_BEND], p[0], sr)
            # La porte retombe un instant entre deux notes, pour relancer les enveloppes.
            nouvelle = z[V_DECLENCHE] != z[etat + 2]
            z[etat + 2] = z[V_DECLENCHE]
            s[1, i] = 1.0 if z[V_PORTE] > 0 and not nouvelle else 0.0
            s[2, i] = z[V_LEVEL]
            s[3, i] = z[etat + 1]
