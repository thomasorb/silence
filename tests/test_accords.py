import pytest

from silence.pilote.composition import PAR_TEMPS as T
from silence.pilote.composition import AccordPose, Morceau, NoteBoucle, morceau_de_depart
from silence.pilote.grille import ErreurGrille, lire_texte
from silence.pilote.harmonie import couleur_de, notes_ecrites


@pytest.mark.parametrize("qualite, attendu", [
    ("", {0, 4, 7}), ("-", {0, 3, 7}), ("7", {0, 4, 7, 10}), ("^7", {0, 4, 7, 11}), ("-7", {0, 3, 7, 10}), ("h7", {0, 3, 6, 10}),
    ("o7", {0, 3, 6, 9}), ("o", {0, 3, 6}), ("+", {0, 4, 8}), ("6", {0, 4, 7, 9}), ("69", {0, 4, 7, 9, 2}), ("9", {0, 4, 7, 10, 2}),
    ("7b9", {0, 4, 7, 10, 1}), ("7#11", {0, 4, 7, 10, 6}), ("13", {0, 4, 7, 10, 2, 9}), ("7b13", {0, 4, 7, 10, 8}), ("sus", {0, 5, 7}),
    ("7sus", {0, 5, 7, 10}), ("sus2", {0, 2, 7}), ("add9", {0, 4, 7, 2}), ("5", {0, 7}), ("-^7", {0, 3, 7, 11}), ("7alt", {0, 4, 8, 10})])
def test_notes_de_l_accord(qualite, attendu):
    assert notes_ecrites(qualite) == attendu


@pytest.mark.parametrize("accord, armure, nom", [
    ("C^7", 0, "majeur"), ("D-7", 0, "dorien"), ("E-7", 0, "phrygien"), ("F^7", 0, "lydien"), ("G7", 0, "mixolydien"),
    ("A-7", 0, "mineur naturel"), ("Bh7", 0, "locrien"), ("E7", 0, "phrygien majeur"), ("D7", 0, "mixolydien"), ("Bb^7", 0, "lydien"),
    ("E-7", 1, "mineur naturel"), ("A7b9", -1, "phrygien majeur"), ("C7b9", 0, "demi-ton ton"), ("C7alt", 0, "altéré")])
def test_gamme_selon_le_ton(accord, armure, nom):
    assert couleur_de(accord, armure).nom == nom


def test_couleur():
    c = couleur_de("Dm7", 0)
    assert [c.role(n) for n in (62, 64, 65, 66, 69, 72)] == [2, 1, 2, 0, 2, 2]
    assert c.degre(65) == "tierce mineure" and c.degre(76) == "neuvième"
    assert couleur_de("C7#9").degre(63) == "neuvième augmentée" and couleur_de("Bo7").degre(68) == "septième diminuée"
    assert couleur_de("D-7", 0, "mineur mélodique").role(61) == 1
    assert couleur_de("N.C.") is None and couleur_de("G7/F#").role(66) == 2


def test_un_accord_dure_jusqu_au_suivant():
    m, suite = Morceau().ecrire_accords(0, "Dm7")
    m, _ = m.ecrire_accords(10 * T, "G7")
    assert suite == 4 * T and [(a.debut, a.texte) for a in m.accords] == [(0, "D-7"), (10 * T, "G7")]
    assert m.accord_a(9 * T).texte == "D-7" and m.accord_a(10 * T).texte == "G7" and Morceau().accord_a(0) is None
    assert [(d // T, f // T, a.texte) for d, f, a in m.harmonies(8 * T, 16 * T)] == [(8, 10, "D-7"), (10, 16, "G7")]
    assert m.fin == 4 * T and m.fin_ecrite == 12 * T
    m, _ = m.ecrire_accords(10 * T, "")
    assert m.accord_a(11 * T).texte == "D-7"


def test_ecrire_une_suite():
    m, suite = Morceau().ecrire_accords(5 * T, "D-7 G7 | C^7 | % | nc")
    assert suite == 20 * T
    assert [(a.debut // T, a.texte) for a in m.accords] == [(4, "D-7"), (6, "G7"), (8, "C^7"), (16, "N.C.")]
    m, _ = m.ecrire_accords(8 * T, "E-7 A7")
    assert [(a.debut // T, a.texte) for a in m.accords] == [(4, "D-7"), (6, "G7"), (8, "E-7"), (10, "A7"), (16, "N.C.")]
    with pytest.raises(ErreurGrille):
        m.ecrire_accords(0, "H7")


def test_accords_d_une_grille():
    m = Morceau().accords_de_grille(lire_texte("| F7 | Bb7 F7 |"), 4 * T)
    assert [(a.debut // T, a.texte) for a in m.accords] == [(4, "F7"), (8, "Bb7"), (10, "F7")]


def test_extrait_montre_les_accords_du_passage():
    m = morceau_de_depart()
    p = m.pistes[0].id
    m, clip = m.nouvelle_boucle(p, 4 * T)
    m = m.etirer([clip], 4 * T)
    m, _ = m.ecrire_accords(0, "C^7 | % | F7 Bb7")
    b = m.clip(clip).boucle
    assert m.extrait(b, p, 4 * T).accords == (AccordPose(0, "C^7", tenu=True),)
    assert [(a.debut // T, a.texte, a.tenu) for a in m.extrait(b, p, 8 * T).accords] == [(0, "F7", False), (2, "Bb7", False)]
    assert m.extrait(b, p).accords == ()


def test_accords_enregistres():
    m, _ = morceau_de_depart().ecrire_accords(0, "D-7 | G7")
    m = m.poser_accords(0, 1, [AccordPose(0, "D-7", "phrygien")])
    d = m.vers_dict()
    assert Morceau.depuis_dict(d).accords == m.accords
    d["accords"].append([T, "n'importe quoi", ""])
    assert Morceau.depuis_dict(d).accords == m.accords
    del d["accords"]
    assert Morceau.depuis_dict(d).accords == ()


def test_faire_une_boucle_d_un_passage():
    m = morceau_de_depart()
    p = m.pistes[0].id
    for t in range(12):
        m, _, _ = m.ecrire(p, t * T, T, 60 + t)
    avant = [(e.debut, e.fin, e.note.note) for e, _ in m.a_jouer(0, 99 * T)]
    m, clip = m.boucler(p, 4 * T, 8 * T)
    assert sorted((e.debut, e.fin, e.note.note) for e, _ in m.a_jouer(0, 99 * T)) == avant  # rien ne change à l'oreille
    c = m.clip(clip)
    assert (c.debut, c.fin) == (4 * T, 8 * T) and [n.debut for n in m.boucle(c.boucle).notes] == [0, T, 2 * T, 3 * T]
    assert m.boucler(p, 4 * T, 8 * T) == (m, clip)
    m, c = m.boucler(p, 20 * T, 24 * T)  # dans le vide : une boucle vide à remplir
    assert m.boucle(m.clip(c).boucle).notes == ()
    m, _ = m.nouvelle_boucle(p, 40 * T)
    m = m.changer_notes(m.clips[-1].boucle, neuves=[NoteBoucle(3 * T, 4 * T, 60)])
    m, c = m.boucler(p, 40 * T, 48 * T)
    assert [n.fin for n in m.boucle(m.clip(c).boucle).notes] == [4 * T]  # comme on l'entendait, coupée au bord
