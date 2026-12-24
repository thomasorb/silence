import time

import numpy as np
import pytest

from silence.audio import alsa, config as cfg, essai, moteur, noyau

CARTES = """ 0 [PCH            ]: HDA-Intel - HDA Intel PCH
                      HDA Intel PCH at 0x4406220000 irq 178
 1 [Audio          ]: USB-Audio - USB Audio
                      Generic USB Audio at usb-0000:00:14.0-2, high speed
 2 [NVidia         ]: HDA-Intel - HDA NVidia
                      HDA NVidia at 0x83080000 irq 17
 3 [UR22mkII       ]: USB-Audio - Steinberg UR22mkII
                      Yamaha Corporation Steinberg UR22mkII at usb-0000:00:14.0-10.3.1, high speed
"""
PRISES = """00-00: ALC1220 Analog : ALC1220 Analog : playback 1 : capture 1
00-02: ALC1220 Alt Analog : ALC1220 Alt Analog : capture 1
01-00: USB Audio : USB Audio : playback 1 : capture 1
01-01: USB Audio #1 : USB Audio : playback 1
02-03: HDMI 0 : HDMI 0 : playback 1
03-00: USB Audio : USB Audio : playback 1 : capture 1
"""


def test_liste_des_cartes(tmp_path):
    (tmp_path / "cards").write_text(CARTES)
    (tmp_path / "pcm").write_text(PRISES)
    sorties = alsa.sorties_directes(tmp_path)
    assert [s.nom for s in sorties] == [
        "hw:CARD=PCH,DEV=0", "hw:CARD=Audio,DEV=0", "hw:CARD=Audio,DEV=1",
        "hw:CARD=UR22mkII,DEV=0", "hw:CARD=NVidia,DEV=3",
    ]
    assert sorties[3].titre == "Steinberg UR22mkII"
    assert len({s.titre for s in sorties}) == 5


def test_liste_sans_alsa(tmp_path):
    assert alsa.sorties_directes(tmp_path) == []


def _convertir(valeurs, fmt, canaux=2):
    x = np.array(valeurs, float).reshape(-1, 2)
    s16, s32, octets = noyau.tampons(len(x), canaux)
    noyau.convertir(x, len(x), canaux, fmt, s16, s32, octets)
    return {alsa.S16: s16, alsa.S32: s32, alsa.S24_3: octets}[fmt]


@pytest.mark.parametrize("fmt,maxi", [(alsa.S16, 2**15 - 1), (alsa.S32, 2**31 - 1)])
def test_conversion_et_limite(fmt, maxi):
    assert list(_convertir([0, 1, -1, 3, float("nan"), float("-inf")], fmt)) == [0, maxi, -maxi, maxi, 0, 0]


def test_conversion_24_bits():
    o = _convertir([1, -1, 0, -1 / 8388607], alsa.S24_3).tobytes()
    assert [int.from_bytes(o[i:i + 3], "little", signed=True) for i in range(0, 12, 3)] == [
        8388607, -8388607, 0, -1]


def test_canaux_supplementaires_muets():
    assert list(_convertir([1, 1], alsa.S16, canaux=4)) == [32767, 32767, 0, 0]


def test_son_de_test_frequence_et_fondu():
    n, etat, reglages = 48000, np.zeros(3), np.array([440.0, 0.5, 0.0])
    x = np.zeros((n, 2))
    reglages = np.append(reglages, 1.0)
    noyau.son_de_test(etat, reglages, 48000.0, x, n, False)
    assert np.argmax(np.abs(np.fft.rfft(x[:, 0]))) == 440
    assert x[-4800:, 0].max() == pytest.approx(0.5, abs=1e-3)
    assert not x[:, 1].any()
    assert np.abs(np.diff(x[:, 0])).max() < 0.03  # aucun saut au départ
    x[:] = 0
    noyau.son_de_test(etat, reglages, 48000.0, x, 2400, True)
    assert abs(x[2399, 0]) < 1e-4


def test_config_aller_retour(tmp_path):
    c = cfg.ConfigAudio("hw:CARD=UR22mkII,DEV=0", 96000, 64, 2)
    cfg.enregistrer(c, tmp_path / "a" / "audio.json")
    assert cfg.charger(tmp_path / "a" / "audio.json") == c
    assert c.latence_ms == pytest.approx(1.333, abs=1e-3)


@pytest.mark.parametrize("texte", ["", "[]", "{", '{"bloc": 77}', '{"bloc": "x"}', '{"bloc": [1]}'])
def test_config_abimee(tmp_path, texte):
    (tmp_path / "audio.json").write_text(texte)
    assert cfg.charger(tmp_path / "audio.json") == cfg.ConfigAudio()


@pytest.mark.parametrize("limite,attendu", [(128, 128), (32, 32), (4096, None)])
def test_recherche_du_bloc(limite, attendu):
    def faux(c, duree, annule=None):
        return essai.Resultat(c, int(c.bloc < limite), 0, 0.1, duree, c.bloc)

    meilleure, _ = essai.chercher_bloc(cfg.ConfigAudio("x"), essai=faux)
    assert (meilleure.bloc if meilleure else None) == attendu


def test_recherche_taille_refusee_par_la_carte():
    def faux(c, duree, annule=None):
        return essai.Resultat(c, 0, 0, 0.1, duree, max(c.bloc, 256))

    assert essai.chercher_bloc(cfg.ConfigAudio("x"), essai=faux)[0].bloc == 256


def test_sortie_inexistante():
    with pytest.raises(alsa.ErreurAudio, match="introuvable"):
        alsa.ouvrir(cfg.ConfigAudio("hw:CARD=Absente,DEV=0"))


@pytest.mark.parametrize("fmt", [alsa.S16, alsa.S32, alsa.S24_3])
def test_entree_relit_ce_que_la_sortie_ecrit(fmt):
    x = np.random.default_rng(1).uniform(-1, 1, (32, 2))
    paquet = noyau.tampons(32, 2)
    noyau.convertir(x, 32, 2, fmt, *paquet)
    y = np.zeros((32, 2))
    noyau.deconvertir(y, 32, 2, fmt, *paquet)
    assert np.abs(x - y).max() < 1e-4


def test_entree_de_la_meme_carte(tmp_path):
    (tmp_path / "cards").write_text(CARTES)
    (tmp_path / "pcm").write_text(PRISES)
    entrees = alsa.sorties_directes(tmp_path, "capture")
    assert "hw:CARD=UR22mkII,DEV=0" in [e.nom for e in entrees]


def test_jamais_longtemps_sans_repos():
    """Un fil temps réel qui n'attend jamais est tué au bout de 200 ms : la boucle doit se reposer seule."""
    import resource
    import threading

    m = moteur.Moteur()
    vu = []

    def travailler():
        m.calculer(48000)  # hors mesure : compile
        avant, debut = resource.getrusage(resource.RUSAGE_THREAD).ru_nvcsw, time.monotonic()
        while time.monotonic() - debut < 0.6:
            noyau.traiter(m.etat, 4096, 48000.0, 0.0, False)
        vu.append(resource.getrusage(resource.RUSAGE_THREAD).ru_nvcsw - avant)

    m.etat.commandes[noyau.C_VOIX] = 250
    fil = threading.Thread(target=travailler)
    fil.start()
    fil.join()
    assert vu[0] >= 6
