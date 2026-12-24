"""La boîte d'un appareil : sa façade et son panneau arrière.

Tout vient des déclarations de la classe. Aucun instrument n'a de code
d'interface : ajouter une ligne `Param` ajoute un bouton.
"""
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QPainter, QPen
from PyQt6.QtWidgets import (
    QComboBox, QFileDialog, QFrame, QLabel, QMenu, QPushButton, QToolButton, QWidget,
)

from ..instrument import Choix, Fichier
from ..sons import BATTERIE, PREFIXE
from . import theme
from .bouton import Bouton

LARGEUR = 860
_ENTETE, _MARGE, _ECART = 30, 12, 8
FILTRE_SONS = "Sons (*.wav *.mp3 *.flac *.ogg *.aiff *.aif);;Tous les fichiers (*)"


def disposer(widgets, largeur, x0=0, y0=0, ecart=_ECART):
    """Range des widgets de gauche à droite, avec retour à la ligne. Renvoie le bas occupé."""
    x, y, haut = x0, y0, 0
    for w in widgets:
        if x > x0 and x + w.width() > x0 + largeur:
            x, y, haut = x0, y + haut + ecart, 0
        w.move(x, y)
        x += w.width() + ecart
        haut = max(haut, w.height())
    return y + haut


class ChoixListe(QWidget):
    """Un réglage à choisir dans une liste."""

    change = pyqtSignal(float)

    def __init__(self, param, valeur, parent=None):
        super().__init__(parent)
        self.param = param
        titre = QLabel(param.titre, self)
        titre.setStyleSheet(f"color: {theme.DOUX}; font-size: 10px;")
        self.liste = QComboBox(self)
        self.liste.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.liste.addItems(param.choix)
        self.liste.setCurrentIndex(int(valeur))
        self.liste.activated.connect(lambda i: self.change.emit(float(i)))
        largeur = max(84, self.liste.sizeHint().width() + 4)
        titre.setGeometry(2, 0, largeur, 14)
        self.liste.setGeometry(0, 26, largeur, 28)
        self.setFixedSize(largeur, Bouton.HAUTEUR)

    def montrer(self, valeur):
        self.liste.setCurrentIndex(int(round(valeur)))


class ChoixFichier(QWidget):
    """Un son à choisir, fourni avec Silence ou pris sur le disque."""

    choisi = pyqtSignal(str)

    def __init__(self, declaration, parent=None):
        super().__init__(parent)
        titre = QLabel(declaration.titre, self)
        titre.setStyleSheet(f"color: {theme.DOUX}; font-size: 10px;")
        titre.setGeometry(2, 0, 140, 14)
        self.bouton = QToolButton(self)
        self.bouton.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.bouton.setGeometry(0, 26, 150, 28)
        self.bouton.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self)
        menu.addAction("Choisir un fichier…", self._parcourir)
        fournis = menu.addMenu("Sons fournis")
        for nom, *_ in BATTERIE:
            fournis.addAction(nom.capitalize(), lambda n=nom: self.choisi.emit(PREFIXE + n))
        menu.addSeparator()
        menu.addAction("Vider", lambda: self.choisi.emit(""))
        self.bouton.setMenu(menu)
        self._chemin = ""
        self.setFixedSize(150, Bouton.HAUTEUR)

    def montrer(self, chemin, erreur=""):
        self._chemin = chemin
        nom = chemin.removeprefix(PREFIXE).capitalize() if chemin.startswith(PREFIXE) else Path(chemin).name
        self.bouton.setText(self.bouton.fontMetrics().elidedText(nom or "Aucun son", Qt.TextElideMode.ElideMiddle, 128))
        self.bouton.setToolTip(erreur or chemin or "Choisir un son WAV ou MP3")
        self.bouton.setStyleSheet(f"border-color: {theme.ALERTE};" if erreur else "")

    def _parcourir(self):
        dossier = "" if not self._chemin or self._chemin.startswith(PREFIXE) else str(Path(self._chemin).parent)
        chemin, _ = QFileDialog.getOpenFileName(self.window(), "Choisir un son", dossier, FILTRE_SONS)
        if chemin:
            self.choisi.emit(chemin)


class Groupe(QFrame):
    """Un cadre titré autour de quelques réglages."""

    def __init__(self, titre, widgets, largeur, parent=None):
        super().__init__(parent)
        self.setObjectName("groupe")
        self.setStyleSheet(f"#groupe {{ border: 1px solid {theme.TRAIT}; border-radius: 5px; }}")
        haut = 6
        if titre:
            label = QLabel(self)
            label.setStyleSheet(f"color: {theme.DOUX}; font-weight: 600; font-size: 11px;")
            haut = 22
        for w in widgets:
            w.setParent(self)
        bas = disposer(widgets, largeur - 12, 6, haut, 2)
        droite = max(w.x() + w.width() for w in widgets) + 6
        if titre:
            label.setText(label.fontMetrics().elidedText(titre, Qt.TextElideMode.ElideRight, droite - 14))
            label.setToolTip(titre)
            label.setGeometry(8, 4, droite - 12, 16)
        self.setFixedSize(droite, bas + 4)


class Facade(QWidget):
    def __init__(self, boite):
        super().__init__(boite)
        self.boite = boite
        self.reglages = {}  # clé -> Bouton ou ChoixListe
        self.fichiers = {}
        self._pages = []
        a = boite.appareil
        simples, series = {}, {}
        for d in [*a.classe.params, *a.classe.fichiers]:
            serie = getattr(d, "serie", None)
            (series if serie else simples).setdefault(d.groupe, []).append(d)
        blocs = [Groupe(titre, [self._widget(d) for d in ds], LARGEUR - 2 * _MARGE, self) for titre, ds in simples.items()]
        if series:
            # Peu de réglages par voie : on montre tout. Sinon, une voie à la fois.
            groupes = [(titre, [self._widget(d) for d in ds]) for titre, ds in series.items()]
            if max(len(ds) for _, ds in groupes) <= 3:
                blocs += [Groupe(t, ds, Bouton.LARGEUR + 13, self) for t, ds in groupes]
                self._hauteur = disposer(blocs, LARGEUR - 2 * _MARGE, _MARGE, 0) + _MARGE
            else:
                y = disposer(blocs, LARGEUR - 2 * _MARGE, _MARGE, 0) + _ECART if blocs else 0
                self._hauteur = self._paginer(groupes, y)
        else:
            self._hauteur = disposer(blocs, LARGEUR - 2 * _MARGE, _MARGE, 0) + _MARGE if blocs else 34
        self.setFixedSize(LARGEUR, self._hauteur)

    def _paginer(self, groupes, y):
        onglets, self._pages = [], []
        for i, (titre, widgets) in enumerate(groupes):
            nom = titre.split(" : ", 1)[-1]
            b = QPushButton(self)
            b.setCheckable(True)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setFixedSize(133, 25)
            b.setStyleSheet("padding: 2px 6px; font-size: 11px;")
            b.setText(b.fontMetrics().elidedText(nom, Qt.TextElideMode.ElideRight, 118))
            b.setToolTip(f"{titre}\nClic : montrer et écouter")
            b.clicked.connect(lambda _, i=i: self.montrer_page(i, True))
            onglets.append(b)
            self._pages.append((b, Groupe(titre, widgets, LARGEUR - 2 * _MARGE, self)))
        bas = disposer(onglets, LARGEUR - 2 * _MARGE, _MARGE, y, 6) + _ECART
        for _, g in self._pages:
            g.move(_MARGE, bas)
        self.montrer_page(0)
        return bas + max(g.height() for _, g in self._pages) + _MARGE

    def montrer_page(self, numero, ecouter=False):
        for i, (b, g) in enumerate(self._pages):
            b.setChecked(i == numero)
            g.setVisible(i == numero)
        cle = f"note_{numero + 1}"
        if ecouter and cle in self.reglages:
            self.boite.ecouter.emit(self.boite.appareil, int(self.reglages[cle].valeur))

    def _widget(self, d):
        a = self.boite.appareil
        if isinstance(d, Fichier):
            w = self.fichiers[d.cle] = ChoixFichier(d)
            w.montrer(a.fichiers.get(d.cle, ""), a.erreurs_fichiers.get(d.cle, ""))
            w.choisi.connect(lambda chemin, cle=d.cle: self.boite.fichier_choisi.emit(a, cle, chemin))
            return w
        w = ChoixListe(d, a.valeur(d.cle)) if isinstance(d, Choix) else Bouton(d, a.valeur(d.cle), self.boite.couleur)
        w.change.connect(lambda v, cle=d.cle: self.boite.regler(cle, v))
        self.reglages[d.cle] = w
        return w


class PriseVue(QWidget):
    """Une prise du panneau arrière."""

    LARGEUR, HAUTEUR = 66, 46

    def __init__(self, boite, prise, parent):
        super().__init__(parent)
        self.boite, self.prise = boite, prise
        self.survol = False
        self.setFixedSize(self.LARGEUR, self.HAUTEUR)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        genre = "CV, de 0 à 1" if prise.est_cv else "Audio, de -1 à 1"
        self.setToolTip(f"{prise.titre}\n{'Entrée' if prise.est_entree else 'Sortie'} {genre}")

    @property
    def cle(self):
        return self.boite.appareil.id, self.prise.cle

    def centre(self, repere):
        return QPointF(self.mapTo(repere, self.rect().topLeft())) + QPointF(self.width() / 2, 14)

    def paintEvent(self, _):
        q = QPainter(self)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        c, x = QPointF(self.width() / 2, 14), theme.couleur(theme.CV if self.prise.est_cv else theme.AUDIO)
        rayon = 8 if self.prise.est_cv else 10
        q.setPen(QPen(theme.couleur(theme.ACTIF) if self.survol else x, 3 if self.survol else 2))
        q.setBrush(theme.couleur(theme.CREUX))
        if self.prise.est_entree:
            q.drawEllipse(c, rayon, rayon)
        else:  # les sorties ont un tour carré
            q.drawRoundedRect(QRectF(c.x() - rayon, c.y() - rayon, 2 * rayon, 2 * rayon), 4, 4)
        q.setPen(Qt.PenStyle.NoPen)
        q.setBrush(theme.couleur("#050606"))
        q.drawEllipse(c, rayon / 2, rayon / 2)
        police = q.font()
        police.setPixelSize(9)
        q.setFont(police)
        q.setPen(theme.couleur(theme.TEXTE))
        q.drawText(QRectF(0, 25, self.width(), 21), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop
                   | Qt.TextFlag.TextWordWrap, self.prise.titre.removeprefix("CV "))

    # Le tirage des câbles est géré par la vue du rack.

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.boite.prise_saisie.emit(self)
        elif e.button() == Qt.MouseButton.RightButton:
            self.boite.prise_menu.emit(self, e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        self.boite.prise_tiree.emit(e.globalPosition().toPoint())

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.boite.prise_lachee.emit(e.globalPosition().toPoint())

    def enterEvent(self, _):
        self.boite.prise_survolee.emit(self)

    def leaveEvent(self, _):
        self.boite.prise_survolee.emit(None)


class Arriere(QWidget):
    def __init__(self, boite):
        super().__init__(boite)
        classe = boite.appareil.classe
        milieu = LARGEUR * 0.67 if len(classe.sorties) <= 4 else LARGEUR * 0.5
        self.prises, bas = {}, 0
        for prises, x, largeur, titre in (
                (classe.entrees, _MARGE, milieu - 2 * _MARGE, "ENTRÉES"),
                (classe.sorties, milieu + _MARGE, LARGEUR - milieu - 2 * _MARGE, "SORTIES")):
            label = QLabel(titre if prises else "", self)
            label.setStyleSheet(f"color: {theme.DOUX}; font-size: 9px; font-weight: 600;")
            label.setGeometry(int(x), 0, 120, 12)
            vues = [PriseVue(boite, p, self) for p in prises]
            bas = max(bas, disposer(vues, largeur, int(x), 16, 4))
            self.prises.update({(v.prise.est_entree, v.prise.cle): v for v in vues})
        self.setFixedSize(LARGEUR, bas + 8)


class Boite(QWidget):
    """Un appareil du rack, vu de face ou de dos."""

    regle = pyqtSignal(object, str, float)
    fichier_choisi = pyqtSignal(object, str, str)
    ecouter = pyqtSignal(object, int)
    canal_change = pyqtSignal(object, int)
    menu_demande = pyqtSignal(object, object)
    prise_saisie = pyqtSignal(object)
    prise_tiree = pyqtSignal(object)
    prise_lachee = pyqtSignal(object)
    prise_menu = pyqtSignal(object, object)
    prise_survolee = pyqtSignal(object)

    def __init__(self, appareil, parent=None, dos=False):
        super().__init__(parent)
        self.appareil = appareil
        self.couleur = theme.FAMILLES.get(appareil.classe.famille, theme.ACTIF)
        self.facade, self.arriere = Facade(self), Arriere(self)
        self.facade.move(0, _ENTETE)
        self.arriere.move(0, _ENTETE)
        self.menu = QToolButton(self)
        self.menu.setText("⋯")
        self.menu.setToolTip("Éditer, renommer, dupliquer, déplacer, supprimer")
        self.menu.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.menu.setStyleSheet("padding: 0;")
        self.menu.setGeometry(LARGEUR - 40, 4, 28, 20)
        self.menu.clicked.connect(lambda: self.menu_demande.emit(self, self.menu.mapToGlobal(self.menu.rect().bottomLeft())))
        self.canal = None
        if appareil.classe.recoit_notes:
            self.canal = QComboBox(self)
            self.canal.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.canal.addItems(["Tous les canaux", *(f"Canal {i}" for i in range(1, 17))])
            self.canal.setCurrentIndex(appareil.canal)
            self.canal.setGeometry(LARGEUR - 176, 4, 130, 20)
            self.canal.setToolTip("Canal MIDI écouté par cet appareil")
            self.canal.activated.connect(lambda i: self.canal_change.emit(self.appareil, i))
        self.setFixedSize(LARGEUR, _ENTETE + max(self.facade.height(), self.arriere.height()))
        self.montrer_dos(dos)

    def montrer_dos(self, dos):
        self.dos = dos
        self.facade.setVisible(not dos)
        self.arriere.setVisible(dos)
        self.update()

    def regler(self, cle, valeur):
        self.regle.emit(self.appareil, cle, valeur)

    def contextMenuEvent(self, e):
        self.menu_demande.emit(self, e.globalPos())

    def paintEvent(self, _):
        q = QPainter(self)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.setPen(QPen(theme.couleur(theme.CREUX), 1))
        q.setBrush(theme.couleur("#1f2224" if self.dos else theme.PLAQUE))
        q.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 5, 5)
        q.setPen(Qt.PenStyle.NoPen)
        q.setBrush(theme.couleur(self.couleur))
        q.drawRoundedRect(QRectF(0, 0, 5, self.height()), 2, 2)
        police = q.font()
        police.setBold(True)
        police.setPixelSize(13)
        q.setFont(police)
        q.setPen(theme.couleur(theme.TEXTE))
        q.drawText(14, 19, self.appareil.nom)
        if self.appareil.nom != self.appareil.classe.nom:
            x = 14 + q.fontMetrics().horizontalAdvance(self.appareil.nom) + 10
            police.setBold(False)
            police.setPixelSize(11)
            q.setFont(police)
            q.setPen(theme.couleur(theme.DOUX))
            q.drawText(x, 19, self.appareil.classe.nom)
