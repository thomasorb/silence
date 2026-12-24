"""Delay. Écrit par l'éditeur de Silence : modifie plutôt le schéma."""
from silence import dsp
from silence.dsp import *  # noqa: F401,F403
from silence.instrument import (  # noqa: F401
    Choix, EntreeAudio, EntreeCV, Fichier, Instrument, Param, Repete, SortieAudio, SortieCV, noyau)

SCHEMA = '{"nom":"Delay","famille":"Effets","voix":{"mode":"notes","nombre":8},"noeuds":[{"id":"n1","type":"bouton","x":0,"y":220,"reglages":{"nom":"Temps","defaut":0.35,"mini":0.01,"maxi":2,"unite":"s","courbe":"log","cv":true}},{"id":"n2","type":"bouton","x":0,"y":330,"reglages":{"nom":"Retour","defaut":0.35,"mini":0,"maxi":0.95,"cv":true}},{"id":"n3","type":"bouton","x":0,"y":440,"reglages":{"nom":"Mix","defaut":0.3,"cv":true}},{"id":"n4","type":"lissage","x":200,"y":220,"reglages":{"temps":0.08}},{"id":"n5","type":"entree_audio","x":0,"y":0,"reglages":{"nom":"Gauche"}},{"id":"renvoi_g","type":"multiplication","x":400,"y":220,"reglages":{}},{"id":"echo_g","type":"ligne","x":600,"y":0,"reglages":{"maximum":2.1}},{"id":"n8","type":"melange","x":800,"y":0,"reglages":{}},{"id":"n9","type":"sortie_audio","x":1000,"y":0,"reglages":{"nom":"Gauche"}},{"id":"n10","type":"entree_audio","x":0,"y":110,"reglages":{"nom":"Droite"}},{"id":"renvoi_d","type":"multiplication","x":400,"y":330,"reglages":{}},{"id":"echo_d","type":"ligne","x":600,"y":110,"reglages":{"maximum":2.1}},{"id":"n13","type":"melange","x":800,"y":110,"reglages":{}},{"id":"n14","type":"sortie_audio","x":1000,"y":110,"reglages":{"nom":"Droite"}}],"fils":[["n1","sortie","n4","entree"],["echo_d","sortie","renvoi_g","a"],["n2","sortie","renvoi_g","b"],["n5","sortie","echo_g","entree"],["renvoi_g","sortie","echo_g","entree"],["n4","sortie","echo_g","temps"],["n5","sortie","n8","a"],["echo_g","sortie","n8","b"],["n3","sortie","n8","dosage"],["n8","sortie","n9","entree"],["echo_g","sortie","renvoi_d","a"],["n2","sortie","renvoi_d","b"],["n10","sortie","echo_d","entree"],["renvoi_d","sortie","echo_d","entree"],["n4","sortie","echo_d","temps"],["n10","sortie","n13","a"],["echo_d","sortie","n13","b"],["n3","sortie","n13","dosage"],["n13","sortie","n14","entree"]]}'


class Delay(Instrument):
    nom = 'Delay'
    famille = 'Effets'
    taille_etat = 0 + 3
    schema = SCHEMA

    entree_gauche = EntreeAudio('Gauche')
    sortie_gauche = SortieAudio('Gauche')
    entree_droite = EntreeAudio('Droite')
    sortie_droite = SortieAudio('Droite')
    temps = Param('Temps', 0.35, 0.01, 2, unite='s', courbe='log', cv=True)
    retour = Param('Retour', 0.35, 0, 0.95, cv=True)
    mix = Param('Mix', 0.3, 0, 1, cv=True)

    @classmethod
    def taille_memoire(cls, sr):
        return (int(2.1 * sr) + 4) * 1 + (int(2.1 * sr) + 4) * 1

    @noyau
    def calcule(e, s, p, z, m, ev, n, sr):
        libre = int(m[0])
        longueur_echo_g = int(2.1 * sr) + 4
        memoire_echo_g = libre
        libre += longueur_echo_g * 1
        longueur_echo_d = int(2.1 * sr) + 4
        memoire_echo_d = libre
        libre += longueur_echo_d * 1
        Z0 = 0
        for i in range(n):
            n1_sortie = p[0]
            n2_sortie = p[1]
            n3_sortie = p[2]
            n4_sortie = dsp.lissage(z, Z0 + 0, n1_sortie, 0.08, sr)
            n5_sortie = e[0, i]
            echo_d_sortie = dsp.retard_lire(z, Z0 + 2, m, memoire_echo_d, longueur_echo_d, n4_sortie, sr)
            renvoi_g_sortie = echo_d_sortie * n2_sortie
            echo_g_sortie = dsp.retard_lire(z, Z0 + 1, m, memoire_echo_g, longueur_echo_g, n4_sortie, sr)
            n8_sortie = n5_sortie * (1.0 - n3_sortie) + echo_g_sortie * n3_sortie
            s[0, i] = n8_sortie
            n10_sortie = e[1, i]
            renvoi_d_sortie = echo_g_sortie * n2_sortie
            n13_sortie = n10_sortie * (1.0 - n3_sortie) + echo_d_sortie * n3_sortie
            s[1, i] = n13_sortie
            dsp.retard_ecrire(z, Z0 + 2, m, memoire_echo_d, longueur_echo_d, (n10_sortie + renvoi_d_sortie))
            dsp.retard_ecrire(z, Z0 + 1, m, memoire_echo_g, longueur_echo_g, (n5_sortie + renvoi_g_sortie))
