"""L'arrangement : une ligne par piste, et des clips qu'on étire, raccourcit, copie et déplace."""
from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QPainterPath, QPen

from ..pilote.composition import PAR_TEMPS
from . import theme
from .vue_temps import AIDE_ACCORDS, VueTemps, ecrire

_LIGNE, _ENTETE = 58, 15
AIDE_VIDE = "Double-clic : nouvelle boucle. Glisser : choisir plusieurs clips. Ctrl+V : coller ici."
AIDE_CLIP = "Glisser : déplacer. Maj+glisser : copier. Ctrl+D : dupliquer juste après. Clic droit : autres actions."
AIDE_BORD = "Tire vers la droite pour répéter la boucle, vers la gauche pour jouer moins de temps."
AIDE_REGLE = "Clic : lire à partir d'ici. Glisser : faire tourner ce passage. Double-clic : tout le morceau."


def en_mesures(tics, mesure):
    """« 2 mesures », « 1 mesure et 2 temps »."""
    m, reste = divmod(tics, mesure)
    temps = f"{reste / PAR_TEMPS:g}".replace(".", ",")
    morceaux = [f"{m} mesure{'s' if m > 1 else ''}"] if m else []
    if reste:
        morceaux.append(f"{temps} temps")
    return " et ".join(morceaux)


class VueArrangement(VueTemps):
    GAUCHE = 168

    piste_demandee = pyqtSignal(object)  # point de l'écran où ouvrir le menu d'ajout

    def __init__(self, edition, parent=None):
        self._geste = None
        super().__init__(edition, 0.25, parent)
        self.setMinimumHeight(self.HAUT + _LIGNE + 40)

    @property
    def morceau(self):
        return self.edition.morceau

    def taille(self):
        m = self.morceau
        return m.fin_ecrite + 8 * m.mesure, (len(m.pistes) + 1) * _LIGNE

    def en_geste(self):
        return self._geste is not None or super().en_geste()

    # Dessin

    def _y(self, rang):
        return self.HAUT + rang * _LIGNE - self.dy

    def rect_clip(self, c):
        return QRectF(self.x(c.debut), self._y(self.morceau.rang(c.piste)) + 2, c.duree * self.zoom, _LIGNE - 5)

    def peindre(self, q):
        m, v = self.morceau, self.vue()
        largeur = self.viewport().width()
        q.save()
        q.setClipRect(QRectF(0, self.HAUT, largeur, v.height()))
        for i, p in enumerate(m.pistes):
            fond = QRectF(self.GAUCHE, self._y(i), v.width(), _LIGNE - 1)
            q.fillRect(fond, theme.couleur("#202427" if p.id == self.edition.piste else "#1c1f21"))
        q.setClipRect(v)
        bas = self._y(len(m.pistes))
        self.grille(q, QRectF(v.left(), v.top(), v.width(), max(0, bas - v.top())), m.mesure, 0)
        solo = any(p.seule for p in m.pistes)
        for c in m.clips:
            r = self.rect_clip(c)
            if r.right() >= v.left() and r.left() <= v.right():
                p = m.piste(c.piste)
                self._clip(q, c, r, p.seule if solo else not p.muette)
        if not self.edition.clips and m.piste(self.edition.piste):
            x, y = self.x(self.curseur), self._y(m.rang(self.edition.piste))
            q.setPen(QPen(theme.couleur(theme.ACTIF), 1.5))
            q.drawLine(QPointF(x, y + 2), QPointF(x, y + _LIGNE - 4))
        if not m.clips and m.pistes:
            ecrire(q, QRectF(v.left() + 16, self._y(0), v.width() - 20, _LIGNE), "Double-clique dans une piste pour créer ta première boucle.",
                   theme.DOUX, 13)
        q.setClipRect(QRectF(0, self.HAUT, largeur, v.height()))
        for i, p in enumerate(m.pistes):
            self._entete(q, i, p)
        ajout = self._bouton_ajout()
        q.setPen(QPen(theme.couleur(theme.TRAIT), 1))
        q.setBrush(theme.couleur(theme.PLAQUE))
        q.drawRoundedRect(ajout, 4, 4)
        ecrire(q, ajout, "+  Ajouter une piste", taille=12, place=Qt.AlignmentFlag.AlignCenter)
        q.restore()
        self.regle(q, m.mesure)
        self.bande_accords(q, m.armure)
        self._reperes(q)

    def accords(self):
        m = self.morceau
        return m.harmonies(0, m.fin_ecrite)

    def _bouton_ajout(self):
        return QRectF(8, self._y(len(self.morceau.pistes)) + 8, self.GAUCHE - 16, 26)

    def _reperes(self, q):
        c = self.edition.composition
        q.save()
        q.setClipRect(QRectF(self.GAUCHE, 0, self.viewport().width(), self.REGLE))
        if c.zone:
            a, b = self.x(c.zone[0]), self.x(c.zone[1])
            q.fillRect(QRectF(a, 0, b - a, self.REGLE), theme.couleur(theme.ACTIF, 60))
            q.fillRect(QRectF(a, 0, b - a, 4), theme.couleur(theme.ACTIF))
        x = self.x(c.depart)
        fleche = QPainterPath(QPointF(x - 5, self.REGLE - 9))
        fleche.lineTo(x + 5, self.REGLE - 9)
        fleche.lineTo(x, self.REGLE)
        q.fillPath(fleche, theme.couleur(theme.TEXTE))
        q.restore()

    def _boutons(self, rang):
        """Cases « M » et « S » de l'en-tête."""
        y = self._y(rang) + _LIGNE / 2 - 10
        return QRectF(self.GAUCHE - 54, y, 21, 20), QRectF(self.GAUCHE - 30, y, 21, 20)

    def _entete(self, q, i, p):
        r = QRectF(0, self._y(i), self.GAUCHE, _LIGNE - 1)
        choisie = p.id == self.edition.piste
        q.fillRect(r, theme.couleur(theme.PLAQUE if choisie else theme.PANNEAU))
        q.fillRect(QRectF(0, r.top(), 4, r.height()), theme.couleur(theme.ACTIF if choisie else theme.TRAIT))
        ecrire(q, QRectF(12, r.top() + 9, self.GAUCHE - 70, 20), p.nom, gras=True, taille=13)
        ecrire(q, QRectF(12, r.top() + 29, self.GAUCHE - 70, 16), f"Canal {p.canal}", theme.DOUX, 11)
        for case, lettre, actif, code in zip(self._boutons(i), "MS", (p.muette, p.seule), (theme.ALERTE, theme.ACTIF)):
            q.setPen(QPen(theme.couleur(theme.TRAIT), 1))
            q.setBrush(theme.couleur(code if actif else theme.CREUX))
            q.drawRoundedRect(case, 3, 3)
            ecrire(q, case, lettre, "#1b1406" if actif else theme.DOUX, 11, True, Qt.AlignmentFlag.AlignCenter)

    def _clip(self, q, c, r, audible):
        m = self.morceau
        b = m.boucle(c.boucle)
        choisi = c.id in self.edition.clips
        couleur = theme.CABLES[b.couleur % len(theme.CABLES)]
        q.save()
        q.setOpacity(1.0 if audible else 0.35)
        q.setPen(Qt.PenStyle.NoPen)
        q.setBrush(theme.couleur(couleur, 105 if choisi else 62))
        q.drawRoundedRect(r, 4, 4)
        q.setClipRect(r.intersected(self.vue()))
        q.setBrush(theme.couleur(couleur))
        q.drawRoundedRect(QRectF(r.left(), r.top(), r.width(), _ENTETE + 4), 4, 4)
        q.fillRect(QRectF(r.left(), r.top() + _ENTETE, r.width(), 4), theme.couleur(theme.FOND))
        q.fillRect(QRectF(r.left(), r.top() + _ENTETE, r.width(), 4), theme.couleur(couleur, 105 if choisi else 62))
        nom = b.nom if c.duree >= b.duree or c.duree % PAR_TEMPS else f"{b.nom} · {c.duree // PAR_TEMPS} temps sur {b.duree / PAR_TEMPS:g}"
        ecrire(q, QRectF(max(r.left(), self.GAUCHE) + 5, r.top(), r.right() - max(r.left(), self.GAUCHE) - 8, _ENTETE + 1), nom, "#16181a", 11, True)
        corps = r.adjusted(0, _ENTETE + 3, 0, -3)
        hauteurs = [n.note for n in b.notes]
        if hauteurs:
            bas, etendue = min(hauteurs), max(8, max(hauteurs) - min(hauteurs))
            for e in m.notes_du_clip(c, int(self.t(self.GAUCHE)) - b.duree, int(self.t(self.viewport().width())) + 1):
                y = corps.bottom() - 3 - (e.note.note - bas) / etendue * (corps.height() - 5)
                q.fillRect(QRectF(self.x(e.debut), y, max(2.0, (e.fin - e.debut) * self.zoom - 1), 2.6),
                           theme.couleur("#ffffff", 225 if e.passage == 0 else 120))
        t = c.debut - c.decalage + b.duree  # un trait à chaque retour de la boucle
        q.setPen(QPen(theme.couleur("#16181a", 200), 1.5))
        while t < c.fin:
            if t > c.debut:
                q.drawLine(QPointF(self.x(t), r.top()), QPointF(self.x(t), r.bottom()))
            t += b.duree
        if choisi and m.accords and c.duree > b.duree and b.id == self.edition.boucle:  # le passage montré dans l'éditeur
            a, z = max(self.edition.origine, c.debut), min(self.edition.origine + b.duree, c.fin)
            if a < z:
                q.fillRect(QRectF(self.x(a) + 1, r.bottom() - 4, (z - a) * self.zoom - 2, 3), theme.couleur(theme.ACCORD))
        if choisi:
            q.setBrush(Qt.BrushStyle.NoBrush)
            q.setPen(QPen(theme.couleur(theme.TEXTE), 1.5))
            q.drawRoundedRect(r.adjusted(1, 1, -1, -1), 4, 4)
        q.restore()

    # Ce qui se trouve sous la souris

    def _rang(self, y):
        return int((y - self.HAUT + self.dy) // _LIGNE)

    def _sous(self, point):
        """(clip, "gauche" | "droite" | "corps"), ou (None, "")."""
        if not self.vue().contains(point):
            return None, ""
        for c in reversed(self.morceau.clips):
            r = self.rect_clip(c)
            if r.adjusted(-1, 0, 3, 0).contains(point):
                bord = min(9.0, r.width() / 4)
                return c, "droite" if point.x() > r.right() - bord else "gauche" if point.x() < r.left() + bord else "corps"
        return None, ""

    def pas(self):
        """Les clips s'accrochent aux temps, ou aux mesures quand on voit de loin."""
        return PAR_TEMPS if PAR_TEMPS * self.zoom >= 7 else self.morceau.mesure

    def _caler(self, t, bas=False):
        return int(t // self.pas() if bas else round(t / self.pas())) * self.pas()

    # Souris

    def mousePressEvent(self, e):
        p, m, ed = e.position(), self.morceau, self.edition
        gauche = e.button() == Qt.MouseButton.LeftButton
        if self._geste or self._cadre is not None or e.button() not in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            return
        if self.clic_accord(e):
            return
        if p.y() < self.HAUT:
            if gauche and p.x() >= self.GAUCHE:
                self._geste = ("regle", self._caler(self.t(p.x())), ed.composition.zone)
            return
        rang = self._rang(p.y())
        if p.x() < self.GAUCHE:
            self._clic_entete(p, rang, gauche, e.globalPosition().toPoint())
            return
        clip, ou = self._sous(p)
        maj, ctrl = (bool(e.modifiers() & k) for k in (Qt.KeyboardModifier.ShiftModifier, Qt.KeyboardModifier.ControlModifier))
        if clip is None:
            if rang < len(m.pistes):
                self.curseur = self._caler(self.t(p.x()), True)
                ed.piste = m.pistes[rang].id
            if not ctrl:
                ed.clips = set()
            ed.change.emit()
            if gauche:
                self._cadre, self._avant = QRectF(self.contenu(p), self.contenu(p)), set(ed.clips)
            elif rang < len(m.pistes):
                self.edition.actions.menu_vide(e.globalPosition().toPoint())
            return
        if ctrl:
            ed.choisir_clips(ed.clips - {clip.id} if clip.id in ed.clips else [*ed.clips, clip.id])
            return
        autres = ed.clips - {clip.id} if clip.id in ed.clips else ()
        ed.choisir_boucle_a(clip.piste, max(clip.debut, min(clip.fin - 1, int(self.t(p.x())))))  # le passage cliqué
        self.curseur = max(clip.debut, ed.origine)
        ed.choisir_clips([*autres, clip.id])
        if gauche:
            self._geste = (ou, self.t(p.x()), clip, rang, maj, list(ed.clips))
        else:
            self.edition.actions.menu_clip(clip, self._caler(self.t(p.x())), e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        p, m = e.position(), self.morceau
        if self._geste is None and self._cadre is None:
            self._survoler(p)
            return
        self.suivre_souris(p)
        if self._cadre is not None:
            self._cadre.setBottomRight(self.contenu(p))
            r = self._cadre.normalized().translated(-self.dx, -self.dy)
            self.edition.clips = self._avant | {c.id for c in m.clips if self.rect_clip(c).intersects(r)}
            self.edition.change.emit()
            return
        c = self.edition.composition
        if self._geste[0] == "regle":
            a, b = sorted((self._geste[1], self._caler(self.t(p.x()))))
            if b > a or c.zone != self._geste[2]:
                c.zone = (a, b) if b > a else self._geste[2]
                self.edition.change.emit()
            return
        genre, t0, clip, rang, copie, ids = self._geste
        dt, base = self.t(p.x()) - t0, c.garde
        if genre == "corps":
            delta, rangs = self._caler(clip.debut + dt) - clip.debut, self._rang(p.y()) - rang
            if abs(dt * self.zoom) < 4 and not rangs:
                delta = 0
            if copie and (delta or rangs):
                morceau, copies = base.copier_vers(ids, delta, rangs)
                c.essayer(morceau)
                self.edition.choisir_clips(copies)
            else:
                c.essayer(base.deplacer(ids, delta, rangs) if delta or rangs else base)
                self.edition.choisir_clips(ids)
        elif genre == "droite":
            c.essayer(base.etirer(ids, self._caler(clip.fin + dt) - clip.fin, self.pas()))
        else:
            c.essayer(base.rogner(ids, self._caler(clip.debut + dt) - clip.debut, self.pas()))
        if genre != "corps":
            self._dire_duree(self.morceau.clip(clip.id))

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        geste, self._geste = self._geste, None
        if self._cadre is not None:
            self._cadre = None
            if self.edition.clips:
                self.edition.choisir_clips(sorted(self.edition.clips))
        elif geste and geste[0] == "regle":
            c = self.edition.composition
            if c.zone == geste[2]:  # un simple clic : la lecture part d'ici
                c.depart = self._caler(self.t(e.position().x()), True)
                self.edition.aller(c.depart)
            else:
                c.depart = c.zone[0]
        elif geste:
            self.edition.composition.valider()
        self.edition.change.emit()

    def mouseDoubleClickEvent(self, e):
        p, m, ed = e.position(), self.morceau, self.edition
        rang = self._rang(p.y())
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self.REGLE <= p.y() < self.HAUT:
            return
        if p.y() < self.HAUT:
            ed.composition.zone = None
            ed.change.emit()
        elif p.x() < self.GAUCHE:
            if rang < len(m.pistes) and not any(b.contains(p) for b in self._boutons(rang)):
                self.edition.actions.renommer_piste(m.pistes[rang])
            else:
                self.mousePressEvent(e)
        elif self._sous(p)[0]:
            self.edition.ouvrir()
        elif rang < len(m.pistes):
            self._cadre = None
            self.nouvelle_boucle(m.pistes[rang].id, int(self.t(p.x()) // m.mesure) * m.mesure)

    def _survoler(self, p):
        curseur, aide = Qt.CursorShape.ArrowCursor, ""
        if p.y() < self.HAUT:
            aide = "" if p.x() < self.GAUCHE else AIDE_REGLE if p.y() < self.REGLE else AIDE_ACCORDS
        elif p.x() < self.GAUCHE:
            aide = "M coupe la piste, S la fait jouer seule. Double-clic : renommer. Clic droit : canal, clé, ordre."
        else:
            clip, ou = self._sous(p)
            aide = AIDE_VIDE if clip is None else AIDE_CLIP if ou == "corps" else AIDE_BORD if ou == "droite" else (
                "Tire pour enlever le début du clip, ou pour le faire partir plus tôt.")
            if ou in ("gauche", "droite"):
                curseur = Qt.CursorShape.SizeHorCursor
        self.viewport().setCursor(curseur)
        self.edition.aide.emit(aide)

    def _dire_duree(self, c):
        b, mesure = self.morceau.boucle(c.boucle), self.morceau.mesure
        fois = f"{c.duree / b.duree:.3g}".replace(".", ",")
        self.edition.aide.emit(f"« {b.nom} » joue {en_mesures(c.duree, mesure)}, soit {fois} fois la boucle.")

    # Actions

    @property
    def curseur(self):
        """Où se colle le presse-papiers, sur la piste choisie."""
        return self.edition.place

    @curseur.setter
    def curseur(self, t):
        self.edition.place = t

    def nouvelle_boucle(self, piste, debut):
        self.edition.actions.nouvelle_boucle(piste, debut)
        self.edition.ouvrir()

    def montrer_place(self, t):
        """Fait défiler jusqu'à cet instant s'il n'est pas à l'écran."""
        if not self.GAUCHE <= self.x(t) <= self.viewport().width() - 40:
            self.horizontalScrollBar().setValue(round(t * self.zoom - self.vue().width() * 0.3))

    def _montrer(self, t):
        if self.x(t) > self.viewport().width() - 10:
            self.horizontalScrollBar().setValue(round(t * self.zoom - self.vue().width() * 0.7))

    def keyPressEvent(self, e):
        K, ed = Qt.Key, self.edition
        ctrl = bool(e.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if ed.actions.touche(e):
            if ctrl:
                self._montrer(self.curseur)
        elif ctrl and e.key() == K.Key_A:
            ed.choisir_clips([c.id for c in self.morceau.clips])
        elif e.key() == K.Key_Escape:
            if self._geste and self._geste[0] != "regle":
                self._geste = None
                ed.composition.abandonner()
            ed.choisir_clips(())
        elif ed.clips and e.key() in (K.Key_Left, K.Key_Right, K.Key_Up, K.Key_Down):
            sens = -1 if e.key() in (K.Key_Left, K.Key_Up) else 1
            horizontal = e.key() in (K.Key_Left, K.Key_Right)
            ed.composition.changer(self.morceau.deplacer(ed.clips, sens * self.pas() * horizontal, sens * (not horizontal)))
            ed.choisir_clips(sorted(ed.clips))
        else:
            super().keyPressEvent(e)

    # Pistes

    def _clic_entete(self, p, rang, gauche, ou):
        m, c = self.morceau, self.edition.composition
        if rang >= len(m.pistes):
            if gauche and self._bouton_ajout().contains(p):
                self.piste_demandee.emit(ou)
            return
        piste = m.pistes[rang]
        self.edition.choisir_piste(piste.id)
        muet, seul = self._boutons(rang)
        if gauche and muet.contains(p):
            c.changer(m.changer_piste(piste.id, muette=not piste.muette))
        elif gauche and seul.contains(p):
            c.changer(m.changer_piste(piste.id, seule=not piste.seule))
        elif not gauche:
            self.edition.actions.menu_piste(piste, ou)
