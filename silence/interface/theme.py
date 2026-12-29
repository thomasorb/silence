"""Couleurs et feuille de style de l'interface."""
from PyQt6.QtGui import QColor, QPalette

FOND, PANNEAU, PLAQUE, CREUX = "#191b1d", "#222528", "#2b2f33", "#141618"
TRAIT, TEXTE, DOUX, ACTIF, ALERTE = "#3b4046", "#e6e3dc", "#9aa0a6", "#e8a33d", "#e0604c"
ACCORD, GAMME = "#6fd08c", "#6d93c4"  # notes de l'accord, et autres notes de la gamme
FAMILLES = {"Instruments": "#4fb8a4", "Effets": "#9b8ae0", "Prises": "#7f93a8"}
AUDIO, CV = "#e8e2d0", "#e8a33d"
# Une couleur par appareil d'origine, pour suivre un câble des yeux.
CABLES = ("#e0604c", "#4fb8a4", "#6fa3e8", "#d77fc0", "#8bc34a", "#e8854a", "#9b8ae0", "#57c7e3")

STYLE = f"""
QWidget {{ color: {TEXTE}; font-size: 12px; }}
QMainWindow, QDialog, QScrollArea, #fond {{ background: {FOND}; }}
QScrollArea {{ border: none; }}
#barre {{ background: {PANNEAU}; border-bottom: 1px solid {CREUX}; }}
QMenuBar {{ background: {PANNEAU}; }}
QMenuBar::item {{ padding: 4px 10px; background: transparent; }}
QMenuBar::item:selected {{ background: {PLAQUE}; }}
QToolTip {{ background: {PLAQUE}; color: {TEXTE}; border: 1px solid {TRAIT}; padding: 4px; }}
QPushButton, QToolButton, QLineEdit, QPlainTextEdit, QListWidget, QTreeWidget {{
    background: {PLAQUE}; border: 1px solid {TRAIT}; border-radius: 4px; padding: 4px 8px; }}
QLineEdit, QPlainTextEdit, QListWidget, QTreeWidget {{ background: {CREUX}; }}
QPushButton:hover, QToolButton:hover {{ border-color: {DOUX}; }}
QPushButton:pressed, QToolButton:pressed {{ background: {CREUX}; }}
QPushButton:checked, QToolButton:checked {{ background: {ACTIF}; color: #1b1406; border-color: {ACTIF}; }}
QPushButton:disabled, QToolButton:disabled {{ color: #666b70; }}
QPushButton:focus, QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {ACTIF}; }}
QToolButton::menu-indicator {{ image: none; }}
QMenu {{ background: {PLAQUE}; border: 1px solid {TRAIT}; selection-background-color: {ACTIF};
    selection-color: #1b1406; }}
QMenu::item {{ padding: 5px 22px; }}
QMenu::item:selected {{ background: {ACTIF}; color: #1b1406; }}
QMenu::item:disabled {{ color: #666b70; }}
QMenu::separator {{ height: 1px; background: {TRAIT}; margin: 4px 8px; }}
QGroupBox {{ border: 1px solid {TRAIT}; border-radius: 5px; margin-top: 9px; padding: 8px 6px 6px 6px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 9px; padding: 0 4px; color: {DOUX}; }}
QScrollBar:vertical {{ background: {FOND}; width: 11px; }}
QScrollBar:horizontal {{ background: {FOND}; height: 11px; }}
QScrollBar::handle {{ background: {TRAIT}; border-radius: 5px; min-height: 30px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; border: none; }}
QCheckBox::indicator {{ width: 13px; height: 13px; border: 1px solid {DOUX}; border-radius: 3px; background: {CREUX}; }}
QCheckBox::indicator:checked {{ background: {ACTIF}; border-color: {ACTIF}; }}
QSplitter::handle {{ background: {CREUX}; }}
QSlider::groove:horizontal {{ height: 4px; background: {CREUX}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ACTIF}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {TEXTE}; width: 12px; margin: -5px 0; border-radius: 6px; }}
QListWidget::item:selected, QTreeWidget::item:selected {{ background: {ACTIF}; color: #1b1406; }}
"""


def couleur(code, alpha=255):
    c = QColor(code)
    c.setAlpha(alpha)
    return c


def appliquer(app):
    app.setStyle("Fusion")
    p, R = QPalette(), QPalette.ColorRole
    for role, code in ((R.Window, FOND), (R.WindowText, TEXTE), (R.Base, CREUX), (R.AlternateBase, PANNEAU), (R.Text, TEXTE),
                       (R.Button, PLAQUE), (R.ButtonText, TEXTE), (R.BrightText, ALERTE), (R.Highlight, ACTIF),
                       (R.HighlightedText, "#1b1406"), (R.ToolTipBase, PLAQUE), (R.ToolTipText, TEXTE), (R.PlaceholderText, DOUX),
                       (R.Light, "#454b51"), (R.Mid, TRAIT), (R.Dark, CREUX), (R.Shadow, "#000000"), (R.Link, ACTIF)):
        p.setColor(role, QColor(code))
    for role in (R.WindowText, R.Text, R.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, role, QColor("#666b70"))
    app.setPalette(p)
    app.setStyleSheet(STYLE)
