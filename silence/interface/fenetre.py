"""La fenêtre principale : transport, grille ou composition, rack et clavier."""
import json
import time
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QActionGroup, QKeySequence, QPainter, QShortcut
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QMainWindow, QMenu, QMessageBox,
    QScrollArea, QSlider, QSpinBox, QSplitter, QStackedWidget, QToolButton, QVBoxLayout, QWidget,
)

from .. import exemples
from ..audio import alsa, config as cfg
from ..audio.midi import Midi
from ..audio.noyau import SOURCE_CLAVIER
from ..catalogue import Catalogue
from ..dsp import JOUE
from ..pilote import bibliotheque
from ..pilote.accompagnement import PARTIES, STYLES
from ..pilote.composition import morceau_de_depart
from ..pilote.enregistreur import Ecoute, Enregistreur
from ..pilote.grille import ErreurGrille, lire_ireal
from ..pilote.pilote import TEMPO_MAX, TEMPO_MIN, Pilote
from ..projet import rack_de_depart
from ..rack import ErreurRack, Rack
from . import theme
from .clavier import Clavier
from .composeur import Composeur, bouton, groupe_exclusif, separateur
from .config_audio import FenetreAudio, Preparation
from .vue_grille import DialogueGrille, VueGrille
from .vue_rack import VueRack, menu_ajouter

FILTRE = "Projets Silence (*.silence)"
CALAGES = {"Croches": 48, "Triolets de croches": 32, "Doubles croches": 24, "Triolets de doubles": 16, "Garder exactement ce que je joue": 0}
MODES = {"grille": "Grille", "boucles": "Boucles", "partition": "Partition"}


class Niveau(QWidget):
    """Deux barres : le niveau de sortie, gauche et droite."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(110, 16)
        self.setToolTip("Niveau de sortie")
        self._cretes = (0.0, 0.0)

    def montrer(self, cretes):
        if cretes != self._cretes:
            self._cretes = cretes
            self.update()

    def paintEvent(self, _):
        q = QPainter(self)
        for i, c in enumerate(self._cretes):
            y = 1 + 8 * i
            q.fillRect(0, y, self.width(), 6, theme.couleur(theme.CREUX))
            largeur = int(self.width() * min(1.0, c) ** 0.5)
            q.fillRect(0, y, largeur, 6, theme.couleur(theme.ALERTE if c > 0.95 else "#4fb8a4"))


class Fenetre(QMainWindow):
    def __init__(self, dossier_instruments=None, chemin_grilles=None, chemin_audio=None):
        super().__init__()
        self.setAcceptDrops(True)
        self._chemin_audio = chemin_audio
        self.config = cfg.charger(chemin_audio)
        self.catalogue = Catalogue(dossier_instruments)
        self.rack = Rack(self.catalogue)
        self.moteur = self.rack.moteur
        self.pilote = Pilote(self.moteur)
        self.midi = Midi(self.moteur)
        self.enregistreur, self.ecoute = Enregistreur(self.pilote), Ecoute(self.moteur)
        self._boucle_prise = None  # dernière boucle où la prise a écrit
        self._canaux_tenus = {}  # note du clavier à l'écran -> canal où elle sonne
        self.bibliotheque = bibliotheque.Bibliotheque(chemin_grilles)
        self.chemin, self._titre = None, "Sans titre"
        self._editeurs = {}
        self._preparation = None
        self._pret = self._modifie = False
        self.mode = "grille"
        self._rack_visible = {"grille": True, "composer": False}
        self._tempo_grille, self._canal_grille = self.pilote.tempo, 0
        rack_de_depart(self.rack)
        self._construire()
        self._remplir_liste()
        self._choisir_grille(self.bibliotheque.fiches[0] if self.bibliotheque.fiches else None)
        self._marquer(False)
        self._horloge = QTimer(self)
        self._horloge.timeout.connect(self._rafraichir)
        self._horloge.start(40)
        self._horloge_midi = QTimer(self)
        self._horloge_midi.timeout.connect(self.midi.surveiller)
        self._horloge_midi.start(3000)
        self._dire("Préparation du moteur audio…")

    def preparer_son(self):
        """Compile le moteur hors de l'interface, puis démarre le son."""
        self._preparation = Preparation(self)
        self._preparation.finished.connect(self._moteur_pret)
        self._preparation.start()

    # Construction

    def _construire(self):
        self.vue = VueRack(self.rack)
        self.vue.modifie.connect(lambda: self._marquer(True))
        self.vue.erreur.connect(self._alerter)
        self.vue.edition.connect(self._editer)
        zone = QScrollArea()
        zone.setWidget(self.vue)
        zone.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        zone.setMinimumWidth(self.vue.width() + 14)
        zone.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.zone_rack = zone
        self.composeur = Composeur(self.pilote.composition, self.rack)
        self.composeur.edition.jouer = self._faire_entendre
        self.composeur.edition.aller = self._aller
        self.composeur.edition.change.connect(self._suivre_piste)
        self.composeur.edition.grille = lambda: self.pilote.grille
        self.composeur.demander_mode = self.changer_mode
        self.composeur.edition.contenu.connect(lambda: self._marquer(True))
        self.composeur.rack_change = self._rack_change
        self.composeur.erreur = self._alerter
        self.panneaux = QStackedWidget()
        self.panneaux.addWidget(self._panneau_grille())
        self.panneaux.addWidget(self.composeur)
        partage = QSplitter()
        partage.addWidget(self.panneaux)
        partage.addWidget(zone)
        partage.setStretchFactor(0, 1)
        partage.setStretchFactor(1, 0)
        partage.setChildrenCollapsible(False)
        self.panneaux.setMinimumWidth(330)
        centre = QWidget()
        page = QVBoxLayout(centre)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(0)
        page.addWidget(self._barre_transport())
        page.addWidget(partage, 1)
        page.addWidget(self._barre_basse())
        self.setCentralWidget(centre)
        self.resize(1300, 860)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFocus()
        self._menus()
        for touche, action in ((Qt.Key.Key_Tab, self.retourner), (Qt.Key.Key_Space, self.basculer_lecture)):
            QShortcut(QKeySequence(touche), self, action)

    def _menus(self):
        fichier = self.menuBar().addMenu("Fichier")
        for nom, touche, action in (
                ("Nouveau", "Ctrl+N", self._nouveau), ("Ouvrir…", "Ctrl+O", self._ouvrir), ("Enregistrer", "Ctrl+S", self._enregistrer),
                ("Enregistrer sous…", "Ctrl+Shift+S", self._enregistrer_sous), (None, None, None), ("Quitter", "Ctrl+Q", self.close)):
            if nom:
                fichier.addAction(nom, touche, action)
            else:
                fichier.addSeparator()
            if nom == "Ouvrir…":
                self.menu_exemples = fichier.addMenu("Exemples")
                for cle, titre in exemples.TITRES.items():
                    self.menu_exemples.addAction(titre, lambda c=cle: self._ouvrir_exemple(c))
        edition = self.menuBar().addMenu("Édition")
        edition.addAction("Annuler", "Ctrl+Z", self._annuler)
        edition.addAction("Rétablir", "Ctrl+Shift+Z", self._refaire)
        edition.addSeparator()
        edition.addAction("Enregistrer ce que je joue", "Ctrl+E", self.basculer_prise)
        edition.addAction("Faire une boucle de ce passage", "Ctrl+B", self._faire_boucle)
        affichage = self.menuBar().addMenu("Affichage")
        for i, (mode, nom) in enumerate(MODES.items(), 1):
            affichage.addAction(nom, f"Ctrl+{i}", lambda m=mode: self.changer_mode(m))
        affichage.addSeparator()
        affichage.addAction("Montrer ou cacher le rack", "Ctrl+R", lambda: self.montrer_rack(self.zone_rack.isHidden()))
        rack = self.menuBar().addMenu("Rack")
        rack.addAction("Retourner (Tab)", self.retourner)
        self._menu_ajout = rack.addMenu("Ajouter")
        self._menu_ajout.aboutToShow.connect(lambda: self._remplir_ajout(self._menu_ajout))
        rack.addAction("Nouvel instrument…", "Ctrl+I", lambda: self._editer(None))
        rack.addSeparator()
        rack.addAction("Remettre le trio de départ", self._trio)
        grilles = self.menuBar().addMenu("Grilles")
        grilles.addAction("Importer un fichier iReal Pro…", self._importer_fichier)
        grilles.addAction("Coller un lien iReal Pro…", self._importer_lien)
        grilles.addAction("Écrire une grille…", self._ecrire_grille)
        audio = self.menuBar().addMenu("Audio")
        audio.addAction("Réglages audio et MIDI…", self.regler_audio)

    def _barre_transport(self):
        barre = QWidget()
        barre.setObjectName("barre")
        ligne = QHBoxLayout(barre)
        ligne.setContentsMargins(12, 8, 12, 8)
        self.modes = [bouton(nom, aide=f"Ctrl+{i}", cochable=True) for i, nom in enumerate(MODES.values(), 1)]
        self._groupe_modes = groupe_exclusif(self, self.modes, lambda i: self.changer_mode(list(MODES)[i]))
        self.lecture = bouton("▶  Lecture", self.basculer_lecture, "Barre d'espace")
        self.lecture.setMinimumWidth(104)
        self.prise = bouton("●  Enregistrer", self.basculer_prise,
                            "Écrit ce que tu joues au clavier MIDI, ou au clavier à l'écran. Ctrl+E", True)
        self.prise.setStyleSheet(f"QPushButton:checked {{ background: {theme.ALERTE}; border-color: {theme.ALERTE}; }}")
        self.reglages_prise = QToolButton()
        self.reglages_prise.setText("▾")
        self.reglages_prise.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.reglages_prise.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.reglages_prise.setToolTip("Calage des notes enregistrées, et métronome")
        menu = QMenu(self.reglages_prise)
        menu.addAction("Poser les notes sur la grille des").setEnabled(False)
        groupe = QActionGroup(menu)
        for nom, pas in CALAGES.items():
            if not pas:
                menu.addSeparator()
            a = menu.addAction(nom, lambda p=pas: setattr(self.enregistreur, "calage", p))
            a.setCheckable(True)
            a.setChecked(pas == self.enregistreur.calage)
            groupe.addAction(a)
        menu.addSeparator()
        self.metronome = menu.addAction("Métronome pendant l'enregistrement")
        self.metronome.setCheckable(True)
        self.metronome.setChecked(True)
        self.metronome.toggled.connect(lambda coche: setattr(self.pilote.composition, "metronome", coche))
        self.reglages_prise.setMenu(menu)
        self.tempo = QSpinBox()
        self.tempo.setRange(TEMPO_MIN, TEMPO_MAX)
        self.tempo.setSuffix(" bpm")
        self.tempo.setKeyboardTracking(False)
        self.tempo.valueChanged.connect(self._changer_tempo)
        self.tempo.editingFinished.connect(self.setFocus)
        self.style_ = QComboBox()
        self.style_.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        for cle, s in STYLES.items():
            self.style_.addItem(s.nom, cle)
        self.style_.setToolTip("En cours de lecture, le nouveau style prend effet au tour suivant.")
        self.style_.activated.connect(self._changer_style)
        self.tours = QSpinBox()
        self.tours.setRange(0, 99)
        self.tours.setValue(0)
        self.tours.setSpecialValueText("en boucle")
        self.tours.setSuffix(" tours")
        self.tours.setToolTip("Nombre de fois que la grille ou le morceau est joué")
        self.tours.valueChanged.connect(self._changer_tours)
        self.tours.editingFinished.connect(self.setFocus)
        self.decompte = QCheckBox("Décompte")
        self.decompte.setChecked(True)
        self.decompte.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.decompte.toggled.connect(self._changer_decompte)
        self.ou = QLabel()
        self.ou.setMinimumWidth(150)
        self.ou.setStyleSheet(f"color: {theme.DOUX};")
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.volume.setRange(0, 100)
        self.volume.setFixedWidth(120)
        self.volume.setToolTip("Volume général")
        self.volume.valueChanged.connect(self._changer_volume)
        self.volume.setValue(80)
        self.niveau = Niveau()
        self.son = bouton("Son", self._basculer_son, "Allume ou éteint la carte son. Éteinte, elle est libre pour les autres programmes.", True)
        for w in self.modes:
            ligne.addWidget(w)
        ligne.addWidget(separateur())
        for w in (self.lecture, self.prise, self.reglages_prise, self.tempo, self.style_, self.tours, self.decompte, self.ou):
            ligne.addWidget(w)
        ligne.addStretch(1)
        self.bouton_rack = bouton("Rack", self.montrer_rack, "Montre ou cache le rack. Ctrl+R", True)
        self.bouton_rack.setChecked(True)
        for w in (QLabel("Volume"), self.volume, self.niveau, self.bouton_rack, self.son):
            ligne.addWidget(w)
        return barre

    def _panneau_grille(self):
        self.titre = QLabel()
        self.titre.setStyleSheet("font-size: 17px; font-weight: 600;")
        self.titre.setWordWrap(True)
        self.sous_titre = QLabel()
        self.sous_titre.setStyleSheet(f"color: {theme.DOUX};")
        self.sous_titre.setWordWrap(True)
        self.vue_grille = VueGrille()
        zone = QScrollArea()
        zone.setWidget(self.vue_grille)
        zone.setWidgetResizable(True)
        zone.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        parties = QHBoxLayout()
        self.parties = {}
        for nom, canal in PARTIES.items():
            b = bouton(nom, lambda coche, c=canal: self._couper(c, coche), f"Partie jouée par le pilote sur le canal {canal}", True)
            b.setChecked(True)
            self.parties[canal] = b
            parties.addWidget(b)
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText("Chercher une grille")
        self.recherche.setClearButtonEnabled(True)
        self.recherche.textChanged.connect(self._filtrer)
        self.liste = QListWidget()
        self.liste.setMaximumHeight(210)
        self.liste.currentRowChanged.connect(self._grille_choisie)
        self.liste.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.liste.customContextMenuRequested.connect(self._menu_grille)
        importer = QToolButton()
        importer.setText("Ajouter ▾")
        importer.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        importer.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(importer)
        menu.addAction("Importer un fichier iReal Pro…", self._importer_fichier)
        menu.addAction("Coller un lien iReal Pro…", self._importer_lien)
        menu.addAction("Écrire une grille…", self._ecrire_grille)
        importer.setMenu(menu)
        haut = QHBoxLayout()
        haut.addWidget(self.recherche, 1)
        haut.addWidget(importer)
        panneau = QWidget()
        panneau.setObjectName("fond")
        panneau.setMinimumWidth(330)
        page = QVBoxLayout(panneau)
        page.setContentsMargins(12, 12, 4, 8)
        page.addWidget(self.titre)
        page.addWidget(self.sous_titre)
        page.addWidget(zone, 1)
        page.addLayout(parties)
        page.addLayout(haut)
        page.addWidget(self.liste)
        return panneau

    def _barre_basse(self):
        barre = QWidget()
        barre.setObjectName("barre")
        ligne = QHBoxLayout(barre)
        ligne.setContentsMargins(12, 6, 12, 6)
        self.canal = QComboBox()
        self.canal.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.canal.setMaximumWidth(210)
        self.canal.setToolTip("Canal joué par le clavier à l'écran")
        self.canal.addItems([f"Canal {i}" for i in range(1, 17)])
        clavier = self.clavier = Clavier()
        self.composeur.montrer_couleur = clavier.montrer_couleur
        clavier.joue.connect(lambda n, level: self._jouer(1, n, level))
        clavier.relache.connect(lambda n: self._jouer(0, n, 0.0))
        self.ajouter = QToolButton()
        self.ajouter.setText("Ajouter ▾")
        self.ajouter.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.ajouter.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.ajouter)
        menu.aboutToShow.connect(lambda: self._remplir_ajout(menu))
        self.ajouter.setMenu(menu)
        self.dos = bouton("Voir le dos", self.retourner, "Touche Tab")
        self.etat = QLabel()
        self.etat.setStyleSheet(f"color: {theme.DOUX};")
        self.etat.setWordWrap(True)
        self.etat.setMinimumWidth(270)
        self.etat.setMaximumWidth(330)
        for w in (self.canal, clavier):
            ligne.addWidget(w)
        ligne.addWidget(self.etat, 1)
        ligne.addWidget(self.ajouter)
        ligne.addWidget(self.dos)
        return barre

    # Messages

    def _dire(self, texte, alerte=False):
        self.etat.setText(texte)
        self.etat.setToolTip(texte)
        self.etat.setStyleSheet(f"color: {theme.ALERTE if alerte else theme.DOUX};")
        self._message = bool(texte)

    def _alerter(self, texte):
        self._dire(texte, True)

    def _marquer(self, modifie):
        self._modifie = modifie
        nom = Path(self.chemin).stem if self.chemin else self._titre
        self.setWindowTitle(f"{nom}{' *' if modifie else ''} — Silence")

    # Son

    def _moteur_pret(self):
        self._pret = True
        try:
            self.midi.demarrer()
        except alsa.ErreurAudio as e:
            self._alerter(str(e))
        self._regler_midi()
        if not self.config.sortie:
            sorties = alsa.lister_sorties()
            partagee = next((s for s in sorties if s.partagee), None)
            if not partagee:
                self._alerter("Choisis une sortie dans Audio, Réglages audio et MIDI.")
                return
            self.config.sortie = partagee.nom
        self.allumer()

    def _regler_midi(self):
        c = self.config
        self.midi.regler(c.midi_entree, c.midi_sortie, c.midi_canal)
        self._suivre_piste()

    def _suivre_piste(self):
        """Quand on compose, les claviers jouent la piste choisie."""
        piste = self.composeur.edition.morceau.piste(self.composeur.edition.piste) if self.mode != "grille" else None
        self.midi.imposer_canal(piste.canal if piste else self.config.midi_canal)
        if piste:
            self.canal.setCurrentIndex(piste.canal - 1)

    def allumer(self):
        self._dire("")
        try:
            self.rack.demarrer(self.config)
        except alsa.ErreurAudio as e:
            self._alerter(str(e))
        self.son.setChecked(self.moteur.actif)

    def eteindre(self):
        self._arreter()
        try:
            self.moteur.arreter()
        except alsa.ErreurAudio as e:
            self._alerter(str(e))
        self.son.setChecked(False)
        self.niveau.montrer((0.0, 0.0))

    def _basculer_son(self):
        if not self._pret:
            self.son.setChecked(False)
        elif self.moteur.flux is not None:
            self.eteindre()
            self._dire("Son éteint.")
        else:
            self.allumer()

    def regler_audio(self):
        if not self._pret:
            return
        actif = self.moteur.flux is not None
        self.eteindre()
        FenetreAudio(self._chemin_audio, self.midi, self).exec()
        ancienne, self.config = self.config, cfg.charger(self._chemin_audio)
        self._regler_midi()
        if (actif or ancienne != self.config) and self.config.sortie:
            self.allumer()

    def _jouer(self, genre, note, level):
        """Le clavier à l'écran. Une note se relâche sur le canal où elle a été jouée."""
        canal = self.canal.currentIndex() + 1
        if genre:
            self._canaux_tenus[note] = canal
        else:
            canal = self._canaux_tenus.pop(note, canal)
        self.moteur.envoyer(SOURCE_CLAVIER, genre, canal, note, level, time.monotonic_ns())

    def _faire_entendre(self, genre, canal, note, level):
        """Une note qu'on vient d'écrire. Son éteint, elle resterait en attente jusqu'au rallumage."""
        if self.moteur.actif:
            self.moteur.envoyer(SOURCE_CLAVIER, genre, canal, note, level)

    def _changer_volume(self, v):
        self.moteur.regler_volume((v / 80) ** 2)

    def _rafraichir(self):
        if self.moteur.flux is not None and not self.moteur.actif:
            erreur = self.moteur.erreur or "La lecture s'est arrêtée."
            self.eteindre()
            self._alerter(f"{erreur} Clique sur Son pour relancer.")
        actif = self.moteur.actif
        if actif:
            self.niveau.montrer(self.moteur.cretes)
            if not self._message:
                m = self.moteur.mesures()
                midi = " · MIDI branché" if self.midi.est_branche("entree") or self.midi.est_branche("sortie") else ""
                self.etat.setText(f"Charge {100 * m.charge:.0f} % (pointe {100 * m.charge_max:.0f} %) · {m.coupures} coupure"
                                  f"{'s' if m.coupures > 1 else ''} · {self.moteur.flux.latence_ms:.1f} ms{midi}")
        self._ecouter_claviers()
        if self.enregistreur.actif and not self.pilote.en_lecture:
            self._finir_prise()
        p = self.pilote.position()
        if self.pilote.compose:
            self.composeur.placer_tete(p)
        else:
            self.vue_grille.suivre(p)
        if p:
            self.ou.setText("Décompte" if p.tour == 0 else f"Tour {p.tour}, mesure {p.mesure + 1}, temps {p.temps + 1}")
        else:
            self.ou.setText("")
        texte = "■  Arrêt" if self.pilote.en_lecture else "▶  Lecture"
        if self.lecture.text() != texte:
            self.lecture.setText(texte)

    # Modes

    def changer_mode(self, mode):
        """Passe de la grille aux boucles ou à la partition."""
        compose, composait = mode != "grille", self.mode != "grille"
        self.mode = mode
        for b, m in zip(self.modes, MODES):
            b.setChecked(m == mode)
        if compose != composait:
            self._arreter()
            if compose:
                self._tempo_grille = self.pilote.tempo
            self.pilote.compose = compose
            self.pilote.tempo = self.pilote.composition.tempo if compose else self._tempo_grille
            self.composeur.placer_tete(None)
            self._montrer_pilote()
            if compose:
                self._canal_grille = self.canal.currentIndex()
            else:
                self.canal.setCurrentIndex(self._canal_grille)
            self.canal.setEnabled(not compose)
            self.clavier.montrer_couleur(None)
            self.composeur._couleur = None
            self.canal.setToolTip("Canal de la piste choisie" if compose else "Canal joué par le clavier à l'écran")
            self._suivre_piste()
        self.panneaux.setCurrentIndex(int(compose))
        # Pour composer il faut de la place : c'est alors le rack qui défile, au lieu de tout serrer.
        self.panneaux.setMinimumWidth(790 if compose else 330)
        self.zone_rack.setMinimumWidth(400 if compose else self.vue.width() + 14)
        if compose:
            self.composeur.montrer(mode)
        self.style_.setVisible(not compose)
        for w in (self.prise, self.reglages_prise):
            w.setVisible(compose)
        self.montrer_rack(self._rack_visible["composer" if compose else "grille"])

    def montrer_rack(self, visible):
        self._rack_visible["composer" if self.mode != "grille" else "grille"] = visible
        self.zone_rack.setVisible(visible)
        self.bouton_rack.setChecked(visible)
        self.dos.setVisible(visible)
        self.ajouter.setVisible(visible)

    def _annuler(self):
        if self.mode != "grille":
            self.pilote.composition.annuler()

    def _refaire(self):
        if self.mode != "grille":
            self.pilote.composition.refaire()

    def _faire_boucle(self):
        if self.mode != "grille":
            self.composeur.faire_boucle()

    def _rack_change(self):
        self.vue.reconstruire()
        self._marquer(True)

    # Transport

    def basculer_lecture(self):
        if self.pilote.en_lecture:
            self._arreter()
        elif self._allumer_si_besoin():
            self._dire("")
            self.pilote.lire()

    def _allumer_si_besoin(self):
        if self._pret and not self.moteur.actif:
            self.allumer()
        return self._pret and self.moteur.actif

    def _arreter(self):
        self._finir_prise()
        self.pilote.arreter()

    def _aller(self, tic):
        if self.enregistreur.actif:
            self._ecouter_claviers()
            self.enregistreur.couper()
        self.pilote.aller(tic)

    # Enregistrement

    def basculer_prise(self):
        """Commence ou termine l'enregistrement de ce qu'on joue. La lecture continue quand il se termine."""
        if self.enregistreur.actif:
            self._finir_prise()
        elif self.mode != "grille":
            self._commencer_prise()
        self.prise.setChecked(self.enregistreur.actif)

    def _commencer_prise(self):
        ed = self.composeur.edition
        if ed.piste is None:
            self._alerter("Ajoute d'abord une piste, pour y enregistrer.")
            return
        if not self._allumer_si_besoin():
            return
        zone, depart = self.composeur.ou_enregistrer()
        self._ecouter_claviers()  # ce qui a été joué avant ne compte pas
        self._boucle_prise = None
        self.enregistreur.commencer(zone)
        p = self.pilote.position()
        if not self.pilote.en_lecture:
            self.pilote.lire(depuis=depart)
        elif zone and p and p.tour and not zone[0] <= p.tic < zone[1]:
            self.pilote.aller(zone[0])
        nom = ed.morceau.piste(ed.piste).nom
        self._dire(f"Enregistrement sur la piste {nom}." if self.midi.est_branche("entree") else
                   f"Enregistrement sur la piste {nom}, depuis le clavier à l'écran. Un clavier MIDI se choisit dans Audio, Réglages.")

    def _finir_prise(self):
        if self.enregistreur.actif:
            self._ecouter_claviers()
            self.enregistreur.finir()
            self._montrer_prise()
            n = self.enregistreur.nombre
            self._dire(f"{n} note{'s' if n > 1 else ''} enregistrée{'s' if n > 1 else ''}. Ctrl+Z retire la prise." if n else
                       "Aucune note enregistrée.")
        self.prise.setChecked(False)

    def _ecouter_claviers(self):
        """Prend les notes jouées depuis la dernière fois : pour la prise en cours, ou pour l'écriture pas à pas."""
        ed = self.composeur.edition
        for evenement in self.ecoute.nouvelles():
            if self.enregistreur.actif:
                self.enregistreur.recevoir(evenement, ed.piste)
            if evenement[1] != JOUE or self.pilote.compose and not self.pilote.en_lecture:
                self.composeur.entrer(*evenement[1:])
        self.enregistreur.ecrire()
        self._montrer_prise()

    def _montrer_prise(self):
        """Ouvre la boucle où la prise vient de commencer à écrire."""
        boucle, ed = self.enregistreur.boucle, self.composeur.edition
        if boucle != self._boucle_prise:
            self._boucle_prise = boucle
            clip = next((c.id for c in ed.morceau.clips if c.boucle == boucle), None)
            if clip and boucle != ed.boucle:
                ed.choisir_clips([clip])

    def _changer_tempo(self, v):
        self.pilote.regler_tempo(v)
        if self.pilote.compose:
            self.pilote.composition.tempo = self.pilote.tempo
        self._marquer(True)

    def _changer_style(self, _):
        self.pilote.regler_style(self.style_.currentData())
        self._marquer(True)

    def _changer_tours(self, v):
        self.pilote.tours = v
        self._marquer(True)

    def _changer_decompte(self, coche):
        self.pilote.decompte = coche

    def _couper(self, canal, joue):
        self.pilote.niveaux[canal] = 1.0 if joue else 0.0
        self._marquer(True)

    # Grilles

    def _remplir_liste(self, choisie=None):
        self.liste.blockSignals(True)
        self.liste.clear()
        for i, f in enumerate(self.bibliotheque.fiches):
            self.liste.addItem(f["titre"])
            if f["titre"] == choisie:
                self.liste.setCurrentRow(i)
        self.liste.blockSignals(False)
        self._filtrer(self.recherche.text())

    def _filtrer(self, texte):
        for i in range(self.liste.count()):
            self.liste.item(i).setHidden(texte.casefold() not in self.liste.item(i).text().casefold())

    def _grille_choisie(self, rang):
        if 0 <= rang < len(self.bibliotheque.fiches):
            self._choisir_grille(self.bibliotheque.fiches[rang])

    def _choisir_grille(self, fiche):
        if fiche is None:
            return
        try:
            self.montrer_grille(bibliotheque.depuis_dict(fiche))
        except ErreurGrille as e:
            self._alerter(str(e))

    def montrer_grille(self, grille):
        self.changer_mode("grille")
        joue = self.pilote.en_lecture
        self.pilote.charger(grille)
        self.vue_grille.montrer(grille)
        self.titre.setText(grille.titre)
        details = [d for d in (grille.compositeur, grille.style, grille.tonalite, f"{len(grille.forme())} mesures") if d]
        self.sous_titre.setText(" · ".join(details))
        self._montrer_pilote()
        self._marquer(True)
        if joue:
            self.pilote.lire()

    def _montrer_pilote(self):
        for w in (self.tempo, self.tours):
            w.blockSignals(True)
        self.tempo.setValue(round(self.pilote.tempo))
        self.tours.setValue(self.pilote.tours)
        for w in (self.tempo, self.tours):
            w.blockSignals(False)
        self.style_.setCurrentIndex(self.style_.findData(self.pilote.style))
        for canal, b in self.parties.items():
            b.setChecked(self.pilote.niveaux.get(canal, 1.0) > 0)

    def _ajouter_grilles(self, texte):
        try:
            grilles = lire_ireal(texte)
            self.bibliotheque.ajouter(grilles)
        except (ErreurGrille, OSError) as e:
            self._alerter(str(e))
            return
        self._remplir_liste(grilles[0].titre)
        self.montrer_grille(grilles[0])
        self._dire(f"{len(grilles)} grilles importées." if len(grilles) > 1 else f"« {grilles[0].titre} » est importée.")

    def _importer_fichier(self, chemin=None):
        if not chemin:
            chemin, _ = QFileDialog.getOpenFileName(self, "Importer des grilles iReal Pro", "", "iReal Pro (*.html *.htm *.txt);;Tous (*)")
        if chemin:
            try:
                self._ajouter_grilles(Path(chemin).read_text(errors="replace"))
            except OSError as e:
                self._alerter(f"Lecture impossible : {e}")

    def _importer_lien(self):
        texte, ok = QInputDialog.getMultiLineText(self, "Coller un lien iReal Pro", "Lien commençant par irealb:// ou irealbook://")
        if ok and texte.strip():
            self._ajouter_grilles(texte)

    def _ecrire_grille(self, grille=None):
        d = DialogueGrille(grille or None, self)
        if d.exec():
            if grille and grille.titre != d.grille.titre:
                self.bibliotheque.retirer(grille.titre)
            self.bibliotheque.ajouter([d.grille])
            self._remplir_liste(d.grille.titre)
            self.montrer_grille(d.grille)

    def _menu_grille(self, point):
        element = self.liste.itemAt(point)
        if element is None:
            return
        fiche = self.bibliotheque.fiches[self.liste.row(element)]
        menu = QMenu(self)
        if not fiche["source"].startswith("irealb"):
            menu.addAction("Modifier…", lambda: self._ecrire_grille(bibliotheque.depuis_dict(fiche)))
        menu.addAction("Retirer de la liste", lambda: self._retirer_grille(fiche["titre"]))
        menu.exec(self.liste.mapToGlobal(point))

    def _retirer_grille(self, titre):
        self.bibliotheque.retirer(titre)
        self._remplir_liste()

    # Rack

    def retourner(self):
        if self.zone_rack.isHidden():
            self.montrer_rack(True)
            return
        self.vue.retourner()
        self.dos.setText("Voir la façade" if self.vue.dos else "Voir le dos")

    def _remplir_ajout(self, menu):
        menu_ajouter(menu, self.catalogue, self.vue.ajouter, self._alerter)

    def _trio(self):
        if QMessageBox.question(self, "Trio de départ", "Remplacer tout le rack par le trio de départ ?") == QMessageBox.StandardButton.Yes:
            rack_de_depart(self.rack)
            self.vue.reconstruire()
            self._marquer(True)

    def _editer(self, appareil):
        from .editeur import FenetreEditeur

        cle = appareil.id if appareil else None
        ouvert = self._editeurs.get(cle)
        if ouvert is None or not ouvert.isVisible():
            ouvert = self._editeurs[cle] = FenetreEditeur(self.catalogue, self.rack, appareil, self)
            ouvert.enregistre.connect(self._instrument_enregistre)
        ouvert.show()
        ouvert.raise_()
        ouvert.activateWindow()

    def _instrument_enregistre(self, _):
        self.vue.reconstruire()
        self._marquer(True)

    # Projets

    def contenu(self):
        """Tout ce qu'il faut pour retrouver la séance."""
        p = self.pilote
        return {"pilote": {
            "grille": bibliotheque.vers_dict(p.grille) if p.grille else None, "tempo": self._tempo_grille if p.compose else p.tempo,
            "style": p.style, "tours": p.tours, "niveaux": {str(c): v for c, v in p.niveaux.items()}, "volume": self.volume.value()},
            "composition": p.composition.vers_dict(), "mode": self.mode}

    def charger_projet(self, chemin):
        try:
            contenu = json.loads(Path(chemin).read_text())
            self._arreter()
            self.changer_mode("grille")
            problemes = self.rack.depuis_dict(contenu)
        except (OSError, ValueError, ErreurRack) as e:
            self._alerter(f"Ouverture impossible : {e}")
            self.vue.reconstruire()
            return False
        self.vue.reconstruire()
        try:
            d = contenu.get("pilote") or {}
            if d.get("grille"):
                self.montrer_grille(bibliotheque.depuis_dict(d["grille"]))
            self.pilote.style = d["style"] if d.get("style") in STYLES else self.pilote.style
            self.pilote.tempo = float(min(TEMPO_MAX, max(TEMPO_MIN, d.get("tempo", self.pilote.tempo))))
            self.pilote.tours = int(d.get("tours", 0))
            self.pilote.niveaux = {int(c): float(v) for c, v in d.get("niveaux", {}).items()}
            self.volume.setValue(int(d.get("volume", 80)))
        except (ErreurGrille, TypeError, ValueError, AttributeError) as e:
            problemes.append(f"Réglages du pilote ignorés : {e}")
        self.pilote.composition.ouvrir(morceau_de_depart())
        if contenu.get("composition") is not None:  # absente des projets d'avant la version 0.6
            try:
                self.pilote.composition.charger(contenu["composition"])
            except ValueError as e:
                problemes.append(f"Composition ignorée : {e}")
        self._montrer_pilote()
        if contenu.get("mode") in MODES:
            self.changer_mode(contenu["mode"])
        self.chemin = str(chemin)
        self._marquer(False)
        self._dire(" ".join(problemes), bool(problemes))
        return True

    def _garder(self):
        """Propose d'enregistrer. Renvoie False si l'utilisateur annule."""
        if not self._modifie:
            return True
        B = QMessageBox.StandardButton
        boite = QMessageBox(QMessageBox.Icon.Question, "Silence", "Enregistrer les changements de ce projet ?",
                            B.Save | B.Discard | B.Cancel, self)
        for b, nom in ((B.Save, "Enregistrer"), (B.Discard, "Ne pas enregistrer"), (B.Cancel, "Annuler")):
            boite.button(b).setText(nom)
        reponse = boite.exec()
        return self._enregistrer() if reponse == B.Save else reponse == B.Discard

    def _nouveau(self):
        if self._garder():
            self._arreter()
            rack_de_depart(self.rack)
            self.vue.reconstruire()
            self.pilote.composition.ouvrir(morceau_de_depart())
            if self.pilote.compose:
                self.pilote.tempo = self.pilote.composition.tempo
                self._montrer_pilote()
            self.chemin, self._titre = None, "Sans titre"
            self._marquer(False)

    def _ouvrir(self):
        if self._garder():
            chemin, _ = QFileDialog.getOpenFileName(self, "Ouvrir un projet", "", FILTRE)
            if chemin:
                self.charger_projet(chemin)

    def _ouvrir_exemple(self, cle):
        """Ouvre une copie : enregistrer demande un nouveau nom, et l'exemple reste intact."""
        if self._garder() and self.charger_projet(exemples.chemin(cle)):
            self.chemin, self._titre = None, exemples.TITRES[cle]
            self._marquer(False)

    def _enregistrer(self):
        if not self.chemin:
            return self._enregistrer_sous()
        try:
            self.rack.enregistrer(self.chemin, self.contenu())
        except OSError as e:
            self._alerter(f"Enregistrement impossible : {e}")
            return False
        self._marquer(False)
        self._dire("Projet enregistré.")
        return True

    def _enregistrer_sous(self):
        chemin, _ = QFileDialog.getSaveFileName(self, "Enregistrer le projet", self.chemin or f"{self._titre if self._titre != 'Sans titre' else 'projet'}.silence", FILTRE)
        if not chemin:
            return False
        self.chemin = chemin if chemin.endswith(".silence") else f"{chemin}.silence"
        return self._enregistrer()

    # Fenêtre

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasText():
            e.acceptProposedAction()

    def dropEvent(self, e):
        fichiers = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if fichiers and fichiers[0].endswith(".silence"):
            if self._garder():
                self.charger_projet(fichiers[0])
        elif fichiers:
            self._importer_fichier(fichiers[0])
        else:
            self._ajouter_grilles(e.mimeData().text())

    def closeEvent(self, e):
        if any(f.isVisible() and not f.close() for f in self._editeurs.values()) or not self._garder():
            e.ignore()
            return
        self._horloge.stop()
        self._horloge_midi.stop()
        self.eteindre()
        self.midi.arreter()
        if self._preparation:
            self._preparation.wait()
        super().closeEvent(e)
