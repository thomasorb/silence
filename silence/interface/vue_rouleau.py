"""Le piano roll d'une boucle, ou sa grille de batterie, avec le niveau de chaque note en bas."""
from dataclasses import replace

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QPen

from ..pilote.composition import PAR_TEMPS, NoteBoucle
from . import theme
from .symboles import place_dans_l_accord
from .vue_temps import AIDE_ACCORDS, VueTemps, ecrire

_NOIRES = {1, 3, 6, 8, 10}
AIDE_VIDE = "Clic : ajouter une note, et glisser pour l'allonger. Ctrl+glisser : choisir plusieurs notes. Ctrl+molette : zoom."
AIDE_NOTE = "Glisser : déplacer. Bord droit : durée. Maj+glisser : copier. Clic droit : effacer. ↑ ↓ : demi-ton."
AIDE_FRAPPE = "Clic : ajouter ou enlever une frappe. Glisser : en peindre plusieurs. Ctrl+glisser : choisir."
AIDE_NIVEAU = "Glisser de haut en bas : régler le niveau de chaque note."
AIDE_FIN = "Tire pour changer la longueur de la boucle."


class VueRouleau(VueTemps):
    GAUCHE, BAS = 128, 62

    def __init__(self, edition, parent=None):
        self._geste = None
        self._montree = None  # boucle à l'écran, pour recentrer quand elle change
        self._touche = None
        self.curseur = 0  # où se collent les notes
        super().__init__(edition, 1.1, parent)
        self.setMinimumHeight(190)

    # Contenu

    @property
    def boucle(self):
        return self.edition.morceau.boucle(self.edition.boucle)

    @property
    def batterie(self):
        return self.edition.est_batterie(self.edition.piste_boucle)

    @property
    def h(self):
        return 21 if self.batterie else 13

    def lignes(self):
        """Notes des lignes, de haut en bas."""
        if not self.batterie:
            return range(127, -1, -1)
        sons = list(self.edition.sons(self.edition.piste_boucle))
        autres = sorted({n.note for n in self.boucle.notes} - set(sons)) if self.boucle else []
        return [*reversed(autres), *reversed(sons)]

    def taille(self):
        b = self.boucle
        if b is None:
            return 0, 0
        return max(b.duree, *(n.fin for n in b.notes), 0) + self.edition.morceau.mesure, len(self.lignes()) * self.h

    def en_geste(self):
        return self._geste is not None or super().en_geste()

    def actualiser(self):
        super().actualiser()
        b = self.boucle
        cle = (b.id, self.batterie) if b else None
        if cle != self._montree and self.isVisible():
            self._montree = cle
            if b:
                self._cadrer()

    def showEvent(self, e):
        super().showEvent(e)
        self.actualiser()

    def _cadrer(self):
        """Montre toute la boucle, si possible, et ses notes au milieu."""
        b, r = self.boucle, self.vue()
        self.curseur = 0
        self.zoom = max(0.35, min(2.2, (r.width() - 40) / max(1, b.duree)))
        self._regler_ascenseurs()
        self.horizontalScrollBar().setValue(0)
        hauteurs = [n.note for n in b.notes]
        p = self.edition.morceau.piste(self.edition.piste_boucle)
        milieu = (min(hauteurs) + max(hauteurs)) / 2 if hauteurs else 43 if p.cle == "fa" else 64
        self.verticalScrollBar().setValue(0 if self.batterie else round((127 - milieu + 0.5) * self.h - r.height() / 2))
        super().actualiser()

    def _y(self, note):
        lignes = self.lignes()
        i = lignes.index(note) if note in lignes else len(lignes)
        return self.HAUT + i * self.h - self.dy

    def _note_a(self, y):
        lignes = self.lignes()
        return lignes[max(0, min(len(lignes) - 1, int((y - self.HAUT + self.dy) // self.h)))]

    def rect_note(self, n):
        largeur = max(5.0, n.duree * self.zoom)
        if self.batterie:
            largeur = max(8.0, min(largeur, 24 * self.zoom, 18.0))
        return QRectF(self.x(n.debut), self._y(n.note) + 1, largeur, self.h - 2)

    # Dessin

    def peindre(self, q):
        b, v = self.boucle, self.vue()
        largeur, hauteur = self.viewport().width(), self.viewport().height()
        if b is None:
            ecrire(q, QRectF(0, 0, largeur, hauteur), "Choisis une boucle dans l'arrangement pour l'éditer ici.", theme.DOUX, 13,
                   place=Qt.AlignmentFlag.AlignCenter)
            return
        m, lignes, bat = self.edition.morceau, self.lignes(), self.batterie
        couleur = theme.CABLES[b.couleur % len(theme.CABLES)]
        q.save()
        q.setClipRect(v)
        premiere = max(0, int(self.dy // self.h))
        visibles = list(enumerate(lignes))[premiere:premiere + int(v.height() // self.h) + 2]
        for i, note in visibles:
            y = self.HAUT + i * self.h - self.dy
            sombre = i % 2 if bat else note % 12 in _NOIRES
            q.fillRect(QRectF(v.left(), y, v.width(), self.h), theme.couleur("#17191b" if sombre else "#1e2124"))
            if not bat and note % 12 in (0, 5):
                q.setPen(QPen(theme.couleur("#33383d" if note % 12 == 0 else "#292d31"), 1))
                q.drawLine(QPointF(v.left(), y + self.h), QPointF(v.right(), y + self.h))
        if not bat and self.edition.harmonie:
            self._gammes(q, visibles, m.armure)
        self.grille(q, v, m.mesure, self.edition.valeur.pas)
        choisies = {n for ident, n in self.edition.notes if ident == b.id}
        for n in b.notes:
            r = self.rect_note(n)
            if r.right() < v.left() or r.left() > v.right() or r.bottom() < v.top() or r.top() > v.bottom():
                continue
            choisie = n in choisies
            q.setPen(QPen(theme.couleur("#ffffff" if choisie else "#101214"), 1.4 if choisie else 1))
            q.setBrush(theme.couleur(theme.ACTIF if choisie else couleur, 255 if choisie else int(110 + 145 * n.level)))
            q.drawRoundedRect(r, 3, 3)
        self._apres_la_fin(q, b, QRectF(v.left(), v.top(), v.width(), v.height()))
        q.setClipRect(QRectF(0, self.HAUT, self.GAUCHE, v.height()))
        self._touches(q, visibles, bat)
        q.restore()
        self._niveaux(q, b, choisies, couleur)
        self.regle(q, m.mesure)
        self.bande_accords(q, m.armure, f"Accords, mesure {self.edition.origine // m.mesure + 1}")
        x = self.x(b.duree)
        if x >= self.GAUCHE:
            q.fillRect(QRectF(x - 5, 0, 10, self.REGLE - 2), theme.couleur(theme.ACTIF))
            q.setPen(QPen(theme.couleur("#1b1406"), 1))
            for d in (-1.5, 1.5):
                q.drawLine(QPointF(x + d, 6), QPointF(x + d, self.REGLE - 8))
        ecrire(q, QRectF(12, 0, self.GAUCHE - 16, self.REGLE), "Sons" if bat else "Notes", theme.DOUX, 11)

    def origine(self):
        return self.edition.origine if self.boucle else None

    def accords(self):
        return self.edition.extrait().harmonies(0, self.boucle.duree) if self.boucle else []

    def _placer_saisie(self, t):
        return super()._placer_saisie(t) if self.boucle and 0 <= t - self.edition.origine < self.boucle.duree else None

    def _gammes(self, q, visibles, armure):
        """Teinte les lignes des notes de la gamme, et davantage celles de l'accord, tant qu'il dure."""
        teintes = {2: theme.couleur(theme.ACCORD, 70), 1: theme.couleur(theme.GAMME, 38)}
        for debut, fin, pose in self.accords():
            couleur, x = pose.couleur(armure), self.x(debut)
            for i, note in visibles if couleur else ():
                role = couleur.role(note)
                if role:
                    q.fillRect(QRectF(x + 1, self.HAUT + i * self.h - self.dy + 0.5, (fin - debut) * self.zoom - 1, self.h - 1), teintes[role])

    def _apres_la_fin(self, q, b, r):
        x = self.x(b.duree)
        q.fillRect(QRectF(max(x, r.left()), r.top(), max(0.0, r.right() - max(x, r.left())), r.height()), theme.couleur(theme.FOND, 170))
        q.setPen(QPen(theme.couleur(theme.ACTIF), 1.5))
        q.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))

    def _touches(self, q, visibles, bat):
        sons = self.edition.sons(self.edition.piste_boucle) if bat else {}
        for i, note in visibles:
            r = QRectF(0, self.HAUT + i * self.h - self.dy, self.GAUCHE - 1, self.h)
            if bat:
                q.fillRect(r, theme.couleur(theme.PLAQUE if note == self._touche else theme.PANNEAU))
                ecrire(q, r.adjusted(10, 0, -4, 0), sons.get(note, f"Note {note}"), taille=11)
                q.fillRect(QRectF(0, r.bottom() - 1, self.GAUCHE, 1), theme.couleur(theme.CREUX))
                continue
            noire = note % 12 in _NOIRES
            q.fillRect(r, theme.couleur("#d9d5cb"))
            if note % 12 in (0, 5):
                q.fillRect(QRectF(0, r.bottom() - 1, self.GAUCHE, 1), theme.couleur("#8a8780"))
            if noire:
                q.fillRect(QRectF(0, r.top(), self.GAUCHE * 0.62, self.h), theme.couleur("#1a1c1e"))
            if note == self._touche:
                q.fillRect(r, theme.couleur(theme.ACTIF, 170))
            if note % 12 == 0:
                ecrire(q, r.adjusted(0, 0, -6, 0), f"do{note // 12 - 2}", "#4a4a46", 10,
                       place=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def _zone_niveaux(self):
        v = self.viewport()
        return QRectF(self.GAUCHE, v.height() - self.BAS, v.width() - self.GAUCHE, self.BAS)

    def _niveaux(self, q, b, choisies, couleur):
        r = self._zone_niveaux()
        q.fillRect(QRectF(0, r.top(), self.viewport().width(), r.height()), theme.couleur(theme.PANNEAU))
        q.fillRect(QRectF(0, r.top(), self.viewport().width(), 1), theme.couleur(theme.TRAIT))
        ecrire(q, QRectF(10, r.top(), self.GAUCHE - 14, r.height()), "Niveau", theme.DOUX, 11)
        q.save()
        q.setClipRect(r)
        for n in b.notes:
            if n.debut < b.duree:
                x, choisie = self.x(n.debut) + 3, n in choisies
                y = r.bottom() - 4 - n.level * (r.height() - 14)
                q.setPen(QPen(theme.couleur(theme.ACTIF if choisie else couleur), 3))
                q.drawLine(QPointF(x, r.bottom() - 3), QPointF(x, y))
                q.setPen(Qt.PenStyle.NoPen)
                q.setBrush(theme.couleur(theme.TEXTE if choisie else couleur))
                q.drawEllipse(QPointF(x, y), 3.5, 3.5)
        self._apres_la_fin(q, b, r)
        q.restore()

    # Souris

    def _sous(self, p):
        if self.boucle and self.vue().contains(p):
            for n in reversed(self.boucle.notes):
                r = self.rect_note(n)
                if r.adjusted(-1, 0, 2, 0).contains(p):
                    bord = not self.batterie and p.x() > r.right() - min(8.0, r.width() / 3)
                    return n, bord
        return None, False

    def _bas(self, t):
        return int(t // self.edition.valeur.pas) * self.edition.valeur.pas

    def _caler(self, t):
        return round(t / self.edition.valeur.pas) * self.edition.valeur.pas

    def mousePressEvent(self, e):
        p, ed, b = e.position(), self.edition, self.boucle
        droit = e.button() == Qt.MouseButton.RightButton
        if b is None or self._geste or self._cadre is not None or not (droit or e.button() == Qt.MouseButton.LeftButton):
            return
        maj, ctrl = (bool(e.modifiers() & k) for k in (Qt.KeyboardModifier.ShiftModifier, Qt.KeyboardModifier.ControlModifier))
        if self.clic_accord(e):
            return
        if ed.piste != ed.piste_boucle:  # on revient travailler sur cette boucle
            ed.choisir_piste(ed.piste_boucle)
        if p.y() < self.HAUT:
            if abs(p.x() - self.x(b.duree)) < 9:
                self._geste = ("fin",)
            return
        if self._zone_niveaux().contains(p):
            self._geste = ("niveau", {n for i, n in ed.notes if i == b.id})
            self._regler_niveau(p)
            return
        if p.x() < self.GAUCHE:
            self._geste = ("clavier",)
            self._jouer_touche(self._note_a(p.y()))
            return
        if not self.vue().contains(p):
            return
        note, bord = self._sous(p)
        if droit:
            self._geste = ("gomme",)
            self._gommer(p)
        elif note is None and ctrl:
            self._cadre, self._avant = QRectF(self.contenu(p), self.contenu(p)), set(ed.notes)
        elif note is None:
            self._ajouter(p)
        elif ctrl:
            ed.choisir_notes(ed.notes ^ {(b.id, note)})
        elif self.batterie and (b.id, note) not in ed.notes:
            self._geste = ("gomme",)
            self._gommer(p)
        else:
            ed.choisir_notes(ed.notes if (b.id, note) in ed.notes else {(b.id, note)})
            ed.level, self.curseur = note.level, note.debut
            if not bord:
                ed.ecouter(ed.piste_boucle, note.note, note.level)
            self._geste = ("duree" if bord else "corps", self.t(p.x()), note, set(ed.notes), maj, note.note)

    def _ajouter(self, p):
        ed, b = self.edition, self.boucle
        n = NoteBoucle(self._bas(self.t(p.x())), ed.valeur.duree, self._note_a(p.y()), ed.level)
        m = self._loger(ed.composition.garde, n.debut + 1)
        self.curseur = n.debut
        ed.composition.essayer(m.changer_notes(b.id, neuves=[n]))
        if self.batterie:
            ed.choisir_notes(())
            self._geste = ("peindre", n.note, n.debut)
        else:
            ed.choisir_notes({(b.id, n)}, True)
            self._geste = ("neuve", n)
        ed.ecouter(ed.piste_boucle, n.note, n.level)

    def _loger(self, m, fin):
        """Écrire après la fin de la boucle l'allonge jusqu'à la mesure entière."""
        b = m.boucle(self.boucle.id)
        return m.regler_duree(b.id, m.arrondir(fin)) if fin > b.duree else m

    def _gommer(self, p):
        note, _ = self._sous(p)
        if note:
            c = self.edition.composition
            c.essayer(c.morceau.changer_notes(self.boucle.id, [note]))

    def _jouer_touche(self, note):
        if note != self._touche:
            self._touche = note
            if note is not None:
                self.edition.ecouter(self.edition.piste_boucle, note)
            self.actualiser()

    def _regler_niveau(self, p):
        """Règle les notes sous la souris. Si des notes sont choisies, elles seules bougent."""
        r, b, c = self._zone_niveaux(), self.boucle, self.edition.composition
        level = max(0.02, min(1.0, (r.bottom() - 4 - p.y()) / (r.height() - 14)))
        if not b.notes:
            return
        proche = min(b.notes, key=lambda n: abs(self.x(n.debut) + 3 - p.x()))
        if abs(self.x(proche.debut) + 3 - p.x()) > 9:
            return
        choisies = {n for i, n in self.edition.notes if i == b.id}
        colonne = {n for n in b.notes if n.debut == proche.debut}
        cibles = choisies if proche in choisies or colonne & choisies else colonne
        nouvelles = [replace(n, level=round(level, 3)) for n in cibles]
        garde_choix = {(b.id, replace(n, level=round(level, 3))) if n in cibles else (b.id, n) for n in choisies}
        c.essayer(c.morceau.changer_notes(b.id, cibles, nouvelles))
        self.edition.level = round(level, 3)
        self.edition.choisir_notes(garde_choix)
        self.edition.aide.emit(f"Niveau {100 * level:.0f} %")

    def mouseMoveEvent(self, e):
        p, ed = e.position(), self.edition
        if self._geste is None and self._cadre is None:
            self._survoler(p)
            return
        if self._cadre is not None:
            self.suivre_souris(p)
            self._cadre.setBottomRight(self.contenu(p))
            r = self._cadre.normalized().translated(-self.dx, -self.dy)
            ed.choisir_notes(self._avant | {(self.boucle.id, n) for n in self.boucle.notes if self.rect_note(n).intersects(r)})
            return
        genre, c = self._geste[0], ed.composition
        if genre == "niveau":
            self._regler_niveau(p)
        elif genre == "gomme":
            self._gommer(p)
        elif genre == "clavier":
            self._jouer_touche(self._note_a(p.y()))
        elif genre == "fin":
            self._tirer_fin(p)
        elif genre == "peindre":
            _, note, avant = self._geste
            t, pas = self._bas(self.t(p.x())), ed.valeur.pas
            self._geste = (genre, note, t)
            for place in range(min(avant, t), max(avant, t) + 1, pas):  # une souris rapide saute des cases
                if place < self.boucle.duree and not any(n.note == note and n.debut == place for n in self.boucle.notes):
                    c.essayer(c.morceau.changer_notes(self.boucle.id, neuves=[NoteBoucle(place, ed.valeur.duree, note, ed.level)]))
        elif genre == "neuve":
            self.suivre_souris(p)
            n, pas, bout = self._geste[1], ed.valeur.pas, self.t(p.x())
            longue = n
            if bout > n.fin:
                fin = n.debut - (n.debut - round(bout)) // pas * pas  # arrondi à la case suivante
                longue = replace(n, duree=max(n.duree, min(fin, self.boucle.duree) - n.debut))
            c.essayer(self._loger(c.garde, n.debut + 1).changer_notes(self.boucle.id, neuves=[longue]))
            ed.choisir_notes({(self.boucle.id, longue)}, True)
        else:
            self._tirer_notes(p)

    def _tirer_notes(self, p):
        ed, c = self.edition, self.edition.composition
        genre, t0, note, notes, copie, entendue = self._geste
        self.suivre_souris(p)
        dt = self.t(p.x()) - t0
        if genre == "duree":
            d = self._caler(note.fin + dt) - note.fin
            ed.changer_choisies(lambda _, n: replace(n, duree=max(min(n.duree, ed.valeur.pas), n.duree + d)), c.garde, notes)
            return
        lignes = self.lignes()
        dn = lignes.index(note.note) - lignes.index(self._note_a(p.y()))
        d = self._caler(note.debut + dt) - note.debut if abs(dt * self.zoom) >= 4 else 0
        base = c.garde
        if copie and (d or dn):  # les notes d'origine restent : on remet celles que le déplacement a retirées
            ed.deplacer_choisies(d, dn, base, notes)
            m, neuves = base, set(ed.notes)
            for b in {b for b, _ in neuves}:
                m = m.changer_notes(b, neuves=[n for i, n in sorted(neuves, key=lambda x: x[1].debut) if i == b])
            c.essayer(m)
            ed.choisir_notes(neuves)
        else:
            ed.deplacer_choisies(d, dn, base, notes)
        haut = self._note_a(p.y())
        if haut != entendue:
            self._geste = (*self._geste[:5], haut)
            ed.ecouter(ed.piste_boucle, haut, note.level)

    def _tirer_fin(self, p):
        c, b = self.edition.composition, self.boucle
        duree = max(PAR_TEMPS, round(self.t(p.x()) / PAR_TEMPS) * PAR_TEMPS)
        c.essayer(c.garde.regler_duree(b.id, duree))
        from .vue_arrangement import en_mesures

        self.edition.aide.emit(f"« {b.nom} » dure {en_mesures(duree, self.edition.morceau.mesure)}.")

    def mouseReleaseEvent(self, e):
        geste, self._geste = self._geste, None
        if self._cadre is not None:
            self._cadre = None
        elif geste and geste[0] == "clavier":
            self._jouer_touche(None)
        elif geste:
            self.edition.composition.valider()
            if geste[0] in ("duree", "neuve") and len(self.edition.notes) == 1:
                (_, n), = self.edition.notes
                self.curseur = n.debut
        self.actualiser()

    def mouseDoubleClickEvent(self, e):
        self.mousePressEvent(e)  # deux clics rapides sont deux clics

    def _survoler(self, p):
        b = self.boucle
        if b is None:
            return
        curseur, aide = Qt.CursorShape.ArrowCursor, ""
        if self.REGLE <= p.y() < self.HAUT:
            aide = AIDE_ACCORDS if p.x() >= self.GAUCHE else ""
        elif p.y() < self.HAUT:
            if abs(p.x() - self.x(b.duree)) < 9:
                curseur, aide = Qt.CursorShape.SizeHorCursor, AIDE_FIN
        elif self._zone_niveaux().contains(p):
            curseur, aide = Qt.CursorShape.SizeVerCursor, AIDE_NIVEAU
        elif p.x() >= self.GAUCHE:
            note, bord = self._sous(p)
            aide = AIDE_FRAPPE if self.batterie else AIDE_NOTE if note else AIDE_VIDE
            m = self.edition.extrait()
            if m.accords and not self.batterie:
                aide = f"{place_dans_l_accord(self._note_a(p.y()), m.accord_a(int(self.t(p.x()))), m.armure)}. {aide}"
            curseur = Qt.CursorShape.SizeHorCursor if bord else curseur
        self.viewport().setCursor(curseur)
        self.edition.aide.emit(aide)

    # Clavier

    def copier(self):
        b = self.boucle
        choisies = sorted((n for i, n in self.edition.notes if b and i == b.id), key=lambda n: n.debut)
        if choisies:
            t0 = choisies[0].debut
            self.edition.presse = ("notes", [(n.debut - t0, 0, n) for n in choisies])
            self.curseur = self._suite(choisies)
        return choisies

    @staticmethod
    def _suite(notes):
        """Où reprendre après ces notes : au temps qui suit la dernière."""
        return -(-max(n.fin for n in notes) // PAR_TEMPS) * PAR_TEMPS

    def coller(self):
        ed = self.edition
        if ed.presse and ed.presse[0] == "notes" and self.boucle:
            neuves = [replace(n, debut=self.curseur + d) for d, _, n in ed.presse[1]]
            m = self._loger(ed.morceau, max(n.debut for n in neuves) + 1)
            ed.composition.changer(m.changer_notes(self.boucle.id, neuves=neuves))
            ed.choisir_notes({(self.boucle.id, n) for n in neuves})
            self.curseur = self._suite(neuves)

    def keyPressEvent(self, e):
        K, ed = Qt.Key, self.edition
        ctrl = bool(e.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if self.boucle is None:
            super().keyPressEvent(e)
        elif e.key() == K.Key_Escape and self._geste:
            self._geste = None
            ed.composition.abandonner()
        elif ctrl and e.key() in (K.Key_C, K.Key_X):
            if self.copier() and e.key() == K.Key_X:
                ed.supprimer_notes()
        elif ctrl and e.key() == K.Key_V:
            self.coller()
        elif ctrl and e.key() == K.Key_D:
            if self.copier():
                self.coller()
        elif ctrl and e.key() == K.Key_A:
            ed.choisir_notes({(self.boucle.id, n) for n in self.boucle.notes})
        elif not ed.touche_de_note(e):
            super().keyPressEvent(e)
