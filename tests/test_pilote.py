from urllib.parse import quote

import numpy as np
import pytest

from silence.audio import noyau
from silence.pilote.accompagnement import CANAL_BASSE, CANAL_BATTERIE, CANAL_PIANO, STYLES, Musiciens, style_pour
from silence.pilote.grille import ErreurGrille, _remettre_en_ordre, exemples, lire_ireal, lire_texte
from silence.pilote.harmonie import lire_accord, voicing
from silence.pilote.pilote import Pilote


def melanger(s):
    """Le mélange d'iReal est sa propre réciproque, bloc par bloc."""
    return _remettre_en_ordre(s)


def lien(musique, titre="Essai", style="Medium Swing", tempo=120):
    champs = [titre, "Moi", "", style, "C", "", "1r34LbKcu7" + melanger(musique), "", str(tempo), "0"]
    return "irealb://" + quote("=".join(champs))


def forme(musique, derniere=False):
    return lire_ireal(lien(musique))[0].forme(derniere)


@pytest.mark.parametrize("texte, attendu", [
    ("C^7", (0, (4, 7, 11, 14))), ("F-7", (5, (3, 7, 10, 14))), ("Bb7", (10, (4, 7, 10, 14))),
    ("Dm7b5", (2, (3, 6, 10, 12))), ("Bdim7", (11, (3, 6, 9, 12))), ("Gmaj7", (7, (4, 7, 11, 14))),
    ("A7b9", (9, (4, 7, 10, 13))), ("Eb6", (3, (4, 7, 9, 14))), ("G7sus", (7, (5, 7, 10, 14)))])
def test_accords(texte, attendu):
    a = lire_accord(texte)
    assert (a.fondamentale, a.intervalles) == attendu


def test_basse_etrangere_et_accord_inconnu():
    assert lire_accord("G7/B").basse == 11
    assert lire_accord("H7") is None


def test_voicings_restent_dans_le_registre_et_bougent_peu():
    precedent = None
    for g in exemples():
        for m in g.mesures:
            for _, a in m.accords:
                v = voicing(a, precedent)
                assert 48 <= min(v) and max(v) <= 78 and len(set(v)) == len(v)
                if precedent:
                    assert abs(sum(v) / len(v) - sum(precedent) / len(precedent)) < 7
                precedent = v


def test_lien_ireal():
    g = lire_ireal(lien("*A[T44C^7   |A-7 D-7 |D-7 G7/B |x  ]"))[0]
    assert (g.titre, g.compositeur, g.style, g.tempo) == ("Essai", "Moi", "Medium Swing", 120)
    assert [[(t, a.texte) for t, a in m.accords] for m in g.mesures] == [
        [(0, "C^7")], [(0, "A-7"), (2, "D-7")], [(0, "D-7"), (2, "G7/B")], [(0, "D-7"), (2, "G7/B")]]
    assert g.mesures[0].section == "A"


@pytest.mark.parametrize("musique, attendu", [
    ("{C |D }E |F Z", [0, 1, 0, 1, 2, 3]),
    ("{C |N1D }|N2E |F Z", [0, 1, 0, 2, 3]),
    ("{C |N1D |E }|N2F |G ]A Z", [0, 1, 2, 0, 3, 4, 5]),
    ("[C |D <Fine>|E |F <D.C. al Fine>Z", [0, 1, 2, 3, 0, 1]),
    ("[C |SD |E |F <D.S. al Fine>Z", [0, 1, 2, 3, 1, 2, 3]),
    ("[C |QD |E <D.C. al Coda>][QF |G Z", [0, 1, 2, 0, 3, 4]),
    ("{C |D <3x>}E Z", [0, 1, 0, 1, 0, 1, 2]),
])
def test_reprises(musique, attendu):
    assert forme(musique) == attendu


def test_coda_sans_renvoi_seulement_au_dernier_tour():
    musique = "[C |D |E Q|F ][QG |A Z"
    assert forme(musique) == [0, 1, 2, 3]
    assert forme(musique, True) == [0, 1, 2, 4, 5]


def test_liens_illisibles():
    for mauvais in ("bonjour", "irealb://", "irealb://A=B==C", "irealb://%FF%FF"):
        with pytest.raises(ErreurGrille):
            lire_ireal(mauvais)


def test_texte():
    g = lire_texte("| C-7 F7 | % | / Bb^7 / / |")
    assert [len(m.accords) for m in g.mesures] == [2, 2, 2]
    with pytest.raises(ErreurGrille, match="Z9"):
        lire_texte("| Z9 |")


@pytest.mark.parametrize("nom", STYLES)
def test_accompagnement_couvre_la_grille(nom):
    for g in exemples():
        m = Musiciens(g, nom, tempo=140)
        for dernier in (False, True):
            notes, departs = m.tour(dernier)
            assert {n.canal for n in notes} == {CANAL_BASSE, CANAL_BATTERIE, CANAL_PIANO}
            assert all(0 <= n.debut < m.duree and 0 < n.level <= 1 and n.duree > 0 for n in notes)
            assert all(28 <= n.note <= 51 for n in notes if n.canal == CANAL_BASSE)
            assert len(departs) == len(g.mesures) + dernier


def test_basse_joue_la_fondamentale_au_changement():
    g = exemples()[0]
    notes, _ = Musiciens(g, "swing").tour()
    basse = [n for n in notes if n.canal == CANAL_BASSE]
    for i, m in enumerate(g.mesures):
        if i and g.mesures[i - 1].accords[-1][1] == m.accords[0][1]:
            continue
        premiere = min(basse, key=lambda n: abs(n.debut - 4 * i))
        assert premiere.note % 12 == m.accords[0][1].basse


def test_meme_graine_memes_notes():
    g = exemples()[1]
    assert Musiciens(g, "swing", 5).tour() == Musiciens(g, "swing", 5).tour()
    assert Musiciens(g, "swing", 5).tour() != Musiciens(g, "swing", 6).tour()


def test_styles_reconnus():
    assert [style_pour(g) for g in exemples()] == ["swing", "swing", "bossa", "valse", "ballade"]


def derouler(rack, pilote, actions=None):
    """Fait tourner le pilote sans carte et relève la sortie MIDI."""
    positions, i = [], 0
    pilote.lire(fil=False)
    while pilote.avancer():
        rack.moteur.calculer(2048)
        positions.append(pilote.position())
        if actions and i in actions:
            actions[i]()
        i += 1
        assert i < 5000
    g = rack.moteur.etat
    return g.midi[:min(g.midi_ecrit[0], noyau.CAPACITE)].copy(), [p for p in positions if p]


def test_pilote_joue_toute_la_grille_au_bon_tempo(rack):
    p = Pilote(rack.moteur)
    p.charger(lire_texte("| C7 | F7 | G7 | C7 |", style="Medium Swing", tempo=120))
    p.tours = 2
    midi, positions = derouler(rack, p)
    vues = list(dict.fromkeys((q.tour, q.mesure) for q in positions))
    assert vues == [(0, -1), *[(t, m) for t in (1, 2) for m in range(4)]]
    joues = midi[midi[:, noyau.A_TYPE] == 1]
    relaches = midi[midi[:, noyau.A_TYPE] == 0]
    assert len(joues) == len(relaches) > 60
    crash = joues[(joues[:, noyau.A_NOTE] == 49) & (joues[:, noyau.A_CANAL] == CANAL_BATTERIE)][:, noyau.A_TEMPS] / 1e9
    assert crash == pytest.approx([0.1 + 2, 0.1 + 10, 0.1 + 18], abs=0.01)  # décompte, tour 2, accord final
    assert (np.diff(midi[:, noyau.A_TEMPS]) >= 0).all()


def test_changement_de_tempo_sans_trou(rack):
    p = Pilote(rack.moteur)
    p.charger(lire_texte("| C7 | F7 | G7 | C7 |", tempo=120))
    p.tours, p.decompte = 1, False
    midi, _ = derouler(rack, p, {60: lambda: p.regler_tempo(240)})
    batterie = midi[midi[:, noyau.A_CANAL] == CANAL_BATTERIE]
    pied = batterie[(batterie[:, noyau.A_TYPE] == 1) & (batterie[:, noyau.A_NOTE] == 44)][:, noyau.A_TEMPS] / 1e9
    ecarts = np.diff(pied)
    assert ecarts[0] == pytest.approx(1, abs=0.02) and ecarts[-1] == pytest.approx(0.5, abs=0.02)
    assert ecarts.min() > 0.48 and ecarts.max() < 1.02


def test_arret_relache_tout(rack):
    p = Pilote(rack.moteur)
    p.charger(exemples()[0])
    p.lire(fil=False)
    for _ in range(100):
        p.avancer()
        rack.moteur.calculer(2048)
    p.arreter()
    rack.moteur.calculer(4096)
    e = rack.moteur.etat
    assert e.midi[e.midi_ecrit[0] - 1, noyau.A_TYPE] == 4  # tout relâcher, puis plus rien
    assert p.position() is None


def test_partie_coupee(rack):
    p = Pilote(rack.moteur)
    p.charger(lire_texte("| C7 | F7 |", tempo=200))
    p.tours, p.niveaux = 1, {CANAL_BATTERIE: 0}
    midi, _ = derouler(rack, p)
    assert CANAL_BATTERIE not in midi[midi[:, noyau.A_TYPE] == 1][:, noyau.A_CANAL]
