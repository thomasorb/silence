"""Fenêtre de configuration audio et MIDI."""
import threading

from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QProgressBar, QPushButton, QSlider, QVBoxLayout,
)

from ..audio import alsa, config as cfg, essai, midi, moteur

DUREE_LONGUE = 600


class Preparation(QThread):
    """Compile le moteur sans figer la fenêtre."""

    def run(self):
        moteur.compiler()
        midi.compiler()


class Travail(QThread):
    """Lance un essai de stabilité hors du fil de l'interface."""

    avance = pyqtSignal(int, str)
    termine = pyqtSignal(object, object)
    echec = pyqtSignal(str)

    def __init__(self, config, recherche, parent=None):
        super().__init__(parent)
        self._config, self._recherche = config, recherche
        self._annule = threading.Event()

    def annuler(self):
        self._annule.set()

    def run(self):
        try:
            if self._recherche:
                resultat = essai.chercher_bloc(
                    self._config, suivre=lambda b: self.avance.emit(-1, f"Essai du bloc {b}…"),
                    annule=self._annule.is_set,
                )
            else:
                r = essai.essayer(self._config, DUREE_LONGUE, self._suivre, self._annule.is_set)
                resultat = (self._config if r.stable else None, [r])
            self.termine.emit(*resultat)
        except alsa.ErreurAudio as e:
            self.echec.emit(str(e))

    def _suivre(self, part, m):
        reste = int(DUREE_LONGUE * (1 - part))
        self.avance.emit(
            int(100 * part), f"Encore {reste // 60} min {reste % 60:02d} s, {m.coupures} coupure(s)"
        )


class FenetreAudio(QDialog):
    def __init__(self, chemin_config=None, midi=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Silence : configuration audio")
        self.setMinimumWidth(560)
        self._chemin = chemin_config
        self._config = cfg.charger(chemin_config)
        self._midi = midi
        self.moteur = moteur.Moteur()
        self._travail = None
        self._construire()
        self._remplir_sorties()
        self._afficher_config(self._config)

        self._horloge = QTimer(self)
        self._horloge.timeout.connect(self._rafraichir_mesures)
        self._horloge.start(100)
        self._pret = False
        self._activer()
        self._dire("Préparation du moteur audio (quelques secondes la première fois)…")
        self._preparation = Preparation(self)
        self._preparation.finished.connect(self._moteur_pret)
        self._preparation.start()

    # Construction

    def _construire(self):
        self.sortie, self.frequence, self.bloc, self.periodes = (QComboBox() for _ in range(4))
        self.sortie.setMinimumContentsLength(34)
        self.sortie.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        for f in cfg.FREQUENCES:
            self.frequence.addItem(f"{f} Hz", f)
        for b in cfg.BLOCS:
            self.bloc.addItem(f"{b} échantillons", b)
        for p in cfg.PERIODES:
            self.periodes.addItem(f"{p} blocs", p)
        self.actualiser = QPushButton("Actualiser")
        self.latence, self.mode = QLabel(), QLabel()
        self.mode.setWordWrap(True)
        self.mode.setMinimumHeight(3 * self.fontMetrics().lineSpacing() + 4)
        ligne = QHBoxLayout()
        ligne.addWidget(self.sortie, 1)
        ligne.addWidget(self.actualiser)
        formulaire = QFormLayout()
        formulaire.addRow("Carte", ligne)
        formulaire.addRow("", self.mode)
        formulaire.addRow("Fréquence", self.frequence)
        formulaire.addRow("Taille de bloc", self.bloc)
        formulaire.addRow("Tampon", self.periodes)
        formulaire.addRow("Latence de sortie", self.latence)
        self.entree = QCheckBox("Ouvrir aussi l'entrée audio de cette carte")
        self.entree.setToolTip("Le signal arrive dans le rack par l'appareil « Entrée audio ».")
        formulaire.addRow("Entrée", self.entree)
        reglages = QGroupBox("Audio")
        reglages.setLayout(formulaire)

        self.midi_entree, self.midi_sortie, self.midi_canal = (QComboBox() for _ in range(3))
        self.midi_canal.addItem("Garder le canal reçu", 0)
        for c in range(1, 17):
            self.midi_canal.addItem(f"Tout mettre sur le canal {c}", c)
        formulaire = QFormLayout()
        formulaire.addRow("Jouer avec", self.midi_entree)
        formulaire.addRow("Canal", self.midi_canal)
        formulaire.addRow("Envoyer le pilote vers", self.midi_sortie)
        midi = QGroupBox("MIDI")
        midi.setLayout(formulaire)

        self.jouer = QPushButton("Jouer un son de test")
        self.gauche, self.droite = QCheckBox("Gauche"), QCheckBox("Droite")
        self.gauche.setChecked(True)
        self.droite.setChecked(True)
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(-60, -6)
        self.volume.setValue(-30)
        self.valeur_volume = QLabel()
        self.valeur_volume.setMinimumWidth(60)
        ligne_son = QHBoxLayout()
        for w in (self.jouer, self.gauche, self.droite):
            ligne_son.addWidget(w)
        ligne_son.addWidget(self.volume, 1)
        ligne_son.addWidget(self.valeur_volume)
        self.mesures = QLabel("Arrêté")
        self.mesures.setWordWrap(True)
        self.mesures.setMinimumHeight(2 * self.fontMetrics().lineSpacing() + 4)
        colonne = QVBoxLayout()
        colonne.addLayout(ligne_son)
        colonne.addWidget(self.mesures)
        test = QGroupBox("Son de test")
        test.setLayout(colonne)

        self.chercher = QPushButton("Trouver le plus petit bloc stable")
        self.long = QPushButton("Essai de 10 minutes")
        self.annuler = QPushButton("Annuler")
        self.progres = QProgressBar()
        self.progres.setVisible(False)
        ligne_essai = QHBoxLayout()
        for w in (self.chercher, self.long, self.annuler):
            ligne_essai.addWidget(w)
        explication = QLabel("Ces essais sont silencieux. Ils imitent un rack chargé et une interface active.")
        explication.setWordWrap(True)
        colonne = QVBoxLayout()
        colonne.addWidget(explication)
        colonne.addLayout(ligne_essai)
        colonne.addWidget(self.progres)
        stabilite = QGroupBox("Stabilité")
        stabilite.setLayout(colonne)

        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setMinimumHeight(48)
        self.message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.enregistrer = QPushButton("Enregistrer")
        fermer = QPushButton("Fermer")
        bas = QHBoxLayout()
        bas.addStretch(1)
        bas.addWidget(self.enregistrer)
        bas.addWidget(fermer)
        page = QVBoxLayout(self)
        for w in (reglages, midi, test, stabilite, self.message):
            page.addWidget(w)
        page.addLayout(bas)

        for w in (self.sortie, self.frequence, self.bloc, self.periodes):
            w.activated.connect(self._reglage_change)
        self.entree.toggled.connect(self._reglage_change)
        self.actualiser.clicked.connect(self._actualiser_sorties)
        self.jouer.clicked.connect(self._basculer_son)
        self.volume.valueChanged.connect(self._regler_son)
        self.gauche.toggled.connect(self._regler_son)
        self.droite.toggled.connect(self._regler_son)
        self.chercher.clicked.connect(lambda: self._lancer_travail(True))
        self.long.clicked.connect(lambda: self._lancer_travail(False))
        self.annuler.clicked.connect(lambda: self._travail and self._travail.annuler())
        self.enregistrer.clicked.connect(self._enregistrer)
        fermer.clicked.connect(self.close)
        self._regler_son()

    def _remplir_sorties(self, choisie=None):
        choisie = choisie or self._config.sortie
        self.sortie.clear()
        self._sorties = {s.nom: s for s in alsa.lister_sorties()}
        for s in self._sorties.values():
            self.sortie.addItem(s.titre, s.nom)
        if choisie and choisie not in self._sorties:
            self.sortie.addItem(f"{choisie} (débranchée)", choisie)
        self.sortie.setCurrentIndex(max(0, self.sortie.findData(choisie)) if self.sortie.count() else -1)
        self._remplir_midi()

    def _remplir_midi(self):
        ports = self._midi.ports() if self._midi else []
        for liste, sens, rien in ((self.midi_entree, "entree", "Aucun appareil"), (self.midi_sortie, "sortie", "Rien, rester dans le rack")):
            choisi = liste.currentData() if liste.count() else getattr(self._config, f"midi_{sens}")
            liste.clear()
            liste.addItem(rien, "")
            for nom in dict.fromkeys(p.nom for p in ports if getattr(p, sens)):
                liste.addItem(nom.replace(":", ", "), nom)
            if choisi and liste.findData(choisi) < 0:
                liste.addItem(f"{choisi.replace(':', ', ')} (débranché)", choisi)
            liste.setCurrentIndex(max(0, liste.findData(choisi)))

    def _afficher_config(self, config):
        for liste, valeur in (
            (self.frequence, config.frequence), (self.bloc, config.bloc), (self.periodes, config.periodes)
        ):
            liste.setCurrentIndex(liste.findData(valeur))
        self.entree.setChecked(config.entree)
        self.midi_canal.setCurrentIndex(self.midi_canal.findData(config.midi_canal))
        self._afficher_details()

    def config_affichee(self):
        return cfg.ConfigAudio(
            self.sortie.currentData() or "", self.frequence.currentData(),
            self.bloc.currentData(), self.periodes.currentData(), self.entree.isChecked(),
            self.midi_entree.currentData() or "", self.midi_canal.currentData() or 0, self.midi_sortie.currentData() or "",
        )

    def _afficher_details(self):
        c = self.config_affichee()
        self.latence.setText(f"environ {c.latence_ms:.1f} ms, plus le délai propre à la carte")
        sortie = self._sorties.get(c.sortie)
        if not c.sortie:
            self.mode.setText("Aucune sortie audio trouvée.")
        elif sortie and sortie.partagee:
            self.mode.setText(
                "Les autres applications continuent de jouer. La carte utilisée est celle choisie dans "
                "le bureau, et certaines coupures peuvent échapper au compteur."
            )
        else:
            self.mode.setText("Accès direct : latence minimale, mais la carte est réservée à Silence tant que le son est allumé.")

    # État

    def _dire(self, texte):
        self.message.setText(texte)

    def _moteur_pret(self):
        self._pret = True
        self._dire("Prêt." if self.sortie.count() else "Branche une carte son, puis clique sur Actualiser.")
        self._activer()

    def _activer(self):
        occupe = self._travail is not None
        libre = self._pret and not occupe
        possible = libre and self.sortie.count() > 0
        for w in (self.sortie, self.frequence, self.bloc, self.periodes, self.actualiser, self.entree):
            w.setEnabled(libre)
        for w in (self.jouer, self.chercher, self.long, self.enregistrer):
            w.setEnabled(possible)
        self.annuler.setEnabled(occupe)
        self.progres.setVisible(occupe)

    def _rafraichir_mesures(self):
        if self.moteur.flux is None:
            return
        if not self.moteur.actif:
            erreur = self.moteur.erreur
            self._arreter_son()
            self._dire(erreur or "La lecture s'est arrêtée.")
            return
        m, f = self.moteur.mesures(), self.moteur.flux
        self.mesures.setText(
            f"Coupures : {m.coupures}   Blocs en retard : {m.retards}   "
            f"Charge : {100 * m.charge:.1f} % (pointe {100 * m.charge_max:.0f} %)\n"
            f"Obtenu : {f.frequence} Hz, blocs de {f.bloc}, tampon de {f.tampon}, "
            f"{alsa.FORMATS[f.format]}, {f.latence_ms:.1f} ms. Priorité {self.moteur.priorite}."
        )

    # Actions

    def _reglage_change(self, _=None):
        self._afficher_details()
        if self.moteur.flux is not None:
            self._demarrer_son()

    def _actualiser_sorties(self):
        self._remplir_sorties(self.sortie.currentData())
        self._afficher_details()
        self._activer()

    def _regler_son(self):
        db = self.volume.value()
        self.valeur_volume.setText(f"{db} dB")
        niveau = 10 ** (db / 20)
        self.moteur.regler_son(
            gauche=niveau * self.gauche.isChecked(), droite=niveau * self.droite.isChecked()
        )

    def _basculer_son(self):
        if self.moteur.flux is not None:
            self._arreter_son()
        else:
            self._demarrer_son()

    def _demarrer_son(self):
        try:
            self.moteur.demarrer(self.config_affichee())
        except alsa.ErreurAudio as e:
            self._arreter_son()
            self._dire(str(e))
            return
        self.jouer.setText("Arrêter")
        self._dire("Tu devrais entendre un la (440 Hz).")

    def _arreter_son(self):
        try:
            self.moteur.arreter()
        except alsa.ErreurAudio as e:
            self._dire(str(e))
        self.jouer.setText("Jouer un son de test")
        self.mesures.setText("Arrêté")

    def _lancer_travail(self, recherche):
        self._arreter_son()
        self._travail = Travail(self.config_affichee(), recherche, self)
        self._travail.avance.connect(self._avancer)
        self._travail.termine.connect(self._travail_termine)
        self._travail.echec.connect(self._dire)
        self._travail.finished.connect(self._travail_fini)
        self.progres.setRange(0, 0 if recherche else 100)
        self._activer()
        self._travail.start()

    def _avancer(self, pourcent, texte):
        if pourcent >= 0:
            self.progres.setValue(pourcent)
        self._dire(texte)

    def _travail_termine(self, conseillee, resultats):
        dernier = resultats[-1]
        if dernier.interrompu:
            self._dire("Essai annulé.")
        elif dernier.erreur:
            self._dire(dernier.erreur)
        elif len(resultats) == 1 and conseillee and dernier.duree >= DUREE_LONGUE:
            self._dire(f"Réussi : 10 minutes sans coupure avec des blocs de {dernier.bloc_obtenu}.")
        elif conseillee:
            self._afficher_config(conseillee)
            self._dire(
                f"Le plus petit bloc stable est {conseillee.bloc}, soit environ {conseillee.latence_ms:.1f} ms. "
                "Lance l'essai de 10 minutes pour confirmer, puis enregistre."
                + (" En mode partagé, vérifie aussi à l'oreille : des coupures peuvent échapper au compteur."
                   if self._sorties[conseillee.sortie].partagee else "")
            )
        else:
            self._dire(
                f"Avec des blocs de {dernier.bloc_obtenu} : {dernier.coupures} coupure(s) et "
                f"{dernier.retards} bloc(s) en retard. Essaie un bloc plus grand ou un tampon de 4 blocs."
            )

    def _travail_fini(self):
        self._travail = None
        self._activer()

    def _enregistrer(self):
        self._config = self.config_affichee()
        try:
            cfg.enregistrer(self._config, self._chemin)
        except OSError as e:
            self._dire(f"Enregistrement impossible : {e}")
            return
        self._dire(f"Réglages enregistrés dans {self._chemin or cfg.chemin_config()}.")

    def _liberer(self):
        if self._travail is not None:
            self._travail.annuler()
            self._travail.wait()
        self._preparation.wait()
        self._arreter_son()

    def done(self, resultat):
        # Appelé par Fermer, Échap et la croix de la fenêtre.
        self._liberer()
        super().done(resultat)
