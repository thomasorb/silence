import json

import numpy as np
import pytest
import soundfile

from silence.audio import noyau
from silence.catalogue import Catalogue
from silence.instrument import EntreeAudio, Instrument, Param, SortieAudio, noyau as marquer
from silence.rack import ErreurRack, Rack
from silence.sons import BATTERIE, son_fourni

SR = 48000


def jouer(rack, note, level=0.8, debut=0, fin=None, canal=1):
    rack.moteur.envoyer(noyau.SOURCE_PILOTE, 1, canal, note, level, debut)
    if fin is not None:
        rack.moteur.envoyer(noyau.SOURCE_PILOTE, 0, canal, note, 0, fin)


def brancher(rack, type_, sortie="sortie", **reglages):
    a, fin = rack.ajouter(type_), rack.ajouter("sortie")
    for cle, valeur in reglages.items():
        a.regler(cle, valeur)
    a.positions[:] = a.cibles
    droite = "sortie_droite" if sortie == "sortie_gauche" else sortie
    rack.relier(a.id, sortie, fin.id, "entree_gauche")
    rack.relier(a.id, droite, fin.id, "entree_droite")
    return a


def test_synthe_note_juste_et_enveloppe(rack):
    brancher(rack, "synthe", onde=2, attaque=0.01, declin=0.05, soutien=0.5, relache=0.05, volume=1)
    jouer(rack, 69, 0.8, debut=4800, fin=52800)
    y = rack.calculer(2)[:, 0]
    assert np.abs(y[:4800]).max() < 1e-9  # rien avant la note, à l'échantillon près
    tenu = y[24000:48000]
    assert np.argmax(np.abs(np.fft.rfft(tenu))) == 220  # 440 Hz sur une demi-seconde
    assert tenu.max() == pytest.approx(0.8 * 0.5 * 0.5, rel=0.01)  # level x soutien x gain
    assert np.abs(y[72000:]).max() < 1e-4


@pytest.mark.parametrize("onde", [0, 1, 2])
def test_ondes_bornees_et_centrees(rack, onde):
    brancher(rack, "synthe", onde=onde, soutien=1, volume=1)
    jouer(rack, 57, 1.0)
    y = rack.calculer(1)[24000:, 0]
    assert 0.45 < np.abs(y).max() < 0.56
    assert abs(y.mean()) < 1e-3


def test_resultat_independant_de_la_taille_de_bloc(tmp_path):
    rendus = []
    for bloc in (64, 256, 1024):
        r = Rack(Catalogue(tmp_path))
        brancher(r, "synthe")
        for i, note in enumerate((48, 60, 64)):
            jouer(r, note, debut=1000 * i + 7, fin=20000)
        rendus.append(r.calculer(0.512, bloc=bloc))
    assert np.array_equal(rendus[0], rendus[1]) and np.array_equal(rendus[0], rendus[2])


def test_polyphonie_canal_et_pedale(rack):
    a = brancher(rack, "synthe")
    a.canal = 2
    rack.publier()
    for note in range(60, 72):  # douze notes pour huit voix
        jouer(rack, note, canal=2)
    jouer(rack, 40, canal=3)  # autre canal : ignorée
    rack.calculer(0.1)
    notes = {a.z[v * 6] for v in range(8)}
    assert notes == set(range(64, 72))
    rack.moteur.envoyer(1, 2, 2, 64, 1.0)
    rack.moteur.envoyer(1, 0, 2, 71, 0)
    rack.calculer(0.1)
    porte = {a.z[v * 6]: a.z[v * 6 + 2] for v in range(8)}
    assert porte[71] == 2  # relâchée, mais tenue par la pédale
    rack.moteur.envoyer(1, 2, 2, 64, 0.0)
    rack.calculer(0.1)
    assert {a.z[v * 6]: a.z[v * 6 + 2] for v in range(8)}[71] == 0


def test_arret_du_pilote_relache_et_oublie(rack):
    a = brancher(rack, "synthe", relache=0.01)
    jouer(rack, 60)
    jouer(rack, 72, debut=SR)
    rack.calculer(0.2)
    rack.moteur.annuler_notes()
    y = rack.calculer(1.5)
    assert np.abs(y[SR // 2:]).max() == 0
    assert not a.z[:48].reshape(8, 6)[:, 3].any()


def test_batterie(rack):
    a = brancher(rack, "sampleur", "sortie_gauche")
    for i, (_, note, _) in enumerate(BATTERIE):
        jouer(rack, note, 1.0, debut=i * SR // 4, canal=10)
    y = rack.calculer(3.5)
    for i in range(12):
        assert np.abs(y[i * SR // 4:i * SR // 4 + 2000]).max() > 0.02
    assert len(a.classe.params) == 12 * 9 + 2
    assert a.classe.params[2].groupe.startswith("Son 1")


def test_charleston_fermee_coupe_ouverte(rack):
    a = brancher(rack, "sampleur", "sortie_gauche")
    jouer(rack, 46, 1.0, canal=10)
    rack.calculer(0.1)
    jouer(rack, 42, 1.0, debut=rack.moteur.position, canal=10)
    rack.calculer(0.02)
    assert a.z[5 * 6 + 2] == 0 and a.z[3 * 6 + 2] == 1


@pytest.mark.parametrize("extension", ["wav", "mp3"])
def test_charger_un_son(rack, tmp_path, extension):
    chemin = tmp_path / f"son.{extension}"
    soundfile.write(chemin, 0.5 * np.sin(2 * np.pi * 1000 * np.arange(22050) / 44100), 44100)
    a = brancher(rack, "sampleur", "sortie_gauche", volume_1=1, volume_general=1, panoramique_1=0)
    assert rack.charger_fichier(a.id, "fichier_1", chemin) == ""
    jouer(rack, 36, 1.0, canal=10)
    y = rack.calculer(0.4)[4800:14400, 0]
    assert np.argmax(np.abs(np.fft.rfft(y))) == pytest.approx(200, abs=1)  # toujours 1000 Hz à 48 kHz
    assert np.abs(y).max() == pytest.approx(0.5, abs=0.05)
    assert "introuvable" in rack.charger_fichier(a.id, "fichier_1", tmp_path / "absent.wav")


def test_sons_fournis():
    for nom, _, _ in BATTERIE:
        son = son_fourni(nom)
        assert np.abs(son).max() == pytest.approx(0.9) and son[-1] == 0


def impulsion(rack, type_, **reglages):
    """Envoie une impulsion dans un effet par l'entrée de la carte son."""
    entree, effet, fin = rack.ajouter("entree"), rack.ajouter(type_), rack.ajouter("sortie")
    for cle, valeur in reglages.items():
        effet.regler(cle, valeur)
    effet.positions[:] = effet.cibles
    suffixe = "_1" if type_ == "melangeur" else ""
    for cote in ("gauche", "droite"):
        rack.relier(entree.id, f"sortie_{cote}", effet.id, f"entree_{cote}{suffixe}")
        rack.relier(effet.id, f"sortie_{cote}", fin.id, f"entree_{cote}")
    rack.calculer(0.5)
    rack.moteur.etat.capture[0, 0] = 0.5
    un = rack.calculer(256 / SR)
    rack.moteur.etat.capture[:] = 0
    return np.concatenate([un, rack.calculer(2)])


def test_delay(rack):
    y = impulsion(rack, "delay", temps=0.25, retour=0.5, mix=0.5)
    assert y[0, 0] == pytest.approx(0.25, abs=0.01)
    assert np.argmax(np.abs(y[100:, 0])) + 100 == pytest.approx(12000, abs=2)
    assert np.argmax(np.abs(y[100:, 1])) + 100 == pytest.approx(24000, abs=3)  # rebond à droite


def test_reverb_s_eteint(rack):
    y = impulsion(rack, "reverb", taille=0.5, mix=1)
    assert 0 < np.abs(y[60000:]).max() < np.abs(y[2000:20000]).max() / 5


def test_melangeur_neutre_au_centre(rack):
    assert impulsion(rack, "melangeur", volume_1=1)[0] == pytest.approx([0.5, 0], abs=1e-3)


class Explosif(Instrument):
    entree = EntreeAudio()
    sortie = SortieAudio()
    gain = Param("Gain", 1, 0, 2, cv=True)

    @marquer
    def calcule(e, s, p, z, m, ev, n, sr):
        for i in range(n):
            z[0] = z[0] * 1e30 + p[0]
            s[0, i] = z[0] if e[0, i] == 0 else 0.0

    taille_etat = 1


def test_calcul_divergent_ne_contamine_rien(rack):
    rack.catalogue._classes["explosif"] = Explosif
    brancher(rack, "explosif")
    synthe = rack.ajouter("synthe")
    rack.relier(synthe.id, "sortie", rack.appareils[1].id, "entree_gauche")
    y = rack.calculer(0.2)
    assert np.isfinite(y).all() and np.abs(y).max() <= 1
    assert rack.moteur.etat.mesures[noyau.M_REPARATIONS] > 0


def test_limiteur(rack):
    a = brancher(rack, "synthe", onde=0, soutien=1, volume=1)
    for i in range(8):
        jouer(rack, 48 + i, 1.0)
        rack.relier(a.id, "sortie", rack.appareils[1].id, "entree_gauche")
    y = rack.calculer(1)
    assert 0.9 < np.abs(y).max() <= 0.98 + 1e-12


def test_cv_deplace_le_bouton(rack):
    a = brancher(rack, "synthe", onde=2, soutien=1, volume=0.25)
    cv = rack.ajouter("notes_cv")
    rack.relier(cv.id, "level", a.id, "cv_volume")
    jouer(rack, 69, 0.5)
    y = rack.calculer(1)[24000:, 0]
    assert y.max() == pytest.approx((0.25 + 0.5) * 0.5 * 0.5, rel=0.02)


def test_boucle_de_cables(rack):
    d = rack.ajouter("delay")
    rack.relier(d.id, "sortie_gauche", d.id, "entree_gauche")
    autre = rack.ajouter("reverb")
    rack.relier(d.id, "sortie_gauche", autre.id, "entree_gauche")
    rack.relier(autre.id, "sortie_gauche", d.id, "entree_droite")
    assert np.isfinite(rack.calculer(0.5)).all()


def test_sauvegarde(rack, tmp_path):
    a = brancher(rack, "synthe", attaque=0.5, onde=0)
    a.canal = 4
    rack.charger_fichier(rack.ajouter("sampleur").id, "fichier_3", "silence:crash")
    fichier = tmp_path / "essai.silence"
    rack.enregistrer(fichier)
    autre = Rack(rack.catalogue)
    assert autre.depuis_dict(json.loads(fichier.read_text())) == []
    assert autre.vers_dict() == rack.vers_dict()
    assert autre.appareils[0].valeur("attaque") == pytest.approx(0.5)
    contenu = rack.vers_dict()
    contenu["appareils"][0]["type"] = "perso:disparu"
    assert any("disparu" in p for p in autre.depuis_dict(contenu))
    with pytest.raises(ErreurRack):
        autre.depuis_dict({"n'importe": "quoi"})


def test_instrument_reecrit_dans_la_meme_seconde(tmp_path):
    catalogue = Catalogue(tmp_path)
    for valeur in (0.3, 0.5, 0.4):
        catalogue.enregistrer({"nom": "Fixe", "noeuds": [{"id": "c", "type": "constante", "reglages": {"valeur": valeur}},
                                                         {"id": "f", "type": "sortie_audio", "reglages": {}}],
                               "fils": [["c", "sortie", "f", "entree"]]}, "perso:fixe")
        assert catalogue.schema("perso:fixe")["noeuds"][0]["reglages"]["valeur"] == valeur


def test_un_projet_emporte_ses_instruments(rack, tmp_path):
    def gain(valeur):
        return {"nom": "Fixe", "noeuds": [{"id": "c", "type": "constante", "reglages": {"valeur": valeur}},
                                          {"id": "f", "type": "sortie_audio", "reglages": {"nom": "Sortie"}}],
                "fils": [["c", "sortie", "f", "entree"]]}
    type_ = rack.catalogue.enregistrer(gain(0.25))
    brancher(rack, type_)
    fichier = tmp_path / "essai.silence"
    rack.enregistrer(fichier)
    contenu = json.loads(fichier.read_text())
    assert list(contenu["instruments"]) == [type_]
    ailleurs = Rack(Catalogue(tmp_path / "ailleurs"))
    assert ailleurs.depuis_dict(contenu) == []
    assert ailleurs.calculer(0.1)[-1, 0] == pytest.approx(0.25, abs=1e-3)
    # déjà là : le sien reste
    ailleurs.catalogue.enregistrer(gain(0.5), type_)
    assert ailleurs.depuis_dict(contenu) == [] and ailleurs.calculer(0.1)[-1, 0] == pytest.approx(0.5, abs=1e-3)
    # un projet abîmé, ou qui vise hors du dossier
    contenu["instruments"] = {"perso:../mal": gain(1), "synthe": gain(1), "perso:vide": {"noeuds": []}, "perso:faux": "print()"}
    assert len([p for p in ailleurs.depuis_dict(contenu) if p.startswith("Instrument ignoré")]) == 4
    assert [f.name for f in (tmp_path / "ailleurs").glob("*.py")] == ["fixe.py"] and not list(tmp_path.glob("*.py"))


def test_retirer_libere_les_cables(rack):
    for _ in range(3):
        a = brancher(rack, "synthe")
        rack.retirer(a.id)
        rack.retirer(rack.appareils[0].id)
    assert rack.cables == [] and len(rack._cases_libres) == noyau.MAX_CABLES
    with pytest.raises(ErreurRack):
        rack.relier(1, "x", 2, "y")


def test_types_interdits(rack):
    for type_ in ("perso:../../etc/passwd", "perso:", "inconnu"):
        with pytest.raises(ErreurRack):
            rack.ajouter(type_)


def test_courbes_des_boutons():
    p = Param("Temps", 0.1, 0.001, 10, unite="s", courbe="log")
    for v in (0.001, 0.1, 10):
        assert p.vers_valeur(p.vers_position(v)) == pytest.approx(v)
    assert p.texte(0.05) == "50 ms"
    with pytest.raises(ValueError):
        Param("Faux", 0.5, 0, 1, courbe="log")
