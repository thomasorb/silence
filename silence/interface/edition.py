"""Ce que partagent l'arrangement, le piano roll et la partition : sélection, valeur de note, presse-papiers."""
from PyQt6.QtCore import QObject, QPoint, QPointF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QFontDatabase, QIcon, QPainter, QPainterPath, QPixmap

from dataclasses import dataclass, replace
from pathlib import Path

from ..pilote.composition import PAR_TEMPS
from . import theme

_POLICE = Path(__file__).parent / "polices" / "silence-musique.otf"
_familles = {}


def police_musique(taille):
    """La police des signes de musique. Une hauteur de portée vaut `taille` pixels."""
    if not _familles:
        numero = QFontDatabase.addApplicationFont(str(_POLICE))
        _familles[0] = (QFontDatabase.applicationFontFamilies(numero) or ["Silence Musique"])[0]
    police = QFont(_familles[0])
    police.setPixelSize(max(1, round(taille)))
    return police


def icone(signe, taille=18, cote=24):
    """Icône faite d'un signe de musique, claire au repos et sombre quand le bouton est enfoncé."""
    trace = QPainterPath()
    trace.addText(QPointF(0, 0), police_musique(taille), signe)
    boite, resultat = trace.boundingRect(), QIcon()
    trace.translate(cote / 2 - boite.center().x(), cote / 2 - boite.center().y())
    for etat, couleur in ((QIcon.State.Off, theme.TEXTE), (QIcon.State.On, "#1b1406")):
        image = QPixmap(cote * 2, cote * 2)
        image.setDevicePixelRatio(2)
        image.fill(Qt.GlobalColor.transparent)
        q = QPainter(image)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.fillPath(trace, theme.couleur(couleur))
        q.end()
        resultat.addPixmap(image, QIcon.Mode.Normal, etat)
    return resultat


@dataclass(frozen=True)
class Valeur:
    """La durée des notes qu'on ajoute. Elle règle aussi la grille."""

    base: int = PAR_TEMPS
    pointee: bool = False
    triolet: bool = False

    @property
    def duree(self):
        return self.base * 3 // 2 if self.pointee else self.base * 2 // 3 if self.triolet else self.base

    @property
    def pas(self):
        """Écart entre deux places possibles : jamais plus d'un temps."""
        if self.triolet:
            return min(self.duree, PAR_TEMPS * 2 // 3)
        return min(self.base // 2 if self.pointee else self.base, PAR_TEMPS)


# Touche, tics, nom, signe
VALEURS = (("1", 384, "Ronde", "\uE1D2"), ("2", 192, "Blanche", "\uE1D3"), ("3", 96, "Noire", "\uE1D5"), ("4", 48, "Croche", "\uE1D7"),
           ("5", 24, "Double croche", "\uE1D9"), ("6", 12, "Triple croche", "\uE1DB"))
DEMI_TONS = {Qt.Key.Key_Up: 1, Qt.Key.Key_Down: -1}


class Edition(QObject):
    change = pyqtSignal()  # la musique, la sélection ou un réglage d'édition a changé
    contenu = pyqtSignal()  # la musique a changé
    aide = pyqtSignal(str)

    def __init__(self, composition, parent=None):
        super().__init__(parent)
        self.composition = composition
        self.boucle = None  # boucle ouverte dans l'éditeur
        self.piste = None  # piste choisie : elle reçoit ce qu'on colle et ce qu'on joue
        self._piste_boucle = None  # celle de la boucle ouverte, qui peut être une autre
        self.clips = set()
        self.notes = set()  # (boucle, NoteBoucle)
        self.fraiches = False  # les notes choisies viennent d'être écrites
        self.valeur = Valeur()
        self.level = 0.75
        self.presse = None  # ("clips", …) ou ("notes", …)
        self.ecoute_seule = False
        self.place = 0  # où l'on se trouve dans le morceau : on y colle, et on y reste en changeant de mode
        self._origine = 0  # début du passage de la boucle à l'écran, dans le morceau
        self.harmonie = True  # montre les notes de la gamme et de l'accord
        # Branchés par la fenêtre.
        self.jouer = lambda genre, canal, note, level: None
        self.aller = lambda tic: None
        self.sons = lambda piste: {}
        self.ouvrir = lambda: None  # montre l'éditeur de la boucle choisie
        self.grille = lambda: None  # la grille du pilote
        composition.au_changement = self._musique_changee
        self._reprendre()

    @property
    def morceau(self):
        return self.composition.morceau

    # Suivi de la musique

    def _reprendre(self):
        """Oublie ce qui a disparu de la musique."""
        m = self.morceau
        self.clips = {c for c in self.clips if m.clip(c)}
        if not m.piste(self.piste):
            self.piste = m.pistes[0].id if m.pistes else None
        if not m.boucle(self.boucle):
            self.boucle = None
        elif self.piste == self._piste_boucle:  # la boucle a pu changer de piste : on la suit
            self.piste = self.piste_boucle
        self._piste_boucle = self.piste_boucle
        vivantes = {}
        self.notes = {(b, n) for b, n in self.notes if m.boucle(b) and n in vivantes.setdefault(b, set(m.boucle(b).notes))}
        self._regler_ecoute()

    def _musique_changee(self):
        self._reprendre()
        self.contenu.emit()
        self.change.emit()

    def _regler_ecoute(self):
        self.composition.seule = (self.boucle, self.piste_boucle) if self.ecoute_seule and self.boucle else None

    def ecouter_seule(self, seule):
        self.ecoute_seule = seule
        self._regler_ecoute()
        self.change.emit()

    def regler_valeur(self, **champs):
        """Change la valeur courante, et celle des notes choisies.

        Une note qu'on vient d'écrire garde la sienne : la nouvelle valeur est pour la suivante.
        """
        if champs.get("pointee"):
            champs["triolet"] = False
        if champs.get("triolet"):
            champs["pointee"] = False
        self.valeur = replace(self.valeur, **champs)
        if self.notes and not self.fraiches:
            self.changer_choisies(lambda b, n: replace(n, duree=self.valeur.duree))
            self.composition.valider()
        self.change.emit()

    # Sélection

    def choisir_clips(self, clips):
        """Choisit des clips. Le dernier s'ouvre dans l'éditeur."""
        clips = list(clips)
        self.clips = set(clips)
        if clips:
            c = self.morceau.clip(clips[-1])
            self.notes = {(b, n) for b, n in self.notes if b == c.boucle}
            self.boucle, self.piste, self._piste_boucle = c.boucle, c.piste, c.piste
            if not self._passe_a(c, self._origine):
                self._origine = c.debut - c.decalage
        self._regler_ecoute()
        self.change.emit()

    def choisir_boucle_a(self, piste, t):
        """Choisit le clip joué à cet instant, et le passage de sa boucle. Renvoie le clip, ou None."""
        clip = self.morceau.clip_a(piste, t)
        if clip:
            self._origine = t - self.morceau.local(clip, t)
            self.choisir_clips([clip.id])
        return clip

    # Passage de la boucle à l'écran : une boucle répétée peut passer sous plusieurs accords

    def _passe_a(self, clip, origine):
        d = self.morceau.boucle(clip.boucle).duree
        return clip.debut < origine + d and origine < clip.fin and (origine - clip.debut + clip.decalage) % d == 0

    @property
    def piste_boucle(self):
        """La piste qui joue la boucle ouverte. On peut en choisir une autre sans fermer la boucle."""
        pistes = [c.piste for c in self.morceau.clips if c.boucle == self.boucle]
        return next((p for p in (self.piste, self._piste_boucle) if p in pistes), pistes[0] if pistes else None)

    @property
    def origine(self):
        """Où commence, dans le morceau, le passage à l'écran de la boucle ouverte. None sans boucle."""
        clips = [c for c in self.morceau.clips_de(self.piste_boucle) if c.boucle == self.boucle]
        if not clips:
            return None
        if not any(self._passe_a(c, self._origine) for c in clips):
            c = next((c for c in clips if c.id in self.clips), clips[0])
            self._origine = c.debut - c.decalage
        return self._origine

    def suivre_passage(self, tic):
        """Montre les accords du passage qui s'entend."""
        clip = self.morceau.clip_a(self.piste_boucle, tic)
        if self.morceau.accords and clip and clip.boucle == self.boucle and not self.composition.en_geste:
            origine = tic - self.morceau.local(clip, tic)
            if origine != self.origine:
                self._origine = origine
                self.change.emit()

    def extrait(self):
        """La boucle ouverte toute seule, avec les accords du passage à l'écran. None sans boucle."""
        return self.morceau.extrait(self.boucle, self.piste_boucle, self.origine) if self.boucle else None

    # Accords

    def ecrire_accords(self, t, texte):
        """Écrit un accord ou une suite d'accords. Renvoie la place de la suite. Lève ErreurGrille."""
        m, suite = self.morceau.ecrire_accords(t, texte)
        self.composition.changer(m)
        return suite

    def place_d_accord(self, t):
        """Où écrire un accord quand on clique en t : à la barre de mesure, ou au temps si elle a déjà le sien."""
        m = self.morceau
        barre = int(t // m.mesure) * m.mesure
        return int(t // PAR_TEMPS) * PAR_TEMPS if any(a.debut == barre for a in m.accords) else barre

    def montrer_harmonie(self, visible):
        self.harmonie = visible
        self.change.emit()

    def couleur_a(self, m, t):
        """La couleur à montrer à cet instant de `m`, ou None."""
        pose = m.accord_a(t) if self.harmonie else None
        return pose.couleur(m.armure) if pose else None

    def choisir_piste(self, piste):
        self.piste = piste
        self.change.emit()

    def choisir_notes(self, notes, fraiches=False):
        self.notes, self.fraiches = set(notes), fraiches
        self.change.emit()

    # Son

    def ecouter(self, piste, note, level=None, duree=220):
        """Fait entendre une note tout de suite."""
        p = self.morceau.piste(piste)
        if p:
            self.jouer(1, p.canal, note, self.level if level is None else level)
            QTimer.singleShot(duree, lambda: self.jouer(0, p.canal, note, 0.0))

    def est_batterie(self, piste):
        p = self.morceau.piste(piste)
        return bool(p) and p.cle == "batterie"

    # Notes choisies

    def changer_choisies(self, fonction, base=None, notes=None):
        """Remplace chaque note choisie par fonction(boucle, note), à partir du morceau `base`."""
        m, neuves = base or self.morceau, set()
        par_boucle = {}
        for b, n in notes if notes is not None else self.notes:
            par_boucle.setdefault(b, []).append(n)
        for b, anciennes in par_boucle.items():
            changees = [fonction(b, n) for n in sorted(anciennes, key=lambda n: (n.debut, n.note))]
            m = m.changer_notes(b, anciennes, changees)
            neuves |= {(b, n) for n in changees}
        self.notes = neuves
        self.composition.essayer(m)

    def deplacer_choisies(self, dt, dn, base=None, notes=None):
        """Déplace les notes choisies ensemble, sans en faire sortir une de sa boucle ou du clavier."""
        m, notes = base or self.morceau, list(self.notes if notes is None else notes)
        if not notes:
            return
        dt = max(-min(n.debut for _, n in notes), min(min(m.boucle(b).duree - 1 - n.debut for b, n in notes), dt))
        piste = self.piste_des_notes(notes, m)
        if self.est_batterie(piste):
            sons = list(self.sons(piste))
            echelle = sons or range(128)

            def monter(note):
                i = echelle.index(note) if note in echelle else 0
                return echelle[max(0, min(len(echelle) - 1, i + dn))]
        else:
            dn = max(-min(n.note for _, n in notes), min(127 - max(n.note for _, n in notes), dn))

            def monter(note):
                return note + dn
        self.changer_choisies(lambda _, n: replace(n, debut=n.debut + dt, note=monter(n.note)), m, notes)

    def caler_choisies(self):
        """Pose les notes choisies sur la grille de la valeur courante."""
        pas, m = self.valeur.pas, self.morceau

        def caler(b, n):
            debut = min(round(n.debut / pas), (m.boucle(b).duree - 1) // pas) * pas
            return replace(n, debut=debut, duree=max(1, round(n.duree / pas)) * pas)

        self.changer_choisies(caler)
        self.composition.valider()

    @staticmethod
    def piste_des_notes(notes, m):
        boucles = {b for b, _ in notes}
        return next((c.piste for c in m.clips if c.boucle in boucles), None)

    def supprimer_notes(self, notes=None):
        m = self.morceau
        for b, n in self.notes if notes is None else notes:
            m = m.changer_notes(b, [n])
        self.composition.changer(m)

    def touche_de_note(self, e):
        """Raccourcis communs au piano roll et à la partition. Renvoie False si la touche n'en est pas un."""
        touche, maj = e.key(), bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        ctrl = bool(e.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if not ctrl and e.text() in [v[0] for v in VALEURS]:
            self.regler_valeur(base=next(v[1] for v in VALEURS if v[0] == e.text()))
        elif not ctrl and e.text() == ".":
            self.regler_valeur(pointee=not self.valeur.pointee)
        elif not ctrl and touche == Qt.Key.Key_T:
            self.regler_valeur(triolet=not self.valeur.triolet)
        elif self.notes and not ctrl and touche == Qt.Key.Key_Q:
            self.caler_choisies()
        elif self.notes and touche in DEMI_TONS:
            pas = 12 if maj and not self.est_batterie(self.piste_des_notes(self.notes, self.morceau)) else 1
            self.deplacer_choisies(0, DEMI_TONS[touche] * pas)
            self.composition.valider()
            if self.notes:
                _, n = max(self.notes, key=lambda x: x[1].note)
                self.ecouter(self.piste_des_notes(self.notes, self.morceau), n.note, n.level)
        elif self.notes and touche in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            pas = min(self.valeur.pas, PAR_TEMPS // 2)
            self.deplacer_choisies(-pas if touche == Qt.Key.Key_Left else pas, 0)
            self.composition.valider()
        elif self.notes and touche in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.supprimer_notes()
        elif touche == Qt.Key.Key_Escape:
            self.choisir_notes(())
        else:
            return False
        return True


def distance(a, b):
    d = QPoint(a) - QPoint(b)
    return abs(d.x()) + abs(d.y())
