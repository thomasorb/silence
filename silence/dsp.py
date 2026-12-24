"""Briques de calcul du son, compilées, communes à tous les instruments.

Les noyaux écrits par l'éditeur ne contiennent presque que des appels à ces
fonctions. Chacune traite un seul échantillon et range sa mémoire dans `z`, à
partir de la case `k`. Le nombre de cases utilisées est indiqué par `[n]`.
"""
import math

from numba import njit

DEUX_PI = 2 * math.pi
# Voix : note, level, porte, active, âge, numéro de déclenchement
V_NOTE, V_LEVEL, V_PORTE, V_ACTIVE, V_AGE, V_DECLENCHE, TAILLE_VOIX = 0, 1, 2, 3, 4, 5, 6
# Après les voix : pédale de maintien, puis pitch bend
Z_PEDALE, Z_BEND, TAILLE_COMMUNE = 0, 1, 2
# Colonnes d'un événement reçu par un noyau
EV_DECALAGE, EV_TYPE, EV_NOTE, EV_LEVEL, NB_EV = 0, 1, 2, 3, 4
RELACHE, JOUE, CONTROLEUR, PITCH_BEND, SILENCE_TOTAL = 0, 1, 2, 3, 4
CARRE, TRIANGLE, SINUS, SCIE = 0, 1, 2, 3

_brique = njit(nogil=True, cache=True, error_model="numpy", inline="never")
_petite = njit(nogil=True, cache=True, error_model="numpy")


@_petite
def borner(x, bas, haut):
    return bas if x < bas else (haut if x > haut else x)


@_petite
def hauteur_vers_hz(hauteur):
    """CV de hauteur vers fréquence : 0,1 par octave, 0,575 = la 440 Hz."""
    return 440.0 * 2.0 ** (borner(hauteur, -0.5, 1.5) * 10.0 - 5.75)


@_petite
def note_vers_hauteur(note):
    return note / 120.0


# --- Sources -----------------------------------------------------------------


@_petite
def _angle_adouci(t, pas):
    """Correction polyBLEP : arrondit un saut pour réduire le repliement."""
    if t < pas:
        t /= pas
        return t + t - t * t - 1.0
    if t > 1.0 - pas:
        t = (t - 1.0) / pas
        return t * t + t + t + 1.0
    return 0.0


@_brique
def oscillateur(z, k, hz, forme, sr):
    """Une onde entre -1 et 1. [1]"""
    pas = borner(abs(hz) / sr, 0.0, 0.49)
    t = z[k]
    if forme < 0.5:  # carré
        y = (1.0 if t < 0.5 else -1.0) + _angle_adouci(t, pas) - _angle_adouci((t + 0.5) % 1.0, pas)
    elif forme < 1.5:  # triangle
        y = 1.0 - 4.0 * abs(((t + 0.25) % 1.0) - 0.5)
    elif forme < 2.5:  # sinus
        y = math.sin(DEUX_PI * t)
    else:  # scie
        y = 2.0 * t - 1.0 - _angle_adouci(t, pas)
    t += pas
    z[k] = t - math.floor(t)
    return y


@_brique
def bruit(z, k):
    """Bruit blanc entre -1 et 1. [1]"""
    # Générateur congruentiel sur 32 bits, exact en virgule flottante double.
    g = (z[k] * 1664525.0 + 1013904223.0 + k) % 4294967296.0
    z[k] = g
    return g / 2147483648.0 - 1.0


@_brique
def lfo(z, k, hz, forme, sr):
    """Oscillation lente entre 0 et 1. [1]"""
    t = z[k]
    if forme < 0.5:
        y = 1.0 if t < 0.5 else 0.0
    elif forme < 1.5:
        y = 1.0 - abs(2.0 * t - 1.0)
    elif forme < 2.5:
        y = 0.5 - 0.5 * math.cos(DEUX_PI * t)
    else:
        y = t
    t += borner(hz, 0.0, sr / 2) / sr
    z[k] = t - math.floor(t)
    return y


@_brique
def lecteur(z, k, m, debut, longueur, taux, declenche, demi_tons, sr):
    """Lit un son en mémoire à chaque nouveau déclenchement. [5]

    Un son coupé par le suivant s'éteint en 2 ms, pour éviter un craquement.
    """
    if declenche != z[k + 1]:
        z[k + 1] = declenche
        z[k + 2] += z[k + 3]
        z[k] = 0.0
        z[k + 4] = 1.0
    y = 0.0
    if z[k + 4] > 0:
        x = z[k]
        i = int(x)
        if longueur < 4 or i >= longueur - 1:
            z[k + 4] = 0.0
            z[k + 2] += z[k + 3]
        else:
            f = x - i
            base = int(debut) + i
            a = m[base - 1] if i > 0 else 0.0
            b = m[base]
            c = m[base + 1]
            d = m[base + 2] if i + 2 < longueur else 0.0
            # Interpolation cubique d'Hermite
            y = b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a)))
            z[k] = x + taux / sr * 2.0 ** (demi_tons / 12.0)
    z[k + 3] = y
    z[k + 2] *= math.exp(-1.0 / (0.002 * sr))
    if abs(z[k + 2]) < 1e-9:
        z[k + 2] = 0.0
    return y + z[k + 2]


# --- Contrôle ----------------------------------------------------------------


@_brique
def adsr(z, k, porte, declenche, attaque, declin, soutien, relache, sr):
    """Enveloppe entre 0 et 1, temps en secondes. [3]"""
    niveau, etape = z[k], z[k + 1]
    if porte > 0.5:
        if declenche != z[k + 2] or etape == 0:
            z[k + 2] = declenche
            etape = 1.0
        if etape == 1.0:
            niveau += 1.0 / max(1.0, attaque * sr)
            if niveau >= 1.0:
                niveau, etape = 1.0, 2.0
        else:
            niveau += (soutien - niveau) * (1.0 - math.exp(-4.0 / max(1.0, declin * sr)))
    else:
        etape = 0.0
        niveau -= niveau * (1.0 - math.exp(-5.0 / max(1.0, relache * sr)))
        if niveau < 1e-5:
            niveau = 0.0
    z[k], z[k + 1] = niveau, etape
    return niveau


@_brique
def lissage(z, k, x, temps, sr):
    """Suit l'entrée en douceur, en `temps` secondes. [1]"""
    z[k] += (x - z[k]) * (1.0 - math.exp(-1.0 / max(1e-9, temps * sr)))
    return z[k]


@_brique
def echantillonneur(z, k, x, horloge):
    """Garde la valeur de l'entrée à chaque montée de l'horloge. [2]"""
    if horloge > 0.5 and z[k + 1] <= 0.5:
        z[k] = x
    z[k + 1] = horloge
    return z[k]


# --- Filtres -----------------------------------------------------------------


@_brique
def filtre(z, k, x, hz, resonance, sr):
    """Filtre à deux pôles : renvoie passe-bas, passe-bande et passe-haut. [2]"""
    g = math.tan(math.pi * borner(hz, 5.0, 0.45 * sr) / sr)
    r = 2.0 - 1.95 * borner(resonance, 0.0, 1.0)
    h = 1.0 / (1.0 + g * (g + r))
    a, b = z[k], z[k + 1]
    v3 = x - b
    v1 = h * (a + g * v3)
    v2 = b + g * v1
    z[k] = 2.0 * v1 - a + 1e-25
    z[k + 1] = 2.0 * v2 - b + 1e-25
    return v2, v1, x - r * v1 - v2


# --- Mémoire -----------------------------------------------------------------


@_brique
def retard_lire(z, k, m, debut, longueur, temps, sr):
    """Relit une ligne à retard, `temps` secondes en arrière. [1]"""
    d = borner(temps * sr, 1.0, longueur - 2.0)
    x = z[k] - d
    if x < 0:
        x += longueur
    i = int(x)
    f = x - i
    j = i + 1 if i + 1 < longueur else 0
    b = int(debut)
    return m[b + i] * (1.0 - f) + m[b + j] * f


@_brique
def retard_ecrire(z, k, m, debut, longueur, x):
    i = int(z[k])
    m[int(debut) + i] = x if abs(x) < 1e6 else 0.0
    i += 1
    z[k] = 0.0 if i >= longueur else float(i)


@_brique
def peigne(z, k, m, debut, longueur, x, retour, amorti):
    """Filtre en peigne amorti, brique de réverbération. [2]"""
    i = int(z[k])
    a = int(debut) + i
    y = m[a]
    z[k + 1] = y * (1.0 - amorti) + z[k + 1] * amorti + 1e-25
    v = x + z[k + 1] * retour
    m[a] = v if abs(v) < 1e6 else 0.0
    i += 1
    z[k] = 0.0 if i >= longueur else float(i)
    return y


@_brique
def passe_tout(z, k, m, debut, longueur, x, retour):
    """Passe-tout, brique de réverbération. [1]"""
    i = int(z[k])
    a = int(debut) + i
    y = m[a]
    v = x + y * retour + 1e-25
    m[a] = v if abs(v) < 1e6 else 0.0
    i += 1
    z[k] = 0.0 if i >= longueur else float(i)
    return y - x


# --- Voix --------------------------------------------------------------------


@_brique
def repartir(z, nb, genre, note, level):
    """Donne chaque note à une voix libre, sinon à la plus ancienne.

    Une porte à 2 signale une note relâchée mais tenue par la pédale.
    """
    commun = nb * TAILLE_VOIX
    if genre == JOUE and level > 0:
        choix, pire = 0, -1.0
        for v in range(nb):
            k = v * TAILLE_VOIX
            if z[k + V_ACTIVE] and z[k + V_PORTE] and z[k + V_NOTE] == note:
                choix = v
                break
            # Ordre de préférence : libre, puis relâchée, puis la plus ancienne.
            rang = z[k + V_AGE] + (0.0 if z[k + V_PORTE] else 1e9) + (0.0 if z[k + V_ACTIVE] else 1e12)
            if rang > pire:
                choix, pire = v, rang
        k = choix * TAILLE_VOIX
        z[k + V_NOTE] = note
        z[k + V_LEVEL] = level
        z[k + V_PORTE] = z[k + V_ACTIVE] = 1.0
        z[k + V_DECLENCHE] += 1.0
        for v in range(nb):
            z[v * TAILLE_VOIX + V_AGE] += 1.0
        z[k + V_AGE] = 0.0
    elif genre == RELACHE or genre == JOUE:
        for v in range(nb):
            k = v * TAILLE_VOIX
            if z[k + V_PORTE] and z[k + V_NOTE] == note:
                z[k + V_PORTE] = 2.0 if z[commun + Z_PEDALE] else 0.0
    elif genre == CONTROLEUR and note == 64:
        z[commun + Z_PEDALE] = 1.0 if level >= 0.5 else 0.0
        if level < 0.5:
            for v in range(nb):
                k = v * TAILLE_VOIX
                if z[k + V_PORTE] == 2.0:
                    z[k + V_PORTE] = 0.0
    elif genre == PITCH_BEND:
        z[commun + Z_BEND] = level / 60.0  # deux demi-tons au maximum
    elif genre == SILENCE_TOTAL:
        z[commun + Z_PEDALE] = z[commun + Z_BEND] = 0.0
        for v in range(nb):
            z[v * TAILLE_VOIX + V_PORTE] = 0.0


@_brique
def declencher(z, nb, genre, note, level, p, notes, groupes, tenu):
    """Une voix par son : chaque son répond à sa note (réglages `notes` et suivants)."""
    for v in range(nb):
        k = v * TAILLE_VOIX
        if genre == SILENCE_TOTAL:
            z[k + V_PORTE] = 0.0
        elif int(round(p[notes + v])) != int(note):
            continue
        elif genre == JOUE and level > 0:
            z[k + V_NOTE] = note
            z[k + V_LEVEL] = level
            z[k + V_PORTE] = z[k + V_ACTIVE] = 1.0
            z[k + V_DECLENCHE] += 1.0
            groupe = p[groupes + v]
            if groupe > 0.5:  # une charleston fermée coupe la charleston ouverte
                for w in range(nb):
                    if w != v and p[groupes + w] == groupe:
                        z[w * TAILLE_VOIX + V_PORTE] = 0.0
        elif tenu > 0.5:
            z[k + V_PORTE] = 0.0


# --- Calcul ------------------------------------------------------------------


@_petite
def seuil(x, limite):
    return 1.0 if x > limite else 0.0


@_petite
def convertir_plage(x, bas, haut, vers_bas, vers_haut):
    largeur = haut - bas
    return vers_bas if largeur == 0 else vers_bas + (x - bas) / largeur * (vers_haut - vers_bas)


@_petite
def saturation(x, gain):
    return math.tanh(x * gain)


@_petite
def panoramique(x, position):
    """Renvoie gauche et droite, à puissance constante. 0 = gauche, 1 = droite."""
    a = borner(position, 0.0, 1.0) * math.pi / 2
    return x * math.cos(a), x * math.sin(a)
