"""Boucle audio compilée.

Règles de ce fichier : aucune allocation, aucun verrou, aucun objet Python.
La boucle tourne sans le verrou global de Python, donc une interface figée ne
peut pas la retarder.

Le rack est décrit par des tableaux (`noeuds`, `cables`), rangés dans deux
plans. L'interface remplit le plan inactif, puis le désigne comme actif : le
câblage change entre deux blocs, sans rien recompiler.
"""
import math
from collections import namedtuple

import numpy as np
from llvmlite import ir
from numba import carray, njit, types
from numba.core import cgutils
from numba.extending import intrinsic

from ..dsp import NB_EV, SILENCE_TOTAL
from ..instrument import SIGNATURE, TRANCHE
from . import alsa

_ecrire = types.ExternalFunction("snd_pcm_writei", types.int64(types.uintp, types.uintp, types.uint64))
_lire = types.ExternalFunction("snd_pcm_readi", types.int64(types.uintp, types.uintp, types.uint64))
_reprendre = types.ExternalFunction("snd_pcm_recover", types.int32(types.uintp, types.int32, types.int32))
_couper = types.ExternalFunction("snd_pcm_drop", types.int32(types.uintp))
_preparer = types.ExternalFunction("snd_pcm_prepare", types.int32(types.uintp))
_lancer = types.ExternalFunction("snd_pcm_start", types.int32(types.uintp))
_usage = types.ExternalFunction("getrusage", types.int32(types.int32, types.uintp))
_dormir = types.ExternalFunction("usleep", types.int32(types.uint32))
_horloge = types.ExternalFunction("clock_gettime", types.int32(types.int32, types.uintp))

# Commandes écrites par l'interface, lues par la boucle.
C_MARCHE, C_VOIX, C_PLAN, C_GENERATION, NB_COMMANDES = 0, 1, 2, 3, 4
# Réglages continus : son de test, volume général.
R_FREQ, R_GAUCHE, R_DROITE, R_VOLUME, NB_REGLAGES = 0, 1, 2, 3, 4
# Mesures écrites par la boucle, lues par l'interface.
(M_BLOCS, M_COUPURES, M_RETARDS, M_CALCUL_NS, M_CALCUL_MAX_NS, M_ERREUR, M_PLAN_VU,
 M_ECHANTILLONS, M_REPARATIONS, M_GENERATION, M_LATENCE, M_ORIGINE, NB_MESURES) = range(13)
# Description d'un appareil dans un plan.
(N_GENRE, N_ADRESSE, N_NB_E, N_NB_E_NOYAU, N_NB_S, N_LIGNE_S, N_NB_P, N_CIBLES, N_POSITIONS, N_META, N_NB_Z, N_Z,
 N_NB_M, N_M, N_CANAL, N_NOTES, N_CABLE_DEBUT, N_CABLE_FIN, NB_N) = range(19)
GENRE_NOYAU, GENRE_ENTREE, GENRE_SORTIE = 0, 1, 2
C_DEST, C_SOURCE, C_GAIN, NB_C = 0, 1, 2, 3
# Réglage d'un appareil : minimum, maximum, courbe, entrée CV (ou -1).
P_MINI, P_MAXI, P_COURBE, P_CV, NB_P = 0, 1, 2, 3, 4
# Événement en transit : échantillon, type, canal, note, level, génération.
A_TEMPS, A_TYPE, A_CANAL, A_NOTE, A_LEVEL, A_GENERATION, NB_A = 0, 1, 2, 3, 4, 5, 6
SOURCE_PILOTE, SOURCE_CLAVIER, SOURCE_MIDI, NB_SOURCES = 0, 1, 2, 3

MAX_NOEUDS, MAX_CABLES, MAX_LIGNES, MAX_ENTREES, MAX_PARAMS = 128, 2048, 2048, 128, 512
MAX_EV, CAPACITE = 256, 8192
VOIX_MAX = 256
_MAX_ERREURS_DE_SUITE = 20
# Linux tue un programme dont un fil temps réel calcule 200 ms sans jamais attendre.
SANS_REPOS_NS = 50_000_000
_S16, _S32 = alsa.S16, alsa.S32

Etat = namedtuple("Etat", (
    "commandes", "reglages", "mesures", "noeuds", "cables", "nb_noeuds", "gains", "cibles",
    "lignes", "entrees", "valeurs", "capture", "melange", "anneaux", "ecrits", "lus",
    "midi", "midi_ecrit", "evenements", "tous", "test", "voix", "maitre", "ts", "repos",
))


def creer_etat(bloc_max=8192):
    f, i = np.float64, np.int64
    return Etat(
        commandes=np.zeros(NB_COMMANDES, i), reglages=np.array([440.0, 0.0, 0.0, 1.0]),
        mesures=np.zeros(NB_MESURES, i),
        noeuds=np.zeros((2, MAX_NOEUDS, NB_N), i), cables=np.zeros((2, MAX_CABLES, NB_C), i),
        nb_noeuds=np.zeros(2, i), gains=np.zeros(MAX_CABLES), cibles=np.zeros(MAX_CABLES),
        lignes=np.zeros((MAX_LIGNES, TRANCHE)), entrees=np.zeros((MAX_ENTREES, TRANCHE)),
        valeurs=np.zeros(MAX_PARAMS), capture=np.zeros((bloc_max, 2)), melange=np.zeros((bloc_max, 2)),
        anneaux=np.zeros((NB_SOURCES, CAPACITE, NB_A)), ecrits=np.zeros(NB_SOURCES, i), lus=np.zeros(NB_SOURCES, i),
        midi=np.zeros((CAPACITE, NB_A), f), midi_ecrit=np.zeros(1, i),
        evenements=np.zeros((MAX_EV, NB_EV)), tous=np.zeros((MAX_EV, NB_EV + 1)),
        test=np.zeros(3), voix=np.zeros((VOIX_MAX, 4)), maitre=np.array([1.0, 1.0, 0.0, 0.0]), ts=np.zeros(2, i),
        repos=np.zeros(20, i),
    )


@intrinsic
def _pointeur(typingctx, adresse):
    def generer(context, builder, sig, args):
        return builder.inttoptr(args[0], cgutils.voidptr_t)

    return types.voidptr(adresse), generer


@intrinsic
def _appeler(typingctx, adresse, e, s, p, z, m, ev, n, sr):
    """Appelle un noyau compilé dont on ne connaît que l'adresse."""
    signature = types.none(types.int64, *SIGNATURE)

    def generer(context, builder, sig, args):
        arguments = [context.get_value_type(t) for t in sig.args[1:]]
        fonction = ir.FunctionType(context.get_value_type(types.none), arguments)
        builder.call(builder.inttoptr(args[0], fonction.as_pointer()), list(args[1:]))
        return context.get_dummy_value()

    return signature, generer


@njit(nogil=True, cache=True)
def maintenant(ts):
    _horloge(1, ts.ctypes.data)  # CLOCK_MONOTONIC
    return ts[0] * 1_000_000_000 + ts[1]


@njit(nogil=True, cache=True)
def _se_reposer(g):
    """Fait une pause de 1 ms si le fil n'a pas attendu depuis longtemps.

    La carte fait attendre le fil à chaque bloc. Un rack trop lourd, ou une
    sortie sans horloge, l'en empêche : mieux vaut alors une coupure de son
    qu'un programme tué par le système.
    """
    r = g.repos
    _usage(1, r.ctypes.data)  # RUSAGE_THREAD : la case 16 compte les attentes
    instant = maintenant(g.ts)
    if r[16] != r[18]:
        r[18], r[19] = r[16], instant
    elif instant - r[19] > SANS_REPOS_NS:
        _dormir(1000)
        r[19] = maintenant(g.ts)


@njit(nogil=True, cache=True)
def son_de_test(etat, reglages, frequence, melange, n, silence):
    """Ajoute un sinus dont le volume est lissé sur environ 5 ms."""
    phase, g, d = etat[0], etat[1], etat[2]
    cible_g = 0.0 if silence else reglages[R_GAUCHE]
    cible_d = 0.0 if silence else reglages[R_DROITE]
    if cible_g == 0 and cible_d == 0 and abs(g) + abs(d) < 1e-9:
        return
    lissage = 1.0 - math.exp(-1.0 / (0.005 * frequence))
    pas = reglages[R_FREQ] / frequence
    for i in range(n):
        g += (cible_g - g) * lissage
        d += (cible_d - d) * lissage
        x = math.sin(2 * math.pi * phase)
        melange[i, 0] += x * g
        melange[i, 1] += x * d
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
def _valeur(position, meta):
    x = max(0.0, min(1.0, position))
    bas, haut = meta[P_MINI], meta[P_MAXI]
    if meta[P_COURBE] == 1:
        return bas * (haut / bas) ** x
    v = bas + x * (haut - bas)
    return math.floor(v + 0.5) if meta[P_COURBE] == 2 else v


@njit(nogil=True, cache=True)
def _noter(tous, nb, decalage, genre, canal, note, level):
    if nb < MAX_EV:
        tous[nb, 0], tous[nb, 1], tous[nb, 2], tous[nb, 3], tous[nb, 4] = decalage, genre, note, level, canal
        return nb + 1
    return nb


@njit(nogil=True, cache=True)
def _vers_midi(g, instant, genre, canal, note, level):
    i = g.midi_ecrit[0]
    ligne = g.midi[i % CAPACITE]
    ligne[A_TEMPS], ligne[A_TYPE], ligne[A_CANAL], ligne[A_NOTE], ligne[A_LEVEL] = instant, genre, canal, note, level
    g.midi_ecrit[0] = i + 1


@njit(nogil=True, cache=True)
def _collecter(g, n, frequence, instant):
    """Rassemble les événements des `n` prochains échantillons."""
    nb = 0
    debut = g.mesures[M_ECHANTILLONS]
    generation = g.commandes[C_GENERATION]
    if generation != g.mesures[M_GENERATION]:  # arrêt ou saut du pilote
        g.mesures[M_GENERATION] = generation
        nb = _noter(g.tous, nb, 0, SILENCE_TOTAL, 0, 0, 0)
        _vers_midi(g, instant, SILENCE_TOTAL, 0, 0, 0)
    for source in (SOURCE_CLAVIER, SOURCE_MIDI, SOURCE_PILOTE):
        while g.lus[source] < g.ecrits[source] and nb < MAX_EV:
            a = g.anneaux[source, g.lus[source] % CAPACITE]
            decalage = 0
            if source == SOURCE_PILOTE:
                if a[A_GENERATION] != generation:
                    g.lus[source] += 1
                    continue
                if a[A_TEMPS] >= debut + n:
                    break
                decalage = max(0, int(a[A_TEMPS]) - debut)
                _vers_midi(g, instant + decalage * 1e9 / frequence, a[A_TYPE], a[A_CANAL], a[A_NOTE], a[A_LEVEL])
            nb = _noter(g.tous, nb, decalage, a[A_TYPE], a[A_CANAL], a[A_NOTE], a[A_LEVEL])
            g.lus[source] += 1
    return nb


@njit(nogil=True, cache=True)
def _tranche(g, plan, debut, n, frequence, instant):
    nb_ev = _collecter(g, n, frequence, instant)
    lissage_cable = 1.0 - math.exp(-1.0 / (0.004 * frequence))
    lissage_param = 1.0 - math.exp(-n / (0.012 * frequence))
    for numero in range(g.nb_noeuds[plan]):
        noeud = g.noeuds[plan, numero]
        ne, ns, ligne = noeud[N_NB_E], noeud[N_NB_S], noeud[N_LIGNE_S]
        if noeud[N_GENRE] == GENRE_ENTREE:
            for i in range(n):
                g.lignes[ligne, i] = g.capture[debut + i, 0]
                g.lignes[ligne + 1, i] = g.capture[debut + i, 1]
            continue
        # Entrées : somme des câbles branchés, zéro si rien n'est branché.
        for j in range(ne):
            for i in range(n):
                g.entrees[j, i] = 0.0
        for c in range(noeud[N_CABLE_DEBUT], noeud[N_CABLE_FIN]):
            dest, source, k = g.cables[plan, c, C_DEST], g.cables[plan, c, C_SOURCE], g.cables[plan, c, C_GAIN]
            gain, cible = g.gains[k], g.cibles[k]
            if gain == cible:
                for i in range(n):
                    g.entrees[dest, i] += gain * g.lignes[source, i]
            else:
                for i in range(n):
                    gain += (cible - gain) * lissage_cable
                    g.entrees[dest, i] += gain * g.lignes[source, i]
                g.gains[k] = cible if abs(cible - gain) < 1e-4 else gain
        if noeud[N_GENRE] == GENRE_SORTIE:
            for i in range(n):
                g.melange[debut + i, 0] += g.entrees[0, i]
                g.melange[debut + i, 1] += g.entrees[1, i]
            continue
        # Réglages : position lissée, plus la moyenne du CV sur la tranche.
        np_ = noeud[N_NB_P]
        if np_:
            cibles = carray(_pointeur(noeud[N_CIBLES]), (np_,), np.float64)
            positions = carray(_pointeur(noeud[N_POSITIONS]), (np_,), np.float64)
            metas = carray(_pointeur(noeud[N_META]), (np_, NB_P), np.float64)
            for j in range(np_):
                meta = metas[j]
                if meta[P_COURBE] == 2:
                    positions[j] = cibles[j]
                else:
                    positions[j] += (cibles[j] - positions[j]) * lissage_param
                x = positions[j]
                if meta[P_CV] >= 0:
                    somme = 0.0
                    for i in range(n):
                        somme += g.entrees[int(meta[P_CV]), i]
                    x += somme / n
                g.valeurs[j] = _valeur(x, meta)
        combien = 0
        if noeud[N_NOTES]:
            for i in range(nb_ev):
                canal = g.tous[i, 4]
                if canal == 0 or noeud[N_CANAL] == 0 or canal == noeud[N_CANAL]:
                    for j in range(NB_EV):
                        g.evenements[combien, j] = g.tous[i, j]
                    combien += 1
        z = carray(_pointeur(noeud[N_Z]), (noeud[N_NB_Z],), np.float64)
        s = g.lignes[ligne:ligne + ns]
        _appeler(noeud[N_ADRESSE], g.entrees[:noeud[N_NB_E_NOYAU]], s, g.valeurs[:np_], z,
                 carray(_pointeur(noeud[N_M]), (noeud[N_NB_M],), np.float64), g.evenements[:combien], n, frequence)
        # Un calcul qui diverge est remis à zéro, au lieu de contaminer tout le rack.
        sain = True
        for j in range(ns):
            total = 0.0
            for i in range(n):
                total += s[j, i]
            sain = sain and math.isfinite(total)
        if not sain:
            z[:] = 0.0
            s[:] = 0.0
            g.mesures[M_REPARATIONS] += 1
    g.mesures[M_ECHANTILLONS] += n


@njit(nogil=True, cache=True)
def _finir(g, n, frequence, silence):
    """Volume général, puis limiteur : la sortie ne dépasse jamais -1..1."""
    volume, gain = g.maitre[0], g.maitre[1]
    cible = 0.0 if silence else g.reglages[R_VOLUME]
    lissage = 1.0 - math.exp(-1.0 / (0.005 * frequence))
    retour = 1.0 - math.exp(-1.0 / (0.15 * frequence))
    crete_g, crete_d = 0.0, 0.0
    for i in range(n):
        volume += (cible - volume) * lissage
        a, b = g.melange[i, 0] * volume, g.melange[i, 1] * volume
        crete = max(abs(a), abs(b))
        gain += (1.0 - gain) * retour
        if crete * gain > 0.98:
            gain = 0.98 / crete
        a *= gain
        b *= gain
        crete_g, crete_d = max(crete_g, abs(a)), max(crete_d, abs(b))
        g.melange[i, 0], g.melange[i, 1] = a, b
    if not (math.isfinite(volume) and math.isfinite(gain)):
        volume, gain = 0.0, 1.0
    g.maitre[0], g.maitre[1] = volume, gain
    g.maitre[2] = max(crete_g, g.maitre[2] * 0.9)
    g.maitre[3] = max(crete_d, g.maitre[3] * 0.9)


@njit(nogil=True, cache=True)
def traiter(g, n, frequence, instant, silence):
    """Calcule `n` échantillons du rack dans g.melange."""
    plan = g.commandes[C_PLAN]
    g.mesures[M_PLAN_VU] = plan
    # Heure à laquelle l'échantillon 0 se serait entendu : relie l'horloge aux échantillons en une seule écriture.
    g.mesures[M_ORIGINE] = int(instant - g.mesures[M_ECHANTILLONS] * 1e9 / frequence)
    for i in range(n):
        g.melange[i, 0] = g.melange[i, 1] = 0.0
    debut = 0
    while debut < n:
        t = min(TRANCHE, n - debut)
        _tranche(g, plan, debut, t, frequence, instant + debut * 1e9 / frequence)
        debut += t
        _se_reposer(g)
    son_de_test(g.test, g.reglages, frequence, g.melange, n, silence)
    charge(g.voix, min(g.commandes[C_VOIX], VOIX_MAX), n, frequence)
    _finir(g, n, frequence, silence)


@njit(nogil=True, cache=True)
def convertir(melange, n, canaux, fmt, s16, s32, octets):
    """Passe de -1..1 au format de la carte, et coupe ce qui dépasse."""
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
def deconvertir(capture, n, canaux, fmt, s16, s32, octets):
    """Passe du format de la carte à -1..1. Une entrée mono va des deux côtés."""
    for i in range(n):
        for c in range(2):
            k = i * canaux + min(c, canaux - 1)
            if fmt == _S32:
                x = s32[k] / 2147483648.0
            elif fmt == _S16:
                x = s16[k] / 32768.0
            else:
                e = int(octets[3 * k]) | int(octets[3 * k + 1]) << 8 | int(octets[3 * k + 2]) << 16
                x = (e - 16777216 if e >= 8388608 else e) / 8388608.0
            capture[i, c] = x


@njit(nogil=True, cache=True)
def _adresse(canaux, fmt, s16, s32, octets):
    if fmt == _S32:
        return s32.ctypes.data, 4 * canaux
    if fmt == _S16:
        return s16.ctypes.data, 2 * canaux
    return octets.ctypes.data, 3 * canaux


@njit(nogil=True, cache=True)
def _amorcer(pcm, entree, n, tampon, melange, canaux, fmt, s16, s32, octets):
    """Relance sortie et entrée ensemble, avec un tampon de silence."""
    _couper(pcm)
    _couper(entree)
    _preparer(pcm)
    _preparer(entree)
    adresse, taille = _adresse(canaux, fmt, s16, s32, octets)
    melange[:n] = 0.0
    convertir(melange, n, canaux, fmt, s16, s32, octets)
    ecrit = 0
    while ecrit < tampon:
        r = _ecrire(pcm, adresse, min(n, tampon - ecrit))
        if r <= 0:
            return False
        ecrit += r
    _lancer(entree)  # sans effet si les deux flux sont déjà liés
    return True


@njit(nogil=True, cache=True)
def boucle(pcm, n, tampon, canaux, fmt, entree, canaux_e, fmt_e, frequence, g, sortie, lecture):
    """Calcule et envoie des blocs jusqu'à l'arrêt ou une erreur définitive.

    `entree` vaut 0 quand aucune entrée audio n'est ouverte.
    """
    s16, s32, octets = sortie
    adresse, taille = _adresse(canaux, fmt, s16, s32, octets)
    adresse_e, taille_e = _adresse(canaux_e, fmt_e, lecture[0], lecture[1], lecture[2])
    limite = int(1e9 * n / frequence)
    # À l'arrêt : fondu de 30 ms, puis assez de silence pour vider le tampon.
    reste = int(0.03 * frequence) + tampon
    erreurs = 0
    if entree:
        _amorcer(pcm, entree, n, tampon, g.melange, canaux, fmt, s16, s32, octets)
    while reste > 0:
        arret = g.commandes[C_MARCHE] == 0
        if arret:
            reste -= n
        code = 0
        if entree:
            fait = 0
            while fait < n:
                r = _lire(entree, adresse_e + fait * taille_e, n - fait)
                if r <= 0:
                    code = r if r < 0 else -5
                    break
                fait += r
            deconvertir(g.capture, fait, canaux_e, fmt_e, lecture[0], lecture[1], lecture[2])
        debut = maintenant(g.ts)
        traiter(g, n, frequence, debut + g.mesures[M_LATENCE], arret)
        convertir(g.melange, n, canaux, fmt, s16, s32, octets)
        duree = maintenant(g.ts) - debut
        g.mesures[M_CALCUL_NS] += duree
        if duree > g.mesures[M_CALCUL_MAX_NS]:
            g.mesures[M_CALCUL_MAX_NS] = duree
        if duree > limite:
            g.mesures[M_RETARDS] += 1
        fait = 0
        while fait < n and code == 0:
            r = _ecrire(pcm, adresse + fait * taille, n - fait)
            if r > 0:
                fait += r
                erreurs = 0
                continue
            if entree:
                code = r if r < 0 else -5
                break
            erreurs += 1
            if r == -32:  # EPIPE : la carte a manqué de son
                g.mesures[M_COUPURES] += 1
            if erreurs > _MAX_ERREURS_DE_SUITE or (r < 0 and _reprendre(pcm, r, 1) < 0):
                g.mesures[M_ERREUR] = r if r < 0 else -5
                return
        if code:  # avec une entrée, sortie et entrée repartent ensemble
            erreurs += 1
            g.mesures[M_COUPURES] += 1
            if (code != -32 and code != -86) or erreurs > _MAX_ERREURS_DE_SUITE or not _amorcer(
                pcm, entree, n, tampon, g.melange, canaux, fmt, s16, s32, octets
            ):
                g.mesures[M_ERREUR] = code
                return
        g.mesures[M_BLOCS] += 1
    _couper(pcm)
    if entree:
        _couper(entree)


def tampons(n, canaux):
    taille = n * canaux
    return np.zeros(taille, np.int16), np.zeros(taille, np.int32), np.zeros(3 * taille, np.uint8)
