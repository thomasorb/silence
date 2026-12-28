import pytest
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication
from test_interface import app, appareil, fenetre  # noqa: F401

from silence.audio import noyau
from silence.pilote.composition import PAR_TEMPS as T
from silence.pilote.composition import NoteBoucle

G, D = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton
FS = 48000
MAJ, CTRL, RIEN = Qt.KeyboardModifier.ShiftModifier, Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.NoModifier
K = Qt.Key


@pytest.fixture
def c(fenetre):  # noqa: F811
    fenetre.changer_mode("boucles")
    fenetre.joues = []
    fenetre.composeur.edition.jouer = lambda genre, canal, note, level: fenetre.joues.append((genre, canal, note))
    QApplication.processEvents()
    c = fenetre.composeur
    c.fenetre = fenetre
    return c


def surface(vue):
    return vue.viewport() if hasattr(vue, "viewport") else vue


def tirer(vue, *points, bouton=G, touches=RIEN):
    """Appuie au premier point, passe par les suivants et relâche au dernier."""
    s, points = surface(vue), [QPointF(p).toPoint() for p in points]
    QTest.mousePress(s, bouton, touches, points[0])
    for p in points[1:]:
        QTest.mouseMove(s, p)
    QTest.mouseRelease(s, bouton, touches, points[-1])


def case(a, t, piste=0):
    """Point de l'arrangement au temps t."""
    return QPointF(a.x(t * T) + 1, a._y(piste) + 35)


def creer(c, t=0, piste=0):
    a = c.arrangement
    QTest.mouseDClick(a.viewport(), G, RIEN, case(a, t, piste).toPoint())
    return max(c.edition.morceau.clips, key=lambda x: x.id)


def places(c, piste=0):
    m = c.edition.morceau
    return [(x.debut / T, x.duree / T) for x in m.clips_de(m.pistes[piste].id)]


def notes(c):
    b = c.edition.morceau.boucle(c.edition.boucle)
    return [(n.debut / T, round(n.duree / T, 3), n.note) for n in b.notes]


def point(r, t, note):
    """Point du piano roll au temps t, sur la ligne de cette note."""
    if not r.vue().adjusted(0, r.h, 0, -r.h).contains(r.vue().center().x(), r._y(note)):
        r.verticalScrollBar().setValue(int(r.lignes().index(note) * r.h - 80))
    return QPointF(r.x(t * T) + 2, r._y(note) + r.h / 2)


# Arrangement


def test_double_clic_cree_une_boucle_et_l_ouvre(c):
    creer(c, 5.5, piste=1)
    assert places(c, 1) == [(4, 4)] and c.edition.boucle and c.edition.piste == c.edition.morceau.pistes[1].id
    assert "Basse 1" in c.nom_boucle.text()


def test_etendre_et_reduire_a_la_souris(c):
    a, clip = c.arrangement, creer(c)
    c.edition.composition.changer(c.edition.morceau.changer_notes(clip.boucle, neuves=[NoteBoucle(t * T, T, 60 + t) for t in range(4)]))
    bord = lambda t: QPointF(a.x(t * T) - 3, a._y(0) + 35)  # noqa: E731
    tirer(a, bord(4), bord(7), bord(10))
    assert places(c) == [(0, 10)]
    assert [e.note.note for e, _ in c.edition.morceau.a_jouer(0, 99 * T)] == [60, 61, 62, 63] * 2 + [60, 61]
    assert "2,5 fois la boucle" in c.aide.text()
    tirer(a, bord(10), bord(3))
    assert places(c) == [(0, 3)]
    c.fenetre._annuler()
    c.fenetre._annuler()
    assert places(c) == [(0, 4)]  # chaque geste s'annule d'un coup


def test_deplacer_copier_et_changer_de_piste(c):
    a = c.arrangement
    creer(c)
    tirer(a, case(a, 1), case(a, 6), case(a, 9))
    assert places(c) == [(8, 4)]
    tirer(a, case(a, 9), case(a, 9, 1), touches=MAJ)
    assert places(c) == [(8, 4)] and places(c, 1) == [(8, 4)] and len(c.edition.morceau.boucles) == 1
    assert "2 copies liées" in c.nom_boucle.text()


def test_copier_coller_au_clavier(c):
    a = c.arrangement
    creer(c)
    QTest.keyClick(a, K.Key_C, CTRL)
    QTest.keyClick(a, K.Key_V, CTRL)
    QTest.keyClick(a, K.Key_V, CTRL)
    assert places(c) == [(0, 4), (4, 4), (8, 4)]
    QTest.keyClick(a, K.Key_D, CTRL)
    assert places(c)[-1] == (12, 4)
    QTest.mouseClick(a.viewport(), G, RIEN, case(a, 17, 2).toPoint())
    QTest.keyClick(a, K.Key_V, CTRL)
    assert places(c, 2) == [(17, 4)]
    QTest.keyClick(a, K.Key_Delete)
    assert places(c, 2) == []


def test_cadre_puis_couper_coller(c):
    a = c.arrangement
    creer(c)
    creer(c, 4, 1)
    tirer(a, case(a, 11, 1), case(a, 4, 0), case(a, 1, 0))
    assert len(c.edition.clips) == 2
    QTest.keyClick(a, K.Key_X, CTRL)
    assert not c.edition.morceau.clips and c.edition.boucle is None
    QTest.keyClick(a, K.Key_V, CTRL)
    assert places(c) == [(0, 4)] and places(c, 1) == [(4, 4)]


def test_echap_abandonne_un_geste(c):
    a = c.arrangement
    creer(c)
    QTest.mousePress(a.viewport(), G, RIEN, case(a, 1).toPoint())
    QTest.mouseMove(a.viewport(), case(a, 9).toPoint())
    assert places(c) == [(8, 4)]
    QTest.keyClick(a, K.Key_Escape)
    QTest.mouseRelease(a.viewport(), G, RIEN, case(a, 9).toPoint())
    assert places(c) == [(0, 4)]


def test_regle_zone_et_depart(c):
    a, comp = c.arrangement, c.edition.composition
    sur = lambda t: QPointF(a.x(t * T) + 1, 10)  # noqa: E731
    tirer(a, sur(4), sur(6), sur(8))
    assert comp.zone == (4 * T, 8 * T)
    QTest.mouseClick(a.viewport(), G, RIEN, sur(6).toPoint())
    assert comp.depart == 6 * T and comp.zone == (4 * T, 8 * T)
    QTest.mouseDClick(a.viewport(), G, RIEN, sur(6).toPoint())
    assert comp.zone is None


def test_muet_et_solo(c):
    a = c.arrangement
    muet, seul = a._boutons(1)
    QTest.mouseClick(a.viewport(), G, RIEN, muet.center().toPoint())
    QTest.mouseClick(a.viewport(), G, RIEN, seul.center().toPoint())
    assert c.edition.morceau.pistes[1].muette and c.edition.morceau.pistes[1].seule


# Piano roll


def test_ecrire_allonger_deplacer_effacer(c):
    creer(c)
    r = c.rouleau
    QTest.mouseClick(r.viewport(), G, RIEN, point(r, 1.4, 60).toPoint())
    assert notes(c) == [(1, 1, 60)] and (1, 1, 60) in c.fenetre.joues
    tirer(r, point(r, 2, 64), point(r, 3, 64), point(r, 3.9, 64))
    assert notes(c)[-1] == (2, 2, 64)
    tirer(r, point(r, 1.3, 60), point(r, .3, 62))
    assert notes(c)[0] == (0, 1, 62)
    fin = point(r, 1, 62) - QPointF(5, 0)
    tirer(r, fin, point(r, 2, 62))
    assert notes(c)[0] == (0, 2, 62)
    QTest.mouseClick(r.viewport(), D, RIEN, point(r, 2.5, 64).toPoint())
    assert notes(c) == [(0, 2, 62)]


def test_copier_des_notes(c):
    creer(c)
    r = c.rouleau
    for t, n in ((0, 60), (1, 64)):
        QTest.mouseClick(r.viewport(), G, RIEN, point(r, t, n).toPoint())
    tirer(r, point(r, .2, 60), point(r, .2, 67), touches=MAJ)
    assert notes(c) == [(0, 1, 60), (0, 1, 67), (1, 1, 64)]
    QTest.keyClick(r, K.Key_A, CTRL)
    QTest.keyClick(r, K.Key_D, CTRL)
    assert notes(c)[3:] == [(2, 1, 60), (2, 1, 67), (3, 1, 64)] and places(c) == [(0, 4)]
    QTest.keyClick(r, K.Key_V, CTRL)  # la boucle s'allonge pour loger la suite, et son clip aussi
    assert places(c) == [(0, 8)] and len(notes(c)) == 9


def test_raccourcis_des_notes(c):
    creer(c)
    r = c.rouleau
    QTest.mouseClick(r.viewport(), G, RIEN, point(r, 1, 60).toPoint())
    QTest.keyClick(r, K.Key_1)  # pour la prochaine note : celle-ci garde sa durée
    QTest.keyClick(r, K.Key_3)
    assert notes(c) == [(1, 1, 60)]
    QTest.mouseClick(r.viewport(), G, RIEN, point(r, 1.2, 60).toPoint())
    for touche, attendu in ((K.Key_Up, (1, 1, 61)), (K.Key_Right, (1.5, 1, 61)), (K.Key_4, (1.5, .5, 61)), (K.Key_T, (1.5, .333, 61)),
                            (K.Key_Period, (1.5, .75, 61)), (K.Key_2, (1.5, 3, 61))):
        QTest.keyClick(r, touche)
        assert notes(c) == [attendu]
    QTest.keyClick(r, K.Key_Down, MAJ)
    assert notes(c) == [(1.5, 3, 49)]
    QTest.keyClick(r, K.Key_Delete)
    assert notes(c) == []


def test_niveau_et_longueur(c):
    creer(c)
    r = c.rouleau
    QTest.mouseClick(r.viewport(), G, RIEN, point(r, 1, 60).toPoint())
    c.edition.choisir_notes(())
    z = r._zone_niveaux()
    tirer(r, QPointF(r.x(T) + 3, z.top() + 40), QPointF(r.x(T) + 3, z.top() + 10))
    assert c.edition.morceau.boucles[0].notes[0].level == 1.0
    tirer(r, QPointF(r.x(4 * T), 10), QPointF(r.x(3 * T), 10))
    assert places(c) == [(0, 3)] and c.longueur.text() == "0,75 mesure"
    c.longueur.setValue(2)
    assert places(c) == [(0, 8)] and c.longueur.text() == "2 mesures"


def test_grille_de_batterie(c):
    creer(c, piste=2)
    r = c.rouleau
    assert r.batterie and r.lignes()[-1] == 36 and c.edition.sons(c.edition.piste)[38] == "Caisse claire"
    QTest.keyClick(r, K.Key_4)
    tirer(r, point(r, 0, 42), point(r, 3.6, 42))  # une charleston peinte d'un geste
    assert [t for t, *_ in notes(c)] == [i / 2 for i in range(8)]
    QTest.mouseClick(r.viewport(), G, RIEN, point(r, 1, 42).toPoint())
    assert len(notes(c)) == 7
    QTest.mouseClick(r.viewport(), G, RIEN, point(r, 1, 38).toPoint())
    assert (1, .5, 38) in notes(c)


def test_cliquer_apres_la_fin_allonge_la_boucle(c):
    creer(c)
    r = c.rouleau
    QTest.mouseClick(r.viewport(), G, RIEN, point(r, 4.2, 60).toPoint())
    assert places(c) == [(0, 8)] and notes(c) == [(4, 1, 60)]


# Partition


def ou(v, i, t, pas):
    """Point de la partition au temps t, sur la portée i."""
    k, reste = divmod(round(t * T), v.morceau.mesure)
    s, (_, x, w) = next((s, me) for s in v.systemes for me in s.mesures if me[0] == k)
    return QPointF(v._x(x, w, reste) + 0.59 * v.e, v._y(s, i, pas))


@pytest.fixture
def p(c):
    c.fenetre.changer_mode("partition")
    QApplication.processEvents()
    return c.partition


def morceau_joue(c, piste=0):
    m = c.edition.morceau
    return sorted((e.debut / T, (e.fin - e.debut) / T, e.note.note) for e, canal in m.a_jouer(0, 999 * T) if canal == m.pistes[piste].canal)


def test_ecrire_sur_la_portee(c, p):
    for t, pas in ((0, 37), (1, 38), (2, 39), (4, 42)):
        QTest.mouseClick(p, G, RIEN, ou(p, 0, t, pas).toPoint())
    assert morceau_joue(c) == [(0, 1, 64), (1, 1, 65), (2, 1, 67), (4, 1, 72)]
    assert places(c) == [(0, 8)]  # une seule phrase, qui s'est allongée
    QTest.mouseClick(p, G, RIEN, ou(p, 1, 0, 25).toPoint())
    QTest.mouseClick(p, G, RIEN, ou(p, 3, 1, 42).toPoint())
    assert (0, 1, 43) in morceau_joue(c) and morceau_joue(c, 2) == [(1, 1, 38)]


def test_tirer_une_note_sur_la_portee(c, p):
    QTest.mouseClick(p, G, RIEN, ou(p, 0, 0, 37).toPoint())
    tirer(p, ou(p, 0, 0, 37), ou(p, 0, 1, 40), ou(p, 0, 2, 41))
    assert morceau_joue(c) == [(2, 1, 71)]
    QTest.keyClick(p, K.Key_Down)
    assert morceau_joue(c) == [(2, 1, 70)]
    QTest.mouseClick(p, D, RIEN, ou(p, 0, 2, epele(70)).toPoint())
    assert morceau_joue(c) == []


def epele(h):
    from silence.pilote.gravure import epeler

    return epeler(h)[0]


def test_ecrire_au_clavier(c, p):
    QTest.mouseClick(p, G, CTRL, ou(p, 0, 0, 40).toPoint())
    QTest.keyClick(p, K.Key_4)
    for touche in (K.Key_C, K.Key_D, K.Key_R, K.Key_E, K.Key_3, K.Key_G, K.Key_A):
        QTest.keyClick(p, touche)
    assert morceau_joue(c) == [(0, .5, 60 + 12), (.5, .5, 74), (1.5, .5, 76), (2, 1, 79), (3, 1, 81)]
    QTest.keyClick(p, K.Key_Backspace)
    QTest.keyClick(p, K.Key_F)
    assert morceau_joue(c)[-1] == (3, 1, 77)


def test_partition_et_boucles_montrent_la_meme_musique(c, p):
    c.fenetre.changer_mode("boucles")
    clip = creer(c)
    c.edition.composition.changer(c.edition.morceau.etirer([clip.id], 4 * T))
    c.fenetre.changer_mode("partition")
    QTest.mouseClick(p, G, RIEN, ou(p, 0, 5, 39).toPoint())  # dans la répétition
    assert morceau_joue(c) == [(1, 1, 67), (5, 1, 67)] and notes(c) == [(1, 1, 67)]
    c.fenetre.changer_mode("boucles")
    c.vues[1].click()
    QApplication.processEvents()
    QTest.mouseClick(c.portee, G, RIEN, ou(c.portee, 0, 2, 41).toPoint())
    assert notes(c) == [(1, 1, 67), (2, 1, 71)]
    QTest.keyClick(c.portee, K.Key_A, CTRL)
    QTest.keyClick(c.portee, K.Key_D, CTRL)
    assert places(c) == [(0, 8)] and (4, 1, 67) not in notes(c) and len(notes(c)) == 4


def test_choisir_et_coller_sur_la_portee(c, p):
    for t in (0, 1):
        QTest.mouseClick(p, G, RIEN, ou(p, 0, t, 38 + t).toPoint())
    tirer(p, ou(p, 0, 1.4, 30), ou(p, 0, 0, 44), touches=CTRL)
    tirer(p, ou(p, 0, 1, 34) + QPointF(25, 0), ou(p, 0, 0, 44) - QPointF(12, 0), touches=CTRL)
    assert len(c.edition.notes) == 2
    QTest.keyClick(p, K.Key_C, CTRL)
    QTest.mouseClick(p, G, CTRL, ou(p, 0, 8, 38).toPoint())
    QTest.keyClick(p, K.Key_V, CTRL)
    assert morceau_joue(c) == [(0, 1, 65), (1, 1, 67), (8, 1, 65), (9, 1, 67)]


def test_affichage_dans_tous_les_cas(c, p, fenetre):  # noqa: F811
    """Rien ne lève d'erreur en peignant des mesures, des armures et des rythmes variés."""
    import random

    h = random.Random(1)
    for armure, temps in ((-6, 3), (0, 4), (6, 5), (2, 7)):
        c._regler(armure=armure, temps=temps)
        m = c.edition.morceau
        for piste in m.pistes:
            for _ in range(25):
                m, _, _ = m.ecrire(piste.id, h.randrange(0, 60 * T, 4), h.randrange(4, 300, 4), h.randrange(20, 100))
        m, _ = m.ecrire_accords(0, "D-7 G7 | C^7 | NC | F#h7 B7b9 | Bb13")
        c.edition.composition.changer(m)
        for mode in ("partition", "boucles"):
            fenetre.changer_mode(mode)
            c.edition.choisir_clips([c.edition.morceau.clips[0].id])
            for vue in c.vues:
                vue.click()
                QApplication.processEvents()
                assert not fenetre.grab().isNull()
        fenetre.changer_mode("partition")


# Fenêtre


def test_modes_tempo_et_rack(fenetre):  # noqa: F811
    f = fenetre
    grille = f.tempo.value()
    f.changer_mode("boucles")
    assert f.pilote.compose and f.zone_rack.isHidden() and f.tempo.value() == 120
    f.tempo.setValue(90)
    f.retourner()
    assert not f.zone_rack.isHidden() and not f.vue.dos
    f.changer_mode("grille")
    assert f.tempo.value() == grille and not f.pilote.compose and not f.zone_rack.isHidden()
    f.changer_mode("partition")
    assert f.tempo.value() == 90 and f.contenu()["pilote"]["tempo"] == grille


def test_composition_dans_le_projet(c, tmp_path):
    f = c.fenetre
    creer(c, 4)
    f.tempo.setValue(77)
    c._regler(armure=-3)
    f.chemin = str(tmp_path / "essai.silence")
    assert f._enregistrer() and not f._modifie
    f.pilote.composition.ouvrir(type(c.edition.morceau)())
    assert f.charger_projet(f.chemin)
    assert places(c) == [(4, 4)] and c.edition.morceau.armure == -3
    assert (f.mode, f.tempo.value(), f._modifie) == ("boucles", 77, False)


def test_projet_sans_composition(c, tmp_path):
    import json

    f = c.fenetre
    creer(c)
    ancien = {k: v for k, v in {**f.rack.vers_dict(), **f.contenu()}.items() if k not in ("composition", "mode")}
    (tmp_path / "ancien.silence").write_text(json.dumps(ancien))
    assert f.charger_projet(tmp_path / "ancien.silence")
    assert f.mode == "grille" and not c.edition.morceau.clips and len(c.edition.morceau.pistes) == 3
    (tmp_path / "abime.silence").write_text(json.dumps({**ancien, "composition": {"pistes": 3}}))
    assert f.charger_projet(tmp_path / "abime.silence") and "Composition ignorée" in f.etat.text()


def test_nouvel_instrument_branche_et_joue(c):
    r = c.rack
    c.ajouter_instrument("synthe")
    a = appareil(c.fenetre, "Synthé polyphonique")
    assert c.edition.morceau.pistes[-1].canal == a.canal == 3
    assert [x.entree for x in r.cables if x.source == a.id] == ["entree_gauche_4", "entree_droite_4"]
    m, clip = c.edition.morceau.nouvelle_boucle(c.edition.piste, 0)
    c.edition.composition.changer(m.changer_notes(m.clip(clip).boucle, neuves=[NoteBoucle(0, 2 * T, 60, 1.0)]))
    p = c.fenetre.pilote
    p.decompte, p.tours = False, 1
    p.lire(fil=False)
    son = 0.0
    while p.avancer():
        son = max(son, abs(r.moteur.calculer(2048)).max())
        c.fenetre._rafraichir()
    assert son > 0.05


# Clavier MIDI


class Joueur:
    """Joue sur le clavier MIDI d'une fenêtre qui avance sans carte son."""

    def __init__(self, f, monkeypatch):
        self.f, self.m = f, f.moteur
        f._horloge.stop()
        f.rack.preparer(FS)
        lire = f.pilote.lire
        monkeypatch.setattr(f, "_allumer_si_besoin", lambda: True)
        monkeypatch.setattr(f.pilote, "lire", lambda **quoi: lire(**{**quoi, "fil": False}))
        f.decompte.setChecked(False)

    def touche(self, genre, note, level=0.6):
        self.m.envoyer(noyau.SOURCE_MIDI, genre, 1, note, level, max(1.0, 1e9 * self.m.position / FS))
        self.f._rafraichir()

    def attendre(self, temps):
        for _ in range(round(temps * 12)):
            self.f.pilote.avancer()
            self.m.calculer(FS // 24, FS)
            self.f._rafraichir()


@pytest.fixture
def joueur(c, monkeypatch):
    return Joueur(c.fenetre, monkeypatch)


def test_enregistrer_dans_la_boucle_choisie(c, joueur):
    f, clip = c.fenetre, creer(c, 4)
    f.basculer_prise()
    assert f.prise.isChecked() and f.pilote.composition.zone_prise == (4 * T, 8 * T)
    joueur.attendre(0.25)  # le départ est donné avec un dixième de seconde d'avance
    joueur.touche(1, 60)
    joueur.attendre(1)
    joueur.touche(0, 60)
    joueur.attendre(4)
    joueur.touche(1, 64)
    joueur.attendre(1)
    f.basculer_prise()  # la note tenue se termine, la lecture continue
    assert notes(c) == [(0, 1, 60), (1, 1, 64)] and c.edition.boucle == clip.boucle
    assert not f.prise.isChecked() and f.pilote.en_lecture
    assert "2 notes enregistrées" in f.etat.text()
    f.basculer_lecture()
    f._annuler()
    assert notes(c) == []


def test_enregistrer_sans_boucle_en_ecrit_une(c, joueur):
    f = c.fenetre
    c.edition.choisir_piste(c.edition.morceau.pistes[1].id)
    assert f.canal.currentIndex() == 1 and f.midi._commandes[1] == 2  # les claviers suivent la piste
    f.basculer_prise()
    joueur.attendre(2.25)
    joueur.touche(1, 40)
    joueur.attendre(4)
    f.basculer_lecture()  # arrêter la lecture termine aussi la prise
    assert places(c, 1) == [(0, 8)] and notes(c) == [(2, 4, 40)] and not f.prise.isChecked()
    f.changer_mode("grille")
    assert f.canal.isEnabled() and f.midi._commandes[1] == f.config.midi_canal
    assert f.prise.isHidden() and not f.style_.isHidden()


def test_ecrire_pas_a_pas(c, p, joueur):  # noqa: F811
    c.pas[1].click()
    p.curseur = (c.edition.morceau.pistes[0].id, T)
    for n in (60, 64, 67):
        joueur.touche(1, n)
    for n in (60, 64):
        joueur.touche(0, n)
    assert p.curseur[1] == T
    joueur.touche(0, 67)
    c.edition.regler_valeur(base=T // 2)
    joueur.touche(1, 72, 0.9)
    joueur.touche(0, 72)
    m = c.edition.morceau
    ecrites = [(n.debut / T, n.duree / T, n.note) for n in m.boucles[0].notes]
    assert ecrites == [(1, 1, 60), (1, 1, 64), (1, 1, 67), (2, 0.5, 72)] and p.curseur[1] == 2.5 * T
    assert m.boucles[0].notes[-1].level == pytest.approx(0.9)
    QTest.keyClick(p, K.Key_Backspace)
    QTest.keyClick(p, K.Key_Backspace)  # l'accord s'efface d'un coup
    assert not c.edition.morceau.boucles[0].notes and p.curseur[1] == T
    c.pas[0].click()
    joueur.touche(1, 60)
    assert not c.edition.morceau.boucles[0].notes


def test_caler_des_notes(c):
    creer(c)
    b = c.edition.boucle
    c.edition.composition.changer(c.edition.morceau.changer_notes(b, neuves=[NoteBoucle(50, 40, 60), NoteBoucle(380, 10, 62)]))
    c.edition.choisir_notes({(b, n) for n in c.edition.morceau.boucle(b).notes})
    c.rouleau.setFocus()
    QTest.keyClick(c.rouleau, K.Key_Q)
    assert notes(c) == [(1, 1, 60), (3, 1, 62)]


# Accords


def bande(v, t):
    """Point de la bande des accords, dans l'arrangement ou le piano roll."""
    return QPointF(v.x(t * T) + 3, v.REGLE + 10).toPoint()


def accords(c):
    return [(a.debut / T, a.texte) for a in c.edition.morceau.accords]


def taper(vue, texte, touche=K.Key_Return):
    assert vue.saisie.isVisible()
    vue.saisie.setText(texte)
    QTest.keyClick(vue.saisie, touche)


def test_ecrire_des_accords_dans_l_arrangement(c):
    a = c.arrangement
    QTest.mouseClick(a.viewport(), G, RIEN, bande(a, 5))
    taper(a, "Dm7", K.Key_Tab)
    taper(a, "G7", K.Key_Tab)  # la mesure suivante
    taper(a, "C^7")
    assert accords(c) == [(4, "D-7"), (8, "G7"), (12, "C^7")] and not a.saisie.isVisible()
    QTest.mouseClick(a.viewport(), G, RIEN, bande(a, 10.3))  # la mesure a déjà le sien : au temps
    taper(a, "H7")
    assert a.saisie.isVisible() and "Accord inconnu" in c.aide.text()
    taper(a, "Db7")
    assert (10, "Db7") in accords(c)
    QTest.mouseClick(a.viewport(), G, RIEN, bande(a, 4))
    assert a.saisie.text() == "D-7"
    taper(a, "")
    assert (4, "D-7") not in accords(c)
    c.edition.composition.annuler()
    assert (4, "D-7") in accords(c)


def test_accords_du_passage_dans_l_editeur(c):
    clip, ed, r = creer(c, 4), c.edition, c.rouleau
    ed.composition.changer(ed.morceau.etirer([clip.id], 4 * T))
    ed.ecrire_accords(0, "C^7 | % | F7")
    vus = lambda: [(d / T, p.texte) for d, _, p in r.accords()]  # noqa: E731
    assert vus() == [(0, "C^7")]
    QTest.mouseClick(c.arrangement.viewport(), G, RIEN, case(c.arrangement, 9).toPoint())  # la répétition
    assert vus() == [(0, "F7")] and ed.origine == 8 * T
    QTest.mouseClick(r.viewport(), G, RIEN, bande(r, 2))
    taper(r, "Bb7")
    assert (10, "Bb7") in accords(c) and vus() == [(0, "F7"), (2, "Bb7")]
    ed.suivre_passage(5 * T)  # la lecture revient au premier passage
    assert vus() == [(0, "C^7")]
    c.placer_tete(None)
    couleur = c.fenetre.clavier._couleur
    assert [couleur.role(n) for n in (60, 62, 61)] == [2, 1, 0]
    c.harmonie.click()
    c.placer_tete(None)
    assert c.fenetre.clavier._couleur is None


def test_ecrire_des_accords_sur_la_partition(c, p):
    sur = lambda t: QPointF(ou(p, 0, t, 40).x(), next(s.y for s in p.systemes for k, *_ in s.mesures if k == t // 4) + 8).toPoint()  # noqa: E731
    QTest.mouseClick(p, G, RIEN, sur(6))
    taper(p, "D-7 G7 | C^7")
    assert accords(c) == [(4, "D-7"), (6, "G7"), (8, "C^7")]
    QTest.mouseClick(p, G, RIEN, sur(6))
    assert p.saisie.text() == "G7"
    QTest.keyClick(p.saisie, K.Key_Escape)
    c.fenetre.show()
    QTest.mouseMove(p, ou(p, 0, 4, 38).toPoint())
    assert c.aide.text().startswith("fa3 : tierce mineure de D–7")
    assert not c.edition.morceau.clips  # aucune note écrite par ces clics


def test_reprendre_la_grille(c, monkeypatch):
    from PyQt6.QtWidgets import QMenu

    def choisir(debut):
        def exec_(menu, *_):
            sous = [x for a in menu.actions() if a.menu() for x in a.menu().actions()]
            next(a for a in [*menu.actions(), *sous] if a.text().startswith(debut)).trigger()

        monkeypatch.setattr(QMenu, "exec", exec_)

    choisir("Reprendre les accords")
    a = c.arrangement
    QTest.mouseClick(a.viewport(), D, RIEN, bande(a, 0))
    grille = c.fenetre.pilote.grille
    assert accords(c)[0] == (0, grille.mesures[0].accords[0][1].texte) and len(accords(c)) > 4
    choisir("Mineur mélodique")
    QTest.mouseClick(a.viewport(), D, RIEN, bande(a, 0))
    assert c.edition.morceau.accords[0].gamme == "mineur mélodique"
    choisir("Effacer tous")
    QTest.mouseClick(a.viewport(), D, RIEN, bande(a, 0))
    assert accords(c) == []


# Boucles sur la partition


def trait(p, t, piste=0, fin=False):
    """Point du trait de couleur des boucles à l'instant t."""
    i = next(i for i, x in enumerate(p.portees) if x.piste is p.morceau.pistes[piste])
    s, x = next((s, x) for s in p.systemes if (x := p._abscisse(s, round(t * T), fin)) is not None)
    return QPointF(x + (-3 if fin else 9), s.dessus[i] - 0.4 * p.e - 4)


def test_faire_une_boucle_et_la_repeter_sur_la_partition(c, p):
    for t, pas in ((0, 37), (1, 38), (2, 39), (3, 40)):
        QTest.mouseClick(p, G, RIEN, ou(p, 0, t, pas).toPoint())
    p.viser(c.edition.piste, T)
    c.edition.choisir_notes(())
    c.fenetre._faire_boucle()
    clip, = c.edition.clips
    assert places(c) == [(0, 4)]
    tirer(p, trait(p, 4, fin=True), trait(p, 7, fin=True), trait(p, 12, fin=True))
    assert places(c) == [(0, 12)] and [n[0] for n in morceau_joue(c)] == list(range(12))
    assert c.edition.clips == {clip}
    QTest.mouseClick(p, G, RIEN, ou(p, 0, 9, 45).toPoint())  # écrire dans une répétition change la boucle
    assert not c.edition.clips and [n[0] for n in morceau_joue(c) if n[2] == 77] == [1, 5, 9]
    tirer(p, trait(p, 12, fin=True), trait(p, 2, fin=True))
    assert places(c) == [(0, 2)]


def test_deplacer_copier_supprimer_une_boucle_sur_la_partition(c, p):
    QTest.mouseDClick(p, G, RIEN, trait(p, 4).toPoint())
    assert places(c) == [(4, 4)] and len(c.edition.clips) == 1
    tirer(p, trait(p, 5), trait(p, 10), trait(p, 13))
    assert places(c) == [(12, 4)]
    tirer(p, trait(p, 13), trait(p, 6), trait(p, 1), touches=MAJ)
    assert places(c) == [(0, 4), (12, 4)] and len(c.edition.morceau.boucles) == 1
    QTest.keyClick(p, K.Key_D, CTRL)
    assert places(c) == [(0, 4), (4, 4), (12, 4)]
    QTest.keyClick(p, K.Key_Delete)
    assert places(c) == [(0, 4), (12, 4)]
    QTest.mouseClick(p, G, RIEN, trait(p, 13).toPoint())
    QTest.keyClick(p, K.Key_C, CTRL)
    QTest.mouseClick(p, G, RIEN, trait(p, 9, 1).toPoint())  # dans le vide, sur la basse
    QTest.keyClick(p, K.Key_V, CTRL)
    assert places(c, 1) == [(8, 4)]


def test_changer_de_mode_garde_la_place(c, p):
    f, ed = c.fenetre, c.edition
    for t in (0, 40):
        QTest.mouseClick(p, G, RIEN, ou(p, 0, t, 38).toPoint()) if t == 0 else ed.composition.changer(
            ed.morceau.nouvelle_boucle(ed.piste, t * T)[0])
    p.viser(ed.piste, 41 * T)
    f.changer_mode("boucles")
    QTest.qWait(20)
    clip = ed.morceau.clip_a(ed.piste, 41 * T)
    assert ed.clips == {clip.id} and ed.boucle == clip.boucle
    a = c.arrangement
    assert a.GAUCHE <= a.x(41 * T) <= a.viewport().width()
    QTest.mouseClick(a.viewport(), G, RIEN, QPointF(a.x(43 * T), a._y(0) + 35).toPoint())
    f.changer_mode("partition")
    QTest.qWait(20)
    assert p.curseur == (ed.piste, 40 * T) and ed.clips == {clip.id}
    s, _ = p._ou_est(40 * T)
    assert p.visibleRegion().boundingRect().intersects(QRectF(0, s.y + 30, 50, s.hauteur - 60).toRect())
    QTest.mouseDClick(p, G, RIEN, trait(p, 41).toPoint())  # éditer la boucle : retour au piano roll
    assert f.mode == "boucles" and ed.boucle == clip.boucle


def test_supprimer_des_notes_n_efface_pas_la_boucle(c, p):
    creer_clip = c.edition.actions.nouvelle_boucle
    creer_clip(c.edition.piste, 0)
    QTest.mouseClick(p, G, RIEN, ou(p, 0, 0, 38).toPoint())
    for _ in range(3):
        QTest.keyClick(p, K.Key_Delete)
    assert places(c) == [(0, 4)] and notes(c) == []


# Une autre piste que celle de la boucle ouverte


def peindre(c):
    """Dessine tout, comme le fait le minuteur de la fenêtre."""
    QApplication.processEvents()
    c.fenetre.grab()
    c.placer_tete(None)


@pytest.mark.parametrize("vue", [0, 1], ids=["rouleau", "portee"])
@pytest.mark.parametrize("piste", [1, 2], ids=["basse", "batterie"])
def test_double_clic_sur_une_autre_piste_que_celle_de_la_boucle_ouverte(c, vue, piste):
    clip, ed = creer(c, 4), c.edition
    ed.ecrire_accords(0, "C^7 | F7")
    c.vues[vue].click()
    peindre(c)
    m = ed.morceau
    for place in (case(c.arrangement, 1, piste), QPointF(20, c.arrangement._y(piste) + 20)):  # la ligne vide, puis son nom
        ed.choisir_clips([clip.id])
        QTest.mouseClick(c.arrangement.viewport(), G, RIEN, place.toPoint())
        peindre(c)
        assert ed.piste == m.pistes[piste].id and ed.boucle == clip.boucle  # le piano reste ouvert
        assert ed.piste_boucle == m.pistes[0].id and ed.origine == 4 * T and not c.rouleau.batterie
        ed.suivre_passage(5 * T)
        assert ed.extrait().pistes[0].id == m.pistes[0].id
    neuf = creer(c, 1, piste)
    peindre(c)
    assert neuf.piste == ed.piste == ed.piste_boucle and ed.boucle == neuf.boucle != clip.boucle


def test_ecrire_dans_la_boucle_ramene_a_sa_piste(c):
    creer(c)
    ed = c.edition
    QTest.mouseClick(c.arrangement.viewport(), G, RIEN, case(c.arrangement, 1, 2).toPoint())
    assert ed.est_batterie(ed.piste)
    c.fenetre.joues.clear()
    tirer(c.rouleau, point(c.rouleau, 1, 60))
    assert ed.piste == ed.morceau.pistes[0].id and notes(c) == [(1, 1, 60)]
    assert {canal for _, canal, _ in c.fenetre.joues} == {ed.morceau.pistes[0].canal}
