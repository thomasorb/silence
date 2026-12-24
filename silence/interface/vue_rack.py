"""Le rack à l'écran : les boîtes empilées, et leurs câbles au dos."""
import math

from PyQt6.QtCore import QPoint, QPointF, Qt, pyqtSignal
from PyQt6.QtGui import QPainter, QPen
from PyQt6.QtWidgets import QApplication, QInputDialog, QMenu, QMessageBox, QScrollArea, QWidget

from ..audio.noyau import SOURCE_CLAVIER
from ..catalogue import PREFIXE
from ..rack import ErreurRack
from . import theme
from .boite import LARGEUR, Boite

_ECART, _BORD, _PORTEE = 8, 14, 22


class Cables(QWidget):
    """Calque transparent posé sur les boîtes : il ne fait que dessiner."""

    def __init__(self, vue):
        super().__init__(vue)
        self.vue = vue
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, _):
        q = QPainter(self)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        vue = self.vue
        survol = vue.survol.cle if vue.survol else None
        lignes = []
        for c in vue.rack.cables:
            a, b = vue.prise(c.source, c.sortie, False), vue.prise(c.dest, c.entree, True)
            if a and b and c is not vue.cable_tenu:
                vif = survol in ((c.source, c.sortie), (c.dest, c.entree))
                lignes.append((vif, a.centre(vue), b.centre(vue), vue.couleur_cable(c.source), a.prise.est_cv))
        lignes.sort(key=lambda x: x[0])  # les câbles survolés passent devant
        for vif, a, b, couleur, cv in lignes:
            alpha = 255 if vif else 60 if survol else 215
            self._tracer(q, a, b, couleur, alpha, cv)
        if vue.fixe and vue.curseur is not None:
            self._tracer(q, vue.fixe.centre(vue), vue.curseur, theme.ACTIF, 255, vue.fixe.prise.est_cv)

    @staticmethod
    def _tracer(q, a, b, couleur, alpha, cv):
        q.setPen(QPen(theme.couleur("#000000", alpha // 2), 6 if not cv else 4.5, cap=Qt.PenCapStyle.RoundCap))
        q.drawLine(a, b)
        q.setPen(QPen(theme.couleur(couleur, alpha), 3.4 if not cv else 2,
                      Qt.PenStyle.DashLine if cv else Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        q.drawLine(a, b)
        q.setPen(Qt.PenStyle.NoPen)
        q.setBrush(theme.couleur(couleur, alpha))
        for p in (a, b):
            q.drawEllipse(p, 5, 5)


class VueRack(QWidget):
    """Montre un Rack et transmet les gestes. `modifie` signale un changement à enregistrer."""

    modifie = pyqtSignal()
    erreur = pyqtSignal(str)
    edition = pyqtSignal(object)  # appareil à ouvrir dans l'éditeur

    def __init__(self, rack, parent=None):
        super().__init__(parent)
        self.setObjectName("fond")
        self.rack = rack
        self.dos = False
        self.boites = {}
        self.fixe = self.curseur = self.cable_tenu = self.survol = None
        self.calque = Cables(self)
        self.reconstruire()

    # Affichage

    def reconstruire(self):
        """Refait les boîtes dont l'appareil a changé, et les range dans l'ordre du rack."""
        presents = {a.id: a for a in self.rack.appareils}
        for ident, b in list(self.boites.items()):
            if presents.get(ident) is not b.appareil:
                b.hide()
                b.deleteLater()
                del self.boites[ident]
        self.survol = None
        y = _BORD
        for a in self.rack.appareils:
            b = self.boites.get(a.id)
            if b is None:
                b = self.boites[a.id] = self._fabriquer(a)
            b.move(_BORD, y)
            y += b.height() + _ECART
        self.setFixedSize(LARGEUR + 2 * _BORD, max(y + _BORD, 200))
        self.calque.resize(self.size())
        self.calque.raise_()
        self.calque.setVisible(self.dos)
        self.update()

    def _fabriquer(self, a):
        b = Boite(a, self, self.dos)
        b.regle.connect(self._regler)
        b.fichier_choisi.connect(self._charger_fichier)
        b.ecouter.connect(self._ecouter)
        b.canal_change.connect(self._changer_canal)
        b.menu_demande.connect(self._menu)
        b.prise_saisie.connect(self._saisir)
        b.prise_tiree.connect(self._tirer)
        b.prise_lachee.connect(self._lacher)
        b.prise_menu.connect(self._menu_prise)
        b.prise_survolee.connect(self._survoler)
        b.show()
        return b

    def paintEvent(self, _):
        if not self.boites:
            q = QPainter(self)
            q.setPen(theme.couleur(theme.DOUX))
            q.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Le rack est vide.\nClique sur « Ajouter » pour y mettre un appareil.")

    def retourner(self):
        self.dos = not self.dos
        self._abandonner()
        for b in self.boites.values():
            b.montrer_dos(self.dos)
        self.calque.setVisible(self.dos)
        self.calque.update()

    def prise(self, ident, cle, entree):
        b = self.boites.get(ident)
        return b.arriere.prises.get((entree, cle)) if b else None

    def couleur_cable(self, ident):
        rang = next((i for i, a in enumerate(self.rack.appareils) if a.id == ident), 0)
        return theme.CABLES[rang % len(theme.CABLES)]

    # Gestes sur les boîtes

    def _essayer(self, action):
        """Exécute une modification du rack, et montre l'erreur s'il y en a une."""
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            resultat = action()
        except ErreurRack as e:
            self.erreur.emit(str(e))
            return None
        finally:
            QApplication.restoreOverrideCursor()
            self.reconstruire()
        self.modifie.emit()
        return resultat

    def ajouter(self, type_):
        a = self._essayer(lambda: self.rack.ajouter(type_))
        if a:
            QApplication.processEvents()
            zone = self._zone()
            if zone:
                zone.ensureWidgetVisible(self.boites[a.id])
        return a

    def _zone(self):
        w = self.parentWidget()
        while w and not isinstance(w, QScrollArea):
            w = w.parentWidget()
        return w

    def _regler(self, a, cle, valeur):
        a.regler(cle, valeur)
        self.modifie.emit()

    def _changer_canal(self, a, canal):
        a.canal = canal
        self.rack.publier()
        self.modifie.emit()

    def _charger_fichier(self, a, cle, chemin):
        erreur = self._essayer(lambda: self.rack.charger_fichier(a.id, cle, chemin))
        self.boites[a.id].facade.fichiers[cle].montrer(a.fichiers[cle], erreur or "")
        if erreur:
            self.erreur.emit(erreur)

    def _ecouter(self, a, note):
        for genre in (1, 0):
            self.rack.moteur.envoyer(SOURCE_CLAVIER, genre, a.canal or 1, note, 0.8 * genre)

    def _menu(self, boite, ou):
        a = boite.appareil
        rang = self.rack.appareils.index(a)
        menu = QMenu(self)
        editer = menu.addAction("Éditer l'instrument…", lambda: self.edition.emit(a))
        editer.setEnabled(bool(a.classe.schema))
        if not a.classe.schema:
            editer.setText("Écrit à la main, pas d'éditeur")
        menu.addSeparator()
        menu.addAction("Renommer…", lambda: self._renommer(a))
        menu.addAction("Dupliquer", lambda: self._essayer(lambda: self._dupliquer(a)))
        menu.addAction("Monter", lambda: self._deplacer(a, rang - 1)).setEnabled(rang > 0)
        menu.addAction("Descendre", lambda: self._deplacer(a, rang + 1)).setEnabled(rang + 1 < len(self.rack.appareils))
        menu.addAction("Remettre les réglages de départ", lambda: self._reinitialiser(a))
        menu.addSeparator()
        menu.addAction("Supprimer", lambda: self._supprimer(a))
        menu.exec(ou)

    def _renommer(self, a):
        nom, ok = QInputDialog.getText(self.window(), "Renommer", "Nom de l'appareil", text=a.nom)
        if ok and nom.strip():
            a.nom = nom.strip()[:40]
            self.boites[a.id].update()
            self.modifie.emit()

    def _dupliquer(self, a):
        copie = self.rack.ajouter(a.type, position=self.rack.appareils.index(a) + 1)
        for cle, valeur in a.valeurs().items():
            copie.regler(cle, valeur)
        copie.positions[:] = copie.cibles
        copie.canal = a.canal
        copie.fichiers.update(a.fichiers)
        copie.preparer(self.rack.moteur.frequence)
        self.rack.publier()

    def _deplacer(self, a, position):
        self._essayer(lambda: self.rack.deplacer(a.id, position))

    def _reinitialiser(self, a):
        for p in a.classe.params:
            a.regler(p.cle, p.defaut)
            self.boites[a.id].facade.reglages[p.cle].montrer(p.defaut)
        self.modifie.emit()

    def _supprimer(self, a):
        if any(a.id in (c.source, c.dest) for c in self.rack.cables):
            reponse = QMessageBox.question(self.window(), "Supprimer", f"Supprimer « {a.nom} » et débrancher ses câbles ?")
            if reponse != QMessageBox.StandardButton.Yes:
                return
        self._essayer(lambda: self.rack.retirer(a.id))

    # Câbles

    def _survoler(self, prise):
        self.survol = prise
        self.calque.update()

    def _saisir(self, prise):
        """Une sortie tire un câble neuf. Une entrée déjà branchée rend le sien."""
        self.fixe, self.cable_tenu = prise, None
        if prise.prise.est_entree:
            ident, cle = prise.cle
            tenus = [c for c in self.rack.cables if (c.dest, c.entree) == (ident, cle)]
            if tenus:
                self.cable_tenu = tenus[-1]
                self.fixe = self.prise(self.cable_tenu.source, self.cable_tenu.sortie, False)
        self.curseur = prise.centre(self)
        self.calque.update()

    def _cible(self, point):
        """Prise de l'autre sens la plus proche du curseur."""
        meilleure, moindre = None, _PORTEE
        for b in self.boites.values():
            for (entree, _), p in b.arriere.prises.items():
                if entree != self.fixe.prise.est_entree:
                    ecart = p.centre(self) - QPointF(point)
                    distance = math.hypot(ecart.x(), ecart.y())
                    if distance < moindre:
                        meilleure, moindre = p, distance
        return meilleure

    def _tirer(self, global_):
        if not self.fixe:
            return
        point = self.mapFromGlobal(global_)
        cible = self._cible(point)
        for b in self.boites.values():
            for p in b.arriere.prises.values():
                if p.survol != (p is cible):
                    p.survol = p is cible
                    p.update()
        self.curseur = cible.centre(self) if cible else QPointF(point)
        zone = self._zone()
        if zone:
            zone.ensureVisible(point.x(), point.y(), 0, 40)
        self.calque.update()

    def _lacher(self, global_):
        if not self.fixe:
            return
        fixe, tenu = self.fixe, self.cable_tenu
        cible = self._cible(self.mapFromGlobal(global_))
        self._abandonner()
        depart, arrivee = (cible, fixe) if fixe.prise.est_entree else (fixe, cible)
        nouveau = (*depart.cle, *arrivee.cle) if cible else None
        if tenu and tenu.cle == nouveau or not (tenu or nouveau):
            return

        def changer():
            if tenu:
                self.rack.delier(tenu)
            if nouveau:
                self.rack.relier(*nouveau)

        self._essayer(changer)

    def _abandonner(self):
        self.fixe = self.curseur = self.cable_tenu = None
        for b in self.boites.values():
            for p in b.arriere.prises.values():
                if p.survol:
                    p.survol = False
                    p.update()
        self.calque.update()

    def _menu_prise(self, prise, ou):
        ident, cle = prise.cle
        entree = prise.prise.est_entree
        cables = [c for c in self.rack.cables if ((c.dest, c.entree) if entree else (c.source, c.sortie)) == (ident, cle)]
        menu = QMenu(self)
        for c in cables:
            autre = self.rack.appareil(c.source if entree else c.dest)
            bout = self.prise(autre.id, c.sortie if entree else c.entree, not entree)
            menu.addAction(f"Débrancher de {autre.nom}, {bout.prise.titre}",
                           lambda c=c: self._essayer(lambda: self.rack.delier(c)))
        if not cables:
            menu.addAction("Rien n'est branché ici").setEnabled(False)
        menu.exec(ou if isinstance(ou, QPoint) else ou.toPoint())


def menu_ajouter(menu, catalogue, choisir, erreur):
    """Remplit un menu avec tous les instruments, rangés par famille."""
    menu.clear()
    familles = {}
    for t in catalogue.types():
        try:
            classe = catalogue.classe(t)
        except ErreurRack as e:
            familles.setdefault("Illisibles", []).append((t.removeprefix(PREFIXE), t, str(e)))
            continue
        famille = "Mes instruments" if t.startswith(PREFIXE) else classe.famille
        familles.setdefault(famille, []).append((classe.nom, t, ""))
    for famille, elements in familles.items():
        menu.addSection(famille)
        for nom, t, probleme in elements:
            if probleme:
                menu.addAction(f"{nom} (illisible)", lambda p=probleme: erreur(p))
            else:
                menu.addAction(nom, lambda t=t: choisir(t))
