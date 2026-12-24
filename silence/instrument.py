"""La classe Instrument : tout ce que le rack et le compilateur doivent savoir.

Un instrument déclare ses prises et ses réglages comme attributs de classe, et
fournit un noyau de calcul. Le rack fabrique sa boîte à partir de ces
déclarations : une ligne `Param` de plus donne un bouton de plus.

    class Gain(Instrument):
        nom = "Gain"
        entree = EntreeAudio("Entrée")
        sortie = SortieAudio("Sortie")
        volume = Param("Volume", 0.5)

        @noyau
        def calcule(e, s, p, z, m, ev, n, sr):
            for i in range(n):
                s[0, i] = e[0, i] * p[0]

Le noyau reçoit, dans l'ordre de déclaration : les entrées `e`, les sorties `s`,
les réglages `p`, sa mémoire d'états `z`, sa grande mémoire `m` (sons, lignes à
retard), les événements `ev`, le nombre d'échantillons `n` et la fréquence `sr`.

La grande mémoire `m` commence par un sommaire. Pour le fichier numéro f, les
cases 3f, 3f+1 et 3f+2 donnent son début, sa longueur et sa fréquence. La case
qui suit le dernier fichier donne le début de la partie libre, dont la taille
vient de `taille_memoire`.

Le noyau ne doit rien allouer et n'utiliser que ce que Numba sait compiler.
"""
from copy import copy

import numpy as np
from numba import njit, types

TRANCHE = 64  # le moteur calcule toujours par tranches de 64 échantillons au plus

_v = types.Array(types.float64, 1, "C")
_t = types.Array(types.float64, 2, "C")
SIGNATURE = (_t, _t, _v, _v, _v, _t, types.int64, types.float64)


def noyau(fonction):
    """Marque une fonction comme noyau de calcul. Elle est compilée à la demande."""
    return staticmethod(njit(nogil=True, cache=True, error_model="numpy")(fonction))


class _Declaration:
    cle = ""  # nom de l'attribut, posé par la classe
    titre = ""

    def __set_name__(self, _, cle):
        self.cle = cle
        self.titre = self.titre or cle.replace("_", " ").capitalize()


class Prise(_Declaration):
    est_entree = est_cv = False

    def __init__(self, titre="", plage=None):
        self.titre = titre
        self.plage = plage or ((0.0, 1.0) if self.est_cv else (-1.0, 1.0))


class EntreeAudio(Prise):
    est_entree = True


class SortieAudio(Prise):
    pass


class EntreeCV(Prise):
    est_entree = est_cv = True


class SortieCV(Prise):
    est_cv = True


class Param(_Declaration):
    """Un réglage continu. `cv=True` ajoute une prise CV à l'arrière du bouton."""

    LINEAIRE, LOG, ENTIER = 0, 1, 2

    def __init__(self, titre="", defaut=0.5, mini=0.0, maxi=1.0, unite="", courbe="lin", cv=False, groupe="", aide=""):
        self.titre, self.defaut, self.mini, self.maxi = titre, float(defaut), float(mini), float(maxi)
        self.unite, self.cv, self.groupe, self.aide = unite, cv, groupe, aide
        self.courbe = {"lin": self.LINEAIRE, "log": self.LOG, "entier": self.ENTIER}[courbe]
        if self.courbe == self.LOG and self.mini <= 0:
            raise ValueError("Une courbe log demande un minimum plus grand que 0.")
        if not self.mini < self.maxi:
            raise ValueError("Le minimum doit être plus petit que le maximum.")
        if not self.mini <= self.defaut <= self.maxi:
            raise ValueError("La valeur par défaut est hors des limites.")

    lisse = property(lambda self: self.courbe != self.ENTIER)

    def vers_position(self, valeur):
        """Valeur réelle vers position du bouton, entre 0 et 1."""
        v = min(self.maxi, max(self.mini, float(valeur)))
        if self.courbe == self.LOG:
            return float(np.log(v / self.mini) / np.log(self.maxi / self.mini))
        return (v - self.mini) / (self.maxi - self.mini)

    def vers_valeur(self, position):
        x = min(1.0, max(0.0, float(position)))
        if self.courbe == self.LOG:
            return self.mini * (self.maxi / self.mini) ** x
        v = self.mini + x * (self.maxi - self.mini)
        return float(np.floor(v + 0.5)) if self.courbe == self.ENTIER else v

    def texte(self, valeur):
        if self.courbe == self.ENTIER:
            return f"{int(round(valeur))} {self.unite}".strip()
        if self.unite == "s" and valeur < 1:
            return f"{1000 * valeur:.3g} ms"
        if self.unite == "Hz" and valeur >= 1000:
            return f"{valeur / 1000:.3g} kHz"
        if not self.unite and self.mini == 0 and self.maxi == 1:
            return f"{100 * valeur:.0f} %"
        return f"{valeur:.3g} {self.unite}".strip()


class Choix(Param):
    """Un réglage à choisir dans une liste. Le noyau reçoit le numéro du choix."""

    def __init__(self, titre, choix, defaut=0, groupe="", aide=""):
        super().__init__(titre, defaut, 0, len(choix) - 1, courbe="entier", groupe=groupe, aide=aide)
        self.choix = tuple(choix)

    def texte(self, valeur):
        return self.choix[int(round(valeur))]


class Fichier(_Declaration):
    """Un son WAV ou MP3, chargé en mémoire."""

    def __init__(self, titre="", groupe="", defaut=""):
        self.titre, self.groupe, self.defaut = titre, groupe, defaut


class Repete:
    """Répète des déclarations : `Repete(12, "Son", volume=Param(...))`.

    Les attributs deviennent volume_1 à volume_12, groupés par « Son 1 »…
    Les valeurs d'un même réglage se suivent dans `p`.
    """

    def __init__(self, nombre, groupe, defauts=None, noms=None, **declarations):
        self.nombre, self.groupe, self.declarations = nombre, groupe, declarations
        self.defauts, self.noms = defauts or {}, noms or ()

    def developper(self):
        for cle, modele in self.declarations.items():
            for i in range(self.nombre):
                d = copy(modele)
                nom = self.noms[i] if i < len(self.noms) else ""
                groupe = f"{self.groupe} {i + 1}" + (f" : {nom}" if nom else "")
                if isinstance(d, Prise):
                    d.titre = f"{modele.titre} {i + 1}"
                else:
                    d.groupe = groupe
                valeurs = self.defauts.get(cle, ())
                if i < len(valeurs):
                    d.defaut = valeurs[i]
                d.cle = f"{cle}_{i + 1}"
                d.serie = (cle, i)
                yield d


class Instrument:
    nom = ""  # affiché dans le rack
    famille = "Instruments"
    recoit_notes = False
    taille_etat = 0  # nombre de cases de `z`
    materiel = ""  # "entree" ou "sortie" pour les prises de la carte son
    schema = None  # texte JSON du schéma, si la classe vient de l'éditeur

    def __init_subclass__(cls, **options):
        super().__init_subclass__(**options)
        cls.entrees, cls.sorties, cls.params, cls.fichiers = [], [], [], []
        declarations = []
        for base in reversed(cls.__mro__):
            for valeur in vars(base).values():
                if isinstance(valeur, Repete):
                    declarations += valeur.developper()
                elif isinstance(valeur, _Declaration):
                    declarations.append(valeur)
        cles = [d.cle for d in declarations]
        if len(set(cles)) != len(cles):
            raise ValueError(f"{cls.__name__} : deux déclarations portent le même nom.")
        for d in declarations:
            if isinstance(d, Param):
                cls.params.append(d)
            elif isinstance(d, Fichier):
                cls.fichiers.append(d)
            else:
                (cls.entrees if d.est_entree else cls.sorties).append(d)
        # Un réglage pilotable reçoit sa propre entrée CV, après les entrées déclarées.
        cls.nb_entrees_noyau = len(cls.entrees)
        cls.cv_des_params = {}
        for i, p in enumerate(cls.params):
            if p.cv:
                prise = EntreeCV(f"CV {p.titre}" + (f" {p.serie[1] + 1}" if hasattr(p, "serie") else ""))
                prise.cle = f"cv_{p.cle}"
                cls.cv_des_params[i] = len(cls.entrees)
                cls.entrees.append(prise)
        cls.nom = cls.__dict__.get("nom") or cls.__name__

    @staticmethod
    def calcule(e, s, p, z, m, ev, n, sr):
        raise NotImplementedError

    @classmethod
    def taille_memoire(cls, sr):
        """Nombre de cases de `m` à réserver, en plus des sons chargés."""
        return 0

    @classmethod
    def adresse_noyau(cls):
        """Compile le noyau si besoin, et renvoie l'adresse de sa fonction native."""
        fonction = cls.calcule
        if not hasattr(fonction, "compile"):
            raise TypeError(f"{cls.nom} : la méthode calcule doit être décorée avec @noyau.")
        fonction.compile(SIGNATURE)
        resultat = fonction.overloads[SIGNATURE]
        return resultat.library.get_pointer_to_function(resultat.fndesc.llvm_cfunc_wrapper_name)
