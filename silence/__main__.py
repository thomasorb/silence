"""Lance Silence : `silence [projet.silence]`."""
import argparse
import sys

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QApplication, QMessageBox, QSplashScreen


def _attente(theme):
    """Un petit panneau, parce que la toute première ouverture compile les instruments."""
    image = QPixmap(420, 110)
    image.fill(theme.couleur(theme.PANNEAU))
    panneau = QSplashScreen(image)
    panneau.showMessage("Silence\n\nPréparation des instruments.\nLa première fois, cela prend quelques secondes.",
                        Qt.AlignmentFlag.AlignCenter, theme.couleur(theme.TEXTE))
    panneau.show()
    QApplication.processEvents()
    return panneau


def main():
    lecteur = argparse.ArgumentParser(prog="silence", description="Grilles de jazz, rack d'instruments et éditeur.")
    lecteur.add_argument("projet", nargs="?", help="projet .silence à ouvrir")
    lecteur.add_argument("--audio", action="store_true", help="ouvrir seulement les réglages audio et MIDI")
    arguments = lecteur.parse_args()
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Silence")
    app.setDesktopFileName("silence")
    try:
        from .interface import theme
        from .interface.secours import Secours

        Secours().installer()
        theme.appliquer(app)
        attente = _attente(theme)
        if arguments.audio:
            from .interface.config_audio import FenetreAudio

            fenetre = FenetreAudio()
        else:
            from .interface.fenetre import Fenetre

            fenetre = Fenetre()
            if arguments.projet:
                fenetre.charger_projet(arguments.projet)
            QTimer.singleShot(0, fenetre.preparer_son)
    except RuntimeError as e:
        QMessageBox.critical(None, "Silence", str(e))
        return 1
    fenetre.show()
    attente.finish(fenetre)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
