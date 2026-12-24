"""La fenêtre de l'éditeur : dessiner un instrument, puis l'envoyer dans le rack."""
from PyQt6.QtCore import QMimeData, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QSplitter, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ..catalogue import PREFIXE
from ..editeur import generateur
from ..editeur.micro import FAMILLES, LISTE, MICROS
from ..rack import ErreurRack
from . import theme
from .toile import MIME, Toile, nombre_court, ranger, se_chevauchent

MODES = {"notes": "Une voix par note jouée", "sons": "Un son par touche (batterie)", "pistes": "Des pistes toujours actives"}


def modele():
    """Point de départ d'un nouvel instrument : un synthé d'un seul oscillateur."""
    n = [("n1", "note", 0, 0, {}), ("n2", "oscillateur", 1, 0, {"forme": 3}), ("n3", "adsr", 1, 1, {}),
         ("n4", "multiplication", 2, 0, {}), ("n5", "somme_voix", 3, 0, {}),
         ("n6", "bouton", 3, 1, {"nom": "Volume", "defaut": 0.3}), ("n7", "multiplication", 4, 0, {}),
         ("n8", "sortie_audio", 5, 0, {"nom": "Sortie"})]
    return {"nom": "Mon instrument", "famille": "Instruments", "voix": {"mode": "notes", "nombre": 8},
            "noeuds": [{"id": i, "type": t, "x": 220 * x, "y": 130 * y, "reglages": r} for i, t, x, y, r in n],
            "fils": [["n1", "hauteur", "n2", "hauteur"], ["n1", "porte", "n3", "porte"], ["n1", "declenche", "n3", "declenche"],
                     ["n2", "sortie", "n4", "a"], ["n3", "sortie", "n4", "b"], ["n4", "sortie", "n5", "entree"],
                     ["n5", "sortie", "n7", "a"], ["n6", "sortie", "n7", "b"], ["n7", "sortie", "n8", "entree"]]}


class Palette(QTreeWidget):
    """Les micro-modules, par famille. Glisser sur la toile, ou double-cliquer."""

    def __init__(self):
        super().__init__()
        self.setHeaderHidden(True)
        self.setDragEnabled(True)
        self.setIndentation(12)
        for famille in FAMILLES:
            tete = QTreeWidgetItem(self, [famille])
            tete.setFlags(Qt.ItemFlag.ItemIsEnabled)
            tete.setExpanded(True)
            for m in LISTE:
                if m.famille == famille:
                    ligne = QTreeWidgetItem(tete, [m.titre])
                    ligne.setData(0, Qt.ItemDataRole.UserRole, m.type)
                    ligne.setToolTip(0, m.aide)

    def mimeTypes(self):
        return [MIME]

    def mimeData(self, elements):
        donnees = QMimeData()
        donnees.setData(MIME, (elements[0].data(0, Qt.ItemDataRole.UserRole) or "").encode())
        return donnees

    def filtrer(self, texte):
        texte = texte.casefold()
        for i in range(self.topLevelItemCount()):
            tete = self.topLevelItem(i)
            vus = 0
            for k in range(tete.childCount()):
                garde = texte in tete.child(k).text(0).casefold()
                tete.child(k).setHidden(not garde)
                vus += garde
            tete.setHidden(not vus)


def _lire_nombre(texte):
    return float(texte.replace(",", ".").strip())


class Inspecteur(QScrollArea):
    """Les valeurs du micro-module choisi, ou de l'instrument si rien n'est choisi."""

    change = pyqtSignal()

    def __init__(self, toile):
        super().__init__()
        self.toile = toile
        self.setWidgetResizable(True)
        self.setMinimumWidth(270)

    def montrer(self, noeud):
        page = QWidget()
        page.setObjectName("fond")
        self.formulaire = QFormLayout(page)
        self.formulaire.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        if noeud is None:
            self._instrument()
        else:
            self._noeud(noeud)
        ancien = self.takeWidget()
        if ancien:
            ancien.deleteLater()
        self.setWidget(page)

    def _titre(self, texte, aide):
        titre, detail = QLabel(texte), QLabel(aide)
        titre.setStyleSheet("font-size: 15px; font-weight: 600;")
        titre.setWordWrap(True)
        detail.setWordWrap(True)
        detail.setStyleSheet(f"color: {theme.DOUX};")
        self.formulaire.addRow(titre)
        self.formulaire.addRow(detail)

    def _texte(self, titre, valeur, ecrire, nombre=False):
        """Une ligne de texte. `ecrire` reçoit la valeur quand elle est lisible."""
        w = QLineEdit(nombre_court(valeur) if nombre else str(valeur))

        def fini():
            try:
                ecrire(_lire_nombre(w.text()) if nombre else w.text().strip())
                w.setStyleSheet("")
            except ValueError:
                w.setStyleSheet(f"border-color: {theme.ALERTE};")
                return
            self.change.emit()

        w.editingFinished.connect(fini)
        self.formulaire.addRow(titre, w)
        return w

    def _liste(self, titre, choix, valeur, ecrire):
        w = QComboBox()
        for cle, nom in choix:
            w.addItem(nom, cle)
        w.setCurrentIndex(max(0, w.findData(valeur)))
        w.activated.connect(lambda _: (ecrire(w.currentData()), self.change.emit()))
        self.formulaire.addRow(titre, w)

    def _instrument(self):
        s = self.toile.schema
        voix = s.setdefault("voix", {"mode": "notes", "nombre": 8})
        self._titre("Instrument", "Clique sur un micro-module pour régler ses valeurs.")
        self._texte("Nom", s.get("nom", ""), lambda v: s.update(nom=v))
        self._liste("Famille", [(f, f) for f in ("Instruments", "Effets")], s.get("famille"), lambda v: s.update(famille=v))

        def changer_mode(mode):
            voix["mode"] = mode
            QTimer.singleShot(0, lambda: self.montrer(None))

        self._liste("Voix", list(MODES.items()), voix.get("mode", "notes"), changer_mode)
        nombre = QSpinBox()
        nombre.setRange(1, generateur.VOIX_MAX)
        nombre.setKeyboardTracking(False)
        nombre.setValue(int(voix.get("nombre", 8)))
        nombre.valueChanged.connect(lambda v: (voix.update(nombre=v), self.change.emit()))
        self.formulaire.addRow("Nombre", nombre)
        if voix.get("mode") != "notes":
            self._suite("Noms", voix, "noms", str)
        if voix.get("mode") == "sons":
            self._suite("Notes MIDI", voix, "notes", lambda x: max(0, min(127, int(x))))
            self._suite("Étouffement", voix, "groupes", lambda x: max(0, min(8, int(x))))

    def _suite(self, titre, cible, cle, convertir):
        def ecrire(texte):
            valeurs = [convertir(x.strip()) for x in texte.split(",") if x.strip()]
            if valeurs:
                cible[cle] = valeurs
            else:
                cible.pop(cle, None)

        w = self._texte(titre, ", ".join(nombre_court(x) for x in cible.get(cle, [])), ecrire)
        w.setPlaceholderText("séparés par des virgules")

    def _noeud(self, noeud):
        micro, reglages = MICROS[noeud["type"]], noeud.setdefault("reglages", {})
        self._titre(micro.titre, micro.aide)
        for r in micro.reglages:
            valeur, ecrire = reglages.get(r.cle, r.defaut), lambda v, cle=r.cle: reglages.update({cle: v})
            if r.genre == "oui_non":
                w = QCheckBox(r.titre)
                w.setChecked(bool(valeur))

                def basculer(coche, cle=r.cle):
                    reglages[cle] = coche
                    self.change.emit()
                    if cle == "par_voix":
                        QTimer.singleShot(0, lambda: self.montrer(noeud))

                w.toggled.connect(basculer)
                self.formulaire.addRow("", w)
            elif r.genre == "choix":
                noms = {"lin": "Linéaire", "log": "Logarithmique", "entier": "Nombres entiers"}
                self._liste(r.titre, [(c, noms.get(c, c)) for c in r.choix], valeur, ecrire)
            else:
                self._texte(r.titre, valeur, ecrire, r.genre == "nombre")
        if reglages.get("par_voix") and micro.special in ("bouton", "lecteur"):
            self._suite("Départ de chaque voix", reglages, "defauts", str if micro.special == "lecteur" else float)
        for e in micro.entrees:
            if self.toile.est_branche(noeud["id"], e.cle):
                self.formulaire.addRow(e.titre, QLabel("branché"))
                continue
            valeur, ecrire = reglages.get(e.cle, e.defaut), lambda v, cle=e.cle: reglages.update({cle: v})
            if e.choix:
                self._liste(e.titre, list(enumerate(e.choix)), int(valeur), ecrire)
            else:
                self._texte(e.titre, valeur, ecrire, True)


class FenetreEditeur(QMainWindow):
    enregistre = pyqtSignal(str)  # type de l'instrument

    def __init__(self, catalogue, rack, appareil=None, parent=None):
        super().__init__(parent)
        self.catalogue, self.rack = catalogue, rack
        self.ident = appareil.id if appareil else None
        self.type = appareil.type if appareil else None
        schema = catalogue.schema(self.type) if appareil else modele()
        if appareil and not self.type.startswith(PREFIXE):
            self.type = None  # un instrument fourni reste intact : on en fait une copie
            schema["nom"] = f"{schema['nom']} modifié"
        if se_chevauchent(schema):
            ranger(schema)
        self.resize(1200, 760)
        self.toile = Toile(schema)
        self.inspecteur = Inspecteur(self.toile)
        self.palette_ = Palette()
        self.palette_.itemDoubleClicked.connect(self._poser)
        cherche = QLineEdit()
        cherche.setPlaceholderText("Chercher un micro-module")
        cherche.setClearButtonEnabled(True)
        cherche.textChanged.connect(self.palette_.filtrer)
        gauche = QWidget()
        colonne = QVBoxLayout(gauche)
        colonne.setContentsMargins(8, 8, 4, 8)
        colonne.addWidget(cherche)
        colonne.addWidget(self.palette_)
        partage = QSplitter()
        for w in (gauche, self.toile, self.inspecteur):
            partage.addWidget(w)
        partage.setStretchFactor(1, 1)
        partage.setSizes([210, 700, 290])
        barre = QWidget()
        barre.setObjectName("barre")
        ligne = QHBoxLayout(barre)
        self.envoyer = QPushButton("Enregistrer et mettre à jour le rack" if appareil else "Enregistrer et ajouter au rack")
        self.envoyer.setToolTip("Ctrl+S")
        self.envoyer.clicked.connect(self.enregistrer)
        self.message = QLabel()
        self.message.setWordWrap(True)
        ligne.addWidget(self.envoyer)
        ligne.addWidget(self.message, 1)
        for nom, action, aide in (("Annuler", self.toile.annuler, "Ctrl+Z"), ("Rétablir", self.toile.retablir, "Ctrl+Maj+Z"),
                                  ("Ranger", self.toile.ranger, "Remet les micro-modules en colonnes"),
                                  ("Tout voir", self.toile.tout_voir, "Molette : zoom. Bouton du milieu : déplacer la vue."),
                                  ("Voir le code", self._voir_code, "La classe Python écrite par l'éditeur")):
            b = QPushButton(nom)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setToolTip(aide)
            b.clicked.connect(lambda _=False, a=action: a())
            ligne.addWidget(b)
        centre = QWidget()
        page = QVBoxLayout(centre)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(0)
        page.addWidget(barre)
        page.addWidget(partage, 1)
        self.setCentralWidget(centre)
        for touches, action in (("Ctrl+Z", self.toile.annuler), ("Ctrl+Shift+Z", self.toile.retablir), ("Ctrl+S", self.enregistrer),
                                ("Ctrl+D", self.toile.dupliquer_selection)):
            QShortcut(QKeySequence(touches), self, action)
        self.toile.change.connect(self._change)
        self.toile.selection.connect(self.inspecteur.montrer)
        self.toile.refus.connect(lambda t: self._dire(t, True))
        self.inspecteur.change.connect(self._valeur_changee)
        self.inspecteur.montrer(None)
        self.modifie = False
        self._verifier()
        self._titrer()
        QTimer.singleShot(0, lambda: self.toile.tout_voir(0.6))

    def _titrer(self):
        self.setWindowTitle(f"{self.toile.schema.get('nom') or 'Sans nom'}{' *' if self.modifie else ''} — Éditeur de Silence")

    def _dire(self, texte, alerte=False):
        self.message.setText(texte)
        self.message.setStyleSheet(f"color: {theme.ALERTE if alerte else theme.DOUX};")

    def _poser(self, element, _):
        type_ = element.data(0, Qt.ItemDataRole.UserRole)
        if type_:
            self.toile.ajouter(type_)

    def _valeur_changee(self):
        self.toile.viewport().update()
        self.toile.noter()

    def _change(self):
        self.modifie = True
        self._titrer()
        self._verifier()

    def _verifier(self):
        """Traduit le schéma à chaque changement, pour montrer tout de suite ce qui manque."""
        try:
            generateur.generer(self.toile.schema)
        except generateur.ErreurSchema as e:
            self.toile.montrer_faute(e.noeud)
            self._dire(str(e), True)
            self.envoyer.setEnabled(False)
            return False
        self.toile.montrer_faute(None)
        self.envoyer.setEnabled(True)
        self._dire("Le schéma est complet." if self.modifie else "")
        return True

    def enregistrer(self):
        """Écrit la classe Python, la compile et la met dans le rack."""
        if QApplication.focusWidget():
            QApplication.focusWidget().clearFocus()  # prend en compte une valeur en cours de saisie
        if not self._verifier():
            return False
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.type = self.catalogue.enregistrer(self.toile.schema, self.type)
            self.rack.remplacer_classe(self.type)
            present = next((a for a in self.rack.appareils if a.id == self.ident), None)
            if present is None:
                present = self.rack.ajouter(self.type)
                self.ident = present.id
            elif present.type != self.type:
                self.rack.changer_type(self.ident, self.type)
        except (ErreurRack, generateur.ErreurSchema, OSError) as e:
            self._dire(str(e), True)
            return False
        finally:
            QApplication.restoreOverrideCursor()
        self.modifie = False
        self._titrer()
        self.envoyer.setText("Enregistrer et mettre à jour le rack")
        self._dire(f"En place dans le rack. Classe écrite dans {self.catalogue.fichier(self.type)}")
        self.enregistre.emit(self.type)
        return True

    def _voir_code(self):
        try:
            texte = generateur.generer(self.toile.schema)
        except generateur.ErreurSchema as e:
            self._dire(str(e), True)
            return
        d = QDialog(self)
        d.setWindowTitle("Classe Python")
        d.resize(860, 640)
        page = QVBoxLayout(d)
        zone = QPlainTextEdit(texte)
        zone.setReadOnly(True)
        zone.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        zone.setStyleSheet("font-family: monospace;")
        page.addWidget(zone)
        d.exec()

    def closeEvent(self, e):
        if self.modifie:
            B = QMessageBox.StandardButton
            boite = QMessageBox(QMessageBox.Icon.Question, "Éditeur", "Enregistrer les changements de cet instrument ?",
                                B.Save | B.Discard | B.Cancel, self)
            for b, nom in ((B.Save, "Enregistrer"), (B.Discard, "Ne pas enregistrer"), (B.Cancel, "Annuler")):
                boite.button(b).setText(nom)
            reponse = boite.exec()
            if reponse == B.Cancel or (reponse == B.Save and not self.enregistrer()):
                e.ignore()
                return
        self.modifie = False
        super().closeEvent(e)
