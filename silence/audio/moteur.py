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
    from numba import typeof

    noyau.traiter(noyau.creer_etat(64), 64, 48000.0, 0.0, True)
    entier, reel = typeof(1), typeof(1.0)
    paquet = typeof(noyau.tampons(8, 2))
    noyau.boucle.compile((entier,) * 8 + (reel, typeof(noyau.creer_etat(64)), paquet, paquet))


class Moteur:
    """Le fil audio et les tableaux qu'il partage avec Python."""

    def __init__(self):
        self.etat = noyau.creer_etat()
        self._fil = None
        self.flux = None
        self.flux_entree = None
        self.priorite = ""
        self.frequence = 48000
        self._verrou = threading.Lock()  # entre fils Python seulement

    @property
    def reglages(self):
        return self.etat.reglages

    @property
    def actif(self):
        return self._fil is not None and self._fil.is_alive()

    @property
    def erreur(self):
        code = int(self.etat.mesures[noyau.M_ERREUR])
        return alsa.message_erreur(code) if code else ""

    @property
    def position(self):
        """Nombre d'échantillons calculés depuis la création du moteur."""
        return int(self.etat.mesures[noyau.M_ECHANTILLONS])

    @property
    def cretes(self):
        return float(self.etat.maitre[2]), float(self.etat.maitre[3])

    def regler_son(self, frequence=None, gauche=None, droite=None):
        for indice, valeur in ((noyau.R_FREQ, frequence), (noyau.R_GAUCHE, gauche), (noyau.R_DROITE, droite)):
            if valeur is not None:
                self.reglages[indice] = valeur

    def regler_volume(self, gain):
        self.reglages[noyau.R_VOLUME] = gain

    def envoyer(self, source, genre, canal, note, level, temps=0):
        """Dépose un événement dans une file. Renvoie False si elle est pleine."""
        e = self.etat
        with self._verrou:
            i = int(e.ecrits[source])
            if i - e.lus[source] >= noyau.CAPACITE:
                return False
            e.anneaux[source, i % noyau.CAPACITE] = (
                temps, genre, canal, note, level, e.commandes[noyau.C_GENERATION])
            e.ecrits[source] = i + 1  # en dernier : la boucle ne lit que ce qui est complet
        return True

    def echantillon_entendu(self, instant=None):
        """Échantillon qui sort des haut-parleurs à cet instant de l'horloge, en ns. Par défaut, maintenant."""
        if instant is None:
            if not self.actif:
                return float(self.position)
            instant = time.monotonic_ns()
        return (instant - float(self.etat.mesures[noyau.M_ORIGINE])) * self.frequence / 1e9

    def annuler_notes(self):
        """Oublie les notes prévues par le pilote et relâche celles qui sonnent."""
        with self._verrou:
            self.etat.commandes[noyau.C_GENERATION] += 1

    def demarrer(self, config, voix=0, avant=None):
        """Ouvre la carte et lance le fil. Lève ErreurAudio si elle refuse.

        `avant(frequence)` est appelé juste avant le premier bloc.
        """
        self.arreter()
        compiler()  # jamais dans le fil audio : en temps réel, une compilation le ferait tuer
        flux = alsa.ouvrir(config)
        entree = None
        try:
            if config.entree:
                entree = alsa.ouvrir(config, capture=True)
                if entree.frequence != flux.frequence:
                    raise alsa.ErreurAudio("L'entrée et la sortie n'ont pas la même fréquence.")
                alsa.lier(flux, entree)
            self.frequence = flux.frequence
            if avant:
                avant(flux.frequence)
        except BaseException:
            flux.fermer()
            if entree:
                entree.fermer()
            raise
        self.flux, self.flux_entree = flux, entree
        e = self.etat
        for case in (noyau.M_BLOCS, noyau.M_COUPURES, noyau.M_RETARDS, noyau.M_CALCUL_NS,
                     noyau.M_CALCUL_MAX_NS, noyau.M_ERREUR):
            e.mesures[case] = 0
        e.mesures[noyau.M_LATENCE] = int(1e9 * flux.tampon / flux.frequence)
        e.capture[:] = 0
        e.maitre[0] = 0  # le volume monte en douceur
        e.lus[noyau.SOURCE_CLAVIER:] = e.ecrits[noyau.SOURCE_CLAVIER:]
        e.commandes[noyau.C_MARCHE] = 1
        e.commandes[noyau.C_VOIX] = min(voix, noyau.VOIX_MAX)
        lecture = entree or flux
        arguments = (
            flux.pcm, flux.bloc, flux.tampon, flux.canaux, flux.format,
            entree.pcm if entree else 0, lecture.canaux, lecture.format, float(flux.frequence), e,
            noyau.tampons(flux.bloc, flux.canaux), noyau.tampons(flux.bloc, lecture.canaux),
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
        self.etat.commandes[noyau.C_MARCHE] = 0
        if self._fil is not None:
            self._fil.join(5)
            if self._fil.is_alive():
                # Fermer la sortie sous une boucle qui l'utilise ferait planter le programme.
                raise alsa.ErreurAudio("Le fil audio ne répond plus. Redémarre le programme.")
            self._fil = None
        for flux in (self.flux_entree, self.flux):
            if flux:
                flux.fermer()
        self.flux = self.flux_entree = None

    def calculer(self, nb, frequence=48000, bloc=256):
        """Calcule `nb` échantillons sans carte son, aussi vite que possible."""
        if self.actif:
            raise RuntimeError("Le moteur joue déjà.")
        self.frequence = frequence
        sortie = np.zeros((nb, 2))
        for debut in range(0, nb, bloc):
            n = min(bloc, nb - debut)
            noyau.traiter(self.etat, n, float(frequence), 1e9 * self.position / frequence, False)
            sortie[debut:debut + n] = self.etat.melange[:n]
        return sortie

    def attendre_plan(self):
        """Attend que la boucle ait quitté l'ancien plan. Un bloc au plus."""
        limite = time.monotonic() + 2
        while self.actif and self.etat.mesures[noyau.M_PLAN_VU] != self.etat.commandes[noyau.C_PLAN]:
            if time.monotonic() > limite:
                return
            time.sleep(0.0005)

    def mesures(self):
        m = self.etat.mesures.copy()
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
