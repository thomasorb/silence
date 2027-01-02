"""Le rack : des appareils, leurs réglages et leurs câbles. Aucun code d'interface ici.

Le rack traduit son contenu en tableaux (un « plan ») que la boucle audio lit
sans jamais appeler Python.
"""
import json
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .audio import noyau
from .audio.moteur import Moteur

VERSION = 1


class ErreurRack(Exception):
    """Erreur à montrer telle quelle dans l'interface."""


class Appareil:
    """Un exemplaire d'instrument, avec ses réglages et sa mémoire."""

    def __init__(self, ident, classe, nom=None):
        self.id, self.classe, self.nom = ident, classe, nom or classe.nom
        self.canal = 0  # 0 = toutes les notes
        self.fichiers = {f.cle: f.defaut for f in classe.fichiers}
        self.erreurs_fichiers = {}
        self._indices = {p.cle: i for i, p in enumerate(classe.params)}
        self.cibles = np.array([p.vers_position(p.defaut) for p in classe.params] or [0.0])
        self.positions = self.cibles.copy()
        self.meta = np.array(
            [[p.mini, p.maxi, p.courbe, classe.cv_des_params.get(i, -1)] for i, p in enumerate(classe.params)]
            or [[0.0, 1.0, 0.0, -1.0]])
        self.z = np.zeros(max(1, classe.taille_etat))
        self.m = np.zeros(1)
        self.sons = {}
        self.frequence = 0

    def regler(self, cle, valeur):
        i = self._indices[cle]
        self.cibles[i] = self.classe.params[i].vers_position(valeur)

    def valeur(self, cle):
        i = self._indices[cle]
        return self.classe.params[i].vers_valeur(self.cibles[i])

    def valeurs(self):
        return {p.cle: self.valeur(p.cle) for p in self.classe.params}

    def preparer(self, sr):
        """Réserve la mémoire pour cette fréquence. L'ancienne reste valable jusqu'au prochain plan."""
        from .sons import charger_son

        fichiers = self.classe.fichiers
        self.erreurs_fichiers = {}
        blocs, sommaire = [], []
        debut = 3 * len(fichiers) + 1
        for f in fichiers:
            chemin = self.fichiers.get(f.cle) or ""
            son, taux = np.zeros(0), 48000.0
            if chemin:
                try:
                    son, taux = charger_son(chemin)
                except (OSError, ValueError, RuntimeError) as e:
                    self.erreurs_fichiers[f.cle] = str(e)
            sommaire += [debut, len(son), taux]
            blocs.append(son)
            debut += len(son)
        libre = int(self.classe.taille_memoire(sr))
        self.m = np.concatenate([np.array(sommaire + [debut], float), *blocs, np.zeros(libre + 1)])
        if self.frequence != sr:
            self.z = np.zeros(max(1, self.classe.taille_etat))
        self.frequence = sr


@dataclass
class Cable:
    source: int  # identifiant de l'appareil
    sortie: str
    dest: int
    entree: str
    case: int = -1  # numéro du gain dans le moteur

    @property
    def cle(self):
        return self.source, self.sortie, self.dest, self.entree


class Rack:
    def __init__(self, catalogue, moteur=None):
        """`catalogue` donne une classe d'instrument à partir de son identifiant."""
        self.catalogue = catalogue
        self.moteur = moteur or Moteur()
        self.appareils = []
        self.cables = []
        self._prochain = 1
        self._cases_libres = list(range(noyau.MAX_CABLES - 1, -1, -1))
        self._a_liberer = []
        self._en_vie = []  # tableaux lus par le plan actif

    # Contenu

    def appareil(self, ident):
        for a in self.appareils:
            if a.id == ident:
                return a
        raise ErreurRack("Cet appareil n'est plus dans le rack.")

    def ajouter(self, type_, nom=None, position=None, ident=None):
        classe = self.catalogue.classe(type_)
        if len(self.appareils) >= noyau.MAX_NOEUDS:
            raise ErreurRack(f"Le rack est limité à {noyau.MAX_NOEUDS} appareils.")
        if len(classe.entrees) > noyau.MAX_ENTREES or len(classe.params) > noyau.MAX_PARAMS:
            raise ErreurRack(f"{classe.nom} a trop de prises ou de réglages.")
        ident = ident or self._prochain
        self._prochain = max(self._prochain, ident + 1)
        a = Appareil(ident, classe, nom or self._nom_libre(classe.nom))
        a.type = type_
        a.preparer(self.moteur.frequence)
        self.appareils.insert(len(self.appareils) if position is None else position, a)
        try:
            self.publier()
        except Exception:
            self.appareils.remove(a)
            raise
        return a

    def _nom_libre(self, nom):
        pris = {a.nom for a in self.appareils}
        i, candidat = 1, nom
        while candidat in pris:
            i += 1
            candidat = f"{nom} {i}"
        return candidat

    def retirer(self, ident):
        a = self.appareil(ident)
        for c in [c for c in self.cables if ident in (c.source, c.dest)]:
            self._debrancher(c)
        self._attendre_fondu()
        self.appareils.remove(a)
        self.publier()

    def relier(self, source, sortie, dest, entree):
        """Branche une sortie sur une entrée. Plusieurs câbles sur une entrée s'additionnent."""
        a, b = self.appareil(source), self.appareil(dest)
        if sortie not in {s.cle for s in a.classe.sorties} or entree not in {e.cle for e in b.classe.entrees}:
            raise ErreurRack("Cette prise n'existe pas.")
        cable = Cable(source, sortie, dest, entree)
        for c in self.cables:
            if c.cle == cable.cle:
                return c
        if not self._cases_libres:
            raise ErreurRack("Il y a trop de câbles.")
        cable.case = self._cases_libres.pop()
        # Le câble s'ouvre en quelques millisecondes, pour éviter un craquement.
        self.moteur.etat.gains[cable.case] = 0.0 if self.moteur.actif else 1.0
        self.moteur.etat.cibles[cable.case] = 1.0
        self.cables.append(cable)
        self.publier()
        return cable

    def delier(self, cable):
        self._debrancher(cable)
        self._attendre_fondu()
        self.publier()

    def _debrancher(self, cable):
        self.moteur.etat.cibles[cable.case] = 0.0

    def _attendre_fondu(self):
        """Laisse les câbles débranchés se taire, puis les oublie."""
        etat = self.moteur.etat
        limite = time.monotonic() + 0.3
        partis = [c for c in self.cables if etat.cibles[c.case] == 0]
        while self.moteur.actif and time.monotonic() < limite and any(etat.gains[c.case] for c in partis):
            time.sleep(0.002)
        self.cables = [c for c in self.cables if c not in partis]
        self._a_liberer += [c.case for c in partis]

    def deplacer(self, ident, position):
        a = self.appareil(ident)
        self.appareils.remove(a)
        self.appareils.insert(max(0, position), a)

    def charger_fichier(self, ident, cle, chemin):
        a = self.appareil(ident)
        a.fichiers[cle] = str(chemin)
        a.preparer(self.moteur.frequence)
        self.publier()
        return a.erreurs_fichiers.get(cle, "")

    def remplacer_classe(self, type_):
        """Recharge une classe modifiée dans l'éditeur, partout où elle sert."""
        for ident in [a.id for a in self.appareils if a.type == type_]:
            self.changer_type(ident, type_)

    def changer_type(self, ident, type_):
        """Donne une autre classe à un appareil, en gardant réglages et câbles communs."""
        ancien = self.appareil(ident)
        classe = self.catalogue.classe(type_)
        neuf = Appareil(ident, classe, ancien.nom)
        neuf.type, neuf.canal = type_, ancien.canal
        for cle, valeur in ancien.valeurs().items():
            if cle in neuf._indices:
                neuf.regler(cle, valeur)
        neuf.positions[:] = neuf.cibles
        neuf.fichiers.update({c: f for c, f in ancien.fichiers.items() if c in neuf.fichiers})
        neuf.preparer(self.moteur.frequence)
        entrees, sorties = {p.cle for p in classe.entrees}, {p.cle for p in classe.sorties}
        for c in self.cables:
            if (c.dest == ident and c.entree not in entrees) or (c.source == ident and c.sortie not in sorties):
                self._debrancher(c)
        self._attendre_fondu()
        self.appareils[self.appareils.index(ancien)] = neuf
        self.publier()
        return neuf

    # Lecture

    def preparer(self, sr):
        self.moteur.frequence = sr
        for a in self.appareils:
            if a.frequence != sr:
                a.preparer(sr)
        self.publier()

    def demarrer(self, config):
        self.moteur.demarrer(config, avant=self.preparer)

    def calculer(self, secondes, sr=48000, bloc=256):
        """Rend le rack sans carte son. Renvoie un tableau (échantillons, 2)."""
        self.preparer(sr)
        return self.moteur.calculer(int(secondes * sr), sr, bloc)

    # Plan

    def _ordre(self):
        """Range les appareils de l'amont vers l'aval. Dans une boucle, un câble prend une tranche de retard."""
        amont = {a.id: [] for a in self.appareils}
        for c in self.cables:
            if c.source not in amont[c.dest] and c.source != c.dest:
                amont[c.dest].append(c.source)
        ordre, etat = [], {}
        par_id = {a.id: a for a in self.appareils}
        for depart in self.appareils:
            pile = [(depart.id, iter(amont[depart.id]))] if depart.id not in etat else []
            etat.setdefault(depart.id, 1)
            while pile:
                ident, suite = pile[-1]
                suivant = next((s for s in suite if s not in etat), None)
                if suivant is None:
                    ordre.append(par_id[ident])
                    pile.pop()
                else:
                    etat[suivant] = 1
                    pile.append((suivant, iter(amont[suivant])))
        return ordre

    def publier(self):
        """Écrit le plan inactif, puis demande à la boucle de l'utiliser."""
        etat = self.moteur.etat
        plan = 1 - int(etat.commandes[noyau.C_PLAN])
        noeuds, cables = etat.noeuds[plan], etat.cables[plan]
        ordre = self._ordre()
        lignes = {}
        for a in ordre:  # une ligne par sortie, stable tant que l'appareil existe
            lignes[a.id] = None
        suivante = 0
        for a in sorted(ordre, key=lambda a: a.id):
            lignes[a.id] = suivante
            suivante += len(a.classe.sorties)
        if suivante > noyau.MAX_LIGNES:
            raise ErreurRack("Le rack a trop de sorties.")
        en_vie, nb_cables = [], 0
        for i, a in enumerate(ordre):
            classe = a.classe
            n = noeuds[i]
            n[:] = 0
            n[noyau.N_GENRE] = {"entree": noyau.GENRE_ENTREE, "sortie": noyau.GENRE_SORTIE}.get(
                classe.materiel, noyau.GENRE_NOYAU)
            if n[noyau.N_GENRE] == noyau.GENRE_NOYAU:
                n[noyau.N_ADRESSE] = classe.adresse_noyau()
            n[noyau.N_NB_E], n[noyau.N_NB_E_NOYAU] = len(classe.entrees), classe.nb_entrees_noyau
            n[noyau.N_NB_S], n[noyau.N_LIGNE_S] = len(classe.sorties), lignes[a.id]
            n[noyau.N_NB_P] = len(classe.params)
            n[noyau.N_CIBLES], n[noyau.N_POSITIONS] = a.cibles.ctypes.data, a.positions.ctypes.data
            n[noyau.N_META] = a.meta.ctypes.data
            n[noyau.N_NB_Z], n[noyau.N_Z] = len(a.z), a.z.ctypes.data
            n[noyau.N_NB_M], n[noyau.N_M] = len(a.m), a.m.ctypes.data
            n[noyau.N_CANAL], n[noyau.N_NOTES] = a.canal, classe.recoit_notes
            n[noyau.N_CABLE_DEBUT] = nb_cables
            cles = [e.cle for e in classe.entrees]
            for c in self.cables:
                if c.dest == a.id:
                    sorties = [s.cle for s in self.appareil(c.source).classe.sorties]
                    cables[nb_cables] = (cles.index(c.entree), lignes[c.source] + sorties.index(c.sortie), c.case)
                    nb_cables += 1
            n[noyau.N_CABLE_FIN] = nb_cables
            en_vie += [classe, a.cibles, a.positions, a.meta, a.z, a.m]
        etat.nb_noeuds[plan] = len(ordre)
        etat.commandes[noyau.C_PLAN] = plan
        self.moteur.attendre_plan()
        # L'ancien plan n'est plus lu : sa mémoire peut disparaître.
        self._en_vie = en_vie
        self._cases_libres += self._a_liberer
        self._a_liberer = []

    # Sauvegarde

    def vers_dict(self):
        return {
            "version": VERSION,
            "appareils": [
                {"id": a.id, "type": a.type, "nom": a.nom, "canal": a.canal,
                 "reglages": {c: float(f"{v:.9g}") for c, v in a.valeurs().items()}, "fichiers": a.fichiers} for a in self.appareils],
            "cables": [list(c.cle) for c in self.cables],
        }

    def vider(self):
        for c in self.cables:
            self._debrancher(c)
        self._attendre_fondu()
        self.appareils = []
        self.publier()

    def depuis_dict(self, contenu):
        """Remplace le contenu du rack. Renvoie la liste des problèmes rencontrés."""
        if not isinstance(contenu, dict) or not isinstance(contenu.get("appareils"), list):
            raise ErreurRack("Ce fichier n'est pas un rack Silence.")
        if contenu.get("version", 0) > VERSION:
            raise ErreurRack("Ce rack vient d'une version plus récente de Silence.")
        problemes = self.catalogue.accueillir(contenu.get("instruments", {}))
        self.vider()
        for d in contenu["appareils"]:
            try:
                a = self.ajouter(d["type"], d.get("nom"), ident=int(d["id"]))
            except (ErreurRack, KeyError, TypeError, ValueError) as e:
                problemes.append(f"Appareil ignoré : {e}")
                continue
            a.canal = int(d.get("canal", 0))
            for cle, valeur in d.get("reglages", {}).items():
                if cle in a._indices:
                    a.regler(cle, valeur)
            a.positions[:] = a.cibles
            a.fichiers.update({c: f for c, f in d.get("fichiers", {}).items() if c in a.fichiers})
            a.preparer(self.moteur.frequence)
            problemes += [f"{a.nom} : {e}" for e in a.erreurs_fichiers.values()]
        self.publier()
        for cable in contenu.get("cables", []):
            try:
                self.relier(*cable)
            except (ErreurRack, TypeError):
                problemes.append("Un câble n'a pas pu être rebranché.")
        return problemes

    def enregistrer(self, chemin, supplement=None):
        contenu = {**self.vers_dict(), **(supplement or {})}
        if instruments := self.catalogue.emporter(a.type for a in self.appareils):
            contenu["instruments"] = instruments
        temporaire = Path(f"{chemin}.tmp")
        temporaire.write_text(json.dumps(contenu, indent=1, ensure_ascii=False))
        temporaire.replace(chemin)
