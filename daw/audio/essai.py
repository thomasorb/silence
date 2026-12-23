"""Essais de stabilité : une taille de bloc, ou la recherche de la plus petite."""
import time
from dataclasses import dataclass, replace

from .config import BLOCS
from .moteur import Agitation, Moteur

VOIX_ESSAI = 20  # comme le rack d'essai : 8 voix de synthé et 12 de sampleur


@dataclass
class Resultat:
    config: object
    coupures: int
    retards: int
    charge_max: float
    duree: float
    bloc_obtenu: int
    interrompu: bool = False
    erreur: str = ""

    @property
    def stable(self):
        return not (self.coupures or self.retards or self.interrompu or self.erreur)


def essayer(config, duree, suivre=None, annule=None, voix=VOIX_ESSAI):
    """Joue en silence sous charge pendant `duree` secondes et compte les coupures."""
    moteur = Moteur()
    interrompu = False
    with Agitation():
        moteur.demarrer(config, voix=voix)
        try:
            bloc = moteur.flux.bloc
            debut = time.monotonic()
            while (ecoule := time.monotonic() - debut) < duree and moteur.actif:
                if annule and annule():
                    interrompu = True
                    break
                if suivre:
                    suivre(ecoule / duree, moteur.mesures())
                time.sleep(min(0.1, duree / 10))
            mesures, erreur = moteur.mesures(), moteur.erreur
        finally:
            moteur.arreter()
    if not (mesures.blocs or erreur or interrompu):
        erreur = "La sortie n'a joué aucun bloc."
    return Resultat(
        config, mesures.coupures, mesures.retards, mesures.charge_max, ecoule, bloc, interrompu, erreur
    )


def chercher_bloc(config, duree=8.0, suivre=None, annule=None, essai=essayer):
    """Descend de 1024 vers 32 et s'arrête à la première taille instable.

    Renvoie (config conseillée ou None, liste des résultats).
    """
    resultats, meilleure = [], None
    for bloc in sorted((b for b in BLOCS if b <= 1024), reverse=True):
        candidate = replace(config, bloc=bloc)
        if suivre:
            suivre(bloc)
        resultat = essai(candidate, duree, annule=annule)
        resultats.append(resultat)
        # Une carte peut refuser une taille : en dessous, il n'y a plus rien à essayer.
        if not resultat.stable or resultat.bloc_obtenu != bloc:
            break
        meilleure = candidate
    return meilleure, resultats
