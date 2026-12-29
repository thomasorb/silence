"""La partition : les mêmes notes que dans les boucles, lues et écrites sur des portées.

Le temps avance régulièrement dans chaque mesure, comme sur le piano roll : un
clic tombe donc toujours là où la note s'écrit.
"""
from dataclasses import dataclass, field

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QScrollArea, QWidget

from ..pilote.composition import PAR_TEMPS, NoteBoucle
from ..pilote.gravure import FA_BAS, SOL_BAS, epeler, graver, hauteur_de, ligatures, son_de_batterie
from . import theme
from .actions import SaisieAccord
from .edition import police_musique
from .symboles import joli, nom_de_note, place_dans_l_accord
from .vue_arrangement import en_mesures
from .vue_temps import AIDE_ACCORDS, TETE, ecrire, ecrire_si_possible

_CLES = {"sol": ("\uE050", 39), "fa": ("\uE062", 31), "batterie": ("\uE069", 41)}
_TETES = {1: "\uE0A2", 2: "\uE0A3"}
_FORMES = {"croix": "\uE0A9", "cercle": "\uE0B3", "losange": "\uE0DB"}
_SILENCES = {0: "\uE4E3", 1: "\uE4E3", 2: "\uE4E4", 4: "\uE4E5", 8: "\uE4E6", 16: "\uE4E7", 32: "\uE4E8"}
_CROCHETS = {8: ("\uE240", "\uE241"), 16: ("\uE242", "\uE243"), 32: ("\uE244", "\uE245")}
_ALTERATIONS = {-2: "\uE264", -1: "\uE260", 0: "\uE261", 1: "\uE262", 2: "\uE263"}
_DIESES, _BEMOLS = (45, 42, 46, 43, 40, 44, 41), (41, 44, 40, 43, 39, 42, 38)
_LETTRES = {Qt.Key.Key_C: 0, Qt.Key.Key_D: 1, Qt.Key.Key_E: 2, Qt.Key.Key_F: 3, Qt.Key.Key_G: 4, Qt.Key.Key_A: 5, Qt.Key.Key_B: 6}
_PORTEE = "#70777d"
_ACCORDS = 2.6  # hauteur de la ligne des accords, en interlignes
# Largeur d'un temps, en interlignes, selon la figure la plus courte de la mesure.
_LARGEURS = ((96, 4.2), (48, 5.4), (32, 7.2), (24, 8.4), (16, 11.0), (0, 15.0))
AIDE = "Clic : écrire une note. Clic droit : effacer. ↑ ↓ : demi-ton. Lettres A à G : écrire au clavier, R : silence. Ctrl+glisser : choisir."
AIDE_TRAIT = "Glisser : déplacer la boucle. Maj+glisser : copier. Tirer le bout : répéter ou raccourcir. Clic droit : autres actions."
AIDE_BORD = "Tire vers la droite pour répéter la boucle, vers la gauche pour jouer moins de temps."
AIDE_LIBRE = "Double-clic : nouvelle boucle. Clic droit : placer une boucle, coller."
AIDE_NOM = "Clic : choisir la piste. Clic droit : couper le son, canal, clé, ordre."


@dataclass
class Portee:
    piste: object
    cle: str  # sol, fa ou batterie
    bas: int  # pas de la ligne du bas
    mini: int = 0  # notes écrites ici, sur un piano à deux portées
    maxi: int = 127


@dataclass
class Systeme:
    y: float = 0.0
    hauteur: float = 0.0
    mesures: list = field(default_factory=list)  # (rang, x, largeur)
    lignes: list = field(default_factory=list)  # y de la ligne du bas de chaque portée
    dessus: list = field(default_factory=list)  # y du haut de chaque portée, sous le nom des boucles
    image: object = None


@dataclass
class Tache:
    """Une tête de note à l'écran, et la note de boucle qu'elle montre."""

    rect: QRectF
    portee: Portee
    source: tuple  # (boucle, NoteBoucle)
    instant: int  # début de la note dans ce qui est affiché


class VuePartition(QWidget):
    def __init__(self, edition, boucle_seule=False, parent=None):
        super().__init__(parent)
        self.setObjectName("fond")
        self.edition, self.boucle_seule = edition, boucle_seule
        self.piste_montree = None  # None : toutes les pistes
        self.e = 8.0  # interligne, en pixels
        self.tete = None
        self._curseur = None
        self.saisie = SaisieAccord(edition, self, self._placer_saisie)
        self._derniere = None  # dernière hauteur écrite, pour rester dans le même octave
        self._tapees = []  # (instant, sources) des notes et des accords écrits au clavier
        self._tenues = set()  # touches enfoncées pendant l'écriture pas à pas : elles forment un accord
        self._accord = None  # le morceau après la dernière note de cet accord
        self._curseur_visible = False  # même sans le focus
        self._boucle_vue = None
        self._geste = self._cadre = self._survol = None
        self.systemes, self.portees, self.tetes, self.figures = [], [], [], {}
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        edition.change.connect(self.actualiser)

    @property
    def curseur(self):
        """(piste, tic) : où s'écrit la prochaine lettre. None tant qu'on n'a rien visé."""
        return self._curseur

    @curseur.setter
    def curseur(self, place):
        self._curseur = place
        if place and not self.boucle_seule:
            self.edition.place = place[1]

    # Ce qu'on montre

    @property
    def _piste(self):
        """Où s'écrit ce qu'on joue au clavier."""
        return self.edition.piste_boucle if self.boucle_seule else self.edition.piste

    @property
    def morceau(self):
        """Le morceau affiché : le vrai, ou la boucle ouverte toute seule."""
        ed = self.edition
        if self.boucle_seule:
            return ed.extrait()
        return ed.morceau

    def montrer_piste(self, piste):
        self.piste_montree = piste
        self.actualiser()

    def showEvent(self, e):
        super().showEvent(e)
        self.actualiser()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if e.size().width() != e.oldSize().width():
            self.actualiser()

    def actualiser(self):
        if self.curseur and not self.edition.morceau.piste(self.curseur[0]):
            self.curseur = None
        if self.boucle_seule and self.edition.boucle != self._boucle_vue:
            self._boucle_vue, self._tapees = self.edition.boucle, []
            self.curseur = (self._piste, 0) if self._curseur_visible else None
        if self.boucle_seule and self.curseur and self.curseur[0] != self._piste:
            self.curseur = (self._piste, self.curseur[1]) if self._piste is not None else None
        if self.isVisible():
            self._composer()
            self.update()

    # Mise en page

    def _faire_portees(self, m):
        portees = []
        montree = self.piste_montree if m.piste(self.piste_montree) else None
        for p in m.pistes:
            if montree in (None, p.id):
                if p.cle == "piano":
                    portees += [Portee(p, "sol", SOL_BAS, 60, 127), Portee(p, "fa", FA_BAS, 0, 59)]
                else:
                    portees.append(Portee(p, p.cle, FA_BAS if p.cle == "fa" else SOL_BAS))
        return portees

    def _composer(self):
        m = self.morceau
        self.systemes, self.tetes, self.figures = [], [], {}
        if m is None or not m.pistes:
            self.portees = []
            self.setMinimumHeight(120)
            return
        e, mesure = self.e, m.mesure
        self.portees = self._faire_portees(m)
        # Une mesure ou deux de libre à la fin, pour continuer d'écrire.
        dernier = max([c.fin for c in m.clips] + [a.debut + 1 for a in m.accords], default=0)
        nombre = -(-dernier // mesure) + (1 if self.boucle_seule else 2)
        nombre = max(nombre, 1 if self.boucle_seule else 8)
        for i, p in enumerate(self.portees):
            notes = [(x.debut, x.fin, x.note.note, x) for c in m.clips if c.piste == p.piste.id for x in m.notes_du_clip(c)
                     if p.mini <= x.note.note <= p.maxi]
            par_mesure = {}
            for n in notes:
                for k in range(n[0] // mesure, (n[1] - 1) // mesure + 1):
                    par_mesure.setdefault(k, []).append(n)
            for k in range(nombre):
                self.figures[i, k] = graver(par_mesure.get(k, []), k * mesure, (k + 1) * mesure, m.armure, p.cle == "batterie")
        largeurs = []
        for k in range(nombre):
            court = min((f.duree for i in range(len(self.portees)) for f in self.figures[i, k]), default=mesure)
            largeurs.append((4 + m.temps * next(l for d, l in _LARGEURS if court >= d)) * e)
        gauche, droite = self._marge(m), self.width() - 1.5 * e
        x, s = gauche, Systeme()
        for k, largeur in enumerate(largeurs):
            if s.mesures and x + largeur > droite:
                self.systemes.append(s)
                x, s = gauche, Systeme()
            s.mesures.append((k, x, largeur))
            x += largeur
        self.systemes.append(s)
        y = 0.8 * e
        for s in self.systemes:
            plein = sum(w for *_, w in s.mesures)
            etirement = (droite - gauche) / plein
            if s is self.systemes[-1]:
                etirement = min(etirement, 1.5)
            x, mesures = gauche, []
            for k, _, w in s.mesures:
                mesures.append((k, x, w * etirement))
                x += w * etirement
            s.mesures, s.y = mesures, y
            y += _ACCORDS * e
            for i, p in enumerate(self.portees):
                dessus, dessous = self._debords(i, mesures)
                premiere = i == 0 or self.portees[i - 1].piste is not p.piste
                s.dessus.append(y + (2.2 * e if premiere else 0))
                y = s.dessus[-1] + dessus * e + 4 * e
                s.lignes.append(y)
                y += dessous * e
            y += 1.6 * e
            s.hauteur = y - s.y
        for s in self.systemes:
            self._placer_tetes(s, m)
        self.setMinimumHeight(int(y + 2 * e))

    def _debords(self, i, mesures):
        """Place prise au-dessus et au-dessous de la portée, en interlignes : têtes et hampes."""
        dessus, dessous, bas = 2.0, 1.8, self.portees[i].bas
        for k, *_ in mesures:
            for f in self.figures[i, k]:
                if f.tetes:
                    montante = self._montante([f], i)
                    haut, creux = (f.tetes[-1].pas - bas) / 2, (f.tetes[0].pas - bas) / 2
                    dessus = max(dessus, haut - 4 + (4.4 if montante else 1.2))
                    dessous = max(dessous, (1.2 if montante else 4.4) - creux)
        return dessus, dessous

    def _marge(self, m):
        """Place prise à gauche par les clés, l'armure et le chiffrage."""
        return (7.2 + abs(m.armure) + 2.2) * self.e

    def _x(self, x, largeur, tic):
        """Abscisse d'un tic de la mesure qui commence en x."""
        return x + 2.6 * self.e + tic / self.morceau.mesure * (largeur - 3.8 * self.e)

    def _y(self, s, i, pas):
        return s.lignes[i] - (pas - self.portees[i].bas) * self.e / 2

    def _placer_tetes(self, s, m):
        for i, p in enumerate(self.portees):
            for k, x, w in s.mesures:
                for f in self.figures[i, k]:
                    for t, cote in self._cotes(f, i):
                        centre = QPointF(self._x(x, w, f.debut) + (0.59 + cote) * self.e, self._y(s, i, t.pas))
                        r = QRectF(centre.x() - 0.75 * self.e, centre.y() - 0.37 * self.e, 1.5 * self.e, 0.74 * self.e)  # moins haut que la tête : on peut écrire juste à côté
                        ev = t.source
                        self.tetes.append(Tache(r, p, (ev.clip.boucle, ev.note), ev.debut))

    def _montante(self, figures, i):
        """La hampe va vers le haut quand les notes sont plutôt basses."""
        if self.portees[i].cle == "batterie":
            return True
        ecarts = [t.pas - self.portees[i].bas - 4 for f in figures for t in f.tetes]
        return abs(min(ecarts)) > abs(max(ecarts)) or (abs(min(ecarts)) == abs(max(ecarts)) and min(ecarts) < 0)

    def _cotes(self, f, i, montante=None):
        """(tête, décalage) : dans un accord, deux notes voisines se mettent de part et d'autre de la hampe."""
        if not f.tetes:
            return []
        if montante is None:
            montante = self._montante([f], i)
        resultat, avant, decale = [], None, False
        for t in f.tetes if montante else reversed(f.tetes):
            decale = avant is not None and abs(t.pas - avant) == 1 and not decale
            resultat.append((t, (1.12 if montante else -1.12) if decale else 0.0))
            avant = t.pas
        return resultat

    # Dessin

    def paintEvent(self, ev):
        q = QPainter(self)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.systemes:
            ecrire(q, QRectF(self.rect()), "Choisis une boucle dans l'arrangement pour l'éditer ici.", theme.DOUX, 13,
                   place=Qt.AlignmentFlag.AlignCenter)
            return
        m, ratio = self.morceau, self.devicePixelRatioF()
        for n, s in enumerate(self.systemes):
            if s.y > ev.rect().bottom() or s.y + s.hauteur < ev.rect().top():
                continue
            if s.image is None:
                s.image = QPixmap(int(self.width() * ratio), int((s.hauteur + 2) * ratio))
                s.image.setDevicePixelRatio(ratio)
                s.image.fill(theme.couleur(theme.FOND))
                p = QPainter(s.image)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.translate(0, -s.y)
                self._dessiner_systeme(p, s, m, n == 0)
                p.end()
            q.drawPixmap(QPointF(0, s.y), s.image)
        self._dessiner_dessus(q, m)

    def _signe(self, q, x, y, signe, couleur=theme.TEXTE, taille=4.0):
        q.setFont(police_musique(taille * self.e))
        q.setPen(theme.couleur(couleur))
        q.drawText(QPointF(x, y), signe)

    def _dessiner_systeme(self, q, s, m, premier):
        e = self.e
        debut, fin = 2.4 * e, s.mesures[-1][1] + s.mesures[-1][2]
        self._dessiner_accords(q, s, m)
        for i, p in enumerate(self.portees):
            bas = s.lignes[i]
            q.setPen(QPen(theme.couleur(_PORTEE), max(1.0, e * 0.11)))
            for l in range(5):
                q.drawLine(QPointF(debut, bas - l * e), QPointF(fin, bas - l * e))
            signe, pas = _CLES[p.cle]
            self._signe(q, debut + 0.5 * e, self._y(s, i, pas), signe)
            x = debut + 3.6 * e
            if p.cle != "batterie" and self.edition.harmonie:
                self._teinter(q, s, i, m)
            if p.cle != "batterie":
                for pas in (_DIESES if m.armure > 0 else _BEMOLS)[:abs(m.armure)]:
                    self._signe(q, x, self._y(s, i, pas - (14 if p.cle == "fa" else 0)), _ALTERATIONS[1 if m.armure > 0 else -1])
                    x += e
            if premier:
                x = debut + (4.4 + abs(m.armure)) * e
                self._signe(q, x, bas - 3 * e, "".join(chr(0xE080 + int(c)) for c in str(m.temps)))
                self._signe(q, x, bas - e, "\uE084")
            if i == 0 or self.portees[i - 1].piste is not p.piste:
                suite = i + 1 < len(self.portees) and self.portees[i + 1].piste is p.piste
                self._dessiner_clips(q, s, i, m)
                if suite:  # accolade du piano
                    bas2 = s.lignes[i + 1]
                    q.save()
                    q.translate(debut - 0.45 * e, bas2)
                    q.scale(2.0, (bas2 - bas + 4 * e) / (4 * e))
                    self._signe(q, -0.5 * e, 0, "\uE000", theme.DOUX)
                    q.restore()
            bas_barre = s.lignes[i + 1] - 4 * e if i + 1 < len(self.portees) and self.portees[i + 1].piste is p.piste else bas
            q.setPen(QPen(theme.couleur(_PORTEE), max(1.0, e * 0.14)))
            for _, x, w in s.mesures:
                q.drawLine(QPointF(x + w, bas - 4 * e), QPointF(x + w, max(bas, bas_barre)))
            self._dessiner_reprises(q, s, i, m)
            for k, x, w in s.mesures:
                self._dessiner_mesure(q, s, i, k, x, w, m)
        q.setPen(QPen(theme.couleur(_PORTEE), max(1.0, e * 0.14)))
        q.drawLine(QPointF(debut, s.lignes[0] - 4 * e), QPointF(debut, s.lignes[-1]))

    def _dessiner_clips(self, q, s, i, m):
        """Au-dessus de la portée, un trait de couleur par boucle, plus pâle quand elle se répète."""
        e, p = self.e, self.portees[i]
        y = s.dessus[i] - 0.4 * e
        k0, x0, _ = s.mesures[0]
        ecrire(q, QRectF(2.4 * e, y - 13, x0 - 2.4 * e, 14), p.piste.nom, theme.DOUX, 11, True)
        q.fillRect(QRectF(x0, y + 1, s.mesures[-1][1] + s.mesures[-1][2] - x0, 1), theme.couleur(theme.TRAIT))
        for c in m.clips_de(p.piste.id):
            b = m.boucle(c.boucle)
            couleur = theme.CABLES[b.couleur % len(theme.CABLES)]
            choisi = not self.boucle_seule and c.id in self.edition.clips
            fois = f" ×{c.duree / b.duree:.3g}".replace(".", ",") if c.duree > b.duree else ""
            t = c.debut - c.decalage
            while t < c.fin:
                a, z = max(t, c.debut), min(t + b.duree, c.fin)
                for k, x, w in s.mesures:
                    g, d = max(a, k * m.mesure), min(z, (k + 1) * m.mesure)
                    if g < d:
                        xg, xd = x + (g - k * m.mesure) / m.mesure * w, x + (d - k * m.mesure) / m.mesure * w
                        trait = QRectF(xg + (2 if g == a else 0), y, xd - xg - (2 if d == z else 0), 3)
                        if choisi:
                            q.fillRect(QRectF(trait.left(), y - 14, trait.width(), 17), theme.couleur(couleur, 60))
                        q.fillRect(trait.adjusted(0, -2 if choisi else 0, 0, 0), theme.couleur(couleur, 235 if a == c.debut or choisi else 110))
                        if g == a:
                            nom = b.nom + fois if a == c.debut else "répétition"
                            if xd - xg > 46:
                                ecrire(q, QRectF(xg + 3, y - 14, xd - xg - 5, 14), nom, couleur if a == c.debut else theme.DOUX, 10)
                t += b.duree

    def _abscisse(self, s, t, fin=False):
        """Où tombe un instant sur le trait des boucles, ou None s'il est ailleurs. `fin` : le bord droit de ce qui finit là."""
        k, reste = divmod(t - 1 if fin else t, self.morceau.mesure)
        return next((x + (reste + fin) / self.morceau.mesure * w for rang, x, w in s.mesures if rang == k), None)

    def _dessiner_reprises(self, q, s, i, m):
        """Les barres de reprise autour d'une boucle qui se répète."""
        e, haut, bas = self.e, s.lignes[i] - 4 * self.e, s.lignes[i]
        for c in m.clips_de(self.portees[i].piste.id):
            d = m.boucle(c.boucle).duree
            if c.duree <= d or c.decalage:
                continue
            for x, sens in ((self._abscisse(s, c.debut), 1), (self._abscisse(s, c.debut + d, True), -1)):
                if x is not None:
                    q.setPen(Qt.PenStyle.NoPen)
                    q.setBrush(theme.couleur(theme.TEXTE))
                    q.drawRect(QRectF(x - (0 if sens > 0 else 0.4 * e), haut, 0.4 * e, bas - haut))
                    q.drawRect(QRectF(x + sens * 0.7 * e, haut, 0.12 * e, bas - haut))
                    for dy in (1.5, 2.5):
                        q.drawEllipse(QPointF(x + sens * 1.25 * e, haut + dy * e), 0.22 * e, 0.22 * e)

    # Accords

    def _harmonies(self, s, m):
        """(mesure, x, largeur, début, fin, accord) de chaque morceau d'accord à l'écran, en tics de la mesure."""
        for k, x, w in s.mesures:
            if self.boucle_seule and k * m.mesure >= m.fin:
                return
            for debut, fin, pose in m.harmonies(k * m.mesure, (k + 1) * m.mesure):
                yield k, x, w, debut - k * m.mesure, fin - k * m.mesure, pose

    def _x_accord(self, x, w, tic):
        return self._x(x, w, tic) if tic else x + 0.6 * self.e

    def _dessiner_accords(self, q, s, m):
        e, haut = self.e, s.y
        for k, x, w, debut, fin, pose in self._harmonies(s, m):
            if pose.debut != k * m.mesure + debut:
                continue
            couleur, xa = pose.couleur(m.armure), self._x_accord(x, w, debut)
            place = (self._x_accord(x, w, fin) if fin < m.mesure else x + w) - xa - 3
            nom = joli(pose.texte)
            ecrire(q, QRectF(xa, haut, place, _ACCORDS * e), nom, theme.ACCORD if couleur and not pose.tenu else theme.DOUX, round(1.9 * e), True)
            suite = q.fontMetrics().horizontalAdvance(nom) + 7
            if couleur and self.edition.harmonie:
                ecrire_si_possible(q, QRectF(xa + suite, haut + 0.2 * e, place - suite, _ACCORDS * e), pose.gamme or couleur.nom, theme.DOUX, 10)

    def _teinter(self, q, s, i, m):
        """Un voile sur les lignes et les interlignes des notes de l'accord, tant qu'il dure."""
        e, bas = self.e, self.portees[i].bas
        for _, x, w, debut, fin, pose in self._harmonies(s, m):
            couleur = pose.couleur(m.armure)
            a, b = self._x_accord(x, w, debut), self._x_accord(x, w, fin) if fin < m.mesure else x + w
            pas = {epeler(60 + n, m.armure)[0] % 7 for n in couleur.accord} if couleur else ()
            for p in range(bas - 2, bas + 11):
                if p % 7 in pas:
                    q.fillRect(QRectF(a, self._y(s, i, p) - 0.25 * e, b - a - 0.3 * e, 0.5 * e), theme.couleur(theme.ACCORD, 26))

    def _placer_saisie(self, t):
        t -= self.edition.origine if self.boucle_seule else 0
        if self.morceau is None or t < 0 or self.boucle_seule and t >= self.morceau.fin:
            return None
        k, reste = divmod(t, self.morceau.mesure)
        s, x = next(((s, self._x_accord(x, w, reste)) for s in self.systemes for rang, x, w in s.mesures if rang == k), (None, 0))
        if s is None:
            return None
        self._montrer(s)
        return QRectF(min(x - 5, self.width() - 160), s.y - 2, 150, _ACCORDS * self.e + 2)

    def _clic_accord(self, e):
        """Un clic au-dessus d'un système écrit ou change un accord. Renvoie False s'il est ailleurs."""
        p, m = e.position(), self.morceau
        s = next((s for s in self.systemes if s.y <= p.y() < s.y + _ACCORDS * self.e), None)
        if s is None:
            return False
        origine = self.edition.origine if self.boucle_seule else 0
        for k, x, w in s.mesures:
            if x <= p.x() < x + w:
                t = self.edition.place_d_accord(origine + k * m.mesure + max(0, min(m.mesure - 1, self._tic(p.x(), x, w))))
                for k2, _, _, debut, _, pose in self._harmonies(s, m):  # sur le nom d'un accord, c'est lui qu'on change
                    xa = self._x_accord(x, w, debut)
                    if k2 == k and pose.debut == k * m.mesure + debut and not pose.tenu and xa <= p.x() <= xa + 1.2 * self.e * len(pose.texte) + 6:
                        t = origine + pose.debut
                t = max(t, origine, 0)
                if e.button() == Qt.MouseButton.LeftButton:
                    self.saisie.ouvrir(t)
                elif e.button() == Qt.MouseButton.RightButton:
                    self.edition.actions.menu_accord(t, lambda: self.saisie.ouvrir(t), e.globalPosition().toPoint())
        return True

    def _encre(self, tete):
        ev = tete.source
        if (ev.clip.boucle, ev.note) in self.edition.notes:
            return theme.ACTIF
        return theme.TEXTE if ev.passage == 0 or self.boucle_seule else "#8d9297"

    def _dessiner_mesure(self, q, s, i, k, x, w, m):
        e, p, figures = self.e, self.portees[i], self.figures[i, k]
        vide = self.boucle_seule and k * m.mesure >= m.fin
        groupes = {r: g for g in ligatures(figures, m.temps) for r in g}
        for r, f in enumerate(figures):
            xf = self._x(x, w, f.debut)
            if not f.tetes:
                hors_clip = m.clip_a(p.piste.id, k * m.mesure + f.debut) is None
                pas = p.bas + (6 if f.valeur < 2 else 4)
                xs = x + w / 2 - 0.6 * e if f.valeur == 0 else xf
                if not (vide or hors_clip and f.valeur == 0):  # une mesure libre reste blanche
                    self._signe(q, xs, self._y(s, i, pas), _SILENCES[f.valeur], theme.DOUX)
                    self._points(q, f, xs + 1.5 * e, self._y(s, i, p.bas + 5))
                continue
            groupe = [figures[j] for j in groupes.get(r, [r])]
            montante = self._montante(groupe, i)
            self._dessiner_accord(q, s, i, k, f, xf, x + w, montante, r in groupes, figures[r + 1:r + 2], x, w)
        for rangs in {id(g): g for g in groupes.values()}.values():
            self._dessiner_ligature(q, s, i, [figures[r] for r in rangs], x, w)
        self._dessiner_triolets(q, s, i, figures, x, w)

    def _points(self, q, f, x, y):
        if f.points:
            q.setPen(Qt.PenStyle.NoPen)
            q.setBrush(theme.couleur(theme.TEXTE))
            q.drawEllipse(QPointF(x, y), 0.2 * self.e, 0.2 * self.e)

    def _dessiner_accord(self, q, s, i, k, f, xf, x_barre, montante, reliee, suivante, x, w):
        e, bas = self.e, self.portees[i].bas
        cotes = self._cotes(f, i, montante)
        for rang, (t, cote) in enumerate(cotes):
            y, xt, encre = self._y(s, i, t.pas), xf + cote * e, self._encre(t)
            q.setPen(QPen(theme.couleur(_PORTEE), max(1.0, e * 0.13)))
            for pas in [*range(bas - 2, t.pas - 1, -2), *range(bas + 10, t.pas + 1, 2)]:
                q.drawLine(QPointF(xt - 0.4 * e, self._y(s, i, pas)), QPointF(xt + 1.6 * e, self._y(s, i, pas)))
            signe = _FORMES.get(t.forme) or _TETES.get(f.valeur, "\uE0A4")
            if self.portees[i].cle != "batterie":
                self._halo(q, xt + 0.59 * e, y, self.edition.couleur_a(self.morceau, k * self.morceau.mesure + f.debut), t.source.note.note)
            self._signe(q, xt, y, signe, encre)
            if t.signe:
                recul = 1.25 + (0.95 if rang % 2 and len(cotes) > 1 else 0) + (1.12 if any(c < 0 for _, c in cotes) else 0)
                self._signe(q, xf - recul * e, y, _ALTERATIONS[t.alteration], encre)
            if f.points:
                q.setPen(Qt.PenStyle.NoPen)
                q.setBrush(theme.couleur(encre))
                q.drawEllipse(QPointF(xf + (2.75 if any(c > 0 for _, c in cotes) else 1.65) * e, y - (0.5 * e if t.pas % 2 == bas % 2 else 0)),
                              0.2 * e, 0.2 * e)
            if t.liee or (t.suite and f.debut == 0):
                sens = 1 if montante else -1
                if t.liee:
                    arrivee = self._x(x, w, suivante[0].debut) - 0.1 * e if suivante else x_barre + 0.2 * e
                    self._liaison(q, xt + 1.25 * e, arrivee, y + sens * 0.55 * e, sens, encre)
                if t.suite and f.debut == 0:
                    self._liaison(q, xt - 1.6 * e, xt - 0.1 * e, y + sens * 0.55 * e, sens, encre)
        if f.valeur > 1 and not reliee:
            hauts = [self._y(s, i, t.pas) for t in f.tetes]
            encre = self._encre(f.tetes[0])
            xh = xf + (1.18 - 0.06 if montante else 0.06) * e
            longueur = (3.5 + (0.8 if f.valeur == 32 else 0)) * e
            depart, bout = (max(hauts), min(hauts) - longueur) if montante else (min(hauts), max(hauts) + longueur)
            q.setPen(QPen(theme.couleur(encre), max(1.0, 0.12 * e)))
            q.drawLine(QPointF(xh, depart), QPointF(xh, bout))
            if f.valeur in _CROCHETS:
                self._signe(q, xh - 0.05 * e, bout, _CROCHETS[f.valeur][0 if montante else 1], encre)

    def _halo(self, q, x, y, couleur, note):
        """Une note de l'accord brille. Les autres notes de la gamme sont cernées, une note étrangère reste nue."""
        role, e = couleur.role(note) if couleur else 0, self.e
        if role == 2:
            q.setPen(Qt.PenStyle.NoPen)
            q.setBrush(theme.couleur(theme.ACCORD, 120))
            q.drawEllipse(QPointF(x, y), 1.05 * e, 0.85 * e)
        elif role == 1:
            q.setPen(QPen(theme.couleur(theme.GAMME), max(1.0, 0.16 * e)))
            q.setBrush(Qt.BrushStyle.NoBrush)
            q.drawEllipse(QPointF(x, y), 0.98 * e, 0.8 * e)

    def _liaison(self, q, a, b, y, sens, encre):
        if b <= a:
            b = a + 0.8 * self.e
        creux = min(1.0, 0.25 + (b - a) / self.e * 0.08) * self.e * sens
        trace = QPainterPath(QPointF(a, y))
        trace.quadTo(QPointF((a + b) / 2, y + 2 * creux), QPointF(b, y))
        trace.quadTo(QPointF((a + b) / 2, y + 2 * creux - sens * 0.4 * self.e), QPointF(a, y))
        q.fillPath(trace, theme.couleur(encre))

    def _dessiner_ligature(self, q, s, i, groupe, x, w):
        e, montante = self.e, self._montante(groupe, i)
        sens = -1 if montante else 1
        xs = [self._x(x, w, f.debut) + (1.12 if montante else 0.06) * e for f in groupe]
        hauts = [[self._y(s, i, t.pas) for t in f.tetes] for f in groupe]
        proches = [min(h) if montante else max(h) for h in hauts]  # la tête du côté de la barre
        pente = max(-e, min(e, (proches[-1] - proches[0]) * 0.5)) / (xs[-1] - xs[0])
        longueur = (3.2 + (0.6 if max(f.valeur for f in groupe) > 16 else 0)) * e
        decalage = [y + sens * longueur - pente * (a - xs[0]) for y, a in zip(proches, xs)]
        origine = min(decalage) if montante else max(decalage)
        barre = lambda a: origine + pente * (a - xs[0])  # noqa: E731
        for f, a, h in zip(groupe, xs, hauts):
            q.setPen(QPen(theme.couleur(self._encre(f.tetes[0])), max(1.0, 0.12 * e)))
            q.drawLine(QPointF(a, max(h) if montante else min(h)), QPointF(a, barre(a)))
        for niveau, valeur in enumerate((8, 16, 32)):
            d = -sens * niveau * 0.78 * e
            traits, k = [], 0
            while k < len(groupe):
                if groupe[k].valeur < valeur:
                    k += 1
                    continue
                j = k
                while j + 1 < len(groupe) and groupe[j + 1].valeur >= valeur:
                    j += 1
                bout = 1.1 * e if k == 0 else -1.1 * e
                traits.append((xs[k], xs[j]) if j > k else (xs[k], xs[k] + bout))
                k = j + 1
            for a, b in traits:
                trace = QPainterPath(QPointF(a, barre(a) + d))
                for px, dy in ((b, 0), (b, -sens * 0.5 * e), (a, -sens * 0.5 * e)):
                    trace.lineTo(px, barre(px) + d + dy)
                q.fillPath(trace, theme.couleur(theme.TEXTE if all(self._encre(f.tetes[0]) == theme.TEXTE for f in groupe)
                                                else self._encre(groupe[0].tetes[0])))

    def _dessiner_triolets(self, q, s, i, figures, x, w):
        par_temps = {}
        for f in figures:
            if f.triolet:
                par_temps.setdefault(f.debut // PAR_TEMPS, []).append(f)
        for groupe in par_temps.values():
            pleines = [f for f in groupe if f.tetes]
            if not pleines:
                continue
            e, montante = self.e, self._montante(pleines, i)
            a = (self._x(x, w, groupe[0].debut) + self._x(x, w, groupe[-1].debut)) / 2 + 0.6 * e
            hauts = [self._y(s, i, t.pas) for f in pleines for t in f.tetes]
            y = min(hauts) - 4.5 * e if montante else max(hauts) + 5.3 * e
            self._signe(q, a - 0.5 * e, y, "\uE883", theme.DOUX)

    def _dessiner_dessus(self, q, m):
        e = self.e
        if self.tete is not None and (place := self._ou_est(self.tete)):
            s, x = place
            q.setPen(QPen(theme.couleur(TETE), 1.5))
            q.drawLine(QPointF(x, s.lignes[0] - 5.5 * e), QPointF(x, s.lignes[-1] + 1.5 * e))
        if self.curseur and (self.hasFocus() or self._curseur_visible) and (place := self._ou_est(self.curseur[1])):
            s, x = place
            rangs = [i for i, p in enumerate(self.portees) if p.piste.id == self.curseur[0]]
            if rangs:
                q.setPen(QPen(theme.couleur(theme.ACTIF), 1.5))
                q.drawLine(QPointF(x, s.lignes[rangs[0]] - 5 * e), QPointF(x, s.lignes[rangs[-1]] + e))
        if self._survol and self._geste is None:
            s, i, k, x, w, tic, pas = self._survol
            xf = self._x(x, w, tic)
            q.setPen(QPen(theme.couleur(theme.ACTIF, 170), 1))
            for l in [*range(self.portees[i].bas - 2, pas - 1, -2), *range(self.portees[i].bas + 10, pas + 1, 2)]:
                q.drawLine(QPointF(xf - 0.4 * e, self._y(s, i, l)), QPointF(xf + 1.6 * e, self._y(s, i, l)))
            q.setOpacity(0.65)
            base = PAR_TEMPS * 4 // self.edition.valeur.base
            self._signe(q, xf, self._y(s, i, pas), _TETES.get(base, "\uE0A4"), theme.ACTIF)
            q.setOpacity(1.0)
        if self._cadre is not None:
            q.setPen(QPen(theme.couleur(theme.ACTIF), 1))
            q.setBrush(theme.couleur(theme.ACTIF, 40))
            q.drawRect(self._cadre.normalized())

    def _ou_est(self, tic):
        """(système, abscisse) d'un instant affiché."""
        k, reste = divmod(tic, self.morceau.mesure)
        for s in self.systemes:
            for rang, x, w in s.mesures:
                if rang == k:
                    return s, self._x(x, w, reste) + 0.59 * self.e
        return None

    def placer_tete(self, tic):
        if tic == self.tete or not self.systemes:
            self.tete = tic
            return
        avant = self.tete is not None and self._ou_est(self.tete)
        self.tete = tic
        apres = tic is not None and self._ou_est(tic)
        for place in (avant, apres):
            if place:
                self.update(int(place[1]) - 3, int(place[0].y), 7, int(place[0].hauteur) + 2)
        if apres and self._geste is None and (not avant or avant[0] is not apres[0]):
            self._montrer(apres[0])

    def _montrer(self, s):
        zone = self.parentWidget() and self.parentWidget().parentWidget()
        if isinstance(zone, QScrollArea):
            zone.ensureVisible(0, int(s.y + s.hauteur / 2), 0, int(min(s.hauteur / 2 + 6, zone.height() / 2 - 2)))

    # Souris

    def _tache(self, p):
        return next((t for t in reversed(self.tetes) if t.rect.contains(p)), None)

    def _systeme(self, p):
        return next((s for s in self.systemes if s.y <= p.y() < s.y + s.hauteur), None)

    def _tic(self, px, x, w):
        """L'inverse de `_x` : le tic, dans la mesure qui commence en x, de la note qui s'écrirait là."""
        return (px - 0.59 * self.e - self._x(x, w, 0)) / (w - 3.8 * self.e) * self.morceau.mesure

    # Le trait de couleur des boucles, au-dessus de chaque piste

    def _temps_du_trait(self, p):
        """L'instant du morceau sous la souris, le long du trait."""
        s = self._systeme(p) or (self.systemes[-1] if p.y() > 0 else self.systemes[0])
        k, x, w = min(s.mesures, key=lambda me: max(me[1] - p.x(), p.x() - me[1] - me[2]))
        return max(0.0, (k + max(0.0, min(1.0, (p.x() - x) / w))) * self.morceau.mesure)

    def _sur_trait(self, p):
        """(rang de portée, clip ou None, "corps" | "gauche" | "droite" | "nom" | "") au-dessus d'une portée, ou None."""
        s = self._systeme(p)
        if s is None or self.boucle_seule:
            return None
        for i, portee in enumerate(self.portees):
            y = s.dessus[i] - 0.4 * self.e
            if y - 15 <= p.y() <= y + 6 and (i == 0 or self.portees[i - 1].piste is not portee.piste):
                break
        else:
            return None
        if p.x() < s.mesures[0][1] - 4:
            return i, None, "nom"
        for c in self.morceau.clips_de(portee.piste.id):
            a, b = self._abscisse(s, c.debut), self._abscisse(s, c.fin, True)
            if b is not None and b - 9 <= p.x() <= b + 4:
                return i, c, "droite"
            if a is not None and a - 1 <= p.x() <= a + 6:
                return i, c, "gauche"
        return i, self.morceau.clip_a(portee.piste.id, self._temps_du_trait(p)), "corps"

    def _clic_trait(self, e, ou):
        """Choisit, puis déplace, copie, étire ou raccourcit une boucle. Mêmes gestes que dans l'arrangement."""
        i, clip, genre = ou
        p, ed, piste, t = e.position(), self.edition, self.portees[i].piste, self._temps_du_trait(e.position())
        gauche, droit = e.button() == Qt.MouseButton.LeftButton, e.button() == Qt.MouseButton.RightButton
        globale = e.globalPosition().toPoint()
        if genre == "nom":
            ed.choisir_piste(piste.id)
            if droit:
                ed.actions.menu_piste(piste, globale)
            return
        temps = int(t // PAR_TEMPS) * PAR_TEMPS
        if clip is None:
            ed.piste = piste.id
            self.curseur = (piste.id, temps // self.morceau.mesure * self.morceau.mesure)
            ed.choisir_clips(())
            if droit:
                ed.actions.menu_vide(globale)
            return
        ctrl, maj = (bool(e.modifiers() & x) for x in (Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier))
        autres = set(ed.clips) if ctrl or clip.id in ed.clips else set()
        if ctrl and clip.id in autres:
            ed.choisir_clips(autres - {clip.id})
            return
        ed.notes = set()
        ed.choisir_boucle_a(piste.id, max(clip.debut, min(clip.fin - 1, int(t))))
        self.curseur = (piste.id, clip.debut)
        ed.choisir_clips([*(autres - {clip.id}), clip.id])
        if gauche and not ctrl:
            self._geste = ("trait", genre, clip, t, maj, list(ed.clips), p)
        elif droit:
            ed.actions.menu_clip(clip, round(t / PAR_TEMPS) * PAR_TEMPS, globale)

    def _tirer_trait(self, p):
        _, genre, clip, t0, copie, ids, depart = self._geste
        ed, c = self.edition, self.edition.composition
        base, t = c.garde, self._temps_du_trait(p)
        caler = lambda x: round(x / PAR_TEMPS) * PAR_TEMPS  # noqa: E731
        if genre == "corps":
            s = self._systeme(p)
            i = min(range(len(self.portees)), key=lambda i: abs(p.y() - (s.lignes[i] - 2 * self.e))) if s else None
            loin = (p - depart).manhattanLength() > 5
            delta = caler(t - t0) if loin else 0
            rangs = base.rang(self.portees[i].piste.id) - base.rang(clip.piste) if loin and s and self._sur_trait(p) else 0
            if copie and (delta or rangs):
                morceau, copies = base.copier_vers(ids, delta, rangs)
                c.essayer(morceau)
                ed.choisir_clips(copies)
            else:
                c.essayer(base.deplacer(ids, delta, rangs) if delta or rangs else base)
                ed.choisir_clips(ids)
            return
        if genre == "droite":
            c.essayer(base.etirer(ids, caler(t) - clip.fin))
        else:
            c.essayer(base.rogner(ids, caler(t) - clip.debut))
        neuf = ed.morceau.clip(clip.id)
        b = ed.morceau.boucle(neuf.boucle)
        fois = f"{neuf.duree / b.duree:.3g}".replace(".", ",")
        ed.aide.emit(f"« {b.nom} » joue {en_mesures(neuf.duree, ed.morceau.mesure)}, soit {fois} fois la boucle.")

    def passage(self):
        """(début, fin) des notes choisies, à leur première apparition, sinon des clips choisis ou de la mesure du repère."""
        ed, m = self.edition, self.edition.morceau
        premieres = {}
        for t in self.tetes:
            if t.source in ed.notes:
                premieres[t.source] = min(t.instant, premieres.get(t.source, t.instant))
        if premieres:
            return min(premieres.values()), max(t + 1 for t in premieres.values())
        if ed.clips:
            return min(m.clip(c).debut for c in ed.clips), max(m.clip(c).fin for c in ed.clips)
        return ed.place, ed.place + 1

    # Notes

    def _viser(self, p):
        """La place d'une note sous la souris : (système, portée, mesure, x, largeur, tic, pas), ou None."""
        s = self._systeme(p)
        if s is None:
            return None
        i = min(range(len(self.portees)), key=lambda i: abs(p.y() - (s.lignes[i] - 2 * self.e)))
        trouve = next(((k, x, w) for k, x, w in s.mesures if x <= p.x() < x + w), None)
        if trouve is None:
            return None
        k, x, w = trouve
        mesure, pas_t = self.morceau.mesure, self.edition.valeur.pas
        brut = self._tic(p.x(), x, w)
        tic = max(0, min((mesure - 1) // pas_t, round(brut / pas_t))) * pas_t
        bas = self.portees[i].bas
        pas = max(bas - 14, min(bas + 22, bas + round((s.lignes[i] - p.y()) / (self.e / 2))))
        if self.portees[i].cle == "batterie":
            pas = max(36, min(47, pas))
        return s, i, k, x, w, tic, pas

    def _hauteur(self, i, pas):
        return son_de_batterie(pas) if self.portees[i].cle == "batterie" else hauteur_de(pas, self.morceau.armure)

    def _ecrire(self, base, piste, t, hauteur, duree=None, level=None):
        """Écrit une note dans `base`. Renvoie (morceau, source)."""
        ed = self.edition
        duree, level = duree or ed.valeur.duree, ed.level if level is None else level
        if not self.boucle_seule:
            m, b, n = base.ecrire(piste, t, duree, hauteur, level)
            return m, (b, n)
        b = base.boucle(ed.boucle)
        if t >= b.duree:
            base = base.regler_duree(b.id, base.arrondir(t + 1))
        n = NoteBoucle(t, duree, hauteur, level)
        return base.changer_notes(b.id, neuves=[n]), (b.id, n)

    def mousePressEvent(self, e):
        p, ed = e.position(), self.edition
        if self._geste or self._cadre is not None or not self.systemes or self._clic_accord(e):
            return
        ou = self._sur_trait(p)
        if ou:
            self._clic_trait(e, ou)
            return
        self._quitter_clips()
        ctrl = bool(e.modifiers() & Qt.KeyboardModifier.ControlModifier)
        tache, vise = self._tache(p), self._viser(p)
        self._tapees = []
        if e.button() == Qt.MouseButton.RightButton:
            if tache:
                ed.supprimer_notes([tache.source])
            return
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if tache:
            piste = tache.portee.piste.id
            ed.piste, self.curseur = piste, (piste, tache.instant)
            if ctrl:
                ed.choisir_notes(ed.notes ^ {tache.source})
                return
            ed.choisir_notes(ed.notes if tache.source in ed.notes else {tache.source})
            n = tache.source[1]
            ed.level, self._derniere = n.level, n.note
            ed.ecouter(piste, n.note, n.level)
            self._geste = ("deplacer", vise, tache, set(ed.notes), n.note)
        elif vise:
            s, i, k, _, _, tic, pas = vise
            piste, t = self.portees[i].piste.id, k * self.morceau.mesure + tic
            ed.piste = piste
            if ctrl:
                self.curseur = (piste, t)
                self._cadre, self._avant = QRectF(p, p), set(ed.notes)
                self.update()
                return
            self._geste = ("neuve", vise, None)
            self._poser(vise)

    def _poser(self, vise):
        """Pendant qu'on tient le bouton, la nouvelle note suit la souris."""
        _, i, k, _, _, tic, pas = vise
        ed, piste, hauteur = self.edition, self.portees[i].piste.id, self._hauteur(i, pas)
        t = k * self.morceau.mesure + tic
        if self._geste[2] == (piste, t, hauteur):
            return
        entendue = self._geste[2] and self._geste[2][2]
        self._geste = ("neuve", vise, (piste, t, hauteur))
        self.curseur, self._derniere = (piste, t + ed.valeur.duree), hauteur
        m, source = self._ecrire(ed.composition.garde, piste, t, hauteur)
        ed.composition.essayer(m)
        ed.choisir_notes({source}, True)
        self.edition.aide.emit("" if ed.est_batterie(piste) else nom_de_note(hauteur, m.armure))
        if hauteur != entendue:
            ed.ecouter(piste, hauteur)

    def mouseMoveEvent(self, e):
        p, ed = e.position(), self.edition
        if self._cadre is not None:
            self._cadre.setBottomRight(p)
            r = self._cadre.normalized()
            ed.choisir_notes(self._avant | {t.source for t in self.tetes if t.rect.intersects(r)})
            return
        if self._geste and self._geste[0] == "trait":
            self._tirer_trait(p)
            return
        ailleurs = self._geste is None and self.systemes and self._survoler_marges(p)
        vise = self._viser(p) if self.systemes and not ailleurs else None
        if self._geste is None:
            survol = None if self._tache(p) else vise
            if survol != self._survol:
                self._survol = survol
                self.update()
            if ailleurs:
                ed.aide.emit(ailleurs)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)
                ed.aide.emit(self._dire_note(p, vise))
            return
        if vise is None:
            return
        if self._geste[0] == "neuve":
            if self.portees[vise[1]].piste.id == self._geste[2][0]:
                self._poser(vise)
            return
        _, depart, tache, notes, entendue = self._geste
        if depart is None:
            return
        mesure = self.morceau.mesure
        dt = (vise[2] - depart[2]) * mesure + vise[5] - depart[5]
        note, i0 = tache.source[1].note, depart[1]
        dn = 0
        if (vise[1], vise[6]) != (i0, depart[6]) and self.portees[vise[1]].piste.id == self.portees[i0].piste.id:
            if ed.est_batterie(ed.piste):
                sons = list(ed.sons(ed.piste))
                but = son_de_batterie(vise[6])
                dn = sons.index(but) - sons.index(note) if but in sons and note in sons else 0
            else:
                dn = hauteur_de(epeler(note, self.morceau.armure)[0] + vise[6] - depart[6], self.morceau.armure) - note
        ed.deplacer_choisies(dt, dn, ed.composition.garde, notes)
        if dn != entendue - note and ed.notes:
            self._geste = (*self._geste[:4], note + dn)
            if not ed.est_batterie(ed.piste):
                ed.ecouter(ed.piste, note + dn)

    def _survoler_marges(self, p):
        """L'aide des accords et du trait des boucles, ou None si la souris est sur les portées."""
        s, ou = self._systeme(p), self._sur_trait(p)
        self.setCursor(Qt.CursorShape.SizeHorCursor if ou and ou[2] in ("gauche", "droite") else Qt.CursorShape.ArrowCursor)
        if s and p.y() < s.y + _ACCORDS * self.e:
            return AIDE_ACCORDS
        if ou:
            return AIDE_NOM if ou[2] == "nom" else AIDE_LIBRE if ou[1] is None else AIDE_BORD if ou[2] == "droite" else AIDE_TRAIT
        return None

    def _dire_note(self, p, vise):
        """Ce que la note sous la souris est dans l'accord du moment, puis les gestes possibles."""
        m, tache = self.morceau, self._tache(p)
        if not (vise and m and m.accords) or self.portees[vise[1]].cle == "batterie":
            return AIDE
        t = tache.instant if tache else vise[2] * m.mesure + vise[5]
        hauteur = tache.source[1].note if tache else self._hauteur(vise[1], vise[6])
        return f"{place_dans_l_accord(hauteur, m.accord_a(t), m.armure)}. {AIDE}"

    def mouseReleaseEvent(self, e):
        geste, self._geste = self._geste, None
        if self._cadre is not None:
            self._cadre = None
        elif geste:
            self.edition.composition.valider()
        self._survol = None
        self.update()

    def mouseDoubleClickEvent(self, e):
        ou = self._sur_trait(e.position()) if self.systemes else None
        if ou and ou[2] != "nom" and e.button() == Qt.MouseButton.LeftButton:
            if ou[1]:
                self.edition.ouvrir()
            else:
                t = int(self._temps_du_trait(e.position()) // self.morceau.mesure) * self.morceau.mesure
                self.edition.actions.nouvelle_boucle(self.portees[ou[0]].piste.id, t)
            return
        self.mousePressEvent(e)

    def leaveEvent(self, e):
        self._survol = None
        self.edition.aide.emit("")
        self.update()

    def wheelEvent(self, e):
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.e = max(5.0, min(14.0, self.e * 1.001 ** e.angleDelta().y()))
            self._survol = None
            self.actualiser()
            e.accept()
        else:
            super().wheelEvent(e)

    # Clavier

    def _taper(self, lettre):
        """Écrit la note de cette lettre la plus proche de la précédente, puis avance."""
        ed, armure = self.edition, self.morceau.armure
        self._quitter_clips()
        piste, t = self.curseur
        if ed.est_batterie(piste):
            return
        depart = self._derniere if self._derniere is not None else 43 if self.morceau.piste(piste).cle == "fa" else 67
        proche = epeler(depart, armure)[0]
        pas = min((p for p in range(proche - 6, proche + 7) if p % 7 == lettre), key=lambda p: abs(p - proche))
        hauteur = hauteur_de(pas, armure)
        m, source = self._ecrire(ed.morceau, piste, t, hauteur)
        ed.composition.changer(m)
        ed.choisir_notes({source}, True)
        ed.ecouter(piste, hauteur)
        self._tapees.append((t, {source}))
        self._derniere = hauteur
        self._avancer(ed.valeur.duree)

    def montrer_curseur(self, visible):
        """Garde à l'écran le repère où s'écrit la prochaine note, et en pose un s'il n'y en a pas."""
        self._curseur_visible, self._tenues = visible, set()
        if visible and not self.curseur and self._piste is not None:
            self.curseur = (self._piste, 0)
        self.update()

    def entrer(self, note, level):
        """Écrit une note jouée au clavier MIDI. Les touches enfoncées ensemble font un accord.

        Un level nul relâche la touche. Le repère avance quand toutes sont relâchées.
        """
        ed = self.edition
        if not level:
            if note in self._tenues:
                self._tenues.remove(note)
                if not self._tenues and self.curseur:
                    self._avancer(ed.valeur.duree)
            return
        if self._geste or ed.composition.en_geste or not self.systemes or self._piste is None:
            return
        self._quitter_clips()
        if not self.curseur or self.curseur[0] != self._piste:
            self.curseur = (self._piste, self.curseur[1] if self.curseur else 0)
        piste, t = self.curseur
        suite = bool(self._tenues) and ed.composition.garde is self._accord
        m, source = self._ecrire(ed.morceau, piste, t, note, level=level)
        ed.composition.changer(m, suite)
        self._accord = ed.composition.garde
        self._tenues.add(note)
        sources = {source}
        if suite and self._tapees:
            sources |= self._tapees.pop()[1]
        self._tapees.append((t, sources))
        ed.choisir_notes(sources, True)
        self._derniere = note

    def _quitter_clips(self):
        """On écrit des notes : Suppr ne doit plus toucher aux boucles choisies."""
        if not self.boucle_seule:
            self.edition.clips = set()

    def _avancer(self, dt):
        self.curseur = (self.curseur[0], max(0, self.curseur[1] + dt))
        place = self._ou_est(self.curseur[1])
        if place:
            self._montrer(place[0])
        self.update()

    def copier(self):
        """Copie les notes choisies, à leur première apparition."""
        premieres = {}
        for t in self.tetes:
            if t.source in self.edition.notes and t.instant < premieres.get(t.source, (1 << 60,))[0]:
                premieres[t.source] = (t.instant, t.portee.piste.id)
        if premieres:
            t0 = min(t for t, _ in premieres.values())
            self.edition.presse = ("notes", sorted(((t - t0, 0, n) for (_, n), (t, _) in premieres.items()), key=lambda x: x[0]))
            fin = max(t + n.duree for (_, n), (t, _) in premieres.items())
            self.curseur = (next(iter(premieres.values()))[1], -(-fin // PAR_TEMPS) * PAR_TEMPS)
        return bool(premieres)

    def coller(self):
        ed = self.edition
        if ed.presse and ed.presse[0] == "notes" and self.curseur:
            m, neuves, (piste, t) = ed.morceau, set(), self.curseur
            for d, _, n in ed.presse[1]:
                m, source = self._ecrire(m, piste, t + d, n.note, n.duree, n.level)
                neuves.add(source)
            ed.composition.changer(m)
            ed.choisir_notes(neuves)
            fin = max(t + d + n.duree for d, _, n in ed.presse[1])
            self.curseur = (piste, -(-fin // PAR_TEMPS) * PAR_TEMPS)
            self.update()

    def _touche_de_clip(self, e):
        """Les raccourcis de l'arrangement, quand une boucle est choisie ou dans le presse-papiers."""
        colle = e.key() == Qt.Key.Key_V and self.edition.presse and self.edition.presse[0] == "clips"
        return bool(self.edition.clips or colle) and self.edition.actions.touche(e)

    def _suivre_place(self):
        """Pose le repère là où une action sur les clips nous a menés."""
        if self.edition.piste is not None:
            self.viser(self.edition.piste, self.edition.place)

    def viser(self, piste, t):
        """Pose le repère à cet endroit du morceau, et le montre."""
        self.curseur, self._tapees = (piste, t), []
        place = self._ou_est(t) if self.systemes else None
        if place:
            self._montrer(place[0])
        self.update()

    def keyPressEvent(self, e):
        K, ed = Qt.Key, self.edition
        ctrl = bool(e.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if not self.systemes:
            super().keyPressEvent(e)
        elif e.key() == K.Key_Escape and self._geste:
            self._geste = None
            ed.composition.abandonner()
        elif e.key() == K.Key_Escape and ed.clips and not self.boucle_seule:
            ed.choisir_clips(())
        elif not self.boucle_seule and not ed.notes and self._touche_de_clip(e):
            self._suivre_place()
        elif ctrl and e.key() in (K.Key_C, K.Key_X):
            if self.copier() and e.key() == K.Key_X:
                ed.supprimer_notes()
        elif ctrl and e.key() == K.Key_V:
            self.coller()
        elif ctrl and e.key() == K.Key_D:
            if self.copier():
                self.coller()
        elif ctrl and e.key() == K.Key_A:
            ed.choisir_notes({t.source for t in self.tetes})
        elif ctrl:
            super().keyPressEvent(e)
        elif self.curseur and e.key() in _LETTRES:
            self._taper(_LETTRES[e.key()])
        elif self.curseur and e.key() in (K.Key_R, K.Key_0):
            ed.choisir_notes(())
            self._avancer(ed.valeur.duree)
        elif e.key() == K.Key_Backspace and self._tapees and ed.notes == self._tapees[-1][1]:
            t, sources = self._tapees.pop()
            self.curseur = (self.curseur[0], t)
            ed.supprimer_notes(sources)
            ed.choisir_notes(self._tapees[-1][1] if self._tapees else (), True)
        elif self.curseur and not ed.notes and e.key() in (K.Key_Left, K.Key_Right):
            self._avancer(ed.valeur.pas if e.key() == K.Key_Right else -ed.valeur.pas)
        elif not ed.touche_de_note(e):
            super().keyPressEvent(e)
