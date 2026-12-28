"""Une composition : des pistes, des boucles de notes, et des clips qui les placent dans le temps.

Un clip joue une boucle pendant `duree`. Plus long que la boucle, il la répète.
Plus court, il n'en joue que le début. Copier un clip ne copie pas la boucle :
la corriger une fois la corrige partout, jusqu'à ce qu'on détache un clip.

Un `Morceau` ne change jamais : chaque modification en renvoie un nouveau.
Annuler revient donc à reprendre l'ancien, et le fil du pilote peut lire le
morceau pendant que l'interface en prépare un autre.
"""
import itertools
from bisect import bisect_right
from dataclasses import dataclass, field, replace
from functools import cached_property

from .grille import lire_texte
from .harmonie import GAMMES, couleur_de, lire_accord

PAR_TEMPS = 96  # tics par noire : tombe juste pour les triples croches et les triolets
NB_COULEURS = 8
CLES = {"sol": "Clé de sol", "fa": "Clé de fa", "piano": "Piano, deux portées", "batterie": "Batterie"}
SWING_MIN, SWING_MAX = 0.5, 0.75
_HISTOIRE_MAX = 300
_SANS_FIN = 1 << 40
SANS_ACCORD = "N.C."

_numeros = itertools.count(1)


def _numero():
    return next(_numeros)


@dataclass(frozen=True)
class NoteBoucle:
    debut: int  # en tics depuis le début de la boucle
    duree: int
    note: int
    level: float = 0.75

    @property
    def fin(self):
        return self.debut + self.duree


@dataclass(frozen=True)
class Boucle:
    id: int
    nom: str
    duree: int
    notes: tuple = ()
    couleur: int = 0
    # Une phrase écrite sur la partition s'allonge toute seule quand on écrit à sa suite.
    phrase: bool = False


@dataclass(frozen=True)
class Clip:
    id: int
    piste: int
    boucle: int
    debut: int
    duree: int
    decalage: int = 0  # endroit de la boucle où le clip commence

    @property
    def fin(self):
        return self.debut + self.duree


@dataclass(frozen=True)
class Piste:
    id: int
    nom: str
    canal: int
    cle: str = "sol"
    muette: bool = False
    seule: bool = False


@dataclass(frozen=True)
class Evenement:
    """Une note telle qu'on l'entend : placée dans le morceau et coupée au bord de son clip."""

    debut: int
    fin: int
    note: NoteBoucle
    clip: Clip
    passage: int  # 0 la première fois que la boucle passe


@dataclass(frozen=True)
class AccordPose:
    """Un accord écrit au-dessus de la musique. Il dure jusqu'au suivant."""

    debut: int
    texte: str  # écrit comme dans une grille, « N.C. » pour aucun accord
    gamme: str = ""  # clé de GAMMES, vide pour la gamme habituelle
    tenu: bool = False  # commencé avant ce qu'on regarde

    def couleur(self, armure):
        return couleur_de(self.texte, armure, self.gamme)


def cle_pour(nom, canal):
    if canal == 10:
        return "batterie"
    nom = nom.casefold()
    return "fa" if "bass" in nom else "piano" if "piano" in nom else "sol"


def ranger(notes, neuves=()):
    """Trie les notes. Deux notes de même hauteur ne se chevauchent pas, et `neuves` l'emportent."""
    neuves = list(dict.fromkeys(neuves))
    par_hauteur = {}
    for n in [*(n for n in notes if n not in neuves), *neuves]:
        par_hauteur.setdefault(n.note, {})[n.debut] = n  # au même instant, la dernière reste
    resultat = []
    for groupe in par_hauteur.values():
        suite = [groupe[d] for d in sorted(groupe)]
        for n, apres in zip(suite, [*suite[1:], None]):
            resultat.append(replace(n, duree=apres.debut - n.debut) if apres and n.fin > apres.debut else n)
    return tuple(sorted(resultat, key=lambda n: (n.debut, n.note)))


@dataclass(frozen=True)
class Morceau:
    pistes: tuple = ()
    boucles: tuple = ()
    clips: tuple = ()
    temps: int = 4  # noires par mesure
    armure: int = 0  # dièses à la clé, ou bémols en négatif
    swing: float = 0.5
    accords: tuple = ()  # AccordPose, dans l'ordre

    # Lecture

    @cached_property
    def _boucles(self):
        return {b.id: b for b in self.boucles}

    @cached_property
    def _clips(self):
        return {c.id: c for c in self.clips}

    @cached_property
    def _pistes(self):
        return {p.id: p for p in self.pistes}

    def boucle(self, ident):
        return self._boucles.get(ident)

    def clip(self, ident):
        return self._clips.get(ident)

    def piste(self, ident):
        return self._pistes.get(ident)

    def rang(self, piste):
        return next(i for i, p in enumerate(self.pistes) if p.id == piste)

    def clips_de(self, piste):
        return sorted((c for c in self.clips if c.piste == piste), key=lambda c: c.debut)

    @property
    def mesure(self):
        return self.temps * PAR_TEMPS

    @property
    def fin(self):
        """Fin du dernier clip, arrondie à la mesure. Au moins une mesure."""
        return self.arrondir(max((c.fin for c in self.clips), default=1))

    @property
    def fin_ecrite(self):
        """Comme `fin`, en comptant aussi les accords notés plus loin."""
        return max(self.fin, self.arrondir(self.accords[-1].debut + 1)) if self.accords else self.fin

    def arrondir(self, t):
        """La barre de mesure à t, ou la suivante."""
        return max(1, -(-t // self.mesure)) * self.mesure

    def libre_apres(self, clip):
        """Début du clip suivant sur la même piste, ou None."""
        return min((c.debut for c in self.clips if c.piste == clip.piste and c.debut >= clip.fin and c.id != clip.id), default=None)

    def notes_du_clip(self, clip, a=None, b=None):
        """Les notes jouées par un clip et qui commencent entre a et b."""
        boucle = self.boucle(clip.boucle)
        a, b = max(clip.debut, clip.debut if a is None else a), min(clip.fin, clip.fin if b is None else b)
        if a >= b:
            return
        origine = clip.debut - clip.decalage
        for k in range((a - origine) // boucle.duree, (b - 1 - origine) // boucle.duree + 1):
            o = origine + k * boucle.duree
            for n in boucle.notes:
                t = o + n.debut
                if n.debut < boucle.duree and a <= t < b:
                    yield Evenement(t, min(o + min(n.fin, boucle.duree), clip.fin), n, clip, k)

    def a_jouer(self, a, b):
        """(événement, canal) de tout ce qui commence entre a et b, sans les pistes coupées."""
        solo = any(p.seule for p in self.pistes)
        for clip in self.clips:
            if clip.debut < b and clip.fin > a:
                p = self.piste(clip.piste)
                if p.seule if solo else not p.muette:
                    for e in self.notes_du_clip(clip, a, b):
                        yield e, p.canal

    def swinguer(self, t):
        """Place d'un tic, en temps, une fois les croches en l'air retardées. Les triolets ne bougent pas."""
        if self.swing <= 0.5 or t % 24:
            return t / PAR_TEMPS
        f = t % PAR_TEMPS / PAR_TEMPS
        s = self.swing
        return t // PAR_TEMPS + (f * 2 * s if f < 0.5 else s + (f - 0.5) * 2 * (1 - s))

    def extrait(self, boucle, piste, origine=None):
        """La boucle toute seule, comme un petit morceau.

        Avec `origine`, le début d'un de ses passages, elle garde les accords qui l'accompagnent là.
        """
        b, p = self.boucle(boucle), self.piste(piste)
        return replace(self, pistes=(replace(p, muette=False, seule=False),), boucles=(b,),
                       clips=(Clip(0, piste, boucle, 0, b.duree),),
                       accords=() if origine is None else tuple(
                           replace(a, debut=debut - origine, tenu=a.debut < debut)
                           for debut, _, a in self.harmonies(origine, origine + b.duree)))

    # Accords

    def harmonies(self, a, b):
        """(début, fin, accord) entre a et b, en commençant par celui qui tient déjà."""
        debuts = [x.debut for x in self.accords]
        i, resultat = max(0, bisect_right(debuts, a) - 1), []
        for x, suivant in zip(self.accords[i:], [*debuts[i + 1:], b]):
            if x.debut >= b:
                break
            if min(suivant, b) > max(x.debut, a):
                resultat.append((max(x.debut, a), min(suivant, b), x))
        return resultat

    def accord_a(self, t):
        """L'accord qui tient à cet instant, ou None."""
        return next((x for *_, x in self.harmonies(t, t + 1)), None)

    def poser_accords(self, a, b, neufs=()):
        """Remplace les accords écrits entre a et b."""
        gardes = [x for x in self.accords if not a <= x.debut < b]
        return replace(self, accords=tuple(sorted([*gardes, *neufs], key=lambda x: x.debut)))

    def ecrire_accords(self, t, texte):
        """Écrit un accord à cet instant, ou toute une suite. Renvoie (morceau, place de la suite).

        « D-7 G7 » se partage la mesure, « D-7 | G7 » en prend deux, et un texte
        vide efface. Lève ErreurGrille si un symbole est inconnu.
        """
        barre = t // self.mesure * self.mesure
        mots = texte.replace("|", " | ").split()
        if not [x for x in mots if x != "|"] or mots == ["%"]:
            return self.poser_accords(t, t + 1), barre + self.mesure
        mesures = lire_texte(" ".join(mots), temps=self.temps).mesures
        if len(mots) == 1:
            ancien = next((x for x in self.accords if x.debut == t), None)
            ecrit = _texte_accord(mesures[0].accords[0][1])
            neuf = AccordPose(t, ecrit, ancien.gamme if ancien and ancien.texte == ecrit else "")
            return self.poser_accords(t, t + 1, [neuf]), barre + self.mesure
        fin = barre + len(mesures) * self.mesure
        return self.poser_accords(barre, fin, _suite_d_accords(mesures, barre, self.mesure)), fin

    def accords_de_grille(self, grille, t=0):
        """Écrit les accords d'une grille, reprises déroulées, à partir de la mesure qui contient t."""
        barre = t // self.mesure * self.mesure
        mesures = [grille.mesures[i] for i in grille.forme()]
        return self.poser_accords(barre, barre + len(mesures) * self.mesure, _suite_d_accords(mesures, barre, self.mesure))

    # Pistes

    def ajouter_piste(self, nom, canal, cle=None):
        p = Piste(_numero(), nom, canal, cle or cle_pour(nom, canal))
        return replace(self, pistes=(*self.pistes, p)), p.id

    def changer_piste(self, ident, **champs):
        return replace(self, pistes=tuple(replace(p, **champs) if p.id == ident else p for p in self.pistes))

    def retirer_piste(self, ident):
        return replace(self, pistes=tuple(p for p in self.pistes if p.id != ident),
                       clips=tuple(c for c in self.clips if c.piste != ident))._menage()

    def deplacer_piste(self, ident, rang):
        p = self.piste(ident)
        reste = [x for x in self.pistes if x.id != ident]
        reste.insert(max(0, rang), p)
        return replace(self, pistes=tuple(reste))

    # Clips

    def _menage(self):
        """Une boucle que plus aucun clip ne joue disparaît."""
        servies = {c.boucle for c in self.clips}
        return replace(self, boucles=tuple(b for b in self.boucles if b.id in servies))

    def poser(self, neufs):
        """Pose des clips. Ce qu'ils recouvrent est raccourci, coupé en deux ou retiré."""
        ids, restes = {c.id for c in neufs}, []
        for c in self.clips:
            if c.id in ids:
                continue
            morceaux = [c]
            for n in neufs:
                if n.piste != c.piste:
                    continue
                suite = []
                for x in morceaux:
                    if n.fin <= x.debut or n.debut >= x.fin:
                        suite.append(x)
                        continue
                    if x.debut < n.debut:
                        suite.append(replace(x, duree=n.debut - x.debut))
                    if x.fin > n.fin:
                        suite.append(self._apres(x, n.fin))
                morceaux = suite
            restes += [replace(x, id=_numero()) if k else x for k, x in enumerate(morceaux)]
        return replace(self, clips=(*restes, *neufs))._menage()

    def _apres(self, clip, t):
        """Le clip, sans ce qui précède t. Ce qui reste ne change pas de place."""
        d = t - clip.debut
        return replace(clip, debut=t, duree=clip.duree - d, decalage=(clip.decalage + d) % self.boucle(clip.boucle).duree)

    def _remplacer(self, clips):
        neufs = {c.id: c for c in clips}
        return replace(self, clips=tuple(neufs.get(c.id, c) for c in self.clips))

    def _nom_libre(self, base):
        pris = {b.nom for b in self.boucles}
        return next(n for i in itertools.count(1) if (n := f"{base} {i}") not in pris)

    def _couleur_libre(self):
        prises = [b.couleur for b in self.boucles]
        return min(range(NB_COULEURS), key=lambda c: (prises.count(c), c))

    def nouvelle_boucle(self, piste, debut, duree=None, phrase=False):
        """Crée une boucle vide et le clip qui la joue. Renvoie (morceau, clip)."""
        duree = duree or self.mesure
        b = Boucle(_numero(), self._nom_libre(self.piste(piste).nom), duree, couleur=self._couleur_libre(), phrase=phrase)
        c = Clip(_numero(), piste, b.id, debut, duree)
        return replace(self, boucles=(*self.boucles, b)).poser([c]), c.id

    def deplacer(self, ids, delta, rangs=0):
        """Déplace des clips dans le temps, et de `rangs` pistes vers le bas."""
        clips = [self.clip(i) for i in ids]
        if not clips:
            return self
        delta = max(delta, -min(c.debut for c in clips))
        places = [self.rang(c.piste) for c in clips]
        rangs = max(-min(places), min(len(self.pistes) - 1 - max(places), rangs))
        return self.poser([replace(c, debut=c.debut + delta, piste=self.pistes[r + rangs].id) for c, r in zip(clips, places)])

    def copier_vers(self, ids, delta, rangs=0):
        """Comme `deplacer`, mais laisse les clips d'origine. Renvoie (morceau, copies)."""
        copies = [replace(self.clip(i), id=_numero()) for i in ids]
        avec = replace(self, clips=(*self.clips, *copies)).deplacer([c.id for c in copies], delta, rangs)
        return avec, [c.id for c in copies]

    def dupliquer(self, ids):
        """Répète des clips juste après eux. Renvoie (morceau, copies)."""
        clips = [self.clip(i) for i in ids]
        return self.copier_vers(ids, max(c.fin for c in clips) - min(c.debut for c in clips))

    def etirer(self, ids, delta, mini=PAR_TEMPS):
        """Tire le bord droit : au-delà de la boucle elle se répète, en deçà elle joue moins de temps.

        Un clip s'arrête au bord du suivant, sans l'écraser.
        """
        neufs = []
        for c in (self.clip(i) for i in ids):
            bute = self.libre_apres(c)
            duree = max(min(mini, c.duree), c.duree + delta)
            neufs.append(replace(c, duree=duree if bute is None else min(duree, bute - c.debut)))
        return self._remplacer(neufs)

    def rogner(self, ids, delta, mini=PAR_TEMPS):
        """Tire le bord gauche, sans déplacer les notes qui restent."""
        neufs = []
        for c in (self.clip(i) for i in ids):
            avant = max((x.fin for x in self.clips if x.piste == c.piste and x.fin <= c.debut and x.id != c.id), default=0)
            neufs.append(self._apres(c, max(avant, min(c.debut + delta, c.fin - min(mini, c.duree)))))
        return self._remplacer(neufs)

    def boucler(self, piste, a, b):
        """Fait une boucle de ce qu'une piste joue entre a et b. Renvoie (morceau, clip)."""
        clip = self.clip_a(piste, a)
        if clip and (clip.debut, clip.fin, clip.decalage) == (a, b, 0) and self.boucle(clip.boucle).duree == b - a:
            return self, clip.id
        notes = [replace(e.note, debut=e.debut - a, duree=min(e.fin, b) - e.debut)
                 for c in self.clips_de(piste) for e in self.notes_du_clip(c, a, b)]
        m, ident = self.nouvelle_boucle(piste, a, b - a)
        return m.changer_notes(m.clip(ident).boucle, neuves=notes), ident

    def retirer(self, ids):
        return replace(self, clips=tuple(c for c in self.clips if c.id not in ids))._menage()

    def couper(self, ident, t):
        """Coupe un clip en deux à l'instant t."""
        c = self.clip(ident)
        if not c.debut < t < c.fin:
            return self
        droite = replace(self._apres(c, t), id=_numero())
        m = self._remplacer([replace(c, duree=t - c.debut)])
        return replace(m, clips=(*m.clips, droite))

    def detacher(self, ident):
        """Donne au clip sa propre copie de la boucle."""
        c = self.clip(ident)
        b = self.boucle(c.boucle)
        copie = replace(b, id=_numero(), nom=self._nom_libre(self.piste(c.piste).nom), couleur=self._couleur_libre())
        return replace(self, boucles=(*self.boucles, copie))._remplacer([replace(c, boucle=copie.id)])._menage()

    def prendre(self, ids):
        """De quoi recoller ces clips plus tard, même si leurs boucles ont disparu entre-temps."""
        clips = [self.clip(i) for i in ids]
        debut, haut = min(c.debut for c in clips), min(self.rang(c.piste) for c in clips)
        return [(replace(c, debut=c.debut - debut), self.rang(c.piste) - haut, self.boucle(c.boucle)) for c in clips]

    def coller(self, contenu, piste, debut):
        """Pose le contenu de `prendre` à partir de cette piste. Renvoie (morceau, copies)."""
        haut, boucles, neufs = self.rang(piste), dict(self._boucles), []
        haut = max(0, min(haut, len(self.pistes) - 1 - max(r for _, r, _ in contenu)))
        for clip, rang, boucle in contenu:
            if haut + rang < len(self.pistes):
                boucles.setdefault(boucle.id, boucle)
                neufs.append(replace(clip, id=_numero(), piste=self.pistes[haut + rang].id, debut=clip.debut + debut))
        return replace(self, boucles=tuple(boucles.values())).poser(neufs), [c.id for c in neufs]

    # Contenu des boucles

    def changer_boucle(self, ident, **champs):
        return replace(self, boucles=tuple(replace(b, **champs) if b.id == ident else b for b in self.boucles))

    def changer_notes(self, ident, retirees=(), neuves=()):
        retirees = set(retirees)
        gardees = [n for n in self.boucle(ident).notes if n not in retirees]
        return self.changer_boucle(ident, notes=ranger(gardees, neuves))

    def regler_duree(self, ident, duree):
        """Change la longueur d'une boucle. Les clips qui la jouaient une fois en entier suivent.

        Les notes qui dépassent se taisent, mais reviennent si on rallonge la boucle.
        """
        ancienne = self.boucle(ident).duree
        m = self.changer_boucle(ident, duree=duree)
        entiers = [c for c in m.clips if c.boucle == ident and c.duree == ancienne and not c.decalage]
        m = m._remplacer([replace(c, decalage=c.decalage % duree) for c in m.clips if c.boucle == ident])
        return m.etirer([c.id for c in entiers], duree - ancienne, 1)

    # Partition

    def clip_a(self, piste, t):
        return next((c for c in self.clips if c.piste == piste and c.debut <= t < c.fin), None)

    def local(self, clip, t):
        """Place dans la boucle de l'instant t du morceau."""
        return (t - clip.debut + clip.decalage) % self.boucle(clip.boucle).duree

    def ecrire(self, piste, t, duree, note, level=0.75):
        """Écrit une note sur la partition. Renvoie (morceau, boucle, note écrite).

        Dans un clip, la note entre dans sa boucle, donc dans toutes ses répétitions.
        Ailleurs, elle prolonge la phrase qui précède ou en commence une nouvelle.
        """
        m, clip = self, self.clip_a(piste, t)
        if clip is None:
            avant = max((c for c in self.clips if c.piste == piste and c.fin <= t), key=lambda c: c.fin, default=None)
            suivant = min((c.debut for c in self.clips if c.piste == piste and c.debut > t), default=None)
            barre = t // self.mesure * self.mesure
            debut = max(barre, avant.fin) if avant else barre
            fin = self.arrondir(t + duree)
            fin = fin if suivant is None else min(fin, suivant)
            if avant and avant.fin == debut and m._est_phrase(avant):
                m = m.regler_duree(avant.boucle, fin - avant.debut)
                clip = m.clip(avant.id)
            else:
                m, ident = m.nouvelle_boucle(piste, debut, fin - debut, phrase=True)
                clip = m.clip(ident)
        elif t + duree > clip.fin and m._est_phrase(clip):
            fin = m.arrondir(t + duree)
            bute = m.libre_apres(clip)
            m = m.regler_duree(clip.boucle, (fin if bute is None else min(fin, bute)) - clip.debut)
        n = NoteBoucle(m.local(clip, t), duree, note, level)
        return m.changer_notes(clip.boucle, neuves=[n]), clip.boucle, n

    def _est_phrase(self, clip):
        b = self.boucle(clip.boucle)
        return (b.phrase and clip.duree == b.duree and not clip.decalage
                and sum(c.boucle == b.id for c in self.clips) == 1)

    # Sauvegarde

    def vers_dict(self):
        return {
            "temps": self.temps, "armure": self.armure, "swing": self.swing,
            "pistes": [vars_(p) for p in self.pistes],
            "boucles": [{**vars_(b), "notes": [[n.debut, n.duree, n.note, round(n.level, 4)] for n in b.notes]} for b in self.boucles],
            "clips": [vars_(c) for c in self.clips],
            "accords": [[a.debut, a.texte, a.gamme] for a in self.accords],
        }

    @classmethod
    def depuis_dict(cls, d):
        """Lève ValueError si le contenu n'est pas celui d'une composition."""
        try:
            numeros = {}
            neuf = lambda genre, i: numeros.setdefault((genre, i), _numero())  # noqa: E731
            pistes = tuple(Piste(
                neuf("piste", p["id"]), str(p["nom"]), _borne(p["canal"], 1, 16), p["cle"] if p.get("cle") in CLES else "sol",
                bool(p.get("muette")), bool(p.get("seule"))) for p in d["pistes"])
            boucles = tuple(Boucle(
                neuf("boucle", b["id"]), str(b["nom"]), max(1, int(b["duree"])),
                ranger(NoteBoucle(max(0, int(t)), max(1, int(l)), _borne(n, 0, 127), min(1.0, max(0.0, float(v)))) for t, l, n, v in b["notes"]),
                int(b.get("couleur", 0)) % NB_COULEURS, bool(b.get("phrase"))) for b in d["boucles"])
            durees = {b.id: b.duree for b in boucles}
            m = cls(pistes, boucles, (), _borne(d["temps"], 2, 12), _borne(d.get("armure", 0), -6, 6),
                    min(SWING_MAX, max(SWING_MIN, float(d.get("swing", 0.5)))))
            clips = []
            for c in d["clips"]:
                piste, boucle = numeros["piste", c["piste"]], numeros["boucle", c["boucle"]]
                clips.append(Clip(_numero(), piste, boucle, max(0, int(c["debut"])), max(1, int(c["duree"])),
                                  int(c.get("decalage", 0)) % durees[boucle]))
            for c in clips:  # un à un : un fichier retouché à la main peut contenir des chevauchements
                m = replace(m, boucles=boucles).poser([c])
            accords = {max(0, int(t)): AccordPose(max(0, int(t)), str(a), g if g in GAMMES else "")
                       for t, a, g in d.get("accords", ()) if a == SANS_ACCORD or lire_accord(str(a))}
            m = replace(m, accords=tuple(accords[t] for t in sorted(accords)))
            return m._menage()
        except (KeyError, TypeError, AttributeError) as e:
            raise ValueError("composition illisible") from e


def _texte_accord(accord):
    return accord.texte if accord else SANS_ACCORD


def _suite_d_accords(mesures, debut, duree):
    """Les accords de ces mesures. Un accord qui se répète n'est écrit qu'une fois."""
    poses = []
    for k, mesure in enumerate(mesures):
        for t, accord in mesure.accords:
            texte = _texte_accord(accord)
            if t * PAR_TEMPS < duree and (not poses or poses[-1].texte != texte):
                poses.append(AccordPose(debut + k * duree + t * PAR_TEMPS, texte))
    return poses


def vars_(objet):
    return dict(vars(objet))


def _borne(v, bas, haut):
    return max(bas, min(haut, int(v)))


def morceau_de_depart():
    """Trois pistes vides, sur les canaux du trio de départ."""
    m = Morceau()
    for nom, canal in (("Piano", 1), ("Basse", 2), ("Batterie", 10)):
        m, _ = m.ajouter_piste(nom, canal)
    return m


@dataclass
class Composition:
    """Le morceau en cours, son tempo, ce qu'il faut en jouer, et de quoi annuler."""

    morceau: Morceau = field(default_factory=morceau_de_depart)
    tempo: float = 120.0
    depart: int = 0  # où commence la lecture
    zone: tuple = None  # (début, fin) à faire tourner, ou None pour tout le morceau
    seule: tuple = None  # (boucle, piste) à écouter seule, ou None
    enregistre: bool = False  # une prise est en cours : le morceau s'allonge tant qu'on joue
    zone_prise: tuple = None  # passage qui tourne pendant la prise
    metronome: bool = True  # pendant une prise

    def __post_init__(self):
        self._garde = self.morceau
        self._passe, self._futur = [], []
        self.au_changement = lambda: None

    @property
    def garde(self):
        """Le morceau d'avant le geste en cours."""
        return self._garde

    @property
    def en_geste(self):
        return self.morceau is not self._garde

    def essayer(self, morceau):
        """Montre et joue un morceau sans l'inscrire dans l'histoire, pendant un geste de la souris."""
        if morceau is not self.morceau:
            self.morceau = morceau
            self.au_changement()

    def valider(self, suite=False):
        """Fin du geste : ce qu'on entend devient une étape de l'histoire, ou complète la dernière si `suite`."""
        if self.morceau != self._garde:
            if not suite:
                self._passe = [*self._passe, self._garde][-_HISTOIRE_MAX:]
            self._futur = []
            self._garde = self.morceau
            self.au_changement()
        self.morceau = self._garde

    def changer(self, morceau, suite=False):
        self.essayer(morceau)
        self.valider(suite)

    def abandonner(self):
        self.essayer(self._garde)

    def _voyager(self, de, vers):
        if self.en_geste:
            self.abandonner()
        if de:
            vers.append(self._garde)
            self._garde = self.morceau = de.pop()
            self.au_changement()

    def annuler(self):
        self._voyager(self._passe, self._futur)

    def refaire(self):
        self._voyager(self._futur, self._passe)

    @property
    def peut_annuler(self):
        return bool(self._passe)

    @property
    def peut_refaire(self):
        return bool(self._futur)

    def ouvrir(self, morceau, tempo=120.0):
        """Remplace tout, et oublie l'histoire."""
        self.morceau = self._garde = morceau
        self.tempo, self.depart, self.zone, self.seule = float(tempo), 0, None, None
        self._passe, self._futur = [], []
        self.au_changement()

    def etendue(self):
        """(morceau à lire, début, fin) selon ce qu'on a choisi d'écouter."""
        m, seule, zone = self.morceau, self.seule, self.zone  # l'interface peut les changer pendant la lecture
        if seule and m.boucle(seule[0]) and m.piste(seule[1]):
            return m.extrait(*seule), 0, m.boucle(seule[0]).duree
        prise, enregistre = self.zone_prise, self.enregistre
        if zone or prise:
            return m, *(zone or prise)
        return m, 0, _SANS_FIN if enregistre else m.fin

    def vers_dict(self):
        return {**self.morceau.vers_dict(), "tempo": self.tempo, "zone": self.zone}

    def charger(self, d):
        """Reprend une composition enregistrée. Lève ValueError si elle est illisible."""
        morceau = Morceau.depuis_dict(d)
        try:
            tempo = float(d.get("tempo", 120))
            zone = tuple(max(0, int(x)) for x in d.get("zone") or ())
        except TypeError as e:
            raise ValueError("composition illisible") from e
        self.ouvrir(morceau, tempo)
        self.zone = zone if len(zone) == 2 and zone[0] < zone[1] else None
