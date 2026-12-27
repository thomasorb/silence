import json

import numpy as np
import pytest

from silence.audio import noyau
from silence.pilote.composition import PAR_TEMPS as T
from silence.pilote.composition import Composition, Morceau, NoteBoucle, morceau_de_depart, ranger
from silence.pilote.pilote import Pilote


@pytest.fixture
def m():
    return morceau_de_depart()


def avec_boucle(m, debut=0, mesures=1, piste=0, notes=((0, 60), (1, 62), (2, 64), (3, 65))):
    """Une boucle d'une note par temps. Renvoie (morceau, clip)."""
    m, c = m.nouvelle_boucle(m.pistes[piste].id, debut * T, mesures * m.mesure)
    return m.changer_notes(m.clip(c).boucle, neuves=[NoteBoucle(t * T, T, n) for t, n in notes]), c


def joue(m, a=0, b=100 * T):
    return sorted((e.debut / T, (e.fin - e.debut) / T, e.note.note) for e, _ in m.a_jouer(a, b))


def places(m, piste=0):
    return [(c.debut / T, c.duree / T) for c in m.clips_de(m.pistes[piste].id)]


def test_etendre_repete_la_boucle(m):
    m, c = avec_boucle(m)
    m = m.etirer([c], 6 * T)
    assert [n for *_, n in joue(m)] == [60, 62, 64, 65, 60, 62, 64, 65, 60, 62]
    assert [t for t, *_ in joue(m)] == list(range(10))


def test_reduire_joue_moins_de_temps(m):
    m, c = avec_boucle(m, notes=((0, 60), (1, 62)))
    m = m.changer_notes(m.clip(c).boucle, neuves=[NoteBoucle(T, 3 * T, 62)])
    court = m.etirer([c], -2 * T)
    assert joue(court) == [(0, 1, 60), (1, 1, 62)]  # la note tenue s'arrête avec le clip
    assert joue(court.etirer([c], 2 * T)) == joue(m)  # rien n'est perdu
    assert places(m.etirer([c], -100 * T)) == [(0, 1)]


def test_etendre_s_arrete_au_clip_suivant(m):
    m, a = avec_boucle(m)
    m, b = avec_boucle(m, debut=8)
    assert places(m.etirer([a], 40 * T)) == [(0, 8), (8, 4)]


def test_rogner_a_gauche_garde_les_notes_en_place(m):
    m, c = avec_boucle(m)
    m = m.etirer([c], 4 * T).rogner([c], 2 * T)
    assert joue(m) == [(2, 1, 64), (3, 1, 65), (4, 1, 60), (5, 1, 62), (6, 1, 64), (7, 1, 65)]
    assert joue(m.rogner([c], -2 * T))[0] == (0, 1, 60)


def test_par_tranches_rien_ne_manque_ni_ne_double(m):
    m, c = avec_boucle(m)
    m = m.etirer([c], 7 * T)
    morceaux = [x for a in range(0, 12 * T, 37) for x in joue(m, a, a + 37)]
    assert morceaux == joue(m)


def test_copie_liee_puis_detachee(m):
    m, a = avec_boucle(m)
    m, (b,) = m.dupliquer([a])
    assert places(m) == [(0, 4), (4, 4)] and len(m.boucles) == 1
    m2 = m.changer_notes(m.clip(b).boucle, neuves=[NoteBoucle(0, T, 72)])
    assert [n for *_, n in joue(m2)].count(72) == 2
    m3 = m.detacher(b)
    m3 = m3.changer_notes(m3.clip(b).boucle, neuves=[NoteBoucle(0, T, 72)])
    assert [n for *_, n in joue(m3)].count(72) == 1 and len(m3.boucles) == 2
    assert m3.boucles[0].couleur != m3.boucles[1].couleur


def test_poser_sur_un_autre_clip_le_coupe(m):
    m, a = avec_boucle(m)
    m = m.etirer([a], 8 * T)
    m, b = avec_boucle(m, debut=16, notes=((0, 80),))
    m = m.deplacer([b], -11 * T)
    assert places(m) == [(0, 5), (5, 4), (9, 3)]
    assert joue(m)[-3:] == [(9, 1, 62), (10, 1, 64), (11, 1, 65)]
    assert len({c.id for c in m.clips}) == 3


def test_deplacer_reste_dans_la_grille(m):
    m, a = avec_boucle(m, debut=4)
    loin = m.deplacer([a], -100 * T, 50)
    assert places(loin, 2) == [(0, 4)]


def test_couper_puis_coller_apres_suppression(m):
    m, a = avec_boucle(m)
    m = m.couper(a, T)
    assert places(m) == [(0, 1), (1, 3)] and joue(m) == [(i, 1, n) for i, n in enumerate((60, 62, 64, 65))]
    contenu = m.prendre([c.id for c in m.clips])
    m = m.retirer([c.id for c in m.clips])
    assert not m.boucles
    m, _ = m.coller(contenu, m.pistes[1].id, 8 * T)
    assert places(m, 1) == [(8, 1), (9, 3)] and len(m.boucles) == 1


def test_longueur_de_boucle(m):
    m, a = avec_boucle(m)
    m, (b,) = m.dupliquer([a])
    m = m.etirer([b], 4 * T)
    ident = m.clip(a).boucle
    court = m.regler_duree(ident, 2 * T)
    assert places(court) == [(0, 2), (4, 8)]  # le clip étendu garde sa longueur et tourne plus vite
    assert [n for *_, n in joue(court)] == [60, 62] * 5
    assert joue(court.regler_duree(ident, 4 * T))[:4] == joue(m)[:4]


def test_notes_de_meme_hauteur():
    a, b, c = NoteBoucle(0, 4 * T, 60), NoteBoucle(T, T, 60), NoteBoucle(0, T, 64)
    assert ranger([a, b, c]) == (NoteBoucle(0, T, 60), c, b)
    neuve = NoteBoucle(T, 2 * T, 60)
    assert ranger([b], [neuve]) == (neuve,)


def test_ecrire_sur_la_partition_allonge_la_phrase(m):
    p = m.pistes[0].id
    m, _, _ = m.ecrire(p, 0, T, 60)
    m, _, _ = m.ecrire(p, 4 * T, T, 62)
    assert places(m) == [(0, 8)] and len(m.boucles) == 1
    m, _, _ = m.ecrire(p, 7 * T, 2 * T, 64)  # une note qui passe la barre
    assert places(m) == [(0, 12)] and joue(m)[-1] == (7, 2, 64)
    m, _, _ = m.ecrire(p, 21 * T, T, 65)
    assert places(m) == [(0, 12), (20, 4)]


def test_ecrire_dans_une_boucle_repetee(m):
    m, c = avec_boucle(m, notes=())
    m = m.etirer([c], 4 * T)
    m, _, _ = m.ecrire(m.pistes[0].id, 6 * T, T, 60)
    assert [t for t, *_ in joue(m)] == [2, 6]
    m, _, _ = m.ecrire(m.pistes[0].id, 8 * T, T, 60)  # derrière une boucle, une phrase à part
    assert places(m) == [(0, 8), (8, 4)] and len(m.boucles) == 2


def test_ecrire_entre_deux_clips_n_ecrase_rien(m):
    m, a = avec_boucle(m)
    m = m.etirer([a], -3 * T)
    m, b = avec_boucle(m, debut=3)
    m, _, _ = m.ecrire(m.pistes[0].id, 2 * T, 4 * T, 72)
    assert places(m) == [(0, 1), (1, 2), (3, 4)] and (2, 1, 72) in joue(m)


def test_pistes_coupees_et_seules(m):
    m, _ = avec_boucle(m)
    m, _ = avec_boucle(m, piste=1, notes=((0, 40),))
    assert (0, 1, 40) not in joue(m.changer_piste(m.pistes[1].id, muette=True))
    assert joue(m.changer_piste(m.pistes[1].id, seule=True)) == [(0, 1, 40)]


def test_annuler_et_refaire(m):
    c = Composition(m)
    vus = []
    c.au_changement = lambda: vus.append(1)
    m1, clip = avec_boucle(m)
    c.changer(m1)
    for d in (1, 2, 3):  # un geste de la souris ne fait qu'une étape
        c.essayer(c.garde.etirer([clip], d * T))
    c.valider()
    assert places(c.morceau) == [(0, 7)] and vus
    c.annuler()
    assert c.morceau == m1
    c.annuler()
    assert c.morceau == m and not c.peut_annuler
    c.refaire()
    c.refaire()
    assert places(c.morceau) == [(0, 7)] and not c.peut_refaire


def test_sauvegarde(m):
    m, a = avec_boucle(m)
    m = m.etirer([a], 3 * T).rogner([a], T).changer_piste(m.pistes[2].id, muette=True)
    c = Composition(m, tempo=97, zone=(0, 4 * T))
    d = Composition()
    d.charger(json.loads(json.dumps(c.vers_dict())))
    assert joue(d.morceau) == joue(m) and (d.tempo, d.zone) == (97, (0, 4 * T))
    assert d.morceau.pistes[2].muette and [p.cle for p in d.morceau.pistes] == ["piano", "fa", "batterie"]


@pytest.mark.parametrize("contenu", [{}, [], {"temps": 4, "pistes": 3}, {"temps": 4, "pistes": [], "boucles": [], "clips": [{"piste": 1}]}])
def test_sauvegarde_illisible(contenu):
    with pytest.raises(ValueError):
        Composition().charger(contenu)


# Lecture


def derouler(rack, pilote, actions=None):
    from test_pilote import derouler as d

    return d(rack, pilote, actions)


def attaques(midi, canal=1):
    a = midi[(midi[:, noyau.A_TYPE] == 1) & (midi[:, noyau.A_CANAL] == canal)]
    return [(round(x[noyau.A_TEMPS] / 1e9 - 0.1, 2), int(x[noyau.A_NOTE])) for x in a]


def pilote_pour(rack, m, **champs):
    p = Pilote(rack.moteur)
    p.composition, p.compose, p.decompte, p.tours, p.tempo = Composition(m, **champs), True, False, 1, 120.0
    return p


def test_lecture_de_la_composition(rack, m):
    m, c = avec_boucle(m)
    p = pilote_pour(rack, m.etirer([c], 2 * T))
    p.tours, p.decompte = 2, True
    midi, positions = derouler(rack, p)
    un_tour = list(enumerate((60, 62, 64, 65, 60, 62)))
    assert attaques(midi) == [(2 + d + t / 2, n) for d in (0, 4) for t, n in un_tour]  # six temps joués, deux mesures par tour
    assert (midi[:, noyau.A_TYPE] == 0).sum() == (midi[:, noyau.A_TYPE] == 1).sum()
    assert list(dict.fromkeys((q.tour, q.mesure) for q in positions)) == [(0, -1), (1, 0), (1, 1), (2, 0), (2, 1)]
    assert max(q.tic for q in positions) < 8 * T
    assert (np.diff(midi[:, noyau.A_TEMPS]) >= 0).all()


def test_retouche_entendue_pendant_la_lecture(rack, m):
    m, c = avec_boucle(m, mesures=2, notes=((0, 60), (7, 67)))
    p = pilote_pour(rack, m)
    midi, _ = derouler(rack, p, {10: lambda: p.composition.changer(
        m.changer_notes(m.clip(c).boucle, m.boucle(m.clip(c).boucle).notes[1:], [NoteBoucle(4 * T, T, 72)]))})
    assert attaques(midi) == [(0, 60), (2, 72)]


def test_boucle_seule_et_zone(rack, m):
    m, a = avec_boucle(m)
    m, _ = avec_boucle(m, debut=4, piste=1, notes=((0, 40), (2, 43)))
    p = pilote_pour(rack, m, zone=(4 * T, 8 * T))
    midi, _ = derouler(rack, p)
    assert attaques(midi) == [] and [n for _, n in attaques(midi, 2)] == [40, 43]
    p = pilote_pour(rack, m, seule=(m.clip(a).boucle, m.pistes[0].id))
    p.tours = 2
    midi, _ = derouler(rack, p)
    assert [n for _, n in attaques(midi)][-8:] == [60, 62, 64, 65] * 2


def test_swing_retarde_les_croches_mais_pas_les_triolets(rack, m):
    from dataclasses import replace

    m, c = avec_boucle(m, notes=((0, 60), (0.5, 62), (1, 64)))
    m = replace(m.changer_notes(m.clip(c).boucle, neuves=[NoteBoucle(2 * T + 64, 32, 70)]), swing=2 / 3)
    midi, _ = derouler(rack, pilote_pour(rack, m))
    assert attaques(midi) == [(0, 60), (0.33, 62), (0.5, 64), (1.33, 70)]


def test_depart_au_milieu(rack, m):
    m, _ = avec_boucle(m)
    midi, positions = derouler(rack, pilote_pour(rack, m, depart=2 * T))
    assert attaques(midi) == [(0, 64), (0.5, 65)] and positions[0].tic >= 2 * T


def test_boucle_sans_fin_a_la_fin_de_la_zone(m):
    c = Composition(Morceau())
    assert c.etendue()[1:] == (0, 4 * T)
