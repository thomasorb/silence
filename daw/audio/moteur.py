"""Démarre, arrête et surveille le fil audio."""
import threading
import time
from dataclasses import dataclass

import numpy as np

from . import alsa, noyau, priorite


@dataclass
class Mesures:
    blocs: int = 0
    coupures: int = 0  # signalées par la carte
    retards: int = 0  # blocs calculés en plus de temps que leur durée
    charge: float = 0.0  # part moyenne du temps disponible
    charge_max: float = 0.0


def compiler():
    """Compile la boucle à l'avance, pour que le premier son parte sans attente."""
    melange, s16, s32, octets, ts = noyau.tampons(8, 2)
    # Une erreur est renvoyée dès la première écriture : pcm vaut 0 et commandes demande l'arrêt.
    noyau.son_de_test(np.zeros(3), np.zeros(3), 48000.0, melange, 8, True)
    noyau.charge(np.zeros((1, 4)), 1, 8, 48000.0)
    noyau.convertir(melange, 8, 2, alsa.S16, s16, s32, octets)
    noyau.boucle.compile(_signature())


def _signature():
    from numba import typeof

    m, s16, s32, octets, ts = (typeof(t) for t in noyau.tampons(8, 2))
    i64, f64 = typeof(1), typeof(1.0)
    vecteur, entiers, voix = typeof(np.zeros(1)), typeof(np.zeros(1, np.int64)), typeof(np.zeros((1, 1)))
    return (i64, i64, i64, i64, i64, f64, entiers, vecteur, entiers, vecteur, voix, m, s16, s32, octets, ts)


class Moteur:
    def __init__(self):
        self.reglages = np.zeros(noyau.NB_REGLAGES)
        self.reglages[noyau.R_FREQ] = 440.0
        self._commandes = np.zeros(noyau.NB_COMMANDES, np.int64)
        self._mesures = np.zeros(noyau.NB_MESURES, np.int64)
        self._fil = None
        self.flux = None
        self.priorite = ""

    @property
    def actif(self):
        return self._fil is not None and self._fil.is_alive()

    @property
    def erreur(self):
        code = int(self._mesures[noyau.M_ERREUR])
        return alsa.message_erreur(code) if code else ""

    def regler_son(self, frequence=None, gauche=None, droite=None):
        for indice, valeur in ((noyau.R_FREQ, frequence), (noyau.R_GAUCHE, gauche), (noyau.R_DROITE, droite)):
            if valeur is not None:
                self.reglages[indice] = valeur

    def demarrer(self, config, voix=0):
        """Ouvre la sortie et lance le fil. Lève ErreurAudio si la carte refuse."""
        self.arreter()
        self.flux = flux = alsa.ouvrir(config)
        self._mesures[:] = 0
        self._commandes[noyau.C_MARCHE] = 1
        self._commandes[noyau.C_VOIX] = min(voix, noyau.VOIX_MAX)
        arguments = (
            flux.pcm, flux.bloc, flux.tampon, flux.canaux, flux.format, float(flux.frequence),
            self._commandes, self.reglages, self._mesures, np.zeros(3), np.zeros((noyau.VOIX_MAX, 4)),
            *noyau.tampons(flux.bloc, flux.canaux),
        )
        pret = threading.Event()

        def executer():
            self.priorite = priorite.demander()
            pret.set()
            noyau.boucle(*arguments)

        self._fil = threading.Thread(target=executer, name="audio", daemon=True)
        self._fil.start()
        pret.wait(5)

    def arreter(self):
        self._commandes[noyau.C_MARCHE] = 0
        if self._fil is not None:
            self._fil.join(5)
            if self._fil.is_alive():
                # Fermer la sortie sous une boucle qui l'utilise ferait planter le programme.
                raise alsa.ErreurAudio("Le fil audio ne répond plus. Redémarre le programme.")
            self._fil = None
        if self.flux:
            self.flux.fermer()
            self.flux = None

    def mesures(self):
        m = self._mesures.copy()
        if not self.flux or not m[noyau.M_BLOCS]:
            return Mesures()
        duree_bloc = 1e9 * self.flux.bloc / self.flux.frequence
        return Mesures(
            int(m[noyau.M_BLOCS]), int(m[noyau.M_COUPURES]), int(m[noyau.M_RETARDS]),
            float(m[noyau.M_CALCUL_NS] / m[noyau.M_BLOCS] / duree_bloc),
            float(m[noyau.M_CALCUL_MAX_NS] / duree_bloc),
        )


class Agitation:
    """Occupe Python 4 ms sur 16, comme une interface qui se redessine sans arrêt."""

    def __enter__(self):
        self._fin = threading.Event()
        self._fil = threading.Thread(target=self._executer, daemon=True)
        self._fil.start()
        return self

    def __exit__(self, *_):
        self._fin.set()
        self._fil.join()

    def _executer(self):
        while not self._fin.wait(0.012):
            fin = time.perf_counter() + 0.004
            while time.perf_counter() < fin:
                [str(i) for i in range(100)]
