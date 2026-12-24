"""Lance la fenêtre de configuration audio : python -m silence"""
import sys

from PyQt6.QtWidgets import QApplication, QMessageBox


def main():
    app = QApplication(sys.argv)
    try:
        from .interface.config_audio import FenetreAudio
    except RuntimeError as e:
        QMessageBox.critical(None, "Silence", str(e))
        return 1
    fenetre = FenetreAudio()
    fenetre.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
