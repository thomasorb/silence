"""Ce qu'on peut faire aux clips, aux pistes et aux accords : les mêmes gestes dans l'arrangement et sur la partition."""
from dataclasses import replace

from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtWidgets import QInputDialog, QLineEdit, QMenu

from ..pilote.composition import CLES, Clip
from ..pilote.grille import ErreurGrille
from ..pilote.harmonie import GAMMES
from . import theme
from .symboles import joli


class Actions:
    """Agit sur ce qui est choisi dans l'édition. `edition.place` dit où l'on se trouve."""

    def __init__(self, edition, fenetre):
        self.edition, self.fenetre = edition, fenetre  # fenetre : le parent des menus et des boîtes

    @property
    def morceau(self):
        return self.edition.morceau

    def appliquer(self, resultat):
        """Applique une action qui renvoie (morceau, clips à choisir)."""
        morceau, clips = resultat
        self.edition.composition.changer(morceau)
        self.edition.choisir_clips(clips)

    # Clips

    def nouvelle_boucle(self, piste, debut):
        m = self.morceau
        suivant = min((c.debut for c in m.clips_de(piste) if c.debut > debut), default=None)
        duree = m.mesure if suivant is None else min(m.mesure, suivant - debut)
        m, clip = m.nouvelle_boucle(piste, debut, duree)
        self.appliquer((m, [clip]))

    def faire_boucle(self, a, b):
        """Fait une boucle des mesures entre a et b, sur la piste choisie."""
        m, piste = self.morceau, self.edition.piste
        if piste is None:
            return
        a, b = a // m.mesure * m.mesure, m.arrondir(b)
        m, clip = m.boucler(piste, a, b)
        self.appliquer((m, [clip]))
        self.edition.aide.emit("La boucle est prête : tire le bout de son trait de couleur pour la répéter.")

    def dupliquer(self):
        if self.edition.clips:
            self.appliquer(self.morceau.dupliquer(self.edition.clips))
            self.edition.place = max(self.morceau.clip(c).fin for c in self.edition.clips)

    def copier(self):
        if self.edition.clips:
            m, ids = self.morceau, self.edition.clips
            self.edition.presse = ("clips", m.prendre(ids))
            self.edition.place = max(m.clip(c).fin for c in ids)  # Ctrl+V colle à la suite

    def supprimer(self):
        if self.edition.clips:
            self.edition.place = min(self.morceau.clip(c).debut for c in self.edition.clips)
            haut = self._piste_du_haut()
            self.edition.composition.changer(self.morceau.retirer(self.edition.clips))
            self.edition.choisir_piste(haut)  # coller remet tout à sa place

    @property
    def peut_coller(self):
        return bool(self.edition.presse and self.edition.presse[0] == "clips" and self.morceau.pistes)

    def coller(self):
        if self.peut_coller:
            self.appliquer(self.morceau.coller(self.edition.presse[1], self._piste_du_haut(), self.edition.place))
            self.edition.place = max(self.morceau.clip(c).fin for c in self.edition.clips)

    def _piste_du_haut(self):
        m, clips = self.morceau, self.edition.clips
        if clips:
            return m.pistes[min(m.rang(m.clip(c).piste) for c in clips)].id
        return self.edition.piste

    def touche(self, e):
        """Raccourcis des clips choisis. Renvoie False si la touche n'en est pas un."""
        ctrl = bool(e.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if ctrl and e.key() in (Qt.Key.Key_C, Qt.Key.Key_X):
            self.copier()
            if e.key() == Qt.Key.Key_X:
                self.supprimer()
        elif ctrl and e.key() == Qt.Key.Key_V:
            self.coller()
        elif ctrl and e.key() == Qt.Key.Key_D:
            self.dupliquer()
        elif e.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.supprimer()
        else:
            return False
        return True

    def menu_vide(self, ou):
        """Là où il n'y a pas de clip : à `edition.place`, sur la piste choisie."""
        piste, debut = self.edition.piste, self.edition.place
        menu = QMenu(self.fenetre)
        menu.addAction("Nouvelle boucle ici", lambda: self.nouvelle_boucle(piste, debut))
        placer = menu.addMenu("Placer une boucle")
        placer.setEnabled(bool(self.morceau.boucles))
        for b in self.morceau.boucles:
            contenu = [(Clip(0, piste, b.id, 0, b.duree), 0, b)]
            placer.addAction(b.nom, lambda c=contenu: self.appliquer(self.morceau.coller(c, piste, debut)))
        menu.addAction("Coller", self.coller).setEnabled(self.peut_coller)
        menu.exec(ou)

    def menu_clip(self, clip, t, ou):
        m, c = self.morceau, self.edition.composition
        b = m.boucle(clip.boucle)
        menu = QMenu(self.fenetre)
        menu.addAction("Éditer la boucle", self.edition.ouvrir)
        menu.addAction("Renommer…", lambda: self._renommer_boucle(b))
        menu.addSeparator()
        menu.addAction("Dupliquer à la suite\tCtrl+D", self.dupliquer)
        menu.addAction("Copier\tCtrl+C", self.copier)
        a = menu.addAction("Rendre cette copie indépendante", lambda: self.appliquer((self.morceau.detacher(clip.id), [clip.id])))
        a.setEnabled(sum(x.boucle == b.id for x in m.clips) > 1)
        a = menu.addAction("Jouer la boucle une fois, en entier", lambda: c.changer(
            self.morceau.etirer([clip.id], b.duree - clip.duree)))
        a.setEnabled(clip.duree != b.duree and not clip.decalage)
        a = menu.addAction("Couper ici", lambda: c.changer(self.morceau.couper(clip.id, t)))
        a.setEnabled(clip.debut < t < clip.fin)
        menu.addSeparator()
        menu.addAction("Supprimer\tSuppr", self.supprimer)
        menu.exec(ou)
        self.edition.change.emit()

    def _renommer_boucle(self, b):
        nom, ok = QInputDialog.getText(self.fenetre, "Renommer la boucle", "Nom", text=b.nom)
        if ok and nom.strip():
            self.edition.composition.changer(self.morceau.changer_boucle(b.id, nom=nom.strip()))

    # Pistes

    def menu_piste(self, piste, ou):
        rang = self.morceau.rang(piste.id)
        changer = lambda **champs: self.edition.composition.changer(self.morceau.changer_piste(piste.id, **champs))  # noqa: E731
        deplacer = lambda r: self.edition.composition.changer(self.morceau.deplacer_piste(piste.id, r))  # noqa: E731
        menu = QMenu(self.fenetre)
        menu.addAction("Renommer…", lambda: self.renommer_piste(piste))
        for nom, champ in (("Couper le son", "muette"), ("Écouter seule", "seule")):
            a = menu.addAction(nom, lambda c=champ: changer(**{c: not getattr(piste, c)}))
            a.setCheckable(True)
            a.setChecked(getattr(piste, champ))
        canaux, cles = menu.addMenu("Canal MIDI"), menu.addMenu("Écriture")
        for i in range(1, 17):
            a = canaux.addAction(f"Canal {i}", lambda c=i: changer(canal=c))
            a.setCheckable(True)
            a.setChecked(i == piste.canal)
        for cle, nom in CLES.items():
            a = cles.addAction(nom, lambda c=cle: changer(cle=c))
            a.setCheckable(True)
            a.setChecked(cle == piste.cle)
        menu.addSeparator()
        menu.addAction("Monter", lambda: deplacer(rang - 1)).setEnabled(rang > 0)
        menu.addAction("Descendre", lambda: deplacer(rang + 1)).setEnabled(rang + 1 < len(self.morceau.pistes))
        menu.addSeparator()
        menu.addAction("Supprimer la piste", lambda: self.edition.composition.changer(self.morceau.retirer_piste(piste.id)))
        menu.exec(ou)

    def renommer_piste(self, piste):
        nom, ok = QInputDialog.getText(self.fenetre, "Renommer la piste", "Nom", text=piste.nom)
        if ok and nom.strip():
            self.edition.composition.changer(self.morceau.changer_piste(piste.id, nom=nom.strip()))

    # Accords

    def menu_accord(self, t, saisir, ou):
        """Menu de l'accord écrit en t, s'il y en a un. `saisir` ouvre la saisie à cet endroit."""
        c, m = self.edition.composition, self.morceau
        pose = next((a for a in m.accords if a.debut == t), None)
        menu = QMenu(self.fenetre)
        menu.addAction("Modifier…" if pose else "Écrire un accord…", saisir)
        couleur = pose and pose.couleur(m.armure)
        if couleur:
            gammes = menu.addMenu("Gamme")
            auto = replace(pose, gamme="").couleur(m.armure).nom
            for cle, nom in (("", f"Habituelle ({auto})" if auto else "Habituelle"), *((g, g.capitalize()) for g in GAMMES)):
                a = gammes.addAction(nom, lambda g=cle: c.changer(self.morceau.poser_accords(t, t + 1, [replace(pose, gamme=g)])))
                a.setCheckable(True)
                a.setChecked(pose.gamme == cle)
        if pose:
            menu.addAction(f"Effacer {joli(pose.texte)}", lambda: c.changer(self.morceau.poser_accords(t, t + 1)))
        menu.addSeparator()
        grille = self.edition.grille()
        a = menu.addAction(f"Reprendre les accords de « {grille.titre} »" if grille else "Reprendre les accords de la grille",
                           lambda: c.changer(self.morceau.accords_de_grille(grille, t)))
        a.setEnabled(grille is not None)
        a = menu.addAction("Effacer tous les accords", lambda: c.changer(replace(self.morceau, accords=())))
        a.setEnabled(bool(m.accords))
        menu.exec(ou)


class SaisieAccord(QLineEdit):
    """Un champ posé là où l'accord s'écrit. Entrée valide, Tab passe à la mesure suivante."""

    AIDE = ("Un accord (C^7, D-7, Bb7…), plusieurs dans la mesure (D-7 G7), ou une suite (D-7 | G7 | C^7). "
            "Tab : mesure suivante. Vide : effacer.")

    def __init__(self, edition, parent, placer):
        """`placer(t)` montre l'endroit et renvoie son rectangle dans `parent`, ou None s'il n'existe pas."""
        super().__init__(parent)
        self.edition, self._placer, self._t = edition, placer, None
        self.setPlaceholderText("D-7 G7")
        self.hide()

    def ouvrir(self, t):
        """Ouvre la saisie à l'instant t du morceau."""
        r = self._placer(t)
        if r is None:
            self.fermer()
            return
        pose = next((a for a in self.edition.morceau.accords if a.debut == t), None)
        self._t, self._avant = t, pose.texte if pose else ""
        self._colorer(theme.ACTIF)
        self.setText(self._avant)
        self.setGeometry(r.toRect())
        self.show()
        self.raise_()
        self.setFocus()
        self.selectAll()
        self.edition.aide.emit(self.AIDE)

    def fermer(self):
        if self._t is not None:
            self._t = None
            self.hide()
            self.parentWidget().setFocus()

    def _colorer(self, couleur):
        self.setStyleSheet(f"font-size: 13px; font-weight: 600; padding: 0 4px; background: {theme.CREUX}; border: 1px solid {couleur};")

    def valider(self, continuer=False):
        t, texte = self._t, self.text().strip()
        if t is None:
            return
        suite = t // self.edition.morceau.mesure * self.edition.morceau.mesure + self.edition.morceau.mesure
        if texte != self._avant:
            try:
                suite = self.edition.ecrire_accords(t, texte)
            except ErreurGrille as e:
                self._colorer(theme.ALERTE)
                self.edition.aide.emit(f"{e}. {self.AIDE}")
                return
        if continuer:
            self.ouvrir(suite)
        else:
            self.fermer()

    def event(self, e):
        # Tab retourne le rack partout ailleurs.
        if e.type() == QEvent.Type.ShortcutOverride and e.key() == Qt.Key.Key_Tab:
            e.accept()
            return True
        if e.type() == QEvent.Type.KeyPress and e.key() == Qt.Key.Key_Tab:
            self.valider(True)
            return True
        return super().event(e)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.valider()
        elif e.key() == Qt.Key.Key_Escape:
            self.fermer()
        else:
            super().keyPressEvent(e)
            self._colorer(theme.ACTIF)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        if self._t is not None and e.reason() != Qt.FocusReason.PopupFocusReason:
            try:
                if self.text().strip() != self._avant:
                    self.edition.ecrire_accords(self._t, self.text().strip())
            except ErreurGrille as erreur:
                self.edition.aide.emit(str(erreur))
            self._t = None
            self.hide()
