import os
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest
from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QWidget

from silence.interface import theme
from silence.interface.boite import ChoixListe
from silence.interface.bouton import Bouton
from silence.interface.fenetre import Fenetre
from silence.interface.secours import Secours


@pytest.fixture(scope="session")
def app():
    a = QApplication.instance() or QApplication([])
    theme.appliquer(a)
    return a


@pytest.fixture
def fenetre(app, tmp_path):
    f = Fenetre(tmp_path / "instruments", tmp_path / "grilles.json", tmp_path / "audio.json")
    f.show()
    app.processEvents()
    yield f
    f._modifie = False
    f.close()
    app.processEvents()


def appareil(f, nom):
    return next(a for a in f.rack.appareils if a.nom == nom)


def glisser(depart, arrivee):
    """Tire de la prise `depart` à la prise `arrivee`, ou à un point du rack."""
    QTest.mousePress(depart, Qt.MouseButton.LeftButton, pos=QPoint(33, 14))
    vue = depart.boite.parent()
    but = arrivee if isinstance(arrivee, QPoint) else arrivee.centre(vue).toPoint()
    ou = depart.mapFrom(vue, but)
    QTest.mouseMove(depart, ou)
    QTest.mouseRelease(depart, Qt.MouseButton.LeftButton, pos=ou)


def test_chaque_reglage_a_son_bouton(fenetre):
    for a in fenetre.rack.appareils:
        reglages = fenetre.vue.boites[a.id].facade.reglages
        assert set(reglages) == {p.cle for p in a.classe.params}
        assert all(isinstance(w, (Bouton, ChoixListe)) for w in reglages.values())


def test_tourner_un_bouton_regle_le_moteur(fenetre):
    a = appareil(fenetre, "Piano")
    b = fenetre.vue.boites[a.id].facade.reglages["volume"]
    avant = a.valeur("volume")
    QTest.mousePress(b, Qt.MouseButton.LeftButton, pos=QPoint(36, 41))
    QTest.mouseMove(b, QPoint(36, 21))
    QTest.mouseRelease(b, Qt.MouseButton.LeftButton, pos=QPoint(36, 21))
    assert a.valeur("volume") == pytest.approx(avant + 20 / 160)
    assert fenetre._modifie
    QTest.mouseDClick(b, Qt.MouseButton.LeftButton)
    assert a.valeur("volume") == 0.5


def test_tab_retourne_le_rack(fenetre):
    boite = next(iter(fenetre.vue.boites.values()))
    assert boite.facade.isVisible() and not boite.arriere.isVisible()
    QTest.keyClick(fenetre, Qt.Key.Key_Tab)
    assert boite.arriere.isVisible() and not boite.facade.isVisible() and fenetre.vue.calque.isVisible()
    QTest.keyClick(fenetre, Qt.Key.Key_Tab)
    assert boite.facade.isVisible()


def test_cabler_a_la_souris(fenetre):
    vue, rack = fenetre.vue, fenetre.rack
    fenetre.retourner()
    piano, melangeur = appareil(fenetre, "Piano"), appareil(fenetre, "Mélangeur")
    sortie = vue.prise(piano.id, "sortie", False)
    e1, e5 = (vue.prise(melangeur.id, f"entree_gauche_{i}", True) for i in (1, 5))
    cles = lambda: {c.cle for c in rack.cables}  # noqa: E731
    nombre = len(rack.cables)
    glisser(sortie, e5)
    assert (piano.id, "sortie", melangeur.id, "entree_gauche_5") in cles() and len(rack.cables) == nombre + 1
    e6 = vue.prise(melangeur.id, "entree_gauche_6", True)
    glisser(e5, e6)  # déplace le bout du câble
    assert (piano.id, "sortie", melangeur.id, "entree_gauche_6") in cles() and len(rack.cables) == nombre + 1
    glisser(e6, QPoint(600, 5))  # lâché dans le vide : débranché
    assert len(rack.cables) == nombre
    glisser(e1, e1)
    assert len(rack.cables) == nombre
    glisser(sortie, vue.prise(melangeur.id, "sortie_gauche", False))
    assert len(rack.cables) == nombre


def test_enregistrer_puis_rouvrir(fenetre, tmp_path):
    a = appareil(fenetre, "Reverb")
    a.regler("taille", 0.123)
    fenetre._grille_choisie(2)
    fenetre.tempo.setValue(99)
    fenetre.parties[10].click()
    fenetre.chemin = str(tmp_path / "essai.silence")
    assert fenetre._enregistrer()
    cables = [c.cle for c in fenetre.rack.cables]
    fenetre._grille_choisie(0)
    fenetre.rack.vider()
    assert fenetre.charger_projet(tmp_path / "essai.silence")
    assert appareil(fenetre, "Reverb").valeur("taille") == pytest.approx(0.123)
    assert [c.cle for c in fenetre.rack.cables] == cables
    p = fenetre.pilote
    assert (p.grille.titre, p.tempo, p.niveaux[10]) == ("Bossa en ré mineur", 99, 0) and fenetre.tempo.value() == 99
    assert not fenetre._modifie


def test_projet_illisible(fenetre, tmp_path):
    (tmp_path / "x.silence").write_text("[1, 2")
    assert not fenetre.charger_projet(tmp_path / "x.silence")
    assert "impossible" in fenetre.etat.text()


def test_importer_un_lien_ireal(fenetre):
    from test_pilote import lien

    fenetre._ajouter_grilles(lien("*A[T44C^7 |A-7 |D-7 |G7 Z", titre="Ma grille"))
    assert fenetre.titre.text() == "Ma grille" and fenetre.pilote.tempo == 120
    assert "Ma grille" in [f["titre"] for f in fenetre.bibliotheque.fiches]
    fenetre._ajouter_grilles("rien")
    assert "Aucun lien" in fenetre.etat.text()


def test_dupliquer_et_supprimer(fenetre):
    vue, rack = fenetre.vue, fenetre.rack
    piano = appareil(fenetre, "Piano")
    vue._essayer(lambda: vue._dupliquer(piano))
    assert len(rack.appareils) == 8 and rack.appareils[1].valeurs() == pytest.approx(piano.valeurs())
    vue._essayer(lambda: rack.retirer(piano.id))
    assert set(vue.boites) == {a.id for a in rack.appareils}


def test_calque_suit_les_prises(fenetre):
    """Les centres des prises servent à dessiner les câbles : ils doivent rester dans leur boîte."""
    fenetre.retourner()
    for b in fenetre.vue.boites.values():
        for p in b.arriere.prises.values():
            assert b.geometry().contains(p.centre(fenetre.vue).toPoint())
    assert isinstance(p.centre(fenetre.vue), QPointF)


# Éditeur


def editeur(fenetre, a):
    fenetre._editer(a)
    QApplication.processEvents()
    return fenetre._editeurs[a.id if a else None]


def test_synthe_reconstruit_dans_l_editeur_sonne_pareil(fenetre):
    from test_rack import jouer

    rack = fenetre.rack
    a = appareil(fenetre, "Piano")
    a.positions[:] = a.cibles

    def rendre():
        rack.moteur.etat.mesures[:] = 0
        for appareil_ in rack.appareils:
            appareil_.z[:] = 0
            appareil_.m[-1000000:] = appareil_.m[-1000000:] * (appareil_.type == "sampleur")
        rack.moteur.etat.maitre[:2] = 1
        jouer(rack, 60, 0.7, debut=100 + rack.moteur.position, fin=20000 + rack.moteur.position)
        return rack.calculer(0.6)

    rack.retirer(appareil(fenetre, "Reverb").id)
    rack.retirer(appareil(fenetre, "Delay").id)
    fenetre.vue.reconstruire()
    avant = rendre()
    e = editeur(fenetre, a)
    assert e.enregistrer(), e.message.text()
    neuf = next(x for x in rack.appareils if x.id == a.id)
    assert neuf.type == "perso:synthe_polyphonique_modifie" and neuf.nom == "Piano" and neuf.canal == 1
    apres = rendre()
    assert abs(avant).max() > 0.01
    assert apres == pytest.approx(avant, abs=1e-9)


def test_editeur_ajouter_relier_annuler(fenetre):
    e = editeur(fenetre, None)
    t = e.toile
    nombre = len(t.schema["noeuds"])
    filtre = t.ajouter("filtre")
    fil = next(f for f in t.fils if f.fil[0] == "n2")
    t.oter_fil(fil)
    t.relier("n2", "sortie", filtre, "entree")
    t.relier(filtre, "grave", "n4", "a")
    assert e._verifier() and len(t.schema["noeuds"]) == nombre + 1
    assert e.enregistrer(), e.message.text()
    assert any(a.nom == "Mon instrument" for a in fenetre.rack.appareils)
    for _ in range(3):
        t.annuler()
    assert len(t.schema["noeuds"]) == nombre and len(t.vues) == nombre
    t.retablir()
    assert len(t.schema["noeuds"]) == nombre + 1
    e.modifie = False


def test_editeur_montre_la_faute(fenetre):
    e = editeur(fenetre, None)
    e.toile.relier("n4", "sortie", "n8", "entree")  # une voix directement vers la sortie
    assert e.toile.fautif == "n8" and not e.envoyer.isEnabled() and "Somme des voix" in e.message.text()
    e.toile.annuler()
    assert e.toile.fautif is None and e.envoyer.isEnabled()
    e.modifie = False


def test_editeur_tirer_un_fil_a_la_souris(fenetre):
    e = editeur(fenetre, None)
    t = e.toile
    ou = lambda i, cle, entree: t.mapFromScene(t.vues[i].prise(cle, entree))  # noqa: E731
    gauche = Qt.MouseButton.LeftButton
    QTest.mousePress(t.viewport(), gauche, pos=ou("n1", "level", False))
    QTest.mouseMove(t.viewport(), ou("n7", "b", True))
    QTest.mouseRelease(t.viewport(), gauche, pos=ou("n7", "b", True))
    assert ["n1", "level", "n7", "b"] in t.schema["fils"]
    t.annuler()
    QTest.mousePress(t.viewport(), gauche, pos=ou("n7", "b", True))  # retire le fil du volume
    QTest.mouseMove(t.viewport(), QPoint(3, 3))
    QTest.mouseRelease(t.viewport(), gauche, pos=QPoint(3, 3))
    assert not t.est_branche("n7", "b")
    e.modifie = False


def test_tous_les_schemas_fournis_se_rangent(fenetre):
    from silence.interface.toile import ranger, se_chevauchent

    for type_ in ("synthe", "sampleur", "delay", "reverb", "melangeur"):
        s = fenetre.catalogue.schema(type_)
        ranger(s)
        assert not se_chevauchent(s)


def test_une_erreur_de_dessin_ne_ferme_pas_silence(app, monkeypatch, capsys):
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    secours = Secours()
    secours.installer()

    class Casse(QWidget):
        def paintEvent(self, e):
            raise ValueError("oups")

    vue = Casse()
    for _ in range(3):  # la même erreur à chaque image ne s'annonce qu'une fois
        vue.grab()
    QApplication.processEvents()
    assert secours.boite.isVisible() and "oups" in secours.boite.detailedText()
    assert capsys.readouterr().err.count("ValueError: oups") == 1
    secours.boite.close()


def test_un_exemple_s_ouvre_comme_une_copie(fenetre):
    from silence import exemples

    for action, (cle, titre) in zip(fenetre.menu_exemples.actions(), exemples.TITRES.items(), strict=True):
        assert action.text() == titre
        action.trigger()
        assert fenetre.chemin is None and not fenetre._modifie
        assert fenetre.windowTitle().startswith(titre)
        assert fenetre.pilote.composition.morceau.clips and fenetre.mode == "boucles"
    fenetre._nouveau()
    assert fenetre.windowTitle().startswith("Sans titre")
