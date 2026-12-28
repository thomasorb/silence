"""Les morceaux livrés avec Silence."""
import json

import numpy as np
import pytest

from silence import exemples
from silence.pilote.composition import PAR_TEMPS, Composition
from silence.pilote.pilote import rendre


def ouvrir(rack, nom):
    contenu = json.loads(exemples.chemin(nom).read_text())
    assert rack.depuis_dict(contenu) == []
    c = Composition()
    c.charger(contenu["composition"])
    return c


@pytest.mark.parametrize("nom", exemples.TITRES)
def test_exemple_complet_sans_instrument_personnel(rack, nom):
    c = ouvrir(rack, nom)
    assert not any(a.type.startswith("perso:") for a in rack.appareils)
    assert {p.canal for p in c.morceau.pistes} == {a.canal for a in rack.appareils if a.classe.recoit_notes}
    assert all(c.morceau.clips_de(p.id) for p in c.morceau.pistes) and c.morceau.accords


@pytest.mark.parametrize("nom", ["les-anneaux", "ocean-sous-la-glace"])
def test_duree_de_cinq_minutes(rack, nom):
    c = ouvrir(rack, nom)
    assert c.morceau.fin / PAR_TEMPS * 60 / c.tempo == 300


@pytest.mark.parametrize("nom", exemples.TITRES)
def test_exemple_sonne(rack, nom):
    c = ouvrir(rack, nom)
    c.zone = (0, 2 * c.morceau.mesure)
    son = rendre(rack, c, queue=0)
    assert np.isfinite(son).all() and 0.02 < np.abs(son).max() < 1
