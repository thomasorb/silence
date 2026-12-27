"""Enregistre ce qu'on joue au clavier, MIDI ou à l'écran, dans la composition.

Chaque note reçue porte l'heure de son arrivée. On la compare à ce qui
s'entendait à cet instant, latence de la carte comprise : une note jouée en
place s'écrit en place, quelle que soit la taille des blocs audio.
"""
from ..audio import noyau
from ..dsp import CONTROLEUR, JOUE, RELACHE, SILENCE_TOTAL
from .composition import PAR_TEMPS, NoteBoucle

_PEDALE = 64
_DUREE_MIN = 12
_ELAN = PAR_TEMPS // 2  # une note jouée si peu avant le départ lui appartient encore


def deswinguer(tic, swing):
    """L'inverse de Morceau.swinguer : la place écrite d'une note jouée avec swing."""
    if swing <= 0.5:
        return tic
    temps, f = divmod(tic / PAR_TEMPS, 1)
    f = f / (2 * swing) if f < swing else 0.5 + (f - swing) / (2 * (1 - swing))
    return (temps + f) * PAR_TEMPS


class Ecoute:
    """Lit les notes jouées, sans les retirer au moteur."""

    def __init__(self, moteur):
        self.moteur = moteur
        self._lus = {s: int(moteur.etat.ecrits[s]) for s in (noyau.SOURCE_CLAVIER, noyau.SOURCE_MIDI)}

    def nouvelles(self):
        """(instant en ns, genre, canal, note, level) de ce qui est arrivé depuis le dernier appel."""
        e, recues = self.moteur.etat, []
        for source, lu in self._lus.items():
            ecrit = int(e.ecrits[source])
            for i in range(max(lu, ecrit - noyau.CAPACITE // 2), ecrit):
                a = e.anneaux[source, i % noyau.CAPACITE]
                if a[noyau.A_TEMPS] > 0:  # sans heure, c'est un son d'essai de l'interface
                    recues.append((float(a[noyau.A_TEMPS]), int(a[noyau.A_TYPE]), int(a[noyau.A_CANAL]), int(a[noyau.A_NOTE]),
                                   float(a[noyau.A_LEVEL])))
            self._lus[source] = ecrit
        return sorted(recues)


class Enregistreur:
    def __init__(self, pilote):
        self.pilote = pilote
        self.calage = PAR_TEMPS // 4  # écart de la grille, ou 0 pour garder le jeu tel quel
        self.actif = False
        self.nombre = 0
        self.boucle = None  # la dernière où la prise a écrit
        self._tenues = {}  # note -> (temps de transport, place, level, piste)
        self._prolongees = {}  # pareil, touche relâchée mais pédale enfoncée
        self._pretes = []  # notes finies, à écrire dès qu'aucun geste de la souris n'est en cours
        self._pedale = False
        self._ecrit = None  # le morceau tel que la prise l'a laissé

    @property
    def composition(self):
        return self.pilote.composition

    def commencer(self, zone=None):
        """Écoute à partir de maintenant. `zone` fait tourner un passage pendant la prise."""
        self.composition.enregistre, self.composition.zone_prise = True, zone
        self.actif, self.nombre, self.boucle, self._ecrit = True, 0, None, None
        self._tenues, self._prolongees, self._pretes, self._pedale = {}, {}, [], False

    def finir(self):
        """Termine la prise. Les notes encore tenues s'arrêtent maintenant. À appeler avant d'arrêter la lecture."""
        if self.actif:
            self.couper()
            self.actif = False
            self.composition.enregistre, self.composition.zone_prise = False, None

    def couper(self):
        """Ferme les notes tenues, par exemple avant un saut de la lecture."""
        temps = self.pilote.temps_entendu()
        for tenues in (self._tenues, self._prolongees):
            for note in list(tenues):
                self._fermer(tenues, note, temps)
        self.ecrire()

    def recevoir(self, evenement, piste):
        instant, genre, _, note, level = evenement
        temps = self.pilote.temps_entendu(instant)
        if temps is None:
            return
        if genre == JOUE and level > 0:
            self._fermer(self._tenues, note, temps)
            self._fermer(self._prolongees, note, temps)
            place = self.pilote.tic_a(temps, _ELAN)
            if place is not None:
                self._tenues[note] = (temps, place, level, piste)
        elif genre in (RELACHE, JOUE):
            if self._pedale and note in self._tenues:
                self._prolongees[note] = self._tenues.pop(note)
            else:
                self._fermer(self._tenues, note, temps)
        elif genre == CONTROLEUR and note == _PEDALE:
            self._pedale = level >= 0.5
            if not self._pedale:
                for n in list(self._prolongees):
                    self._fermer(self._prolongees, n, temps)
        elif genre == SILENCE_TOTAL:
            self.couper()

    def _fermer(self, tenues, note, temps):
        if note in tenues:
            debut, place, level, piste = tenues.pop(note)
            duree = _DUREE_MIN if temps is None else max(_DUREE_MIN, round((temps - debut) * PAR_TEMPS))
            self._pretes.append((place, duree, note, level, piste))

    def ecrire(self):
        """Inscrit les notes finies, sauf pendant un geste de la souris.

        La prise s'annule d'un coup, sauf si autre chose a été modifié pendant ce temps.
        """
        c = self.composition
        if c.en_geste:
            return
        pretes, self._pretes = self._pretes, []
        for place, duree, note, level, piste in pretes:
            m, debut, fin = c.etendue()
            piste = c.seule[1] if c.seule else piste
            if not c.morceau.piste(piste):
                continue
            if self.calage:
                if self.calage % 24 == 0:  # la lecture ne retarde que les croches et les doubles, pas les triolets
                    place = deswinguer(place, m.swing)
                place = round(place / self.calage) * self.calage
                duree = max(1, round(duree / self.calage)) * self.calage
            elif m.swing > 0.5 and round(place) % 24 == 0 and round(place) % PAR_TEMPS:
                place = round(place) + 1  # hors de la grille, pour que la lecture ne la retarde pas une seconde fois
            place = int(round(place))
            if place >= fin:  # jouée juste avant le retour au début : elle était pour le tour suivant
                place = debut
            place = max(place, debut)
            duree = min(duree, fin - place)
            if c.seule:
                self.boucle = c.seule[0]
                neuf = c.morceau.changer_notes(self.boucle, neuves=[NoteBoucle(place, duree, note, level)])
            else:
                neuf, self.boucle, _ = c.morceau.ecrire(piste, place, duree, note, level)
            c.changer(neuf, suite=c.garde is self._ecrit)
            self._ecrit = c.garde
            self.nombre += 1

