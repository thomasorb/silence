"""Le bouton rotatif : il se fabrique tout seul à partir d'un Param."""
import math

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QPainter, QPen
from PyQt6.QtWidgets import QInputDialog, QWidget

from ..instrument import Param
from . import theme


class Bouton(QWidget):
    """Se tourne en glissant vers le haut ou le bas. Maj affine, double-clic remet la valeur de départ."""

    change = pyqtSignal(float)  # valeur réelle
    LARGEUR, HAUTEUR = 72, 82

    def __init__(self, param, valeur=None, couleur=theme.ACTIF, parent=None):
        super().__init__(parent)
        self.param, self.couleur = param, couleur
        self._position = param.vers_position(param.defaut if valeur is None else valeur)
        self._prise = None
        self.setFixedSize(self.LARGEUR, self.HAUTEUR)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setToolTip((f"{param.aide}\n" if param.aide else "")
                        + "Glisser pour régler, Maj pour affiner.\nDouble-clic : valeur de départ. Clic droit : saisir une valeur.")

    @property
    def valeur(self):
        return self.param.vers_valeur(self._position)

    def montrer(self, valeur):
        """Affiche une valeur sans émettre de signal."""
        self._position = self.param.vers_position(valeur)
        self.update()

    def _placer(self, position):
        position = min(1.0, max(0.0, position))
        if position != self._position:
            self._position = position
            self.update()
            self.change.emit(self.valeur)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.RightButton:
            self._saisir()
        elif e.button() == Qt.MouseButton.LeftButton:
            self._prise = e.globalPosition().y()
            self._brut = self._position

    def mouseMoveEvent(self, e):
        if self._prise is None:
            return
        y = e.globalPosition().y()
        fin = 0.1 if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1.0
        self._brut = min(1.0, max(0.0, self._brut + (self._prise - y) * fin / 160))
        self._prise = y
        self._placer(self._brut)

    def mouseReleaseEvent(self, e):
        self._prise = None
        self.update()

    def mouseDoubleClickEvent(self, e):
        self._prise = None
        self._placer(self.param.vers_position(self.param.defaut))

    def wheelEvent(self, e):
        p = self.param
        cran = 1 / (p.maxi - p.mini) if p.courbe == Param.ENTIER else 0.02
        if e.modifiers() & Qt.KeyboardModifier.ShiftModifier and p.courbe != Param.ENTIER:
            cran /= 10
        delta = e.angleDelta().y() or e.angleDelta().x()
        self._placer(self._position + (cran if delta > 0 else -cran if delta < 0 else 0))
        e.accept()

    def _saisir(self):
        p = self.param
        titre = f"{p.titre} ({p.unite})" if p.unite else p.titre
        v, ok = QInputDialog.getDouble(self.window(), "Saisir une valeur", titre, self.valeur, p.mini, p.maxi,
                                       0 if p.courbe == Param.ENTIER else 4)
        if ok:
            self._placer(p.vers_position(v))

    def paintEvent(self, _):
        q = QPainter(self)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        police = q.font()
        police.setPixelSize(10)
        q.setFont(police)
        q.setPen(theme.couleur(theme.DOUX))
        ligne = QRectF(0, 0, self.width(), 14)
        q.drawText(ligne, Qt.AlignmentFlag.AlignCenter,
                   q.fontMetrics().elidedText(self.param.titre, Qt.TextElideMode.ElideRight, self.width() - 2))
        centre, rayon = QPointF(self.width() / 2, 41), 20
        arc = QRectF(centre.x() - rayon, centre.y() - rayon, 2 * rayon, 2 * rayon)
        q.setPen(QPen(theme.couleur(theme.CREUX), 4, cap=Qt.PenCapStyle.RoundCap))
        q.drawArc(arc, -135 * 16 + 360 * 16, -270 * 16)
        # Un réglage centré sur zéro se remplit depuis le milieu.
        zero = self.param.vers_position(0) if self.param.mini < 0 < self.param.maxi else 0.0
        q.setPen(QPen(theme.couleur(self.couleur), 4, cap=Qt.PenCapStyle.RoundCap))
        if abs(self._position - zero) > 0.002:
            q.drawArc(arc, int((225 - 270 * zero) * 16), int(-270 * (self._position - zero) * 16))
        q.setPen(QPen(theme.couleur("#4a5057"), 1))
        q.setBrush(theme.couleur("#3a3f45"))
        q.drawEllipse(centre, 14, 14)
        angle = math.radians(225 - 270 * self._position)
        bout = QPointF(centre.x() + 12 * math.cos(angle), centre.y() - 12 * math.sin(angle))
        pied = QPointF(centre.x() + 5 * math.cos(angle), centre.y() - 5 * math.sin(angle))
        q.setPen(QPen(theme.couleur(theme.TEXTE), 2.4, cap=Qt.PenCapStyle.RoundCap))
        q.drawLine(pied, bout)
        q.setPen(theme.couleur(theme.TEXTE))
        q.drawText(QRectF(0, 65, self.width(), 14), Qt.AlignmentFlag.AlignCenter,
                   q.fontMetrics().elidedText(self.param.texte(self.valeur), Qt.TextElideMode.ElideRight, self.width()))
