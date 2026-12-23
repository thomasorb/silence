"""Boucle audio compilée.

Règles de ce fichier : aucune allocation, aucun verrou, aucun objet Python.
La boucle tourne sans le verrou global de Python, donc une interface figée ne
peut pas la retarder.
"""
import math

import numpy as np
from numba import njit, types

from . import alsa

# Fonctions C appelées directement par le code compilé.
_ecrire = types.ExternalFunction("snd_pcm_writei", types.int64(types.uintp, types.uintp, types.uint64))
_reprendre = types.ExternalFunction("snd_pcm_recover", types.int32(types.uintp, types.int32, types.int32))
_couper = types.ExternalFunction("snd_pcm_drop", types.int32(types.uintp))
_horloge = types.ExternalFunction("clock_gettime", types.int32(types.int32, types.uintp))

# Commandes écrites par l'interface, lues par la boucle.
C_MARCHE, C_VOIX, NB_COMMANDES = 0, 1, 2
# Réglages continus du son de test.
R_FREQ, R_GAUCHE, R_DROITE, NB_REGLAGES = 0, 1, 2, 3
# Mesures écrites par la boucle, lues par l'interface.
M_BLOCS, M_COUPURES, M_RETARDS, M_CALCUL_NS, M_CALCUL_MAX_NS, M_ERREUR, NB_MESURES = 0, 1, 2, 3, 4, 5, 6

_MAX_ERREURS_DE_SUITE = 20
VOIX_MAX = 256
_S16, _S32 = alsa.S16, alsa.S32


@njit(nogil=True, cache=True)
def _maintenant(ts):
    _horloge(1, ts.ctypes.data)  # CLOCK_MONOTONIC
    return ts[0] * 1_000_000_000 + ts[1]


@njit(nogil=True, cache=True)
def son_de_test(etat, reglages, frequence, melange, n, silence):
    """Sinus dont le volume est lissé sur environ 5 ms, pour éviter les craquements."""
    phase, g, d = etat[0], etat[1], etat[2]
    lissage = 1.0 - math.exp(-1.0 / (0.005 * frequence))
    pas = reglages[R_FREQ] / frequence
    cible_g = 0.0 if silence else reglages[R_GAUCHE]
    cible_d = 0.0 if silence else reglages[R_DROITE]
    for i in range(n):
        g += (cible_g - g) * lissage
        d += (cible_d - d) * lissage
        x = math.sin(2 * math.pi * phase)
        melange[i, 0] = x * g
        melange[i, 1] = x * d
        phase += pas
        phase -= math.floor(phase)
    etat[0], etat[1], etat[2] = phase, g, d


@njit(nogil=True, cache=True)
def charge(voix, nb, n, frequence):
    """Calcule des voix de synthé inaudibles, pour imiter le travail d'un vrai rack."""
    total = 0.0
    for v in range(nb):
        phase, a, b = voix[v, 0], voix[v, 1], voix[v, 2]
        pas = 110.0 * (1 + v % 12) / frequence
        for _ in range(n):
            coupure = min(0.45, (500 + 2000 * phase) / frequence)
            g = math.tan(math.pi * coupure)
            h = 1 / (1 + g * (g + 0.5))
            v3 = (1.0 if phase < 0.5 else -1.0) - b
            v1 = h * a + g * h * v3
            v2 = b + g * v1
            a = 2 * v1 - a
            b = 2 * v2 - b
            phase += pas
            phase -= math.floor(phase)
        voix[v, 0], voix[v, 1], voix[v, 2] = phase, a, b
        total += b
    voix[0, 3] = total  # garde le calcul : sans lui, le compilateur pourrait l'enlever


@njit(nogil=True, cache=True)
def convertir(melange, n, canaux, fmt, s16, s32, octets):
    """Passe de -1..1 au format de la carte, et limite ce qui dépasse."""
    for i in range(n):
        for c in range(canaux):
            x = melange[i, c] if c < 2 else 0.0
            if not math.isfinite(x):
                x = 0.0
            x = max(-1.0, min(1.0, x))
            k = i * canaux + c
            if fmt == _S32:
                s32[k] = int(round(x * 2147483647.0))
            elif fmt == _S16:
                s16[k] = int(round(x * 32767.0))
            else:
                e = int(round(x * 8388607.0))
                octets[3 * k] = e & 0xFF
                octets[3 * k + 1] = (e >> 8) & 0xFF
                octets[3 * k + 2] = (e >> 16) & 0xFF


@njit(nogil=True, cache=True)
def boucle(pcm, n, tampon, canaux, fmt, frequence, commandes, reglages, mesures, etat, voix, melange, s16, s32, octets, ts):
    """Calcule et envoie des blocs jusqu'à l'arrêt ou une erreur définitive."""
    if fmt == _S32:
        adresse, taille = s32.ctypes.data, 4 * canaux
    elif fmt == _S16:
        adresse, taille = s16.ctypes.data, 2 * canaux
    else:
        adresse, taille = octets.ctypes.data, 3 * canaux
    limite = int(1e9 * n / frequence)
    # À l'arrêt : fondu de 30 ms, puis assez de silence pour vider le tampon.
    reste = int(0.03 * frequence) + tampon
    erreurs = 0
    while reste > 0:
        arret = commandes[C_MARCHE] == 0
        if arret:
            reste -= n
        debut = _maintenant(ts)
        son_de_test(etat, reglages, frequence, melange, n, arret)
        charge(voix, min(commandes[C_VOIX], len(voix)), n, frequence)
        convertir(melange, n, canaux, fmt, s16, s32, octets)
        duree = _maintenant(ts) - debut
        mesures[M_CALCUL_NS] += duree
        if duree > mesures[M_CALCUL_MAX_NS]:
            mesures[M_CALCUL_MAX_NS] = duree
        if duree > limite:
            mesures[M_RETARDS] += 1
        fait = 0
        while fait < n:
            r = _ecrire(pcm, adresse + fait * taille, n - fait)
            if r > 0:
                fait += r
                erreurs = 0
                continue
            erreurs += 1
            if r == -32:  # EPIPE : la carte a manqué de son
                mesures[M_COUPURES] += 1
            if erreurs > _MAX_ERREURS_DE_SUITE or (r < 0 and _reprendre(pcm, r, 1) < 0):
                mesures[M_ERREUR] = r if r < 0 else -5
                return
        mesures[M_BLOCS] += 1
    _couper(pcm)


def tampons(n, canaux):
    taille = n * canaux
    return (
        np.zeros((n, 2)),
        np.zeros(taille, np.int16),
        np.zeros(taille, np.int32),
        np.zeros(3 * taille, np.uint8),
        np.zeros(2, np.int64),
    )
