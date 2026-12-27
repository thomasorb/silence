import pytest

from silence.pilote.composition import PAR_TEMPS as T
from silence.pilote.gravure import PERCUSSION, epeler, graver, hauteur_de, ligatures, son_de_batterie

LETTRES = "CDEFGAB"


def nom(h, armure=0):
    pas, alt = epeler(h, armure)
    return LETTRES[pas % 7] + {0: "", 1: "#", -1: "b", 2: "##", -2: "bb"}[alt] + str(pas // 7 - 1)


@pytest.mark.parametrize("hauteur, armure, attendu", [
    (60, 0, "C4"), (61, 0, "C#4"), (63, 0, "Eb4"), (66, 0, "F#4"), (68, 0, "G#4"), (70, 0, "Bb4"), (71, 0, "B4"),
    (61, -3, "Db4"), (66, -3, "Gb4"), (59, -6, "Cb4"), (65, 6, "E#4"), (60, 6, "B#3"), (71, -6, "Cb5")])
def test_epeler(hauteur, armure, attendu):
    assert nom(hauteur, armure) == attendu


@pytest.mark.parametrize("armure", range(-6, 7))
def test_chaque_note_se_relit(armure):
    from silence.pilote.gravure import _NATURELLES

    for h in range(12, 120):
        pas, alt = epeler(h, armure)
        assert 12 * (pas // 7) + _NATURELLES[pas % 7] + alt == h
    gamme = {hauteur_de(p, armure) % 12 for p in range(35, 42)}
    assert gamme == {(7 * q) % 12 for q in range(armure - 1, armure + 6)}
    assert all(epeler(hauteur_de(p, armure), armure)[0] == p for p in range(20, 50))


def rythme(notes, longueur=4, **options):
    """Durées écrites : « 4 », « 8. », « r2 », « 8t », avec ~ pour une liaison."""
    f = graver([(round(d * T), round((d + l) * T), h, i) for i, (d, l, h) in enumerate(notes)], 0, longueur * T, **options)
    assert sum(x.duree for x in f) == longueur * T
    return " ".join(("" if x.tetes else "r") + str(x.valeur) + "." * x.points + "t" * x.triolet
                    + "~" * any(t.liee for t in x.tetes) for x in f)


@pytest.mark.parametrize("notes, attendu", [
    ([], "r0"),
    ([(0, 4, 60)], "1"),
    ([(0, 1, 60), (1, 1, 62), (2, 2, 64)], "4 4 2"),
    ([(0, 1.5, 60), (1.5, .5, 62)], "4. 8 r2"),
    ([(0, .5, 60), (.5, 1, 62), (1.5, .5, 64)], "8 4 8 r2"),
    ([(0, 1 / 3, 60), (1 / 3, 1 / 3, 62), (2 / 3, 1 / 3, 64), (1, 1, 65)], "8t 8t 8t 4 r2"),
    ([(0, 2 / 3, 60), (2 / 3, 1 / 3, 64)], "4t 8t r4 r2"),
    ([(0, .75, 60), (.75, .25, 62)], "8. 16 r4 r2"),
    ([(1, 1, 60)], "r4 4 r2"),
    ([(3, 2, 60)], "r2 r4 4~"),
    ([(0, 2, 60), (1, 1, 64)], "4~ 4 r2"),  # la note tenue se lie sous la nouvelle
    ([(0.01, .92, 60), (1.02, .9, 62)], "4 4 r2"),  # un jeu un peu libre s'écrit simplement
    ([(.5, 1.5, 60)], "r8 4~ 8 r2"),
])
def test_rythme(notes, attendu):
    assert rythme(notes) == attendu


def test_rythme_au_hasard_remplit_toujours_la_mesure():
    import random

    h = random.Random(3)
    for _ in range(400):
        temps = h.choice((2, 3, 4, 5, 7))
        notes = [(h.uniform(0, temps), h.uniform(0.02, 3), h.randint(30, 90)) for _ in range(h.randint(0, 8))]
        rythme(notes, temps)
        rythme(notes, temps, batterie=True)


def test_alterations_dans_la_mesure():
    f = graver([(i * T, (i + 1) * T, h, i) for i, h in enumerate((66, 66, 65, 78))], 0, 4 * T)
    assert [x.tetes[0].signe for x in f] == [True, False, True, True]
    f = graver([(0, T, 66, 0), (T, 2 * T, 65, 1)], 0, 4 * T, armure=1)
    assert [x.tetes[0].signe for x in f[:2]] == [False, True]


def test_liaison_par_dessus_la_barre():
    note = [(3 * T, 6 * T, 61, "n")]
    avant, apres = graver(note, 0, 4 * T)[-1].tetes[0], graver(note, 4 * T, 8 * T)[0].tetes[0]
    assert avant.signe and avant.liee and apres.suite and not apres.liee and not apres.signe


def test_batterie():
    assert rythme([(0, .1, 36), (1, .1, 38), (1.5, .1, 42), (3, .1, 38)], batterie=True) == "4 8 8 r4 4"
    assert all(PERCUSSION[son_de_batterie(p)][0] in (p, p + 1) for p in range(36, 48))


def test_ligatures():
    croches = graver([(i * T // 2, (i + 1) * T // 2, 60, i) for i in range(8)], 0, 4 * T)
    assert ligatures(croches) == [[0, 1, 2, 3], [4, 5, 6, 7]]
    melange = graver([(0, 48, 60, 0), (48, 72, 60, 1), (72, 96, 60, 2), (96, 144, 60, 3)], 0, 4 * T)
    assert ligatures(melange) == [[0, 1, 2]]
