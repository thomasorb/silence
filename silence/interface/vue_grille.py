"""La grille d'accords à l'écran, avec la mesure en cours allumée."""
import re

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QPainter, QPen
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QPlainTextEdit, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from ..pilote.grille import ErreurGrille, lire_texte
from . import theme

_HAUT, _BORD = 58, 12


def joli(texte):
    """Écrit un accord avec les signes habituels du jazz."""
    texte = re.sub(r"(?<=[A-G])b|b(?=\d)", "♭", texte)
    return texte.replace("^7", "Δ").replace("^", "Δ").replace("h7", "ø").replace("h", "ø").replace("o7", "°7").replace(
        "o", "°").replace("#", "♯").replace("-", "–")


class VueGrille(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("fond")
        self.grille = None
        self.position = None

    def montrer(self, grille):
        self.grille, self.position = grille, None
        lignes = self._lignes()
        self.setMinimumHeight(_HAUT * len(lignes) + 2 * _BORD)
        self.update()

    def _lignes(self):
        """Quatre mesures par ligne. Une section commence toujours une ligne."""
        lignes = []
        for i, m in enumerate(self.grille.mesures if self.grille else []):
            if not lignes or len(lignes[-1]) == 4 or (m.section and lignes[-1]):
                lignes.append([])
            lignes[-1].append(i)
        return lignes

    def suivre(self, position):
        if position == self.position:
            return
        ancienne, self.position = self.position, position
        self.update()
        if position and position.mesure >= 0 and (ancienne is None or ancienne.mesure != position.mesure):
            zone = self.parentWidget() and self.parentWidget().parentWidget()
            ligne = next(n for n, l in enumerate(self._lignes()) if position.mesure in l)
            if isinstance(zone, QScrollArea):
                zone.ensureVisible(0, _BORD + _HAUT * ligne + _HAUT // 2, 0, _HAUT)

    def paintEvent(self, _):
        if not self.grille:
            return
        q = QPainter(self)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        largeur = (self.width() - 2 * _BORD) / 4
        for n, ligne in enumerate(self._lignes()):
            for k, i in enumerate(ligne):
                self._mesure(q, self.grille.mesures[i], QRectF(_BORD + k * largeur, _BORD + n * _HAUT, largeur, _HAUT), i)

    def _mesure(self, q, m, r, i):
        joue = self.position is not None and self.position.mesure == i
        case = r.adjusted(0, 15, 0, -5)
        if joue:
            q.fillRect(case, theme.couleur(theme.ACTIF, 60))
            pas = case.width() / m.temps
            q.fillRect(QRectF(case.x() + pas * min(self.position.temps, m.temps - 1), case.bottom() - 3, pas, 3),
                       theme.couleur(theme.ACTIF))
        q.setPen(QPen(theme.couleur(theme.DOUX), 1))
        q.drawLine(case.topLeft(), case.bottomLeft())
        q.drawLine(case.topRight(), case.bottomRight())
        for cote, x, sens in ((m.ouvre, case.left(), 1), (m.ferme, case.right(), -1)):
            if cote:
                q.setPen(QPen(theme.couleur(theme.TEXTE), 3))
                q.drawLine(QPointF(x, case.top()), QPointF(x, case.bottom()))
                q.setPen(Qt.PenStyle.NoPen)
                q.setBrush(theme.couleur(theme.TEXTE))
                for dy in (-5, 5):
                    q.drawEllipse(QPointF(x + 7 * sens, case.center().y() + dy), 2, 2)
        police = q.font()
        police.setPixelSize(10)
        police.setBold(True)
        q.setFont(police)
        x = r.x() + 1
        if m.section:
            q.setPen(theme.couleur(theme.ACTIF))
            q.drawText(QPointF(x, r.y() + 11), m.section)
            x += q.fontMetrics().horizontalAdvance(m.section) + 6
        signes = " ".join(s for s in (f"{m.fin}." if m.fin else "", "𝄋" if m.segno else "", "⊕" if m.coda else "", m.texte) if s)
        if signes:
            police.setBold(False)
            q.setFont(police)
            q.setPen(theme.couleur(theme.DOUX))
            q.drawText(QPointF(x, r.y() + 11), q.fontMetrics().elidedText(
                signes, Qt.TextElideMode.ElideRight, int(r.right() - x)))
        pas, marge = case.width() / m.temps, 10 if m.ouvre else 5
        for k, (t, accord) in enumerate(m.accords):
            fin = m.accords[k + 1][0] if k + 1 < len(m.accords) else m.temps
            place = (fin - t) * pas - marge - 1
            texte = joli(accord.texte) if accord else "N.C."
            police.setBold(True)
            for taille in range(17, 8, -1):
                police.setPixelSize(taille)
                q.setFont(police)
                if q.fontMetrics().horizontalAdvance(texte) <= place:
                    break
            q.setPen(theme.couleur(theme.TEXTE))
            q.drawText(QRectF(case.x() + t * pas + marge, case.y(), place + 4, case.height()), Qt.AlignmentFlag.AlignVCenter, texte)


class DialogueGrille(QDialog):
    """Écrire ou corriger une grille au clavier."""

    STYLES = ("Medium Swing", "Up Tempo Swing", "Ballad", "Bossa Nova", "Jazz Waltz", "Even 8ths")
    MODELE = "[A]\n| C^7 | A-7 | D-7 | G7 |\n| C^7 | A7b9 | D-7 G7 | C6 |"

    def __init__(self, grille=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Écrire une grille")
        self.resize(520, 460)
        self.grille = None
        self.titre = QLineEdit(grille.titre if grille else "Nouvelle grille")
        self.style_ = QComboBox()
        self.style_.setEditable(True)
        self.style_.addItems(self.STYLES)
        self.style_.setCurrentText(grille.style if grille else "Medium Swing")
        self.tempo, self.temps = QSpinBox(), QSpinBox()
        self.tempo.setRange(0, 400)
        self.tempo.setSpecialValueText("selon le style")
        self.tempo.setValue(grille.tempo if grille else 0)
        self.temps.setRange(2, 12)
        self.temps.setValue(grille.mesures[0].temps if grille else 4)
        self.texte = QPlainTextEdit(grille.source if grille else self.MODELE)
        self.texte.setStyleSheet("font-family: monospace; font-size: 14px;")
        aide = QLabel("Une mesure entre deux barres. % répète la mesure d'avant, / tient l'accord un temps de plus. "
                      "Majeur ^ ou maj, mineur - ou m, demi-diminué h, diminué o.")
        aide.setWordWrap(True)
        aide.setStyleSheet(f"color: {theme.DOUX};")
        self.message = QLabel()
        self.message.setStyleSheet(f"color: {theme.ALERTE};")
        boutons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        boutons.button(QDialogButtonBox.StandardButton.Cancel).setText("Annuler")
        boutons.accepted.connect(self._valider)
        boutons.rejected.connect(self.reject)
        formulaire = QFormLayout()
        for nom, w in (("Titre", self.titre), ("Style", self.style_), ("Tempo", self.tempo), ("Temps par mesure", self.temps)):
            formulaire.addRow(nom, w)
        page = QVBoxLayout(self)
        page.addLayout(formulaire)
        page.addWidget(self.texte, 1)
        for w in (aide, self.message, boutons):
            page.addWidget(w)

    def _valider(self):
        try:
            self.grille = lire_texte(self.texte.toPlainText(), self.titre.text().strip() or "Sans titre",
                                     self.style_.currentText(), self.tempo.value(), self.temps.value())
        except ErreurGrille as e:
            self.message.setText(str(e))
            return
        self.accept()
