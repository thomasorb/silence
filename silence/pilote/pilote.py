"""Le transport : envoie les notes au moteur un peu avant qu'elles sonnent."""
import heapq
import threading
from bisect import bisect_right
from dataclasses import dataclass

from ..audio import noyau
from .accompagnement import CANAL_BATTERIE, PIED, RIMSHOT, Musiciens, STYLES, style_pour, tempo_pour

AVANCE = 0.4  # secondes préparées à l'avance
TEMPO_MIN, TEMPO_MAX = 30, 400
_RELACHE, _JOUE = 0, 1


@dataclass(frozen=True)
class Position:
    """Où en est la lecture. Pendant le décompte, tour vaut 0 et mesure -1."""

    tour: int
    mesure: int  # rang dans grille.mesures
    temps: int


class Pilote:
    def __init__(self, moteur, avance=AVANCE):
        self.moteur = moteur
        self.avance = avance
        self.grille, self.style = None, "swing"
        self.tempo = 120.0
        self.tours = 0  # 0 = tourne sans fin
        self.decompte = True
        self.graine = 1
        self.niveaux = {}  # canal -> facteur, 0 pour couper une partie
        self._verrou = threading.RLock()
        self._fil = None
        self._fin = threading.Event()
        self.en_lecture = False

    def charger(self, grille):
        self.arreter()
        self.grille = grille
        self.style = style_pour(grille)
        self.tempo = float(tempo_pour(grille))

    def regler_tempo(self, tempo):
        with self._verrou:
            tempo = float(min(TEMPO_MAX, max(TEMPO_MIN, tempo)))
            if self.en_lecture and tempo != self.tempo:
                # Les notes déjà parties gardent l'ancien tempo, les suivantes prennent le nouveau.
                self._ancres.append((self._ecrit, self._echantillon(self._ecrit), tempo))
                self._musiciens.regler_tempo(tempo)
            self.tempo = tempo

    def regler_style(self, style):
        """Change de style. En cours de lecture, il prend effet au tour suivant."""
        with self._verrou:
            self.style = style
            if self.en_lecture:
                self._musiciens.style = STYLES[style]
                self._musiciens.regler_tempo(self.tempo)

    # Lecture

    def lire(self, fil=True):
        """Démarre du début. Avec fil=False, l'appelant fait avancer lui-même la lecture."""
        self.arreter()
        if self.grille is None:
            return
        self._musiciens = Musiciens(self.grille, self.style, self.graine, self.tempo)
        self._attente, self._ordre = [], 0  # tas de (temps, ordre, genre, canal, note, level)
        self._departs = []  # (temps, tour, mesure)
        self._tour, self._suite, self._ecrit = 0, 0.0, 0.0
        depart = self.moteur.position + int(0.1 * self.moteur.frequence)
        self._ancres = [(0.0, float(depart), self.tempo)]  # (temps, échantillon, tempo)
        if self.decompte:
            self._compter()
        self.en_lecture = True
        if fil:
            self._fin.clear()
            self._fil = threading.Thread(target=self._executer, name="pilote", daemon=True)
            self._fil.start()

    def arreter(self):
        self._fin.set()
        if self._fil is not None and self._fil is not threading.current_thread():
            self._fil.join(2)
        self._fil = None
        if self.en_lecture:
            self.en_lecture = False
            self.moteur.annuler_notes()

    def _executer(self):
        while not self._fin.wait(0.02):
            if not self.avancer():
                return

    def avancer(self):
        """Envoie ce qui doit sonner bientôt. Renvoie False quand tout est joué."""
        with self._verrou:
            if not self.en_lecture:
                return False
            limite = self._temps(self.moteur.position + self.avance * self.moteur.frequence)
            while True:
                while self._suite is not None and self._suite <= limite + 1:
                    self._ecrire_tour()
                if not self._attente or self._attente[0][0] > limite:
                    break
                t, _, genre, canal, note, level = self._attente[0]
                facteur = self.niveaux.get(canal, 1.0)
                if genre == _RELACHE or facteur > 0:
                    if not self.moteur.envoyer(noyau.SOURCE_PILOTE, genre, canal, note, min(1.0, level * facteur),
                                               int(self._echantillon(t))):
                        break  # file pleine : on réessaie au prochain passage
                heapq.heappop(self._attente)
                self._ecrit = max(self._ecrit, t)
            self._ecrit = max(self._ecrit, limite)
            if self._suite is None and self._temps(self.moteur.position) > self._terme:
                self.en_lecture = False
            return self.en_lecture

    def _compter(self):
        temps = self.grille.mesures[0].temps
        for i in range(temps):
            self._ajouter(i, 0.2, CANAL_BATTERIE, RIMSHOT if temps < 4 or i % 2 == 0 else PIED, 0.6)
        self._departs.append((0.0, 0, -1))
        self._suite = float(temps)

    def _ecrire_tour(self):
        self._tour += 1
        dernier = self.tours > 0 and self._tour >= self.tours
        notes, departs = self._musiciens.tour(dernier)
        for n in notes:
            self._ajouter(self._suite + n.debut, n.duree, n.canal, n.note, n.level)
        self._departs += [(self._suite + t, self._tour, m) for t, m in departs]
        self._suite += self._musiciens.duree
        if dernier:
            self._terme, self._suite = self._suite, None

    def _ajouter(self, debut, duree, canal, note, level):
        # À temps égal, une note se relâche avant qu'une autre parte.
        heapq.heappush(self._attente, (debut, 2 * self._ordre + 1, _JOUE, canal, note, level))
        heapq.heappush(self._attente, (debut + duree - 1e-4, 2 * self._ordre, _RELACHE, canal, note, 0.0))
        self._ordre += 1

    # Temps et échantillons

    def _echantillon(self, temps):
        t0, e0, tempo = next(a for a in reversed(self._ancres) if a[0] <= temps or a is self._ancres[0])
        return e0 + (temps - t0) * 60 * self.moteur.frequence / tempo

    def _temps(self, echantillon):
        t0, e0, tempo = next(a for a in reversed(self._ancres) if a[1] <= echantillon or a is self._ancres[0])
        return t0 + (echantillon - e0) * tempo / 60 / self.moteur.frequence

    def position(self):
        """Position entendue en ce moment, ou None à l'arrêt."""
        with self._verrou:
            if not self.en_lecture:
                return None
            t = self._temps(self.moteur.position)
            i = bisect_right(self._departs, (t, float("inf"), 0)) - 1
            if i < 0:
                return None
            debut, tour, mesure = self._departs[i]
            return Position(tour, mesure, int(t - debut))


def rendre(rack, grille, tours=1, frequence=48000, queue=3.0, style=None, tempo=None):
    """Joue une grille à travers le rack sans carte son. Renvoie le son (échantillons, 2)."""
    import numpy as np

    rack.preparer(frequence)
    pilote = Pilote(rack.moteur)
    pilote.charger(grille)
    pilote.tours = tours
    if style:
        pilote.style = style
    if tempo:
        pilote.tempo = float(tempo)
    pilote.lire(fil=False)
    pas, morceaux = 4096, []
    while pilote.avancer():
        morceaux.append(rack.moteur.calculer(pas, frequence))
    morceaux.append(rack.moteur.calculer(int(queue * frequence), frequence))
    return np.concatenate(morceaux)
