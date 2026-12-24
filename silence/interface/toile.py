"""La toile de l'éditeur : les micro-modules et leurs fils.

La toile modifie un schéma (voir silence/editeur/generateur.py). Elle ne sait
rien du rack ni du son.
"""
import json

from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QPainter, QPainterPath, QPainterPathStroker, QPen
from PyQt6.QtWidgets import QGraphicsItem, QGraphicsLineItem, QGraphicsScene, QGraphicsView

from ..editeur.micro import MICROS
from . import theme

LARGEUR, _TETE, _RANG, _RAYON = 156, 24, 19, 5
COULEURS = {"Prises": "#7f93a8", "Voix": "#e8a33d", "Sources": "#4fb8a4", "Contrôle": "#d77fc0", "Filtres": "#6fa3e8",
            "Calcul": "#8a8f94", "Mémoire": "#9b8ae0"}
MIME = "application/x-silence-micro"


def nombre_court(x):
    return f"{x:.4g}" if isinstance(x, (int, float)) else str(x)


def hauteur(type_):
    m = MICROS[type_]
    return _TETE + _RANG * max(1, len(m.entrees), len(m.sorties)) + 6


def ranger(schema):
    """Place les micro-modules en colonnes, de la source vers la sortie."""
    noeuds = {n["id"]: n for n in schema["noeuds"]}
    amont = {i: [] for i in noeuds}
    for a, _, b, _ in schema["fils"]:
        amont[b].append(a)
    colonnes, en_cours = {}, set()

    def colonne(i):
        if i in colonnes:
            return colonnes[i]
        if i in en_cours:  # boucle passant par un retard
            return 0
        en_cours.add(i)
        colonnes[i] = 1 + max((colonne(j) for j in amont[i]), default=-1)
        en_cours.discard(i)
        return colonnes[i]

    for i in noeuds:
        colonne(i)
    # Une source se rapproche de ce qu'elle alimente.
    for i in noeuds:
        aval = [colonnes[b] for a, _, b, _ in schema["fils"] if a == i]
        if not amont[i] and aval:
            colonnes[i] = max(0, min(aval) - 1)
    places = {}
    for c in range(max(colonnes.values(), default=0) + 1):
        membres = [i for i in noeuds if colonnes[i] == c]

        def souhait(i):
            ys = [places[j] for j in amont[i] if j in places]
            return sum(ys) / len(ys) if ys else noeuds[i].get("y", 0)

        y = 0
        for i in sorted(membres, key=souhait):
            y = max(y, souhait(i) if c else y)
            noeuds[i]["x"], noeuds[i]["y"] = c * (LARGEUR + 44), round(y)
            places[i] = y
            y += hauteur(noeuds[i]["type"]) + 16


def se_chevauchent(schema):
    cadres = [QRectF(n.get("x", 0), n.get("y", 0), LARGEUR, hauteur(n["type"])) for n in schema["noeuds"]]
    return any(a.intersects(b) for i, a in enumerate(cadres) for b in cadres[:i])


class NoeudVue(QGraphicsItem):
    def __init__(self, toile, noeud):
        super().__init__()
        self.toile, self.noeud, self.micro = toile, noeud, MICROS[noeud["type"]]
        self.haut = hauteur(noeud["type"])
        self.couleur = COULEURS[self.micro.famille]
        self.setPos(noeud.get("x", 0), noeud.get("y", 0))
        F = QGraphicsItem.GraphicsItemFlag
        self.setFlags(F.ItemIsMovable | F.ItemIsSelectable | F.ItemSendsGeometryChanges)
        self.setZValue(1)
        self.setToolTip(self.micro.aide)

    def boundingRect(self):
        return QRectF(-_RAYON - 3, -3, LARGEUR + 2 * _RAYON + 6, self.haut + 6)

    def prise(self, cle, entree):
        """Centre d'une prise, dans le repère de la toile."""
        cles = [e.cle for e in self.micro.entrees] if entree else [c for c, _ in self.micro.sorties]
        return self.mapToScene(QPointF(0 if entree else LARGEUR, _TETE + _RANG * (cles.index(cle) + 0.5)))

    def itemChange(self, changement, valeur):
        if changement == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self.noeud["x"], self.noeud["y"] = round(self.x()), round(self.y())
            self.toile.placer_fils(self.noeud["id"])
        return super().itemChange(changement, valeur)

    def paint(self, q, *_):
        fautif = self.toile.fautif == self.noeud["id"]
        cadre = QRectF(0, 0, LARGEUR, self.haut)
        q.setPen(QPen(theme.couleur(theme.ALERTE if fautif else theme.ACTIF if self.isSelected() else "#454b51"),
                      2 if fautif or self.isSelected() else 1))
        q.setBrush(theme.couleur(theme.PLAQUE))
        q.drawRoundedRect(cadre, 5, 5)
        q.fillRect(QRectF(1, 1, 4, self.haut - 2), theme.couleur(self.couleur))
        reglages = self.noeud.get("reglages", {})
        police = q.font()
        police.setPixelSize(12)
        police.setBold(True)
        q.setFont(police)
        q.setPen(theme.couleur(theme.TEXTE))
        nom = str(reglages.get("nom") or "")
        q.drawText(QRectF(11, 2, LARGEUR - 18, _TETE - 3), Qt.AlignmentFlag.AlignVCenter,
                   q.fontMetrics().elidedText(nom or self.micro.titre, Qt.TextElideMode.ElideRight, LARGEUR - 18))
        police.setBold(False)
        police.setPixelSize(10)
        q.setFont(police)
        for k, e in enumerate(self.micro.entrees):
            y = _TETE + _RANG * k
            branche = self.toile.est_branche(self.noeud["id"], e.cle)
            texte = e.titre
            if not branche:
                v = reglages.get(e.cle, e.defaut)
                texte += f" : {e.choix[int(v)] if e.choix and 0 <= int(v) < len(e.choix) else nombre_court(v)}"
            q.setPen(theme.couleur(theme.TEXTE if branche else theme.DOUX))
            large = LARGEUR - (74 if k < len(self.micro.sorties) else 20)
            q.drawText(QRectF(11, y, large, _RANG), Qt.AlignmentFlag.AlignVCenter,
                       q.fontMetrics().elidedText(texte, Qt.TextElideMode.ElideRight, int(large)))
            self._prise(q, 0, y, branche)
        for k, (cle, titre) in enumerate(self.micro.sorties):
            y = _TETE + _RANG * k
            q.setPen(theme.couleur(theme.TEXTE))
            q.drawText(QRectF(LARGEUR - 72, y, 62, _RANG), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, titre)
            self._prise(q, LARGEUR, y, True)
        if self.micro.type == "constante":
            q.setPen(theme.couleur(theme.DOUX))
            q.drawText(QRectF(11, _TETE, 70, _RANG), Qt.AlignmentFlag.AlignVCenter, nombre_court(reglages.get("valeur", 1.0)))

    def _prise(self, q, x, y, pleine):
        q.setPen(QPen(theme.couleur(self.couleur), 1.6))
        q.setBrush(theme.couleur(self.couleur if pleine else theme.CREUX))
        q.drawEllipse(QPointF(x, y + _RANG / 2), _RAYON, _RAYON)


class FilVue(QGraphicsLineItem):
    def __init__(self, toile, fil):
        super().__init__()
        self.toile, self.fil = toile, fil
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.placer()

    def placer(self):
        a, sortie, b, entree = self.fil
        self.setLine(QLineF(self.toile.vues[a].prise(sortie, False), self.toile.vues[b].prise(entree, True)))

    def shape(self):
        """Un peu plus large que le trait, pour cliquer dessus sans viser."""
        chemin = QPainterPath(self.line().p1())
        chemin.lineTo(self.line().p2())
        crayon = QPainterPathStroker()
        crayon.setWidth(9)
        return crayon.createStroke(chemin)

    def paint(self, q, *_):
        couleur = theme.ACTIF if self.isSelected() else self.toile.vues[self.fil[0]].couleur
        q.setPen(QPen(theme.couleur(couleur, 255 if self.isSelected() else 190), 3 if self.isSelected() else 2))
        q.drawLine(self.line())


class Toile(QGraphicsView):
    change = pyqtSignal()  # le schéma a changé
    selection = pyqtSignal(object)  # nœud choisi, ou None
    refus = pyqtSignal(str)

    def __init__(self, schema, parent=None):
        super().__init__(parent)
        self.scene_ = QGraphicsScene(self)
        self.setScene(self.scene_)
        self.setBackgroundBrush(theme.couleur(theme.FOND))
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setAcceptDrops(True)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.fautif = None
        self._tire = self._elastique = self._main = None
        self._passe, self._futur = [], []
        self.charger(schema)
        self.scene_.selectionChanged.connect(self._selection_changee)

    # Schéma

    def charger(self, schema, garder_histoire=False):
        self.schema = schema
        self._reconstruire()
        if not garder_histoire:
            self._passe, self._futur = [], []
            self._etat = self._photo()

    def _photo(self):
        return json.dumps(self.schema, ensure_ascii=False)

    def noter(self):
        """À appeler après chaque changement : garde de quoi l'annuler."""
        neuf = self._photo()
        if neuf != self._etat:
            self._passe.append(self._etat)
            self._passe = self._passe[-200:]
            self._etat, self._futur = neuf, []
            self.change.emit()

    def _voyager(self, depuis, vers):
        if depuis:
            vers.append(self._etat)
            self._etat = depuis.pop()
            self.charger(json.loads(self._etat), True)
            self.change.emit()

    def annuler(self):
        self._voyager(self._passe, self._futur)

    def retablir(self):
        self._voyager(self._futur, self._passe)

    def _reconstruire(self):
        self.scene_.blockSignals(True)
        self.scene_.clear()
        self.vues, self.fils = {}, []
        for n in self.schema["noeuds"]:
            self.vues[n["id"]] = NoeudVue(self, n)
            self.scene_.addItem(self.vues[n["id"]])
        for f in self.schema["fils"]:
            self._poser_fil(f)
        self.scene_.blockSignals(False)
        self._ajuster_scene()
        self.selection.emit(None)

    def _ajuster_scene(self):
        self.setSceneRect(self.scene_.itemsBoundingRect().adjusted(-400, -300, 400, 300))

    def _poser_fil(self, fil):
        vue = FilVue(self, fil)
        self.fils.append(vue)
        self.scene_.addItem(vue)

    def placer_fils(self, ident):
        for f in getattr(self, "fils", ()):
            if ident in (f.fil[0], f.fil[2]):
                f.placer()

    def est_branche(self, ident, entree):
        return any(f[2] == ident and f[3] == entree for f in self.schema["fils"])

    def ajouter(self, type_, position=None):
        pris = set(self.vues)
        ident = next(f"n{i}" for i in range(1, 10000) if f"n{i}" not in pris)
        p = position or self.mapToScene(self.viewport().rect().center()) - QPointF(LARGEUR / 2, 30)
        reglages = {}
        noeud = {"id": ident, "type": type_, "x": round(p.x()), "y": round(p.y()), "reglages": reglages}
        self.schema["noeuds"].append(noeud)
        vue = self.vues[ident] = NoeudVue(self, noeud)
        self.scene_.addItem(vue)
        self.scene_.clearSelection()
        vue.setSelected(True)
        self._ajuster_scene()
        self.noter()
        return ident

    def relier(self, a, sortie, b, entree):
        fil = [a, sortie, b, entree]
        if a == b and entree not in self.vues[b].micro.differees:
            self.refus.emit("Pour se renvoyer son propre signal, un micro-module a besoin d'un retard.")
            return False
        if fil in self.schema["fils"]:
            return False
        self.schema["fils"].append(fil)
        self._poser_fil(fil)
        self.noter()
        return True

    def oter_fil(self, vue):
        self.schema["fils"].remove(vue.fil)
        self.fils.remove(vue)
        self.scene_.removeItem(vue)

    def supprimer_selection(self):
        choisis = self.scene_.selectedItems()
        noeuds = {v.noeud["id"] for v in choisis if isinstance(v, NoeudVue)}
        for f in list(self.fils):
            if f in choisis or f.fil[0] in noeuds or f.fil[2] in noeuds:
                self.oter_fil(f)
        for i in noeuds:
            self.schema["noeuds"].remove(self.vues[i].noeud)
            self.scene_.removeItem(self.vues.pop(i))
        self.selection.emit(None)
        self.noter()

    def dupliquer_selection(self):
        choisis = [v.noeud for v in self.scene_.selectedItems() if isinstance(v, NoeudVue)]
        nouveaux = {}
        for n in choisis:
            copie = json.loads(json.dumps(n))
            i = 1
            while f"n{i}" in self.vues or f"n{i}" in nouveaux.values():
                i += 1
            copie.update(id=f"n{i}", x=n["x"] + 30, y=n["y"] + 30)
            nouveaux[n["id"]] = copie["id"]
            self.schema["noeuds"].append(copie)
        for a, s, b, e in list(self.schema["fils"]):
            if a in nouveaux and b in nouveaux:
                self.schema["fils"].append([nouveaux[a], s, nouveaux[b], e])
        self._reconstruire()
        for i in nouveaux.values():
            self.vues[i].setSelected(True)
        self.noter()

    def ranger(self):
        ranger(self.schema)
        self._reconstruire()
        self.noter()
        self.tout_voir()

    def tout_voir(self, zoom_mini=0.0):
        cadre = self.scene_.itemsBoundingRect().adjusted(-30, -30, 30, 30)
        self.fitInView(cadre, Qt.AspectRatioMode.KeepAspectRatio)
        if self.transform().m11() > 1:
            self.resetTransform()
            self.centerOn(cadre.center())
        elif self.transform().m11() < zoom_mini:  # trop petit pour être lu : on montre le début
            self.resetTransform()
            self.scale(zoom_mini, zoom_mini)
            vu = self.viewport().rect()
            self.centerOn(cadre.left() + vu.width() / 2 / zoom_mini, cadre.center().y())

    def montrer_faute(self, ident):
        if ident != self.fautif:
            self.fautif = ident
            self.viewport().update()

    def _selection_changee(self):
        noeuds = [v for v in self.scene_.selectedItems() if isinstance(v, NoeudVue)]
        self.selection.emit(noeuds[0].noeud if len(noeuds) == 1 else None)

    # Souris

    def _prise_sous(self, point, entree=None):
        """(nœud, clé, est une entrée) de la prise sous le point, ou None."""
        for ident, v in self.vues.items():
            for est_entree, cles in ((True, [e.cle for e in v.micro.entrees]), (False, [c for c, _ in v.micro.sorties])):
                if entree is not None and est_entree != entree:
                    continue
                for cle in cles:
                    if QLineF(v.prise(cle, est_entree), point).length() < 11:
                        return ident, cle, est_entree
        return None

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.MiddleButton:
            self._main = e.position()
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        prise = self._prise_sous(self.mapToScene(e.position().toPoint()))
        if e.button() == Qt.MouseButton.LeftButton and prise:
            ident, cle, entree = prise
            tenu = next((f for f in reversed(self.fils) if entree and (f.fil[2], f.fil[3]) == (ident, cle)), None)
            if tenu:  # une entrée branchée rend son fil
                ident, cle, entree = tenu.fil[0], tenu.fil[1], False
                self.oter_fil(tenu)
            self._tire = ident, cle, entree
            self._elastique = self.scene_.addLine(QLineF(), QPen(theme.couleur(theme.ACTIF), 2.4))
            self._elastique.setZValue(5)
            self._etirer(e.position())
            return
        super().mousePressEvent(e)

    def _etirer(self, position):
        ident, cle, entree = self._tire
        point = self.mapToScene(position.toPoint())
        but = self._prise_sous(point, not entree)
        if but:
            point = self.vues[but[0]].prise(but[1], but[2])
        self._elastique.setLine(QLineF(self.vues[ident].prise(cle, entree), point))

    def mouseMoveEvent(self, e):
        if self._main is not None:
            d = e.position() - self._main
            self._main = e.position()
            for barre, ecart in ((self.horizontalScrollBar(), d.x()), (self.verticalScrollBar(), d.y())):
                barre.setValue(barre.value() - int(ecart))
        elif self._tire:
            self._etirer(e.position())
        else:
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._main is not None and e.button() == Qt.MouseButton.MiddleButton:
            self._main = None
            self.viewport().unsetCursor()
        elif self._tire:
            ident, cle, entree = self._tire
            but = self._prise_sous(self.mapToScene(e.position().toPoint()), not entree)
            self.scene_.removeItem(self._elastique)
            self._tire = self._elastique = None
            if but:
                self.relier(*((but[0], but[1], ident, cle) if entree else (ident, cle, but[0], but[1])))
            self.noter()  # le fil a pu être seulement retiré
            self.viewport().update()
        else:
            super().mouseReleaseEvent(e)
            self.noter()  # un déplacement compte comme un changement

    def wheelEvent(self, e):
        pas = 1.15 ** (e.angleDelta().y() / 120)
        if 0.2 < self.transform().m11() * pas < 2.5:
            self.scale(pas, pas)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.supprimer_selection()
        else:
            super().keyPressEvent(e)

    # Dépôt depuis la palette

    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat(MIME):
            e.acceptProposedAction()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, e):
        type_ = bytes(e.mimeData().data(MIME)).decode()
        if type_ in MICROS:
            self.ajouter(type_, self.mapToScene(e.position().toPoint()) - QPointF(20, 10))
            e.acceptProposedAction()
