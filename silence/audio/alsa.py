"""Accès à ALSA (libasound) : liste des sorties et ouverture d'une sortie.

Rien ici ne tourne dans le fil audio, sauf les fonctions C que le moteur
appelle directement depuis le code compilé.
"""
import ctypes
import errno
import re
from ctypes import POINTER, byref, c_char_p, c_int, c_long, c_uint, c_ulong, c_void_p
from dataclasses import dataclass
from pathlib import Path

import llvmlite.binding as llvm
from numba import cfunc, types

# La bibliothèque du système d'abord : celle de conda ne connaît pas PipeWire.
_CANDIDATES = (
    "/usr/lib/x86_64-linux-gnu/libasound.so.2",
    "/usr/lib64/libasound.so.2",
    "/usr/lib/libasound.so.2",
    "libasound.so.2",
)


def _charger_bibliotheque():
    for nom in _CANDIDATES:
        try:
            lib = ctypes.CDLL(nom)
        except OSError:
            continue
        llvm.load_library_permanently(nom)  # rend les symboles visibles pour Numba
        return lib
    raise RuntimeError("libasound.so.2 est introuvable (paquet libasound2).")


_lib = _charger_bibliotheque()


def _declarer(nom, *arguments, retour=c_int):
    fonction = getattr(_lib, nom)
    fonction.argtypes = arguments
    fonction.restype = retour
    return fonction


_lier = _declarer("snd_pcm_link", c_void_p, c_void_p)
_strerror = _declarer("snd_strerror", c_int, retour=c_char_p)
_open = _declarer("snd_pcm_open", POINTER(c_void_p), c_char_p, c_int, c_int)
_close = _declarer("snd_pcm_close", c_void_p)
_nonblock = _declarer("snd_pcm_nonblock", c_void_p, c_int)
_hw_malloc = _declarer("snd_pcm_hw_params_malloc", POINTER(c_void_p))
_hw_free = _declarer("snd_pcm_hw_params_free", c_void_p, retour=None)
_hw_any = _declarer("snd_pcm_hw_params_any", c_void_p, c_void_p)
_hw_resample = _declarer("snd_pcm_hw_params_set_rate_resample", c_void_p, c_void_p, c_uint)
_hw_access = _declarer("snd_pcm_hw_params_set_access", c_void_p, c_void_p, c_int)
_hw_format = _declarer("snd_pcm_hw_params_set_format", c_void_p, c_void_p, c_int)
_hw_canaux = _declarer("snd_pcm_hw_params_set_channels_near", c_void_p, c_void_p, POINTER(c_uint))
_hw_freq = _declarer("snd_pcm_hw_params_set_rate_near", c_void_p, c_void_p, POINTER(c_uint), POINTER(c_int))
_hw_bloc = _declarer("snd_pcm_hw_params_set_period_size_near", c_void_p, c_void_p, POINTER(c_ulong), POINTER(c_int))
_hw_tampon = _declarer("snd_pcm_hw_params_set_buffer_size_near", c_void_p, c_void_p, POINTER(c_ulong))
_hw_appliquer = _declarer("snd_pcm_hw_params", c_void_p, c_void_p)
_hw_lire_bloc = _declarer("snd_pcm_hw_params_get_period_size", c_void_p, POINTER(c_ulong), POINTER(c_int))
_hw_lire_tampon = _declarer("snd_pcm_hw_params_get_buffer_size", c_void_p, POINTER(c_ulong))
_sw_malloc = _declarer("snd_pcm_sw_params_malloc", POINTER(c_void_p))
_sw_free = _declarer("snd_pcm_sw_params_free", c_void_p, retour=None)
_sw_actuel = _declarer("snd_pcm_sw_params_current", c_void_p, c_void_p)
_sw_depart = _declarer("snd_pcm_sw_params_set_start_threshold", c_void_p, c_void_p, c_ulong)
_sw_reveil = _declarer("snd_pcm_sw_params_set_avail_min", c_void_p, c_void_p, c_ulong)
_sw_appliquer = _declarer("snd_pcm_sw_params", c_void_p, c_void_p)
_hint = _declarer("snd_device_name_hint", c_int, c_char_p, POINTER(POINTER(c_void_p)))
_hint_get = _declarer("snd_device_name_get_hint", c_void_p, c_char_p, retour=c_void_p)
_hint_free = _declarer("snd_device_name_free_hint", POINTER(c_void_p))
_libc_free = ctypes.CDLL(None).free
_libc_free.argtypes = [c_void_p]
_libc_free.restype = None


# ALSA écrit ses erreurs dans le terminal, parfois depuis le fil audio. Ce
# gestionnaire muet est compilé pour ne jamais réclamer le verrou de Python.
@cfunc(types.void(types.voidptr, types.int32, types.voidptr, types.int32, types.voidptr))
def _muet(fichier, ligne, fonction, erreur, message):
    pass


_lib.snd_lib_error_set_handler.argtypes = [c_void_p]
_lib.snd_lib_error_set_handler(_muet.address)

_LECTURE, _CAPTURE, _NON_BLOQUANT, _ENTRELACE = 0, 1, 1, 3
S16, S32, S24_3 = 2, 10, 32  # SND_PCM_FORMAT_S16_LE, S32_LE, S24_3LE
FORMATS = {S32: "32 bits", S24_3: "24 bits", S16: "16 bits"}


class ErreurAudio(Exception):
    """Erreur à montrer telle quelle dans l'interface."""


def message_erreur(code):
    code = abs(code)
    connus = {
        errno.EBUSY: "La carte est utilisée par une autre application. Ferme-la, "
        "attends quelques secondes, ou choisis la sortie partagée.",
        errno.ENODEV: "Cette carte son est introuvable. Vérifie qu'elle est branchée.",
        errno.ENOENT: "Cette sortie n'existe pas ou n'est pas branchée.",
        errno.EACCES: "Accès refusé à la carte son. Ton compte doit être dans le groupe audio.",
    }
    return connus.get(code) or f"Erreur ALSA : {_strerror(-code).decode(errors='replace')}"


def _verifier(code):
    if code < 0:
        raise ErreurAudio(message_erreur(code))
    return code


@dataclass(frozen=True)
class Sortie:
    nom: str  # nom ALSA, stable d'un démarrage à l'autre
    titre: str
    partagee: bool


def sorties_partagees():
    """Sorties qui passent par PipeWire ou PulseAudio, dont seule la première est utile."""
    liste = POINTER(c_void_p)()
    if _hint(-1, b"pcm", byref(liste)) < 0:
        return []
    noms, i = set(), 0
    while liste[i]:
        texte = _hint_get(liste[i], b"NAME")
        if texte:
            noms.add(ctypes.string_at(texte).decode(errors="replace"))
            _libc_free(texte)
        i += 1
    _hint_free(liste)
    for nom, titre in (("pipewire", "PipeWire"), ("pulse", "PulseAudio")):
        if nom in noms:
            return [Sortie(nom, f"Partagée avec le bureau ({titre})", True)]
    return []


def sorties_directes(racine="/proc/asound", sens="playback"):
    """Une sortie par prise de lecture, désignée par l'identifiant de la carte.

    Avec sens="capture", donne les entrées.

    Le numéro de carte change selon l'ordre de branchement, pas son identifiant.
    """
    racine = Path(racine)
    try:
        cartes = (racine / "cards").read_text()
        prises = (racine / "pcm").read_text()
    except OSError:
        return []
    noms = {
        int(numero): (ident.strip(), titre.strip())
        for numero, ident, titre in re.findall(r"^\s*(\d+) \[(.+?)\]: .+? - (.+)$", cartes, re.M)
    }
    resultat = []
    for ligne in prises.splitlines():
        trouve = re.match(r"(\d+)-(\d+): (.*)", ligne)
        if not trouve or sens not in ligne or int(trouve[1]) not in noms:
            continue
        ident, titre = noms[int(trouve[1])]
        prise = trouve[3].split(" : ")[0].strip()
        numerique = "HDMI" in prise.upper() or "DISPLAYPORT" in prise.upper()
        libelle = titre if prise.startswith("USB Audio") else f"{titre}, {prise}"
        if prise.startswith("USB Audio") and int(trouve[2]):
            libelle += f" (prise {int(trouve[2]) + 1})"
        resultat.append((numerique, Sortie(f"hw:CARD={ident},DEV={int(trouve[2])}", libelle, False)))
    resultat.sort(key=lambda r: r[0])  # les sorties HDMI à la fin
    return [s for _, s in resultat]


def lister_sorties():
    return sorties_directes() + sorties_partagees()


def entree_de(sortie):
    """Entrée audio de la même carte, ou "" si elle n'en a pas.

    Deux cartes différentes n'ont pas la même horloge et se décaleraient.
    """
    if not sortie.startswith("hw:"):
        return sortie
    carte = sortie.split(",")[0]
    return next((e.nom for e in sorties_directes(sens="capture") if e.nom.split(",")[0] == carte), "")


@dataclass
class Flux:
    """Sortie ouverte, avec les valeurs que la carte a vraiment acceptées."""

    pcm: int
    frequence: int
    bloc: int
    tampon: int
    canaux: int
    format: int

    @property
    def latence_ms(self):
        return 1000 * self.tampon / self.frequence

    def fermer(self):
        if self.pcm:
            _close(self.pcm)
            self.pcm = 0


def ouvrir(config, capture=False):
    """Ouvre la sortie (ou l'entrée) au plus près des réglages demandés."""
    nom = entree_de(config.sortie) if capture else config.sortie
    if not nom:
        raise ErreurAudio("Cette carte n'a pas d'entrée audio. Décoche l'entrée dans les réglages audio.")
    pcm = c_void_p()
    # Ouverture non bloquante : une carte occupée répond tout de suite.
    _verifier(_open(byref(pcm), nom.encode(), _CAPTURE if capture else _LECTURE, _NON_BLOQUANT))
    hw, sw = c_void_p(), c_void_p()
    try:
        _verifier(_nonblock(pcm, 0))
        _verifier(_hw_malloc(byref(hw)))
        _verifier(_sw_malloc(byref(sw)))
        _verifier(_hw_any(pcm, hw))
        if nom.startswith("hw:"):
            _verifier(_hw_resample(pcm, hw, 0))
        _verifier(_hw_access(pcm, hw, _ENTRELACE))
        for fmt in FORMATS:
            if _hw_format(pcm, hw, fmt) >= 0:
                break
        else:
            raise ErreurAudio("La carte ne propose aucun format pris en charge (16, 24 ou 32 bits).")
        canaux, freq = c_uint(2), c_uint(config.frequence)
        bloc, tampon = c_ulong(config.bloc), c_ulong(config.bloc * config.periodes)
        _verifier(_hw_canaux(pcm, hw, byref(canaux)))
        _verifier(_hw_freq(pcm, hw, byref(freq), None))
        if freq.value != config.frequence:
            raise ErreurAudio(f"Cette sortie ne prend pas {config.frequence} Hz. La plus proche est {freq.value} Hz.")
        _verifier(_hw_bloc(pcm, hw, byref(bloc), None))
        _verifier(_hw_tampon(pcm, hw, byref(tampon)))
        _verifier(_hw_appliquer(pcm, hw))
        _verifier(_hw_lire_bloc(hw, byref(bloc), None))
        _verifier(_hw_lire_tampon(hw, byref(tampon)))
        _verifier(_sw_actuel(pcm, sw))
        # La lecture démarre quand le tampon est plein, aussi après une coupure.
        _verifier(_sw_depart(pcm, sw, 1 if capture else tampon.value // bloc.value * bloc.value))
        _verifier(_sw_reveil(pcm, sw, bloc.value))
        _verifier(_sw_appliquer(pcm, sw))
    except BaseException:
        _close(pcm)
        raise
    finally:
        if hw:
            _hw_free(hw)
        if sw:
            _sw_free(sw)
    return Flux(pcm.value, freq.value, bloc.value, tampon.value, canaux.value, fmt)


def lier(sortie, entree):
    """Fait démarrer les deux flux au même instant, si la carte le permet."""
    return _lier(sortie.pcm, entree.pcm) >= 0
