from dataclasses import replace

import pytest

from silence.audio import noyau
from silence.audio.moteur import Moteur
from silence.pilote.composition import PAR_TEMPS as T
from silence.pilote.composition import Composition, morceau_de_depart
from silence.pilote.enregistreur import Ecoute, Enregistreur, deswinguer
from silence.pilote.pilote import Pilote

FS = 48000
RELACHE, JOUE, PEDALE = 0, 1, 2


class Seance:
    """Joue des notes à des instants précis, sans carte son. À 120, un temps dure une demi-seconde."""

    def __init__(self, morceau=None, **reglages):
        self.moteur = Moteur()
        self.pilote = Pilote(self.moteur)
        self.pilote.compose = True
        self.c = self.pilote.composition = Composition(morceau or morceau_de_depart(), **reglages)
        self.piste = self.c.morceau.pistes[0].id
        self.prise, self.ecoute = Enregistreur(self.pilote), Ecoute(self.moteur)

    def commencer(self, zone=None, decompte=True, **quoi):
        self.prise.commencer(zone)
        self.pilote.lire(fil=False, decompte=decompte, **quoi)
        self.zero = 0.1 + (2.0 if decompte else 0)  # secondes : premier temps entendu
        self.zero += self.moteur.position / FS

    def jouer(self, jusque, *gestes):
        """`gestes` : (temps, genre, note, level), en temps depuis le départ. Avance jusqu'au temps `jusque`."""
        gestes = sorted(gestes)
        while self.moteur.position / FS < self.zero + jusque / 2:
            self.pilote.avancer()
            self.moteur.calculer(1920, FS)  # l'interface écoute toutes les 40 ms
            while gestes and self.zero + gestes[0][0] / 2 <= self.moteur.position / FS:
                t, genre, note, level = gestes.pop(0)
                self.moteur.envoyer(noyau.SOURCE_MIDI, genre, 1, note, level, (self.zero + t / 2) * 1e9)
            self.ecouter()

    def ecouter(self):
        for e in self.ecoute.nouvelles():
            self.prise.recevoir(e, self.piste)
        self.prise.ecrire()

    def notes(self):
        m = self.c.morceau
        return [(round((c.debut + n.debut) / T, 3), round(n.duree / T, 3), n.note)
                for c in m.clips_de(self.piste) for n in m.boucle(c.boucle).notes]


def note(debut, fin, hauteur, level=0.8):
    return (debut, JOUE, hauteur, level), (fin, RELACHE, hauteur, 0.0)


def test_les_notes_se_posent_sur_la_grille():
    s = Seance()
    s.commencer()
    s.jouer(6, *note(-0.06, 0.9, 60), *note(1.04, 1.45, 64), *note(2.55, 2.7, 67), *note(4.02, 5.1, 72))
    assert s.notes() == [(0, 1, 60), (1, 0.5, 64), (2.5, 0.25, 67), (4, 1, 72)]
    assert s.prise.nombre == 4 and len(s.c.morceau.boucles) == 1  # une seule phrase, qui s'allonge


def test_sans_calage_le_jeu_reste_tel_quel():
    s = Seance()
    s.prise.calage = 0
    s.commencer(decompte=False)
    s.jouer(3, *note(1.1, 1.73, 60))
    assert s.notes() == [(pytest.approx(1.1, abs=0.011), pytest.approx(0.63, abs=0.011), 60)]


def test_le_decompte_ne_s_enregistre_pas():
    s = Seance()
    s.commencer()
    s.jouer(2, *note(-3, -2.5, 60), *note(-0.8, -0.7, 62), *note(-0.3, 0.5, 64))
    assert s.notes() == [(0, 0.75, 64)]


def test_enregistrer_en_boucle_par_dessus():
    m = morceau_de_depart()
    m, clip = m.nouvelle_boucle(m.pistes[0].id, 4 * T)
    s = Seance(m)
    s.commencer((4 * T, 8 * T), depuis=4 * T)
    # Deux tours. Une note jouée un peu avant la fin du tour appartient au suivant.
    s.jouer(9.5, *note(0, 1, 60), *note(3.95, 4.5, 64), *note(6, 6.5, 67), *note(7, 9, 72))
    b = s.c.morceau.boucle(s.c.morceau.clip(clip).boucle)
    assert [(n.debut / T, n.note) for n in b.notes] == [(0, 60), (0, 64), (2, 67), (3, 72)]
    assert b.notes[-1].fin == 4 * T and b.duree == 4 * T  # tenue par-dessus la fin : coupée au bord


def test_ce_qui_vient_d_etre_joue_revient_au_tour_suivant():
    m = morceau_de_depart()
    m, _ = m.nouvelle_boucle(m.pistes[0].id, 0)
    s = Seance(m, metronome=False)
    s.commencer((0, 4 * T), decompte=False)
    s.jouer(8, *note(1, 1.5, 61))
    e = s.moteur.etat
    joues = [r[noyau.A_TEMPS] / 1e9 - s.zero for r in e.midi[:e.midi_ecrit[0]] if r[noyau.A_TYPE] == JOUE and r[noyau.A_NOTE] == 61]
    assert joues == pytest.approx([2.5], abs=0.002)  # temps 5 : une fois, et pas pendant qu'on la joue


def test_boucle_seule():
    m = morceau_de_depart()
    m, clip = m.nouvelle_boucle(m.pistes[1].id, 8 * T)
    s = Seance(m)
    s.c.seule = (m.clip(clip).boucle, m.pistes[1].id)
    s.commencer(decompte=False)
    s.jouer(6, *note(5, 5.5, 40))
    assert [(n.debut, n.duree) for n in s.c.morceau.boucle(s.c.seule[0]).notes] == [(T, T // 2)]


def test_la_pedale_prolonge():
    s = Seance()
    s.commencer(decompte=False)
    s.jouer(5, *note(0, 0.5, 60), (0.2, PEDALE, 64, 1.0), (2, PEDALE, 64, 0.0), *note(3, 3.5, 60))
    assert s.notes() == [(0, 2, 60), (3, 0.5, 60)]


def test_finir_ferme_les_notes_tenues():
    s = Seance()
    s.commencer(decompte=False)
    s.jouer(2, (1, JOUE, 60, 0.8))
    s.prise.finir()
    s.pilote.arreter()
    assert s.notes() == [(1, 1, 60)]
    assert not s.c.enregistre and s.c.etendue()[2] == 4 * T


def test_la_prise_s_annule_d_un_coup():
    s = Seance()
    vide = s.c.morceau
    s.commencer(decompte=False)
    s.jouer(3, *note(0, 1, 60), *note(1, 2, 62))
    s.c.annuler()
    assert s.c.morceau == vide and not s.c.peut_annuler
    s.c.refaire()
    s.c.changer(s.c.morceau.changer_piste(s.piste, muette=True))  # autre chose, pendant la prise
    s.jouer(6, *note(4, 5, 64))
    s.c.annuler()
    assert len(s.notes()) == 2 and s.c.morceau.piste(s.piste).muette


def test_attend_la_fin_d_un_geste():
    s = Seance()
    s.commencer(decompte=False)
    s.c.essayer(s.c.morceau.changer_piste(s.piste, muette=True))
    s.jouer(2, *note(0, 1, 60))
    assert s.notes() == []
    s.c.abandonner()
    s.ecouter()
    assert s.notes() == [(0, 1, 60)]


@pytest.mark.parametrize("swing", (0.6, 0.67, 0.75))
def test_le_swing_joue_s_ecrit_droit(swing):
    m = replace(morceau_de_depart(), swing=swing)
    for t in range(0, 2 * T, 24):
        assert deswinguer(m.swinguer(t) * T, swing) == pytest.approx(t)
    s = Seance(m)
    s.prise.calage = 48
    s.commencer(decompte=False)
    s.jouer(3, *note(swing, 1, 60), *note(1 + swing, 2, 62))
    assert [n[0] for n in s.notes()] == [0.5, 1.5]


def test_metronome_seulement_pendant_la_prise():
    def coups(metronome, enregistre):
        s = Seance(metronome=metronome)
        s.commencer(decompte=False)
        s.c.enregistre = enregistre
        s.jouer(2.5)
        e = s.moteur.etat
        return sum(r[noyau.A_TYPE] == JOUE for r in e.midi[:e.midi_ecrit[0]])

    assert [coups(True, True), coups(False, True), coups(True, False)] == [3, 0, 0]


def test_changer_de_tempo_pendant_la_prise():
    s = Seance()
    s.commencer(decompte=False)
    s.jouer(1)
    s.pilote.regler_tempo(60)
    s.pilote.avancer()
    ecrit, a_sec = s.pilote._ancres[-1][0], s.pilote._ancres[-1][1] / FS
    instant = lambda temps: (a_sec + (temps - ecrit)) * 1e9  # noqa: E731
    s.moteur.calculer(8 * FS, FS)
    for t, genre in ((4, JOUE), (5, RELACHE)):
        s.moteur.envoyer(noyau.SOURCE_MIDI, genre, 1, 60, 0.8, instant(t))
    s.ecouter()
    assert s.notes() == [(4, 1, 60)]


def test_les_sons_d_essai_ne_s_enregistrent_pas():
    s = Seance()
    s.commencer(decompte=False)
    s.jouer(1)
    s.moteur.envoyer(noyau.SOURCE_CLAVIER, JOUE, 1, 60, 0.8)
    assert s.ecoute.nouvelles() == []
