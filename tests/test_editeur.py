import os
import subprocess
import sys

import numpy as np
import pytest

from silence.editeur import usine
from silence.editeur.generateur import ErreurSchema, generer, identifiant, lire_schema
from silence.editeur.micro import LISTE, MICROS
from test_rack import brancher, jouer


def schema(noeuds, fils, **voix):
    return {"nom": "Essai", "voix": voix or {"mode": "notes", "nombre": 4}, "fils": fils,
            "noeuds": [{"id": i, "type": t, "reglages": r} for i, t, r in noeuds]}


@pytest.mark.parametrize("nom", usine.FABRIQUES)
def test_instruments_fournis_a_jour(nom):
    """Après un changement du générateur, relancer python -m silence.editeur.usine."""
    texte = (usine.DOSSIER / f"{nom}.py").read_text()
    assert texte == generer(usine.FABRIQUES[nom]())
    assert generer(lire_schema(texte)) == texte


@pytest.mark.parametrize("micro", [m for m in LISTE if m.special != "sortie"], ids=lambda m: m.type)
def test_chaque_micro_module(rack, micro):
    noeuds = [("note", "note", {}), ("osc", "oscillateur", {}), ("x", micro.type, {}),
              ("somme", "somme_voix", {}), ("fin", "sortie_audio", {"nom": "Sortie"})]
    fils = [["note", "hauteur", "osc", "hauteur"], ["osc", "sortie", "somme", "entree"], ["somme", "sortie", "fin", "entree"]]
    signaux = {"porte": ("note", "porte"), "declenche": ("note", "declenche"), "horloge": ("note", "porte")}
    for e in micro.entrees:
        if e.cle in ("entree", "a"):
            fils.append(["osc", "sortie", "x", e.cle])
        elif e.cle in signaux:
            fils.append([*signaux[e.cle], "x", e.cle])
    sortie = micro.sorties[0][0]
    fils.append(["x", sortie, "fin" if micro.special == "somme" else "somme", "entree"])
    type_ = rack.catalogue.enregistrer(schema(noeuds, fils))
    brancher(rack, type_)
    jouer(rack, 57, fin=9600)
    y = rack.calculer(0.4)
    assert np.isfinite(y).all() and np.abs(y).max() > 0.01


def test_synthe_refait_donne_le_meme_son(rack):
    type_ = rack.catalogue.enregistrer(rack.catalogue.schema("synthe"))
    assert type_ == "perso:synthe_polyphonique"
    a, b = brancher(rack, "synthe"), rack.ajouter(type_)
    rack.relier(b.id, "sortie", rack.appareils[1].id, "entree_droite")
    droite = next(c for c in rack.cables if c.source == a.id and c.entree == "entree_droite")
    rack.delier(droite)
    for i in range(10):
        jouer(rack, 50 + 3 * i, 0.5, debut=3000 * i, fin=3000 * i + 9000)
    y = rack.calculer(1)
    assert np.abs(y).max() > 0.05 and np.array_equal(y[:, 0], y[:, 1])


def test_boucle_refusee_sauf_avec_un_retard():
    noeuds = [("a", "addition", {"b": 0.1}), ("fin", "sortie_audio", {}), ("m", "multiplication", {"b": 0.5})]
    fils = [["a", "sortie", "m", "a"], ["m", "sortie", "a", "a"], ["a", "sortie", "fin", "entree"]]
    with pytest.raises(ErreurSchema, match="boucle") as e:
        generer(schema(noeuds, fils))
    assert e.value.noeud in ("a", "m")
    with pytest.raises(ErreurSchema, match="boucle") as e:      # un module relié à lui-même
        generer(schema(noeuds, [["a", "sortie", "a", "a"], ["a", "sortie", "fin", "entree"]]))
    assert e.value.noeud == "a"
    noeuds.append(("r", "retard1", {}))
    fils[1] = ["r", "sortie", "a", "a"]
    fils.append(["m", "sortie", "r", "entree"])
    assert "retard" not in generer(schema(noeuds, fils)).split("calcule")[1]


def test_retour_de_la_somme_vers_les_voix(rack):
    noeuds = [("n", "note", {}), ("o", "oscillateur", {}), ("a", "addition", {}), ("s", "somme_voix", {}),
              ("r", "retard1", {}), ("g", "multiplication", {"b": 0.1}), ("fin", "sortie_audio", {})]
    fils = [["n", "hauteur", "o", "hauteur"], ["o", "sortie", "a", "a"], ["a", "sortie", "s", "entree"],
            ["s", "sortie", "fin", "entree"], ["s", "sortie", "g", "a"], ["g", "sortie", "r", "entree"],
            ["r", "sortie", "a", "b"]]
    type_ = rack.catalogue.enregistrer(schema(noeuds, fils))
    brancher(rack, type_, "sortie_audio")
    jouer(rack, 60)
    assert np.isfinite(rack.calculer(0.2)).all()


@pytest.mark.parametrize("noeuds,fils,message", [
    ([("n", "note", {}), ("f", "sortie_audio", {})], [["n", "hauteur", "f", "entree"]], "Somme des voix"),
    ([("n", "constante", {})], [], "au moins une sortie"),
    ([("b", "bouton", {"mini": 1, "maxi": 0}), ("f", "sortie_audio", {})], [], "minimum"),
    ([("b", "bouton", {"defaut": "abc"}), ("f", "sortie_audio", {})], [], "pas un nombre"),
    ([("b", "bidule", {})], [], "inconnu"),
    ([("f", "sortie_audio", {})], [["x", "sortie", "f", "entree"]], "n'existe plus"),
])
def test_erreurs_expliquees(noeuds, fils, message):
    with pytest.raises(ErreurSchema, match=message):
        generer(schema(noeuds, fils))


def test_noms_hostiles(rack):
    """Un nom tapé par l'utilisateur ne doit jamais devenir du code."""
    noeuds = [("b", "bouton", {"nom": "x'); import os #"}), ("c", "bouton", {"nom": "nom", "unite": '"""'}),
              ("d", "bouton", {"nom": "lambda"}), ("e", "bouton", {"nom": "nom"}), ("f", "sortie_audio", {"nom": "123"})]
    s = schema(noeuds, [["b", "sortie", "f", "entree"]])
    s["nom"] = 'Mon """ instrument \\ \n étrange'
    type_ = rack.catalogue.enregistrer(s)
    classe = rack.catalogue.classe(type_)
    assert classe.nom == s["nom"].strip() and len(classe.params) == 4
    assert identifiant("Étouffe 2") == "etouffe_2" and identifiant("class") == "class_"


def test_modifier_un_instrument_en_place(rack):
    s = schema([("c", "constante", {"valeur": 0.25}), ("b", "bouton", {"nom": "Gain", "defaut": 1}),
                ("m", "multiplication", {}), ("f", "sortie_audio", {"nom": "Sortie"})],
               [["c", "sortie", "m", "a"], ["b", "sortie", "m", "b"], ["m", "sortie", "f", "entree"]])
    type_ = rack.catalogue.enregistrer(s)
    a = brancher(rack, type_, gain=0.8)
    assert rack.calculer(0.2)[-1, 0] == pytest.approx(0.2, abs=1e-3)
    s["noeuds"][0]["reglages"]["valeur"] = 0.5
    rack.catalogue.enregistrer(s, type_)
    rack.remplacer_classe(type_)
    assert rack.appareil(a.id).valeur("gain") == pytest.approx(0.8) and len(rack.cables) == 2
    assert rack.calculer(0.2)[-1, 0] == pytest.approx(0.4, abs=1e-3)


def test_aide_de_chaque_micro_module():
    assert all(m.aide and m.titre for m in MICROS.values())


def test_un_instrument_personnel_se_recharge_au_lancement_suivant(rack, tmp_path):
    """Numba relit son cache dans un autre processus : le module doit y être retrouvable."""
    noeuds = [("note", "note", {}), ("somme", "somme_voix", {}), ("fin", "sortie_audio", {})]
    type_ = rack.catalogue.enregistrer(schema(noeuds, [["note", "porte", "somme", "entree"], ["somme", "sortie", "fin", "entree"]]))
    code = f"""
from silence.catalogue import Catalogue
from silence.rack import Rack
Rack(Catalogue({str(rack.catalogue.dossier)!r})).ajouter({type_!r})
"""
    env = {k: v for k, v in os.environ.items() if k != "NUMBA_CACHE_DIR"} | {"XDG_CACHE_HOME": str(tmp_path / "cache")}
    for _ in range(2):
        lance = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
        assert lance.returncode == 0, lance.stderr
