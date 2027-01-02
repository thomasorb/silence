"""Trouve les instruments : ceux fournis, et ceux écrits par l'éditeur."""
import importlib
import importlib.util
import inspect
import json
import os
import sys
from pathlib import Path

from .editeur import generateur
from .instrument import Instrument
from .rack import ErreurRack

FOURNIS = {
    "synthe": "synthe", "sampleur": "sampleur", "nappe": "nappe", "cloches": "cloches", "signal": "signal", "souffle": "souffle",
    "perles": "perles", "choeur": "choeur", "delay": "delay", "reverb": "reverb", "melangeur": "melangeur",
    "entree": "prises:EntreeCarte", "sortie": "prises:SortieCarte", "notes_cv": "prises:NotesVersCV",
}
PREFIXE = "perso:"


def dossier_perso():
    base = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path(base) / "silence" / "instruments"


class Catalogue:
    def __init__(self, dossier=None):
        self.dossier = Path(dossier or dossier_perso())
        self._classes = {}

    def types(self):
        """Tous les types disponibles, les fournis d'abord."""
        persos = sorted(self.dossier.glob("*.py")) if self.dossier.is_dir() else []
        return list(FOURNIS) + [PREFIXE + f.stem for f in persos]

    def classe(self, type_):
        if type_ not in self._classes:
            self._classes[type_] = self._charger(type_)
        return self._classes[type_]

    def _charger(self, type_):
        if type_ in FOURNIS:
            module, _, nom = FOURNIS[type_].partition(":")
            return self._extraire(importlib.import_module(f"silence.instruments.{module}"), nom)
        fichier = self.fichier(type_)
        if not fichier.is_file():
            raise ErreurRack(f"L'instrument « {type_.removeprefix(PREFIXE)} » est introuvable.")
        spec = importlib.util.spec_from_file_location(f"silence_perso_{fichier.stem}", fichier)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module  # sinon Numba ne sait pas relire au lancement suivant ce qu'il a compilé
        try:
            spec.loader.exec_module(module)
            return self._extraire(module)
        except ErreurRack:
            raise
        except Exception as e:  # le fichier peut avoir été modifié à la main
            raise ErreurRack(f"{fichier.name} ne se charge pas : {e}") from e

    @staticmethod
    def _extraire(module, nom=""):
        for cle, classe in vars(module).items():
            if inspect.isclass(classe) and issubclass(classe, Instrument) and classe is not Instrument and nom in ("", cle):
                return classe
        raise ErreurRack(f"{module.__name__} ne contient aucun instrument.")

    def fichier(self, type_):
        nom = str(type_).removeprefix(PREFIXE)
        if not nom or nom != Path(nom).name or not type_.startswith(PREFIXE):
            raise ErreurRack(f"Type d'instrument inconnu : {type_}")
        return self.dossier / f"{nom}.py"

    def schema(self, type_):
        """Schéma d'un instrument, ou None s'il a été écrit à la main."""
        texte = self.classe(type_).schema
        return json.loads(texte) if texte else None

    def emporter(self, types):
        """Les schémas des instruments personnels parmi `types`, à ranger dans un projet pour qu'il s'ouvre ailleurs."""
        return {t: s for t in dict.fromkeys(types) if t.startswith(PREFIXE) and (s := self.schema(t))}

    def accueillir(self, instruments):
        """Ajoute les instruments qu'un projet apporte et qui manquent ici. Renvoie la liste des problèmes.

        Un instrument déjà présent n'est jamais remplacé. Le code est réécrit à partir du schéma : un projet
        ne peut pas en apporter.
        """
        if not isinstance(instruments, dict):
            return ["Les instruments de ce projet sont illisibles."]
        problemes = []
        for type_, schema in instruments.items():
            try:
                if not self.fichier(type_).is_file():
                    self.enregistrer(schema, type_)
            except (ErreurRack, generateur.ErreurSchema, AttributeError) as e:
                problemes.append(f"Instrument ignoré : {e}")
        return problemes

    def enregistrer(self, schema, type_=None):
        """Écrit la classe d'un schéma et la compile. Renvoie son type.

        Si la compilation échoue, l'ancien fichier est remis en place.
        """
        texte = generateur.generer(schema)
        type_ = type_ or PREFIXE + self._nom_libre(generateur.identifiant(schema.get("nom"), "instrument"))
        fichier = self.fichier(type_)
        fichier.parent.mkdir(parents=True, exist_ok=True)
        ancien = fichier.read_text() if fichier.exists() else None
        ancienne_classe = self._classes.pop(type_, None)
        fichier.write_text(texte)
        # Python croit inchangé un fichier de même taille réécrit dans la même seconde, et relirait l'ancien code.
        Path(importlib.util.cache_from_source(str(fichier))).unlink(missing_ok=True)
        importlib.invalidate_caches()
        try:
            classe = self._charger(type_)
            classe.adresse_noyau()
        except Exception as e:
            if ancien is None:
                fichier.unlink()
            else:
                fichier.write_text(ancien)
                self._classes[type_] = ancienne_classe or self._charger(type_)
            raise ErreurRack(f"L'instrument ne se compile pas : {e}") from e
        self._classes[type_] = classe
        return type_

    def _nom_libre(self, base):
        nom, i = base, 1
        while (self.dossier / f"{nom}.py").exists():
            i += 1
            nom = f"{base}_{i}"
        return nom
