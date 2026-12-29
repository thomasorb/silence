"""Une erreur dans l'interface se montre, au lieu de fermer Silence avec le travail en cours.

Sans cela, PyQt arrête tout le programme à la première exception d'un clic ou d'un dessin.
"""
import sys
import traceback

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QMessageBox


class Secours:
    def __init__(self):
        self._vues = set()  # une erreur de dessin revient à chaque image : on ne la dit qu'une fois
        self.boite = None

    def installer(self):
        sys.excepthook = self.recevoir

    def recevoir(self, genre, erreur, trace):
        if not issubclass(genre, Exception):  # Ctrl+C dans le terminal
            sys.__excepthook__(genre, erreur, trace)
            QApplication.exit(130)
            return
        lieu = traceback.extract_tb(trace)[-1:]
        cle = (genre, *((l.filename, l.lineno) for l in lieu))
        if cle in self._vues:
            return
        self._vues.add(cle)
        texte = "".join(traceback.format_exception(genre, erreur, trace))
        print(texte, file=sys.stderr, flush=True)
        QTimer.singleShot(0, lambda: self._montrer(texte))  # pas pendant un dessin

    def _montrer(self, texte):
        if self.boite and self.boite.isVisible():
            self.boite.setDetailedText(f"{self.boite.detailedText()}\n{texte}")
            return
        self.boite = QMessageBox(QMessageBox.Icon.Warning, "Silence", "Une erreur est survenue dans l'interface.",
                                 QMessageBox.StandardButton.Ok, QApplication.activeWindow())
        self.boite.setInformativeText("Le morceau est toujours là. Enregistre-le, puis relance Silence si l'affichage reste abîmé.")
        self.boite.setDetailedText(texte)
        self.boite.open()
