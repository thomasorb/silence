"""Le panneau pour composer : les boucles et leur arrangement, ou la partition du morceau."""
from dataclasses import replace

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtWidgets import (
    QButtonGroup, QComboBox, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QScrollArea, QSpinBox, QSplitter,
    QStackedWidget, QVBoxLayout, QWidget,
)

from ..pilote.accompagnement import CANAL_BATTERIE
from ..pilote.composition import PAR_TEMPS, SWING_MAX, SWING_MIN
from ..dsp import JOUE, RELACHE
from ..rack import ErreurRack
from . import theme
from .actions import Actions
from .edition import VALEURS, Edition, icone
from .vue_arrangement import VueArrangement
from .vue_partition import VuePartition
from .vue_rouleau import VueRouleau

ARMURES = ("6 bémols · sol♭ / mi♭ m", "5 bémols · ré♭ / si♭ m", "4 bémols · la♭ / fa m", "3 bémols · mi♭ / do m", "2 bémols · si♭ / sol m",
           "1 bémol · fa / ré m", "Do majeur / la mineur", "1 dièse · sol / mi m", "2 dièses · ré / si m", "3 dièses · la / fa♯ m",
           "4 dièses · mi / do♯ m", "5 dièses · si / sol♯ m", "6 dièses · fa♯ / ré♯ m")


def bouton(texte, action=None, aide="", cochable=False):
    b = QPushButton(texte)
    b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    b.setToolTip(aide)
    b.setCheckable(cochable)
    if action:
        b.clicked.connect(action)
    return b


class Longueur(QDoubleSpinBox):
    """Un nombre de mesures : « 2 mesures », « 1,25 mesure »."""

    def textFromValue(self, v):
        return f"{v:.4g}".replace(".", ",")

    def valueFromText(self, texte):
        return float(texte.removesuffix(self.suffix()).replace(",", ".") or 1)

    def validate(self, texte, place):
        etat, _, _ = super().validate(texte.replace(",", "."), place)
        return etat, texte, place


def separateur():
    trait = QFrame()
    trait.setFixedSize(1, 22)
    trait.setStyleSheet(f"background: {theme.TRAIT};")
    return trait


def groupe_exclusif(parent, boutons, action):
    """Des boutons dont un seul est enfoncé. `action` reçoit son rang."""
    groupe = QButtonGroup(parent)
    for i, b in enumerate(boutons):
        groupe.addButton(b, i)
    boutons[0].setChecked(True)
    groupe.idClicked.connect(action)
    return groupe


def sons_de_batterie(rack, canal):
    """{note: nom} des sons joués sur ce canal, du premier au dernier son du sampleur."""
    candidats = [a for a in rack.appareils if a.canal in (canal, 0) and "note_1" in a._indices]
    if candidats:
        a = min(candidats, key=lambda a: a.canal == 0)
        lire, params = a.valeur, a.classe.params
    else:
        params = rack.catalogue.classe("sampleur").params
        lire = {p.cle: p.defaut for p in params}.get
    return {int(lire(p.cle)): p.groupe.split(" : ")[-1] for p in params if getattr(p, "serie", ("",))[0] == "note"}


class Composeur(QWidget):
    def __init__(self, composition, rack, parent=None):
        super().__init__(parent)
        self.setObjectName("fond")
        self.rack, self._sons = rack, (None, {})
        self.pas_a_pas = False  # à l'arrêt, le clavier MIDI écrit sur la portée
        self.edition = Edition(composition, self)
        self.edition.sons = self._sons_de
        self.edition.actions = Actions(self.edition, self)
        self.edition.ouvrir = self._ouvrir_boucle
        self.demander_mode = lambda mode: None
        self.montrer_couleur = lambda couleur: None  # pour le clavier à l'écran
        self._couleur = None
        self.rack_change = lambda: None
        self.erreur = lambda texte: None
        self._construire()
        self.edition.change.connect(self._montrer)
        self.edition.aide.connect(self.aide.setText)
        self._montrer()

    # Construction

    def _construire(self):
        self.arrangement = VueArrangement(self.edition)
        self.arrangement.piste_demandee.connect(self._menu_piste)
        self.rouleau = VueRouleau(self.edition)
        self.portee, self.zone_portee = self._partition(True)
        self.partition, zone_partition = self._partition(False)
        self.editeurs = QStackedWidget()
        self.editeurs.addWidget(self.rouleau)
        self.editeurs.addWidget(self.zone_portee)
        bas = QWidget()
        page = QVBoxLayout(bas)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(0)
        page.addWidget(self._barre_boucle())
        page.addWidget(self.editeurs, 1)
        self.partage = QSplitter(Qt.Orientation.Vertical)
        self.partage.addWidget(self.arrangement)
        self.partage.addWidget(bas)
        self.partage.setChildrenCollapsible(False)
        self.partage.setSizes([300, 420])
        feuille = QWidget()
        page = QVBoxLayout(feuille)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(0)
        page.addWidget(self._barre_partition())
        page.addWidget(zone_partition, 1)
        self.pages = QStackedWidget()
        self.pages.addWidget(self.partage)
        self.pages.addWidget(feuille)
        self.aide = QLabel()
        self.aide.setStyleSheet(f"color: {theme.DOUX}; padding: 3px 12px; background: {theme.PANNEAU};")
        self.aide.setMinimumWidth(10)
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(0)
        page.addWidget(self._barre_outils())
        page.addWidget(self.pages, 1)
        page.addWidget(self.aide)

    def _partition(self, boucle_seule):
        vue, zone = VuePartition(self.edition, boucle_seule), QScrollArea()
        zone.setWidget(vue)
        zone.setWidgetResizable(True)
        zone.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        zone.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        return vue, zone

    @staticmethod
    def _barre():
        barre = QWidget()
        barre.setObjectName("barre")
        ligne = QHBoxLayout(barre)
        ligne.setContentsMargins(12, 5, 12, 5)
        ligne.setSpacing(5)
        return barre, ligne

    def _barre_outils(self):
        barre, ligne = self._barre()
        ed = self.edition
        self.valeurs = {}
        for touche, tics, nom, signe in VALEURS:
            b = bouton("", lambda _, t=tics: ed.regler_valeur(base=t), f"{nom} : durée des notes, et grille. Touche {touche}", True)
            b.setIcon(icone(signe, 17))
            b.setIconSize(QSize(24, 24))
            b.setFixedSize(30, 30)
            self.valeurs[tics] = b
            ligne.addWidget(b)
        self.triolet = bouton("3", lambda c: ed.regler_valeur(triolet=c), "Triolet : trois notes dans le temps de deux. Touche T", True)
        self.pointee = bouton("•", lambda c: ed.regler_valeur(pointee=c), "Note pointée. Touche .", True)
        for b in (self.triolet, self.pointee):
            b.setFixedSize(30, 30)
            ligne.addWidget(b)
        ligne.addWidget(separateur())
        self.temps, self.armure, self.swing = QComboBox(), QComboBox(), QSpinBox()
        for t in range(2, 13):
            self.temps.addItem(f"{t}/4", t)
        self.temps.setToolTip("Temps par mesure")
        self.temps.activated.connect(lambda: self._regler(temps=self.temps.currentData()))
        for i, nom in enumerate(ARMURES):
            self.armure.addItem(nom, i - 6)
        self.armure.setToolTip("Armure de la partition")
        self.armure.activated.connect(lambda: self._regler(armure=self.armure.currentData()))
        for w in (self.temps, self.armure):
            w.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.swing.setRange(int(100 * SWING_MIN), int(100 * SWING_MAX))
        self.swing.setSpecialValueText("Croches droites")
        self.swing.setPrefix("Swing ")
        self.swing.setSuffix(" %")
        self.swing.setKeyboardTracking(False)
        self.swing.setToolTip("Retarde les croches en l'air à la lecture. 67 % : ternaire. Ce qui est écrit ne change pas.")
        self.swing.valueChanged.connect(lambda v: self._regler(swing=v / 100))
        self.swing.editingFinished.connect(self.swing.clearFocus)
        for w in (self.temps, self.armure, self.swing):
            ligne.addWidget(w)
        ligne.addStretch(1)
        self.harmonie = bouton("Gammes", ed.montrer_harmonie, "Met en valeur les notes de l'accord (en vert) et celles de sa gamme (en bleu). "
                               "Les accords s'écrivent au-dessus de la musique.", True)
        self.harmonie.setChecked(True)
        ligne.addWidget(self.harmonie)
        self.annuler = bouton("Annuler", ed.composition.annuler, "Ctrl+Z")
        self.refaire = bouton("Rétablir", ed.composition.refaire, "Ctrl+Maj+Z")
        ligne.addWidget(self.annuler)
        ligne.addWidget(self.refaire)
        return barre

    def _barre_boucle(self):
        barre, ligne = self._barre()
        self.nom_boucle = QLabel()
        self.nom_boucle.setMinimumWidth(130)
        self.longueur = Longueur()
        self.longueur.setRange(0.25, 256)
        self.longueur.setDecimals(2)
        self.longueur.setSingleStep(1)
        self.longueur.setKeyboardTracking(False)
        self.longueur.setToolTip("Longueur de la boucle. On peut aussi tirer le repère orange de la règle.")
        self.longueur.valueChanged.connect(self._changer_longueur)
        self.longueur.editingFinished.connect(self.longueur.clearFocus)
        self.seule = bouton("Écouter la boucle seule", self.edition.ecouter_seule,
                            "La lecture fait tourner cette boucle au lieu de tout le morceau.", True)
        self.vues = [bouton("Piano roll", cochable=True), bouton("Portée", cochable=True)]
        self._groupe_vues = groupe_exclusif(self, self.vues, self._changer_vue)
        ligne.addWidget(self.nom_boucle)
        ligne.addWidget(self.longueur)
        ligne.addWidget(self.seule)
        ligne.addStretch(1)
        self.pas = [self._bouton_pas_a_pas()]
        self.pas[0].hide()
        ligne.addWidget(self.pas[0])
        for b in self.vues:
            ligne.addWidget(b)
        return barre

    def _barre_partition(self):
        barre, ligne = self._barre()
        self.choix_piste = QComboBox()
        self.choix_piste.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.choix_piste.activated.connect(lambda: self.partition.montrer_piste(self.choix_piste.currentData()))
        ligne.addWidget(QLabel("Afficher"))
        ligne.addWidget(self.choix_piste)
        ligne.addWidget(bouton("Ajouter une piste", lambda: self._menu_piste(
            self.choix_piste.mapToGlobal(self.choix_piste.rect().bottomRight()))))
        ligne.addWidget(bouton("Faire une boucle", self.faire_boucle,
                               "Fait une boucle des mesures qui contiennent les notes choisies, ou de la mesure du repère. Ctrl+B"))
        ligne.addStretch(1)
        self.pas.append(self._bouton_pas_a_pas())
        ligne.addWidget(self.pas[1])
        return barre

    def _bouton_pas_a_pas(self):
        return bouton("Écrire au clavier MIDI", self.ecrire_pas_a_pas, "À l'arrêt, chaque note ou accord joué s'écrit au repère orange, "
                      "de la valeur choisie, puis le repère avance.", True)

    # Écrire et enregistrer depuis un clavier

    def ecrire_pas_a_pas(self, actif):
        self.pas_a_pas = actif
        for b in self.pas:
            b.setChecked(actif)
        for vue in (self.portee, self.partition):
            vue.montrer_curseur(actif)
        vue = self._vue_portee()
        if actif and vue:
            vue.setFocus()

    def _vue_portee(self):
        """La portée à l'écran, ou None si on voit le piano roll."""
        return self.partition if self.pages.currentIndex() else self.portee if self.editeurs.currentIndex() else None

    def entrer(self, genre, _, note, level):
        """Une note jouée au clavier pendant l'arrêt."""
        vue = self._vue_portee()
        if genre == JOUE and self.pas_a_pas and vue:
            vue.entrer(note, level)
        elif genre == RELACHE:  # la touche a pu être enfoncée avant qu'on change de vue
            self.portee.entrer(note, 0.0)
            self.partition.entrer(note, 0.0)

    def ou_enregistrer(self):
        """(passage à faire tourner ou None, départ ou None) selon ce qu'on a choisi à l'écran."""
        ed, m = self.edition, self.edition.morceau
        if ed.composition.seule or ed.composition.zone:
            return None, None
        clips = [m.clip(c) for c in ed.clips]
        if not clips:
            curseur = self.partition.curseur if self.pages.currentIndex() else None
            return None, curseur[1] // m.mesure * m.mesure if curseur else None
        debut, fin = min(c.debut for c in clips), max(c.fin for c in clips)
        if len(clips) == 1:  # une seule fois la boucle : on l'entend revenir, et tout ce qu'on joue y entre
            fin = min(fin, debut + m.boucle(clips[0].boucle).duree)
        return (debut, fin), debut

    # Affichage

    def _changer_vue(self, rang):
        self.editeurs.setCurrentIndex(rang)
        self.pas[0].setVisible(bool(rang))

    def montrer(self, mode):
        """« boucles » ou « partition ». On reste au même endroit de la musique."""
        partition, ed = mode == "partition", self.edition
        change = partition != bool(self.pages.currentIndex())
        self.pages.setCurrentIndex(int(partition))
        self.aide.clear()
        if not change or ed.piste is None:
            return
        if partition:
            t = ed.place
            self.partition.setFocus()
            # Une fois la page mise en place, pour que le défilement connaisse sa hauteur.
            QTimer.singleShot(0, lambda: ed.morceau.piste(ed.piste) and self.partition.viser(ed.piste, t))
        elif self.partition.curseur:
            piste, t = self.partition.curseur
            m = ed.morceau
            clip = m.clip_a(piste, t) or m.clip_a(piste, max(0, t - 1))  # le repère est souvent juste après la dernière note
            if clip and clip.id not in ed.clips:
                ed.choisir_boucle_a(piste, max(clip.debut, min(t, clip.fin - 1)))
            elif not clip:
                ed.choisir_piste(piste)
            ed.place = t
            QTimer.singleShot(0, lambda: self.arrangement.montrer_place(t))

    def _ouvrir_boucle(self):
        if self.pages.currentIndex():
            self.demander_mode("boucles")
        self._editeur().setFocus()

    def faire_boucle(self):
        ed, c = self.edition, self.edition.composition
        if self.pages.currentIndex():
            self.edition.actions.faire_boucle(*self.partition.passage())
        elif ed.clips:
            clips = [ed.morceau.clip(x) for x in ed.clips]
            ed.actions.faire_boucle(min(x.debut for x in clips), max(x.fin for x in clips))
        else:
            ed.actions.faire_boucle(*(c.zone or (ed.place, ed.place + 1)))

    def _editeur(self):
        return self.portee if self.editeurs.currentIndex() else self.rouleau

    def _montrer(self):
        ed, m = self.edition, self.edition.morceau
        for tics, b in self.valeurs.items():
            b.setChecked(tics == ed.valeur.base)
        self.triolet.setChecked(ed.valeur.triolet)
        self.pointee.setChecked(ed.valeur.pointee)
        self.annuler.setEnabled(ed.composition.peut_annuler)
        self.refaire.setEnabled(ed.composition.peut_refaire)
        self.temps.setCurrentIndex(self.temps.findData(m.temps))
        self.armure.setCurrentIndex(self.armure.findData(m.armure))
        b = m.boucle(ed.boucle)
        for w in (self.longueur, self.seule):
            w.setEnabled(b is not None)
        self.seule.setChecked(ed.ecoute_seule)
        for w, v in ((self.swing, round(100 * m.swing)), (self.longueur, b.duree / m.mesure if b else 1)):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        self.longueur.setSuffix(" mesures" if b and b.duree > m.mesure else " mesure")
        if b:
            fois = sum(c.boucle == b.id for c in m.clips)
            couleur = theme.CABLES[b.couleur % len(theme.CABLES)]
            self.nom_boucle.setText(f"<span style='color:{couleur}'>■</span> <b>{b.nom}</b>" + (f" · {fois} copies liées" if fois > 1 else ""))
        else:
            self.nom_boucle.setText("Aucune boucle choisie")
        pistes = [("Toutes les pistes", None), *((p.nom, p.id) for p in m.pistes)]
        if pistes != [(self.choix_piste.itemText(i), self.choix_piste.itemData(i)) for i in range(self.choix_piste.count())]:
            self.choix_piste.clear()
            for nom, ident in pistes:
                self.choix_piste.addItem(nom, ident)
            montree = self.partition.piste_montree
            self.choix_piste.setCurrentIndex(max(0, next((i for i, (_, p) in enumerate(pistes) if p == montree), 0)))

    def placer_tete(self, position):
        """Suit la lecture dans les vues à l'écran. `position` vaut None à l'arrêt."""
        tic = position.tic if position and position.tour else None
        m, ed = self.edition.morceau, self.edition
        if ed.composition.seule:
            local, tic = tic, None
        else:
            local = None
            if tic is not None:
                ed.suivre_passage(int(tic))
            if tic is not None and ed.boucle and (clip := m.clip_a(ed.piste_boucle, tic)) and clip.boucle == ed.boucle:
                local = m.local(clip, tic)
        if self.pages.currentIndex():
            self.partition.placer_tete(tic)
        else:
            self.arrangement.placer_tete(tic)
            self._editeur().placer_tete(local)
        self._suivre_harmonie(tic, local)

    def _suivre_harmonie(self, tic, local):
        """Montre sur le clavier l'accord qui s'entend ou, à l'arrêt, celui de l'endroit où l'on écrit."""
        ed, t = self.edition, tic
        if t is None and ed.boucle and not self.pages.currentIndex():
            vue = self._editeur()
            if local is None:
                local = vue.curseur if vue is self.rouleau else vue.curseur[1] if vue.curseur else 0
            t = ed.origine + local
        couleur = None if ed.est_batterie(ed.piste) else ed.couleur_a(ed.morceau, ed.place if t is None else t)
        if couleur != self._couleur:
            self._couleur = couleur
            self.montrer_couleur(couleur)

    # Réglages

    def _regler(self, **champs):
        self.edition.composition.changer(replace(self.edition.morceau, **champs))

    def _changer_longueur(self, v):
        m, b = self.edition.morceau, self.edition.boucle
        if m.boucle(b):
            self.edition.composition.changer(m.regler_duree(b, max(PAR_TEMPS, round(v * m.temps) * PAR_TEMPS)))

    def _sons_de(self, piste):
        """Noms des sons de la piste, relus seulement si le rack a changé."""
        p = self.edition.morceau.piste(piste)
        if p is None:
            return {}
        cle = (p.canal, *((a.id, a.canal, a.cibles.tobytes()) for a in self.rack.appareils if "note_1" in a._indices))
        if cle != self._sons[0]:
            self._sons = (cle, sons_de_batterie(self.rack, p.canal))
        return self._sons[1]

    # Pistes

    def _menu_piste(self, ou):
        menu = QMenu(self)
        jouables = [a for a in self.rack.appareils if a.classe.recoit_notes and a.canal]
        for a in jouables:
            menu.addAction(f"{a.nom} · canal {a.canal}", lambda a=a: self.ajouter_piste(a.nom, a.canal, batterie="note_1" in a._indices))
        menu.addSeparator()
        menu.addAction("Nouveau synthé dans le rack", lambda: self.ajouter_instrument("synthe"))
        menu.addAction("Nouveau sampleur de batterie dans le rack", lambda: self.ajouter_instrument("sampleur"))
        menu.exec(ou)

    def ajouter_piste(self, nom, canal, batterie=False):
        m = self.edition.morceau
        pris, i, libre = {p.nom for p in m.pistes}, 1, nom
        while libre in pris:
            i += 1
            libre = f"{nom} {i}"
        m, ident = m.ajouter_piste(libre, canal, "batterie" if batterie else None)
        self.edition.composition.changer(m)
        self.edition.choisir_piste(ident)

    def ajouter_instrument(self, type_):
        """Ajoute un instrument branché au mélangeur, et la piste qui le joue."""
        r = self.rack
        pris = {a.canal for a in r.appareils} | {p.canal for p in self.edition.morceau.pistes}
        canal = next((c for c in range(1, 17) if c not in pris and c != CANAL_BATTERIE), None)
        if canal is None:
            self.erreur("Les seize canaux MIDI sont déjà pris.")
            return
        try:
            dernier = max((i for i, a in enumerate(r.appareils) if a.classe.recoit_notes), default=-1)
            a = r.ajouter(type_, position=dernier + 1)
            a.canal = canal
            r.publier()
            self._brancher(a)
        except ErreurRack as e:
            self.erreur(str(e))
            return
        self.rack_change()
        self.ajouter_piste(a.nom, canal, "note_1" in a._indices)

    def _brancher(self, a):
        """Relie l'instrument à la première piste libre du mélangeur, sinon à la sortie."""
        r, sorties = self.rack, [s.cle for s in a.classe.sorties]
        pris = {(c.dest, c.entree) for c in r.cables}
        for m in r.appareils:
            cles = {e.cle for e in m.classe.entrees}
            for i in range(1, 100):
                paire = (f"entree_gauche_{i}", f"entree_droite_{i}")
                if not cles.issuperset(paire):
                    break
                if not any((m.id, e) in pris for e in paire):
                    r.relier(a.id, sorties[0], m.id, paire[0])
                    r.relier(a.id, sorties[-1], m.id, paire[1])
                    return
        for s in (x for x in r.appareils if x.classe.materiel == "sortie"):
            r.relier(a.id, sorties[0], s.id, s.classe.entrees[0].cle)
            r.relier(a.id, sorties[-1], s.id, s.classe.entrees[-1].cle)
            return
