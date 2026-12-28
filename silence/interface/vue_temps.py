"""Base de l'arrangement et du piano roll : un axe du temps, une règle, les accords, un zoom et une tête de lecture."""
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QFontMetricsF, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QAbstractScrollArea, QApplication

from . import theme
from .actions import SaisieAccord
from .symboles import joli

TETE = "#f4efe2"
AIDE_ACCORDS = "Clic : écrire un accord, ou une suite (D-7 G7 | C^7). Clic droit : gamme, effacer, reprendre la grille."


def ecrire(q, r, texte, couleur=theme.TEXTE, taille=12, gras=False, place=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter):
    """Écrit un texte dans un rectangle, avec des points de suspension s'il dépasse."""
    police = QApplication.font()  # le pinceau peut garder la police des signes de musique
    police.setPixelSize(taille)
    police.setBold(gras)
    q.setFont(police)
    q.setPen(theme.couleur(couleur))
    q.drawText(r, place, q.fontMetrics().elidedText(texte, Qt.TextElideMode.ElideRight, int(r.width())))


def ecrire_si_possible(q, r, texte, couleur, taille):
    """Écrit un petit texte seulement s'il tient en entier."""
    police = QApplication.font()
    police.setPixelSize(taille)
    if QFontMetricsF(police).horizontalAdvance(texte) <= r.width():
        ecrire(q, r, texte, couleur, taille)


class VueTemps(QAbstractScrollArea):
    GAUCHE, REGLE, HAUT, BAS = 150, 24, 46, 0  # la règle, puis les accords jusqu'à HAUT
    ZOOM_MIN, ZOOM_MAX = 0.02, 4.0

    def __init__(self, edition, zoom, parent=None):
        super().__init__(parent)
        self.edition, self.zoom = edition, zoom  # zoom : pixels par tic
        self.tete = None
        self._fond = None
        self.saisie = SaisieAccord(edition, self.viewport(), self._placer_saisie)
        self._cadre = None  # rectangle de sélection en cours, en coordonnées du contenu
        self.setFrameShape(QAbstractScrollArea.Shape.NoFrame)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.viewport().setMouseTracking(True)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        edition.change.connect(self.actualiser)

    # Coordonnées

    @property
    def dx(self):
        return self.horizontalScrollBar().value()

    @property
    def dy(self):
        return self.verticalScrollBar().value()

    def x(self, t):
        return self.GAUCHE + t * self.zoom - self.dx

    def t(self, x):
        return max(0.0, (x - self.GAUCHE + self.dx) / self.zoom)

    def vue(self):
        """La partie qui défile : tout sauf la règle, les en-têtes et le bas."""
        v = self.viewport()
        return QRectF(self.GAUCHE, self.HAUT, v.width() - self.GAUCHE, v.height() - self.HAUT - self.BAS)

    def taille(self):
        """(durée en tics, hauteur en pixels) du contenu."""
        raise NotImplementedError

    def peindre(self, q):
        raise NotImplementedError

    def par_dessus(self, q):
        pass

    # Affichage

    def actualiser(self):
        self._regler_ascenseurs()
        self._fond = None
        self.viewport().update()

    def _regler_ascenseurs(self):
        tics, hauteur = self.taille()
        r = self.vue()
        h, v = self.horizontalScrollBar(), self.verticalScrollBar()
        h.setRange(0, max(0, round(tics * self.zoom - r.width())))
        h.setPageStep(max(1, int(r.width())))
        h.setSingleStep(30)
        v.setRange(0, max(0, round(hauteur - r.height())))
        v.setPageStep(max(1, int(r.height())))
        v.setSingleStep(20)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.actualiser()

    def scrollContentsBy(self, dx, dy):
        self._fond = None
        self.viewport().update()

    def paintEvent(self, _):
        v = self.viewport()
        if self._fond is None:  # la tête de lecture bouge 25 fois par seconde : le reste n'est peint qu'au besoin
            ratio = v.devicePixelRatioF()
            self._fond = QPixmap(v.size() * ratio)
            self._fond.setDevicePixelRatio(ratio)
            self._fond.fill(theme.couleur(theme.FOND))
            q = QPainter(self._fond)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            self.peindre(q)
            q.end()
        q = QPainter(v)
        q.drawPixmap(0, 0, self._fond)
        self.par_dessus(q)
        if self._cadre is not None:
            q.setClipRect(self.vue())
            q.setPen(QPen(theme.couleur(theme.ACTIF), 1))
            q.setBrush(theme.couleur(theme.ACTIF, 40))
            q.drawRect(self._cadre.normalized().translated(-self.dx, -self.dy))
            q.setClipping(False)
        if self.tete is not None and self.GAUCHE <= self.x(self.tete) <= v.width():
            q.setPen(QPen(theme.couleur(TETE), 1.5))
            x = self.x(self.tete)
            q.drawLine(QPointF(x, 0), QPointF(x, v.height()))

    def placer_tete(self, tic):
        """Montre l'instant qui s'entend. L'image tourne la page quand la lecture sort de la vue."""
        if tic == self.tete:
            return
        self.tete = tic
        if tic is not None and not self.en_geste():
            x = self.x(tic)
            if x > self.viewport().width() - 10 or x < self.GAUCHE:
                self.horizontalScrollBar().setValue(int(tic * self.zoom - 20))
        self.viewport().update()

    def en_geste(self):
        return self._cadre is not None

    def grille(self, q, r, mesure, pas, fin=None):
        """Lignes verticales : mesures, temps, puis subdivisions s'il y a la place."""
        for ecart, code in ((pas, "#23272a"), (96, "#2c3135"), (mesure, "#474d53")):
            if ecart and ecart * self.zoom >= 7:
                q.setPen(QPen(theme.couleur(code), 1))
                t = int(self.t(r.left()) // ecart) * ecart
                while self.x(t) <= r.right():
                    if self.x(t) >= r.left():
                        x = round(self.x(t)) + 0.5
                        q.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
                    t += ecart

    def regle(self, q, mesure):
        """Numéros de mesure, et temps si le zoom le permet."""
        r = QRectF(0, 0, self.viewport().width(), self.REGLE)
        q.fillRect(r, theme.couleur(theme.PANNEAU))
        q.save()
        q.setClipRect(QRectF(self.GAUCHE, 0, r.width(), self.REGLE))
        saut = next(s for s in (1, 2, 4, 8, 16, 32, 64, 128) if s * mesure * self.zoom >= 34 or s == 128)
        k = int(self.t(self.GAUCHE) // (mesure * saut)) * saut
        while self.x(k * mesure) < r.width():
            x = self.x(k * mesure)
            q.setPen(QPen(theme.couleur("#5a6167"), 1))
            q.drawLine(QPointF(x, 6), QPointF(x, self.REGLE))
            ecrire(q, QRectF(x + 4, 0, 40, self.REGLE), str(k + 1), theme.DOUX, 11)
            if saut == 1 and 96 * self.zoom >= 40:
                for temps in range(1, mesure // 96):
                    ecrire(q, QRectF(self.x(k * mesure + temps * 96) + 3, 1, 40, self.REGLE), f"{k + 1}.{temps + 1}", "#5f666c", 9)
            k += saut
        q.restore()

    # Accords

    def origine(self):
        """Instant du morceau où commence cette vue, ou None si elle ne montre rien."""
        return 0

    def accords(self):
        """(début, fin, accord) à montrer, dans le temps de cette vue."""
        raise NotImplementedError

    def bande_accords(self, q, armure, titre="Accords"):
        r = QRectF(0, self.REGLE, self.viewport().width(), self.HAUT - self.REGLE)
        q.fillRect(r, theme.couleur("#1f2326"))
        q.fillRect(QRectF(0, r.bottom() - 1, r.width(), 1), theme.couleur(theme.CREUX))
        q.save()
        q.setClipRect(QRectF(self.GAUCHE, r.top(), r.width(), r.height()))
        for debut, fin, pose in self.accords():
            case = QRectF(self.x(debut), r.top(), (fin - debut) * self.zoom, r.height())
            if case.right() < self.GAUCHE or case.left() > r.right():
                continue
            couleur = pose.couleur(armure)
            if couleur:
                q.fillRect(case.adjusted(1, 1, 0, -2), theme.couleur(theme.ACCORD, 34))
            q.fillRect(QRectF(case.left(), case.top(), 1.5, case.height() - 1), theme.couleur(theme.ACCORD if couleur else theme.DOUX))
            gauche = max(case.left(), self.GAUCHE) + 5
            nom = joli(pose.texte)
            ecrire(q, QRectF(gauche, case.top(), case.right() - gauche - 2, case.height() - 1), nom,
                   theme.DOUX if pose.tenu or not couleur else theme.TEXTE, 13, True)
            suite = gauche + q.fontMetrics().horizontalAdvance(nom) + 8
            if couleur:
                ecrire_si_possible(q, QRectF(suite, case.top() + 1, case.right() - suite - 4, case.height() - 1), pose.gamme or couleur.nom, theme.DOUX, 10)
        q.restore()
        ecrire(q, QRectF(12, r.top(), self.GAUCHE - 16, r.height()), titre, theme.DOUX, 11)

    def _placer_saisie(self, t):
        x = self.x(t - self.origine())
        if x < self.GAUCHE or x > self.viewport().width() - 90:
            self.horizontalScrollBar().setValue(round((t - self.origine()) * self.zoom - 20))
            x = self.x(t - self.origine())
        return QRectF(x, self.REGLE, 150, self.HAUT - self.REGLE)

    def clic_accord(self, e):
        """Un clic dans la bande des accords. Renvoie False s'il est ailleurs."""
        p = e.position()
        if not self.REGLE <= p.y() < self.HAUT:
            return False
        if p.x() >= self.GAUCHE and self.origine() is not None:
            t = self.edition.place_d_accord(self.t(p.x()) + self.origine())
            police = QApplication.font()
            police.setPixelSize(13)
            police.setBold(True)
            for debut, _, pose in self.accords():  # sur le nom d'un accord, c'est lui qu'on change
                if not pose.tenu and self.x(debut) <= p.x() <= self.x(debut) + 8 + QFontMetricsF(police).horizontalAdvance(joli(pose.texte)):
                    t = pose.debut + self.origine()
            t = max(t, self.origine(), 0)
            if e.button() == Qt.MouseButton.LeftButton:
                self.saisie.ouvrir(t)
            elif e.button() == Qt.MouseButton.RightButton:
                self.edition.actions.menu_accord(t, lambda: self.saisie.ouvrir(t), e.globalPosition().toPoint())
        return True

    # Souris

    def zoomer(self, facteur, x=None):
        x = self.GAUCHE if x is None else max(self.GAUCHE, x)
        t = self.t(x)
        self.zoom = max(self.ZOOM_MIN, min(self.ZOOM_MAX, self.zoom * facteur))
        self.actualiser()
        self.horizontalScrollBar().setValue(round(t * self.zoom - (x - self.GAUCHE)))

    def wheelEvent(self, e):
        d = e.angleDelta().y() or e.angleDelta().x()
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoomer(1.0015 ** d, e.position().x())
        elif e.modifiers() & Qt.KeyboardModifier.ShiftModifier or not e.angleDelta().y():
            self.horizontalScrollBar().setValue(self.dx - d)
        else:
            super().wheelEvent(e)
        e.accept()

    def suivre_souris(self, point):
        """Fait défiler la vue quand un geste arrive au bord."""
        r = self.vue()
        if point.x() > r.right() - 12:
            self.horizontalScrollBar().setValue(self.dx + 16)
        elif point.x() < r.left() + 4:
            self.horizontalScrollBar().setValue(self.dx - 16)

    def contenu(self, point):
        return QPointF(point.x() + self.dx, point.y() + self.dy)

    def leaveEvent(self, e):
        self.edition.aide.emit("")
        super().leaveEvent(e)
