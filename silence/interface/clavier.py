"""Un clavier à l'écran, pour essayer un son sans rien brancher."""
from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QPainter, QPen
from PyQt6.QtWidgets import QWidget

from . import theme

_BLANCHES = (0, 2, 4, 5, 7, 9, 11)
_NOIRES = {0: 1, 1: 3, 3: 6, 4: 8, 5: 10}  # rang de la blanche à gauche -> demi-tons


class Clavier(QWidget):
    """Plus on clique bas sur une touche, plus la note est forte."""

    joue = pyqtSignal(int, float)
    relache = pyqtSignal(int)

    def __init__(self, premiere=36, octaves=5, parent=None):
        super().__init__(parent)
        self.premiere, self.octaves = premiere, octaves
        self._tenue = None
        self.setFixedHeight(58)
        self.setMinimumWidth(420)

    def _touches(self):
        """(rectangle, note, noire), les noires en dernier."""
        nb = 7 * self.octaves + 1
        w = self.width() / nb
        blanches = [(QRectF(i * w, 0, w, self.height()), self.premiere + 12 * (i // 7) + _BLANCHES[i % 7], False) for i in range(nb)]
        noires = [(QRectF((i + 1) * w - 0.3 * w, 0, 0.6 * w, self.height() * 0.6), self.premiere + 12 * (i // 7) + _NOIRES[i % 7], True)
                  for i in range(nb - 1) if i % 7 in _NOIRES]
        return blanches + noires

    def _sous(self, point):
        for r, note, _ in reversed(self._touches()):
            if r.contains(point):
                return note, 0.25 + 0.75 * (point.y() - r.y()) / r.height()
        return None, 0.0

    def _changer(self, note, level=0.0):
        if note == self._tenue:
            return
        if self._tenue is not None:
            self.relache.emit(self._tenue)
        self._tenue = note
        if note is not None:
            self.joue.emit(note, level)
        self.update()

    def mousePressEvent(self, e):
        self._changer(*self._sous(e.position()))

    def mouseMoveEvent(self, e):
        self._changer(*self._sous(e.position()))

    def mouseReleaseEvent(self, _):
        self._changer(None)

    def paintEvent(self, _):
        q = QPainter(self)
        for r, note, noire in self._touches():
            q.setPen(QPen(theme.couleur(theme.CREUX), 1))
            q.setBrush(theme.couleur(theme.ACTIF if note == self._tenue else "#1a1c1e" if noire else "#d9d5cb"))
            q.drawRect(r)
        for r, note, _ in self._touches():
            if note % 12 == 0:
                q.setPen(theme.couleur("#6a6a66"))
                police = q.font()
                police.setPixelSize(8)
                q.setFont(police)
                q.drawText(r.adjusted(-6, 0, 6, -2), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom, f"do{note // 12 - 2}")
