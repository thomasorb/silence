"""Le transport : envoie les notes au moteur un peu avant qu'elles sonnent."""
import heapq
import threading
from bisect import bisect_right
from dataclasses import dataclass

from ..audio import noyau
from .accompagnement import CANAL_BATTERIE, PIED, RIMSHOT, Musiciens, STYLES, style_pour, tempo_pour
from .composition import PAR_TEMPS, Composition

AVANCE = 0.4  # secondes préparées à l'avance
TEMPO_MIN, TEMPO_MAX = 30, 400
_RELACHE, _JOUE = 0, 1


@dataclass(frozen=True)
class Position:
    """Où en est la lecture. Pendant le décompte, tour vaut 0 et mesure -1."""

    tour: int
    mesure: int  # rang dans grille.mesures, ou dans la composition
    temps: int
    tic: float = 0.0  # place exacte dans la composition


class Pilote:
    def __init__(self, moteur, avance=AVANCE):
        self.moteur = moteur
        self.avance = avance
        self.grille, self.style = None, "swing"
        self.composition = Composition()
        self.compose = False  # joue la composition au lieu de la grille
        self.tempo = 120.0
        self.tours = 0  # 0 = tourne sans fin
        self.decompte = True
        self.graine = 1
        self.niveaux = {}  # canal -> facteur, 0 pour couper une partie
        self._verrou = threading.RLock()
        self._fil = None
        self._fin = threading.Event()
        self.en_lecture = False
        self._departs = []  # (temps, tour, mesure ou tic)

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
                if self._musiciens:
                    self._musiciens.regler_tempo(tempo)
            self.tempo = tempo

    def regler_style(self, style):
        """Change de style. En cours de lecture, il prend effet au tour suivant."""
        with self._verrou:
            self.style = style
            if self.en_lecture and self._musiciens:
                self._musiciens.style = STYLES[style]
                self._musiciens.regler_tempo(self.tempo)

    # Lecture

    def lire(self, fil=True, depuis=None, decompte=None):
        """Démarre la grille du début, ou la composition à `depuis`.

        Avec fil=False, l'appelant fait avancer lui-même la lecture.
        """
        self.arreter()
        if not self.compose and self.grille is None:
            return
        self._musiciens = None if self.compose else Musiciens(self.grille, self.style, self.graine, self.tempo)
        self._attente, self._ordre = [], 0  # tas de (temps, ordre, genre, canal, note, level)
        self._departs = []
        self._tour, self._suite, self._ecrit = 0, 0.0, 0.0
        depart = self.moteur.position + int(0.1 * self.moteur.frequence)
        self._ancres = [(0.0, float(depart), self.tempo)]  # (temps, échantillon, tempo)
        if self.decompte if decompte is None else decompte:
            self._compter()
        if self.compose:
            _, debut, fin = self.composition.etendue()
            place = depuis if depuis is not None else debut if self.composition.seule else self.composition.depart
            self._place = int(place) if debut <= place < fin else debut
            self._partir()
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

    def aller(self, tic):
        """Continue la composition à partir de cet endroit."""
        if self.en_lecture and self.compose:
            self.lire(depuis=tic, decompte=False)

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
                if self.compose:
                    self._ecrire_composition(limite)
                while not self.compose and self._suite is not None and self._suite <= limite + 1:
                    self._ecrire_tour()
                if not self._attente or self._attente[0][0] > limite:
                    break
                t, _, genre, canal, note, level = self._attente[0]
                facteur = 1.0 if self.compose else self.niveaux.get(canal, 1.0)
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
        temps = self.composition.morceau.temps if self.compose else self.grille.mesures[0].temps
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

    def _partir(self):
        """Commence un tour de la composition à la place voulue."""
        self._tour += 1
        self._origine = self._suite, self._place
        self._departs.append((self._suite, self._tour, self._place))

    def _ecrire_composition(self, limite):
        """Écrit ce qui commence avant `limite`. Le morceau est relu à chaque passage : une retouche s'entend aussitôt."""
        while self._suite is not None and self._suite <= limite:
            morceau, debut, fin = self.composition.etendue()
            if self._place >= fin:
                if 0 < self.tours <= self._tour and not self.composition.enregistre:
                    self._terme, self._suite = self._suite, None
                    return
                self._place = debut
                self._partir()
            depart, place = self._origine
            jusque = min(fin, self._place + int((limite - self._suite) * PAR_TEMPS) + 1)
            for e, canal in morceau.a_jouer(self._place, jusque):
                a, b = morceau.swinguer(e.debut), morceau.swinguer(min(e.fin, fin))
                self._ajouter(depart + a - place / PAR_TEMPS, max(0.02, b - a), canal, e.note.note, e.note.level)
            if self.composition.enregistre and self.composition.metronome:
                for t in range(-(-self._place // PAR_TEMPS) * PAR_TEMPS, jusque, PAR_TEMPS):
                    level = 0.35 if t % morceau.mesure else 0.6
                    self._ajouter(depart + (t - place) / PAR_TEMPS, 0.2, CANAL_BATTERIE, RIMSHOT, level)
            self._place = jusque
            self._suite = depart + (jusque - place) / PAR_TEMPS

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

    def temps_entendu(self, instant=None):
        """Temps de transport qui s'entend à cet instant de l'horloge, ou None si rien n'a joué."""
        with self._verrou:
            if not self.compose or not self._departs:
                return None
            return self._temps(self.moteur.echantillon_entendu(instant))

    def tic_a(self, temps, elan=0):
        """Place dans la composition d'un temps de transport.

        Pendant le décompte, None, sauf dans les derniers `elan` tics, qui comptent pour le départ.
        """
        with self._verrou:
            i = bisect_right(self._departs, (temps, float("inf"), 0)) - 1
            while i + 1 < len(self._departs) and (i < 0 or self._departs[i][1] == 0):
                i += 1  # avant le premier tour
            if i < 0 or not self._departs[i][1]:
                return None
            debut, _, place = self._departs[i]
            tic = place + (temps - debut) * PAR_TEMPS
            return None if tic < place - elan else max(place, tic)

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
            if self.compose and tour:
                tic = min(mesure + (t - debut) * PAR_TEMPS, self.composition.etendue()[2] - 1)
                rang, reste = divmod(int(tic), self.composition.morceau.mesure)
                return Position(tour, rang, reste // PAR_TEMPS, tic)
            return Position(tour, mesure, int(t - debut))


def rendre(rack, grille, tours=1, frequence=48000, queue=3.0, style=None, tempo=None):
    """Joue une grille ou une composition à travers le rack sans carte son. Renvoie le son (échantillons, 2)."""
    import numpy as np

    rack.preparer(frequence)
    pilote = Pilote(rack.moteur)
    if isinstance(grille, Composition):
        pilote.composition, pilote.compose, pilote.tempo = grille, True, grille.tempo
    else:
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
