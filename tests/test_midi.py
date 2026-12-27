import os
import time

import numpy as np
import pytest

from silence.audio import midi, noyau
from silence.audio.moteur import Moteur


def aller_retour(genre, canal, note, level, impose=0):
    o = np.zeros(28, np.uint8)
    midi.encoder(o, genre, canal, note, level, 1)
    g = noyau.creer_etat(64)
    assert midi.decoder(o, impose, g, 5.0, np.zeros((16, 128), np.int64))
    a = g.anneaux[noyau.SOURCE_MIDI, 0]
    return tuple(a[[noyau.A_TYPE, noyau.A_CANAL, noyau.A_NOTE]]), a[noyau.A_LEVEL], o


def test_level_continu_vers_velocite():
    for level, velocite in ((1.0, 127), (0.5, 64), (0.001, 1), (3.0, 127)):
        (genre, canal, note), _, o = aller_retour(1, 10, 38, level)
        assert (genre, canal, note, o[18]) == (1, 10, 38, velocite)


def test_controleur_bend_et_canal_impose():
    cle, level, _ = aller_retour(2, 3, 64, 1.0)
    assert cle == (2, 3, 64) and level == 1
    for bend in (-1.0, -0.25, 0.5):
        cle, level, _ = aller_retour(3, 1, 0, bend, impose=7)
        assert cle[:2] == (3, 7) and level == pytest.approx(bend, abs=1e-3)


def test_note_de_velocite_nulle_est_un_relachement():
    o = np.zeros(28, np.uint8)
    o[0], o[17], o[18] = 6, 60, 0
    g = noyau.creer_etat(64)
    midi.decoder(o, 0, g, 5.0, np.zeros((16, 128), np.int64))
    assert g.anneaux[noyau.SOURCE_MIDI, 0, noyau.A_TYPE] == 0


def test_une_note_se_relache_sur_le_canal_ou_elle_a_ete_jouee():
    g, o, canaux = noyau.creer_etat(64), np.zeros(28, np.uint8), np.zeros((16, 128), np.int64)
    for genre, impose in ((1, 3), (0, 5), (1, 5), (0, 0)):
        midi.encoder(o, genre, 1, 60, 0.8, 1)
        midi.decoder(o, impose, g, 7.0, canaux)
    a = g.anneaux[noyau.SOURCE_MIDI, :4]
    assert list(a[:, noyau.A_CANAL]) == [3, 3, 5, 5] and (a[:, noyau.A_TEMPS] == 7).all()


def test_compiler_ne_demande_pas_de_midi():
    midi.compiler()
    assert midi.boucle.signatures


@pytest.mark.skipif(not os.access("/dev/snd/seq", os.W_OK), reason="pas de séquenceur ALSA ici")
def test_boucle_entre_deux_silence():
    """Un premier Silence joue vers un second, sans aucun son."""
    a, b = midi.Midi(Moteur()), midi.Midi(Moteur())
    a.demarrer()
    b.demarrer()
    try:
        cible = next(p for p in a.ports() if p.client == b._client and p.sortie)
        a.regler(sortie=cible.nom)
        assert a.est_branche("sortie")
        ts = np.zeros(2, np.int64)
        noyau._vers_midi(noyau.creer_etat(64), 0.0, 1, 2, 40, 0.5)  # compilé avant de regarder l'heure
        depart = noyau.maintenant(ts)
        for i in range(20):
            noyau._vers_midi(a.moteur.etat, float(depart + i * 10e6), 1, 2, 40 + i, 0.5)
        noyau._vers_midi(a.moteur.etat, depart + 250e6, 4, 0, 0, 0)  # relâche tout
        time.sleep(0.6)
        g = b.moteur.etat
        recus = g.anneaux[noyau.SOURCE_MIDI, :g.ecrits[noyau.SOURCE_MIDI]]
        assert list(recus[:20, noyau.A_NOTE]) == list(range(40, 60))
        assert (recus[:20, noyau.A_CANAL] == 2).all() and (recus[20:, noyau.A_TYPE] == 0).all()
        assert len(recus) == 40
        retards = recus[:20, noyau.A_TEMPS] - depart - 10e6 * np.arange(20)
        assert 0 <= np.median(retards) < 5e6  # l'heure notée est celle où la note arrive, à quelques millisecondes près
    finally:
        a.arreter()
        b.arreter()
