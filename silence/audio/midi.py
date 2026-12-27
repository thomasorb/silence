"""Entrée et sortie MIDI par le séquenceur ALSA.

Silence crée deux ports, « Entrée » et « Sortie », visibles par toutes les
applications MIDI. Un fil compilé lit l'un vers le moteur et vide la file du
pilote dans l'autre, à l'instant où chaque note s'entend. À l'intérieur du
logiciel, `level` va de 0 à 1. Il devient une vélocité de 1 à 127 ici seulement.
"""
import errno
import threading
from ctypes import POINTER, byref, c_char_p, c_int, c_uint, c_void_p
from dataclasses import dataclass

import numpy as np
from numba import carray, njit, types

from ..dsp import CONTROLEUR, JOUE, PITCH_BEND, RELACHE, SILENCE_TOTAL
from . import noyau
from .alsa import ErreurAudio, _declarer, message_erreur

_recevoir = types.ExternalFunction("snd_seq_event_input", types.int32(types.uintp, types.uintp))
_envoyer = types.ExternalFunction("snd_seq_event_output_direct", types.int32(types.uintp, types.uintp))
_dormir = types.ExternalFunction("usleep", types.int32(types.uint32))

_ouvrir = _declarer("snd_seq_open", POINTER(c_void_p), c_char_p, c_int, c_int)
_fermer = _declarer("snd_seq_close", c_void_p)
_nommer = _declarer("snd_seq_set_client_name", c_void_p, c_char_p)
_mon_client = _declarer("snd_seq_client_id", c_void_p)
_creer_port = _declarer("snd_seq_create_simple_port", c_void_p, c_char_p, c_uint, c_uint)
_brancher_de = _declarer("snd_seq_connect_from", c_void_p, c_int, c_int, c_int)
_brancher_vers = _declarer("snd_seq_connect_to", c_void_p, c_int, c_int, c_int)
_debrancher_de = _declarer("snd_seq_disconnect_from", c_void_p, c_int, c_int, c_int)
_debrancher_vers = _declarer("snd_seq_disconnect_to", c_void_p, c_int, c_int, c_int)
_client_malloc = _declarer("snd_seq_client_info_malloc", POINTER(c_void_p))
_client_free = _declarer("snd_seq_client_info_free", c_void_p, retour=None)
_client_set = _declarer("snd_seq_client_info_set_client", c_void_p, c_int, retour=None)
_client_id = _declarer("snd_seq_client_info_get_client", c_void_p)
_client_nom = _declarer("snd_seq_client_info_get_name", c_void_p, retour=c_char_p)
_client_suivant = _declarer("snd_seq_query_next_client", c_void_p, c_void_p)
_port_malloc = _declarer("snd_seq_port_info_malloc", POINTER(c_void_p))
_port_free = _declarer("snd_seq_port_info_free", c_void_p, retour=None)
_port_set_client = _declarer("snd_seq_port_info_set_client", c_void_p, c_int, retour=None)
_port_set = _declarer("snd_seq_port_info_set_port", c_void_p, c_int, retour=None)
_port_id = _declarer("snd_seq_port_info_get_port", c_void_p)
_port_nom = _declarer("snd_seq_port_info_get_name", c_void_p, retour=c_char_p)
_port_droits = _declarer("snd_seq_port_info_get_capability", c_void_p, retour=c_uint)
_port_suivant = _declarer("snd_seq_query_next_port", c_void_p, c_void_p)

_LIRE, _ECRIRE, _ABONNE_LIRE, _ABONNE_ECRIRE, _CACHE = 1, 2, 32, 64, 128
_TYPE_APPLICATION = (1 << 1) | (1 << 20)
_DUPLEX, _NON_BLOQUANT = 3, 1
# snd_seq_event_t : 28 octets. type 0, drapeaux 1, file 3, source 12-13, destination 14-15, données 16-27.
_TAILLE = 28
_SE_JOUE, _SE_RELACHE, _SE_CONTROLEUR, _SE_BEND = 6, 7, 10, 13
_EAGAIN, _ENOSPC = -errno.EAGAIN, -errno.ENOSPC
# Commandes du fil : marche, canal imposé (0 = inchangé), port de sortie, événements reçus, envoyés.
F_MARCHE, F_CANAL, F_PORT, F_RECUS, F_ENVOYES, F_ERREUR, NB_F = 0, 1, 2, 3, 4, 5, 6


@njit(nogil=True, cache=True)
def decoder(o, canal_impose, g, instant, canaux):
    """Dépose un événement ALSA dans la file MIDI du moteur. Renvoie False s'il est ignoré.

    `instant` est l'heure de réception. `canaux` retient où chaque note a été
    jouée : elle s'y relâche, même si le canal imposé a changé entre-temps.
    """
    genre, canal = o[0], int(o[16]) + 1
    if genre == _SE_JOUE or genre == _SE_RELACHE:
        note, level = float(o[17]), o[18] / 127.0
        sorte = JOUE if genre == _SE_JOUE and o[18] > 0 else RELACHE
        place = canaux[o[16] & 15]
        if sorte == JOUE:
            place[o[17] & 127] = canal_impose if canal_impose else canal
        elif place[o[17] & 127]:
            canal_impose = place[o[17] & 127]
            place[o[17] & 127] = 0
    elif genre == _SE_CONTROLEUR:
        note, level, sorte = float(o[20]), o[24] / 127.0, CONTROLEUR
        if note == 120 or note == 123:
            sorte = SILENCE_TOTAL
    elif genre == _SE_BEND:
        valeur = int(o[24]) | int(o[25]) << 8 | int(o[26]) << 16 | int(o[27]) << 24
        valeur = valeur - (1 << 32) if valeur >= 1 << 31 else valeur
        note, level, sorte = 0.0, valeur / 8192.0, PITCH_BEND
    else:
        return False
    s = noyau.SOURCE_MIDI
    i = g.ecrits[s]
    if i - g.lus[s] >= noyau.CAPACITE:
        return False
    ligne = g.anneaux[s, i % noyau.CAPACITE]
    ligne[noyau.A_TEMPS] = instant
    ligne[noyau.A_TYPE] = sorte
    ligne[noyau.A_CANAL] = canal_impose if canal_impose else canal
    ligne[noyau.A_NOTE] = note
    ligne[noyau.A_LEVEL] = level
    g.ecrits[s] = i + 1
    return True


@njit(nogil=True, cache=True)
def encoder(o, genre, canal, note, level, port):
    """Écrit un événement du moteur au format ALSA, pour tous les abonnés du port."""
    o[:] = 0
    o[3], o[13], o[14], o[15] = 253, port, 254, 253
    o[16] = max(0, min(15, int(canal) - 1))
    if genre == JOUE or genre == RELACHE:
        o[0] = _SE_JOUE if genre == JOUE else _SE_RELACHE
        o[17] = max(0, min(127, int(note)))
        o[18] = max(1, min(127, int(round(level * 127)))) if genre == JOUE else 0
    elif genre == CONTROLEUR:
        o[0], o[20], o[24] = _SE_CONTROLEUR, int(note), max(0, min(127, int(round(level * 127))))
    elif genre == PITCH_BEND:
        o[0] = _SE_BEND
        v = max(-8192, min(8191, int(round(level * 8192))))
        for k in range(4):
            o[24 + k] = (v >> (8 * k)) & 0xFF


@njit(nogil=True, cache=True)
def _sortir(seq, o, commandes):
    essais = 0
    while True:
        r = _envoyer(seq, o.ctypes.data)
        if r != _EAGAIN or essais >= 20:
            break
        essais += 1
        _dormir(500)
    if r >= 0:
        commandes[F_ENVOYES] += 1


@njit(nogil=True, cache=True)
def _taire(seq, o, tenues, port, commandes):
    for c in range(16):
        for n in range(128):
            if tenues[c, n]:
                tenues[c, n] = 0
                encoder(o, RELACHE, c + 1, n, 0.0, port)
                _sortir(seq, o, commandes)


@njit(nogil=True, cache=True)
def boucle(seq, g, commandes, o, pointeur, tenues, ts, canaux):
    lu = g.midi_ecrit[0]
    while commandes[F_MARCHE]:
        while True:
            r = _recevoir(seq, pointeur.ctypes.data)
            if r == _ENOSPC:  # trop d'événements d'un coup : on continue avec les suivants
                continue
            if r < 0 or pointeur[0] == 0:
                break
            if decoder(carray(noyau._pointeur(pointeur[0]), (_TAILLE,), np.uint8), commandes[F_CANAL], g,
                       noyau.maintenant(ts), canaux):
                commandes[F_RECUS] += 1
        if r < 0 and r != _EAGAIN:
            commandes[F_ERREUR] = r
            return
        ecrit = g.midi_ecrit[0]
        lu = max(lu, ecrit - noyau.CAPACITE + 256)
        instant = noyau.maintenant(ts)
        while lu < ecrit:
            a = g.midi[lu % noyau.CAPACITE]
            if a[noyau.A_TEMPS] > instant:
                break
            lu += 1
            if a[noyau.A_TYPE] == SILENCE_TOTAL:
                _taire(seq, o, tenues, commandes[F_PORT], commandes)
                continue
            c, n = max(0, min(15, int(a[noyau.A_CANAL]) - 1)), max(0, min(127, int(a[noyau.A_NOTE])))
            if a[noyau.A_TYPE] == JOUE:
                tenues[c, n] = 1
            elif a[noyau.A_TYPE] == RELACHE:
                tenues[c, n] = 0
            encoder(o, a[noyau.A_TYPE], a[noyau.A_CANAL], a[noyau.A_NOTE], a[noyau.A_LEVEL], commandes[F_PORT])
            _sortir(seq, o, commandes)
        _dormir(700)
    _taire(seq, o, tenues, commandes[F_PORT], commandes)


def _arguments(seq, etat, commandes):
    return (seq, etat, commandes, np.zeros(_TAILLE, np.uint8), np.zeros(1, np.uint64),
            np.zeros((16, 128), np.int64), np.zeros(2, np.int64), np.zeros((16, 128), np.int64))


def compiler():
    """Compile la boucle à l'avance. Marche arrêtée, elle rend la main sans toucher au séquenceur."""
    boucle(*_arguments(0, noyau.creer_etat(64), np.zeros(NB_F, np.int64)))


@dataclass(frozen=True)
class Port:
    nom: str  # « appareil:port », gardé dans les réglages
    client: int
    port: int
    entree: bool  # on peut en recevoir des notes
    sortie: bool  # on peut lui en envoyer


def _texte(octets):
    return (octets or b"").decode(errors="replace").strip()


class Midi:
    """Les deux ports MIDI de Silence, et le fil qui les sert."""

    def __init__(self, moteur):
        self.moteur = moteur
        self._seq, self._fil = None, None
        self._branche = {}  # "entree" ou "sortie" -> Port branché
        self._voulu = {"entree": "", "sortie": ""}
        self._commandes = np.zeros(NB_F, np.int64)

    @property
    def actif(self):
        return self._fil is not None and self._fil.is_alive()

    @property
    def recus(self):
        return int(self._commandes[F_RECUS])

    @property
    def envoyes(self):
        return int(self._commandes[F_ENVOYES])

    def demarrer(self):
        """Ouvre les ports. Lève ErreurAudio si le système n'a pas de MIDI."""
        if self.actif:
            return
        self.arreter()
        compiler()  # avant d'ouvrir les ports : une note reçue pendant ce temps serait datée trop tard
        seq = c_void_p()
        code = _ouvrir(byref(seq), b"default", _DUPLEX, _NON_BLOQUANT)
        if code < 0:
            if code in (-errno.ENOENT, -errno.ENODEV):
                raise ErreurAudio("Le MIDI n'est pas disponible : le module snd-seq du noyau Linux n'est pas chargé.")
            raise ErreurAudio(message_erreur(code))
        self._seq = seq
        _nommer(seq, b"Silence")
        self._client = _mon_client(seq)
        self._entree = _creer_port(seq, "Entrée".encode(), _ECRIRE | _ABONNE_ECRIRE, _TYPE_APPLICATION)
        self._sortie = _creer_port(seq, b"Sortie", _LIRE | _ABONNE_LIRE, _TYPE_APPLICATION)
        if self._entree < 0 or self._sortie < 0:
            self.arreter()
            raise ErreurAudio("Impossible de créer les ports MIDI.")
        c = self._commandes
        c[F_MARCHE], c[F_PORT], c[F_ERREUR] = 1, self._sortie, 0
        self._fil = threading.Thread(target=boucle, args=_arguments(seq.value, self.moteur.etat, c), name="midi", daemon=True)
        self._fil.start()

    def arreter(self):
        self._commandes[F_MARCHE] = 0
        if self._fil is not None:
            self._fil.join(3)
            if self._fil.is_alive():
                return  # fermer sous le fil ferait planter le programme
            self._fil = None
        if self._seq is not None:
            _fermer(self._seq)
            self._seq = None
        self._branche = {}

    def ports(self):
        """Ports des autres appareils et applications."""
        if self._seq is None:
            return []
        client, port, resultat = c_void_p(), c_void_p(), []
        _client_malloc(byref(client))
        _port_malloc(byref(port))
        try:
            _client_set(client, -1)
            while _client_suivant(self._seq, client) >= 0:
                numero = _client_id(client)
                if numero in (0, self._client):
                    continue
                nom = _texte(_client_nom(client))
                _port_set_client(port, numero)
                _port_set(port, -1)
                while _port_suivant(self._seq, port) >= 0:
                    droits = _port_droits(port)
                    entree = droits & (_LIRE | _ABONNE_LIRE) == _LIRE | _ABONNE_LIRE
                    sortie = droits & (_ECRIRE | _ABONNE_ECRIRE) == _ECRIRE | _ABONNE_ECRIRE
                    if droits & _CACHE or not (entree or sortie) or nom == "Midi Through":
                        continue
                    resultat.append(Port(f"{nom}:{_texte(_port_nom(port))}", numero, _port_id(port), entree, sortie))
        finally:
            _client_free(client)
            _port_free(port)
        return resultat

    def regler(self, entree="", sortie="", canal=0):
        """Choisit les ports à brancher. Un port absent sera branché dès qu'il apparaît."""
        self._voulu = {"entree": entree, "sortie": sortie}
        self._commandes[F_CANAL] = canal
        self.surveiller()

    def imposer_canal(self, canal):
        """Envoie les prochaines notes reçues sur ce canal. 0 : garder celui du clavier."""
        self._commandes[F_CANAL] = canal

    def surveiller(self):
        """Branche ou rebranche les ports choisis. À appeler de temps en temps."""
        if not self.actif:
            return
        presents = self.ports()
        for sens, brancher, debrancher, local in (
                ("entree", _brancher_de, _debrancher_de, self._entree), ("sortie", _brancher_vers, _debrancher_vers, self._sortie)):
            voulu = next((p for p in presents if p.nom == self._voulu[sens] and getattr(p, sens)), None)
            actuel = self._branche.get(sens)
            if voulu == actuel:
                continue
            if actuel in presents:
                debrancher(self._seq, local, actuel.client, actuel.port)
            self._branche.pop(sens, None)
            if voulu and brancher(self._seq, local, voulu.client, voulu.port) >= 0:
                self._branche[sens] = voulu

    def est_branche(self, sens):
        return sens in self._branche
