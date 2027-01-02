"""Traduit un schéma de l'éditeur en une classe Python pour le rack.

Un schéma est un dictionnaire :

    {"nom": "...", "famille": "...", "voix": {"mode": "notes", "nombre": 8},
     "noeuds": [{"id": "n1", "type": "oscillateur", "x": 0, "y": 0, "reglages": {}}],
     "fils": [["n1", "sortie", "n2", "entree"]]}

Le mode des voix décide de ce qu'est une voix :
- "notes" : chaque note jouée prend une voix (synthé) ;
- "sons" : chaque voix est un son qui répond à une note fixe (batterie) ;
- "pistes" : toutes les voix tournent en permanence (mélangeur).
"""
import ast
import json
import keyword
import math
import re
import unicodedata

from ..instrument import Instrument
from .micro import MICROS

MODES = ("notes", "sons", "pistes")
VOIX_MAX = 32


class ErreurSchema(Exception):
    def __init__(self, message, noeud=None):
        super().__init__(message)
        self.noeud = noeud


def identifiant(texte, defaut="reglage"):
    """Transforme un titre en nom de variable Python."""
    t = unicodedata.normalize("NFKD", str(texte)).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z0-9]+", "_", t).strip("_") or defaut
    if t[0].isdigit():
        t = f"_{t}"
    if keyword.iskeyword(t) or hasattr(Instrument, t) or t in ("entrees", "sorties", "params", "fichiers"):
        t += "_"
    return t


def _nombre(x, noeud=None):
    try:
        v = float(x)
    except (TypeError, ValueError):
        v = math.nan
    if not math.isfinite(v):
        raise ErreurSchema(f"« {x} » n'est pas un nombre.", noeud)
    return v


class _Traduction:
    def __init__(self, schema):
        self.schema = schema
        self.nom = str(schema.get("nom") or "").strip() or "Sans nom"
        voix = schema.get("voix") or {}
        self.mode = voix.get("mode", "notes")
        if self.mode not in MODES:
            raise ErreurSchema(f"Mode de voix inconnu : {self.mode}")
        self.voix = voix
        self.nb = int(_nombre(voix.get("nombre", 8)))
        if not 1 <= self.nb <= VOIX_MAX:
            raise ErreurSchema(f"Le nombre de voix doit être entre 1 et {VOIX_MAX}.")
        self.noeuds = {}
        for n in schema.get("noeuds", []):
            if n.get("type") not in MICROS:
                raise ErreurSchema(f"Micro-module inconnu : {n.get('type')}", n.get("id"))
            if not re.fullmatch(r"[a-z][a-z0-9_]*", str(n.get("id"))) or n["id"] in self.noeuds:
                raise ErreurSchema(f"Identifiant de micro-module invalide : {n.get('id')}")
            self.noeuds[n["id"]] = n
        self.arrivees = {}  # (nœud, entrée) -> [(nœud, sortie)]
        for a, sortie, b, entree in schema.get("fils", []):
            if a not in self.noeuds or b not in self.noeuds:
                raise ErreurSchema("Un fil mène à un micro-module qui n'existe plus.")
            if sortie not in dict(self.micro(a).sorties) or entree not in {e.cle for e in self.micro(b).entrees}:
                raise ErreurSchema("Un fil mène à une prise qui n'existe pas.", b)
            self.arrivees.setdefault((b, entree), []).append((a, sortie))

    def micro(self, ident):
        return MICROS[self.noeuds[ident]["type"]]

    def reglage(self, ident, cle):
        definition = next(r for r in self.micro(ident).reglages if r.cle == cle)
        return self.noeuds[ident].get("reglages", {}).get(cle, definition.defaut)

    def _par_voix(self, ident):
        return any(r.cle == "par_voix" for r in self.micro(ident).reglages) and bool(self.reglage(ident, "par_voix"))

    # Domaines et ordre de calcul

    def _domaines(self):
        """Trouve ce qui est calculé une fois par voix."""
        self.dans_voix = {i for i in self.noeuds if self.micro(i).special == "note" or self._par_voix(i)}
        change = True
        while change:
            change = False
            for (b, _), sources in self.arrivees.items():
                if b in self.dans_voix or self.micro(b).special == "somme":
                    continue
                if any(a in self.dans_voix for a, _ in sources):
                    self.dans_voix.add(b)
                    change = True
        for i in self.noeuds:
            special = self.micro(i).special
            if i in self.dans_voix and special == "sortie":
                raise ErreurSchema("Ajoute une « Somme des voix » avant cette sortie.", i)
            if self.mode == "pistes" and special == "note":
                raise ErreurSchema("Le mode « pistes » ne reçoit pas de notes.", i)

    def _trier(self):
        """Ordre : avant les voix, pendant, après. Une boucle sans retard est refusée."""
        VOIX = "*voix*"

        def groupe(i):
            return VOIX if i in self.dans_voix or self.micro(i).special == "somme" else i

        def trier(elements, amont):
            ordre, etat = [], {}

            def visiter(i, chemin):
                if etat.get(i) == 2:
                    return
                if etat.get(i) == 1:
                    vrai = next((x for x in reversed(chemin) if x != VOIX), None)
                    raise ErreurSchema(
                        "Ces fils forment une boucle. Ajoute un « Retard d'un échantillon » ou une « Ligne à retard » "
                        "dans la boucle.", vrai)
                etat[i] = 1
                for j in amont(i):
                    visiter(j, chemin + [i])
                etat[i] = 2
                ordre.append(i)

            for i in elements:
                visiter(i, [])
            return ordre

        amont = {i: [] for i in self.noeuds}
        for (b, entree), sources in self.arrivees.items():
            if entree not in self.micro(b).differees:
                amont[b] += [a for a, _ in sources]
        voix = [i for i in self.noeuds if groupe(i) == VOIX]
        self.ordre_voix = trier(voix, lambda i: [j for j in amont[i] if groupe(j) == VOIX and self.micro(j).special != "somme"])
        # Une somme lue par une voix demande un retard d'un échantillon.
        for i in voix:
            if any(self.micro(j).special == "somme" for j in amont[i]):
                raise ErreurSchema("Pour renvoyer la somme des voix vers les voix, passe par un retard.", i)
        amont_global = {VOIX: []}
        for i in self.noeuds:
            g = groupe(i)
            amont_global.setdefault(g, [])
            amont_global[g] += [groupe(j) for j in amont[i] if g != VOIX or groupe(j) != VOIX]
        ordre = trier(list(amont_global), lambda i: list(dict.fromkeys(amont_global[i])))
        self.a_des_voix = bool(voix)
        # Tout ce dont les voix ont besoin passe avant elles.
        besoin, pile = set(), list(amont_global[VOIX])
        while pile:
            i = pile.pop()
            if i not in besoin:
                besoin.add(i)
                pile += amont_global[i]
        self.avant = [i for i in ordre if i in besoin]
        self.apres = [i for i in ordre if i not in besoin and i != VOIX]

    # Prises et réglages

    def _declarer(self):
        pris = set()

        def cle_libre(titre, defaut):
            base = identifiant(titre, defaut)
            cle, i = base, 1
            while cle in pris:
                i += 1
                cle = f"{base}_bis{i}"
            pris.add(cle)
            return cle

        self.lignes_seules, self.lignes_repetees, self.defauts_repetes = [], [], {}
        self.index = {}  # nœud -> premier numéro dans e, s, p ou les fichiers
        listes = {genre: ([], []) for genre in ("e", "s", "p", "f")}  # seules, répétées
        rangs = sorted(self.noeuds, key=lambda i: (self.noeuds[i].get("rang", 0), self.noeuds[i].get("y", 0),
                                                   self.noeuds[i].get("x", 0)))
        for i in rangs:
            micro = self.micro(i)
            if micro.special not in ("entree", "sortie", "bouton", "lecteur"):
                continue
            titre = str(self.reglage(i, "nom")).strip() or micro.titre
            prefixe = {"entree": "entree", "sortie": "sortie"}.get(micro.special, "")
            simple = identifiant(titre, micro.type)
            cle = cle_libre(titre if simple.startswith(prefixe) else f"{prefixe} {titre}", micro.type)
            repete = self._par_voix(i)
            if micro.special == "entree":
                genre, texte = "e", f"{'EntreeCV' if micro.type.endswith('cv') else 'EntreeAudio'}({titre!r})"
            elif micro.special == "sortie":
                genre, texte = "s", f"{'SortieCV' if micro.type.endswith('cv') else 'SortieAudio'}({titre!r})"
            elif micro.special == "lecteur":
                genre, texte = "f", f"Fichier({titre!r}, defaut={str(self.reglage(i, 'fichier'))!r})"
            else:
                genre, texte = "p", self._texte_bouton(i, titre)
            listes[genre][repete].append(i)
            if repete:
                self.lignes_repetees.append(f"{cle}={texte}")
                defauts = self.noeuds[i].get("reglages", {}).get("defauts")
                if defauts:
                    self.defauts_repetes[cle] = [str(d) if genre == "f" else _nombre(d, i) for d in defauts][:self.nb]
            else:
                self.lignes_seules.append(f"{cle} = {texte}")
        for genre, (seules, repetees) in listes.items():
            suivant = 0
            for i in seules:
                self.index[i] = suivant
                suivant += 1
            if genre == "p" and self.mode == "sons":
                self.lignes_seules.append("tenue = Choix('Mode', ('Coup entier', 'Tenu'))")
                self.p_tenue = suivant
                suivant += 1
            for i in repetees:
                self.index[i] = suivant
                suivant += self.nb
            if genre == "p" and self.mode == "sons":
                self.p_notes, self.p_groupes = suivant, suivant + self.nb
                self.lignes_repetees += ["note=Param('Note', 36, 0, 127, courbe='entier')",
                                         "etouffe=Param('Étouffe', 0, 0, 8, courbe='entier')"]
                self.defauts_repetes["note"] = self.voix.get("notes") or [36 + v for v in range(self.nb)]
                self.defauts_repetes["etouffe"] = self.voix.get("groupes") or [0] * self.nb
            if genre == "f":
                self.nb_fichiers = suivant

    def _texte_bouton(self, i, titre):
        r = lambda cle: self.reglage(i, cle)  # noqa: E731
        groupe = f", groupe={str(r('groupe'))!r}" if r("groupe") else ""
        defaut = _nombre(r("defaut"), i)
        if self.micro(i).type == "choix":
            choix = tuple(c.strip() for c in str(r("choix")).split(",") if c.strip())
            if len(choix) < 2:
                raise ErreurSchema("Une liste demande au moins deux choix.", i)
            return f"Choix({titre!r}, {choix!r}, {int(max(0, min(len(choix) - 1, defaut)))}{groupe})"
        mini, maxi = _nombre(r("mini"), i), _nombre(r("maxi"), i)
        if not mini < maxi:
            raise ErreurSchema("Le minimum doit être plus petit que le maximum.", i)
        if r("courbe") == "log" and mini <= 0:
            raise ErreurSchema("Une courbe log demande un minimum plus grand que 0.", i)
        if r("courbe") not in ("lin", "log", "entier"):
            raise ErreurSchema("Courbe inconnue.", i)
        defaut = max(mini, min(maxi, defaut))
        texte = f"Param({titre!r}, {defaut:g}, {mini:g}, {maxi:g}"
        if r("unite"):
            texte += f", unite={str(r('unite'))!r}"
        if r("courbe") != "lin":
            texte += f", courbe={r('courbe')!r}"
        return texte + (", cv=True" if r("cv") else "") + groupe + ")"

    # Code

    def _reserver(self):
        """Range l'état et la mémoire de chaque micro-module."""
        self.avec_notes = self.a_des_voix and self.mode != "pistes"
        case = f"{self.nb} * TAILLE_VOIX + TAILLE_COMMUNE" if self.avec_notes else "0"
        self.etats, decalage = {}, 0
        self.prologue, self.tailles, self.memoires = [], [], {}
        for i in self.noeuds:
            micro = self.micro(i)
            fois = self.nb if i in self.dans_voix else 1
            if micro.etat:
                debut = f"Z0 + {decalage}"
                self.etats[i] = f"{debut} + v * {micro.etat}" if fois > 1 else debut
                decalage += micro.etat * fois
            if micro.memoire:
                valeurs = {r.cle: repr(max(0.0, min(120000.0, _nombre(self.reglage(i, r.cle), i)))) for r in micro.reglages}
                taille = micro.memoire.format(**valeurs)
                self.prologue += [f"longueur_{i} = {taille}", f"memoire_{i} = libre", f"libre += longueur_{i} * {fois}"]
                self.tailles.append(f"({taille}) * {fois}")
                self.memoires[i] = f"memoire_{i} + v * longueur_{i}" if fois > 1 else f"memoire_{i}"
        self.debut_etat, self.nb_etat = case, decalage

    def _valeur(self, i, entree):
        sources = self.arrivees.get((i, entree.cle))
        if sources:
            texte = " + ".join(f"{a}_{s}" for a, s in sources)
            return f"({texte})" if len(sources) > 1 else texte
        return repr(_nombre(self.noeuds[i].get("reglages", {}).get(entree.cle, entree.defaut), i))

    def _code(self, i, modeles):
        micro = self.micro(i)
        noms = {cle: f"{i}_{cle}" for cle, _ in micro.sorties}
        noms.update({e.cle: self._valeur(i, e) for e in micro.entrees})
        if micro.special in ("entree", "sortie", "bouton"):
            k = f"{self.index[i]}" + (" + v" if self._par_voix(i) else "")
            if micro.special == "entree":
                return [f"{i}_sortie = e[{k}, i]"]
            if micro.special == "sortie":
                return [f"s[{k}, i] = {noms['entree']}"]
            return [f"{i}_sortie = p[{k}]"]
        if micro.special == "note":
            return [f"{i}_hauteur = dsp.note_vers_hauteur(z[k + V_NOTE]) + z[bend]", f"{i}_porte = z[k + V_PORTE]",
                    f"{i}_level = z[k + V_LEVEL]", f"{i}_declenche = z[k + V_DECLENCHE]"]
        if micro.special == "somme":
            return [f"{i}_sortie += {noms['entree']}"]
        if micro.special == "lecteur":
            f = f"3 * ({self.index[i]}" + (" + v)" if self._par_voix(i) else ")")
            return [f"{i}_sortie = dsp.lecteur(z, {self.etats[i]}, m, m[{f}], m[{f} + 1], m[{f} + 2], "
                    f"{noms['declenche']}, {noms['demi_tons']}, sr)"]
        noms.update({r.cle: repr(_nombre(self.reglage(i, r.cle), i)) for r in micro.reglages})
        noms.update(z=self.etats.get(i, ""), m=self.memoires.get(i, ""), longueur=f"longueur_{i}")
        return [m.format(**noms) for m in modeles]

    def _fin_de_voix(self):
        """Condition qui libère une voix devenue silencieuse."""
        env = [i for i in self.ordre_voix if self.micro(i).type == "adsr"]
        sons = [i for i in self.ordre_voix if self.micro(i).special == "lecteur"]
        fini = " and ".join(["z[k + V_PORTE] == 0.0"] + [f"{i}_sortie == 0.0" for i in env])
        if sons:
            muet = " and ".join(f"z[{self.etats[i]} + 4] == 0.0 and z[{self.etats[i]} + 2] == 0.0" for i in sons)
            autres = [i for i in self.ordre_voix if self.micro(i).type in ("oscillateur", "bruit")]
            if not autres:
                fini = f"({fini}) or ({muet})"
        return fini

    def _corps(self):
        t = []
        if self.tailles:
            t += [f"libre = int(m[{3 * self.nb_fichiers}])", *self.prologue]
        if self.nb_etat or self.avec_notes:
            t.append(f"Z0 = {self.debut_etat}")
        if self.avec_notes:
            t += [f"bend = {self.nb} * TAILLE_VOIX + Z_BEND", "suivant = 0"]
        t.append("for i in range(n):")
        c = []
        if self.avec_notes:
            c += ["while suivant < len(ev) and ev[suivant, EV_DECALAGE] <= i:"]
            appel = "ev[suivant, EV_TYPE], ev[suivant, EV_NOTE], ev[suivant, EV_LEVEL]"
            if self.mode == "sons":
                c.append(f"    dsp.declencher(z, {self.nb}, {appel}, p, {self.p_notes}, {self.p_groupes}, p[{self.p_tenue}])")
            else:
                c.append(f"    dsp.repartir(z, {self.nb}, {appel})")
            c.append("    suivant += 1")
        for i in self.avant:
            c += self._code(i, self.micro(i).code)
        if self.a_des_voix:
            c += [f"{i}_sortie = 0.0" for i in self.ordre_voix if self.micro(i).special == "somme"]
            c.append(f"for v in range({self.nb}):")
            v = []
            if self.avec_notes:
                v += ["k = v * TAILLE_VOIX", "if z[k + V_ACTIVE] == 0.0:", "    continue"]
            for i in self.ordre_voix:
                v += self._code(i, self.micro(i).code)
            for i in self.ordre_voix:
                v += self._code(i, self.micro(i).code_apres) if self.micro(i).code_apres else []
            if self.avec_notes:
                v += [f"if {self._fin_de_voix()}:", "    z[k + V_ACTIVE] = z[k + V_PORTE] = 0.0"]
            c += [f"    {x}" for x in v or ["pass"]]
        for i in self.apres:
            c += self._code(i, self.micro(i).code)
        for i in self.avant + self.apres:
            c += self._code(i, self.micro(i).code_apres) if self.micro(i).code_apres else []
        return t + [f"    {x}" for x in c or ["pass"]]

    def traduire(self):
        self._domaines()
        self._trier()
        if not any(self.micro(i).special == "sortie" for i in self.noeuds):
            raise ErreurSchema("Ajoute au moins une sortie.")
        self._declarer()
        self._reserver()
        classe = "".join(m.capitalize() for m in identifiant(self.nom, "instrument").split("_")) or "Instrument"
        if classe[0].isdigit() or classe in ("Instrument", "Param", "Choix", "Fichier", "Repete"):
            classe = f"Mon{classe}"
        attributs = [f"nom = {self.nom!r}", f"famille = {str(self.schema.get('famille') or 'Mes instruments')!r}"]
        if self.avec_notes:
            attributs.append("recoit_notes = True")
        attributs.append(f"taille_etat = {self.debut_etat} + {self.nb_etat}")
        attributs.append("schema = SCHEMA")
        attributs += [""] + self.lignes_seules
        if self.lignes_repetees:
            titre = self.voix.get("titre") or {"sons": "Son", "pistes": "Piste"}.get(self.mode, "Voix")
            suite = "".join(f"\n        {ligne}," for ligne in self.lignes_repetees)
            noms = f"\n        noms={tuple(self.voix['noms'])!r}," if self.voix.get("noms") else ""
            attributs.append(
                f"voies = Repete(\n        {self.nb}, {titre!r},\n        defauts={self.defauts_repetes!r},{noms}{suite}\n    )")
        texte = json.dumps(self.schema, ensure_ascii=False, separators=(",", ":"))
        memoire = ""
        if self.tailles:
            memoire = ("\n    @classmethod\n    def taille_memoire(cls, sr):\n        return " + " + ".join(self.tailles) + "\n")
        corps = "\n".join(f"        {x}" for x in self._corps())
        return (
            f'"""{_sans_guillemets(self.nom)}. Écrit par l\'éditeur de Silence : modifie plutôt le schéma."""\n'
            "from silence import dsp\n"
            "from silence.dsp import *  # noqa: F401,F403\n"
            "from silence.instrument import (  # noqa: F401\n"
            "    Choix, EntreeAudio, EntreeCV, Fichier, Instrument, Param, Repete, SortieAudio, SortieCV, noyau)\n\n"
            f"SCHEMA = {texte!r}\n\n\n"
            f"class {classe}(Instrument):\n"
            + "\n".join(f"    {a}" if a else "" for a in attributs)
            + f"\n{memoire}\n    @noyau\n    def calcule(e, s, p, z, m, ev, n, sr):\n{corps}\n"
        )


def _sans_guillemets(texte):
    return re.sub(r'["\\\n\r]', " ", texte)


def generer(schema):
    """Renvoie le texte du module Python. Lève ErreurSchema si le schéma est incomplet."""
    try:
        return _Traduction(schema).traduire()
    except (KeyError, AttributeError, TypeError, ValueError) as e:
        raise ErreurSchema(f"Schéma illisible : {e}") from e


def lire_schema(texte):
    """Retrouve le schéma dans un fichier Python, sans l'exécuter."""
    for instruction in ast.parse(texte).body:
        if isinstance(instruction, ast.Assign) and getattr(instruction.targets[0], "id", "") == "SCHEMA":
            return json.loads(ast.literal_eval(instruction.value))
    return None
