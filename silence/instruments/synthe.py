"""Synthé polyphonique. Écrit par l'éditeur de Silence : modifie plutôt le schéma."""
from silence import dsp
from silence.dsp import *  # noqa: F401,F403
from silence.instrument import (  # noqa: F401
    Choix, EntreeAudio, EntreeCV, Fichier, Instrument, Param, Repete, SortieAudio, SortieCV, noyau)

SCHEMA = '{"nom":"Synthé polyphonique","famille":"Instruments","voix":{"mode":"notes","nombre":8},"noeuds":[{"id":"n1","type":"choix","x":0,"y":0,"reglages":{"nom":"Onde","choix":"Carré, Triangle, Sinus","defaut":1}},{"id":"n2","type":"bouton","x":0,"y":220,"reglages":{"nom":"Attaque","defaut":0.005,"mini":0.001,"maxi":5,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n3","type":"bouton","x":0,"y":330,"reglages":{"nom":"Déclin","defaut":0.6,"mini":0.005,"maxi":10,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n4","type":"bouton","x":0,"y":440,"reglages":{"nom":"Soutien","defaut":0.4,"mini":0,"maxi":1,"unite":"","courbe":"lin","groupe":"Enveloppe"}},{"id":"n5","type":"bouton","x":0,"y":550,"reglages":{"nom":"Relâche","defaut":0.15,"mini":0.005,"maxi":10,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n6","type":"bouton","x":600,"y":330,"reglages":{"nom":"Volume","defaut":0.5,"cv":true}},{"id":"n7","type":"note","x":200,"y":110,"reglages":{}},{"id":"n8","type":"oscillateur","x":400,"y":0,"reglages":{}},{"id":"n9","type":"adsr","x":400,"y":220,"reglages":{}},{"id":"n10","type":"multiplication","x":600,"y":110,"reglages":{}},{"id":"n11","type":"multiplication","x":800,"y":0,"reglages":{}},{"id":"n12","type":"somme_voix","x":1000,"y":0,"reglages":{}},{"id":"n13","type":"multiplication","x":1000,"y":220,"reglages":{"b":0.5}},{"id":"n14","type":"multiplication","x":1200,"y":0,"reglages":{}},{"id":"n15","type":"sortie_audio","x":1400,"y":0,"reglages":{"nom":"Sortie"}}],"fils":[["n7","hauteur","n8","hauteur"],["n1","sortie","n8","forme"],["n7","porte","n9","porte"],["n7","declenche","n9","declenche"],["n2","sortie","n9","attaque"],["n3","sortie","n9","declin"],["n4","sortie","n9","soutien"],["n5","sortie","n9","relache"],["n9","sortie","n10","a"],["n7","level","n10","b"],["n8","sortie","n11","a"],["n10","sortie","n11","b"],["n11","sortie","n12","entree"],["n6","sortie","n13","a"],["n12","sortie","n14","a"],["n13","sortie","n14","b"],["n14","sortie","n15","entree"]]}'


class SynthePolyphonique(Instrument):
    nom = 'Synthé polyphonique'
    famille = 'Instruments'
    recoit_notes = True
    taille_etat = 8 * TAILLE_VOIX + TAILLE_COMMUNE + 32
    schema = SCHEMA

    onde = Choix('Onde', ('Carré', 'Triangle', 'Sinus'), 1)
    sortie = SortieAudio('Sortie')
    attaque = Param('Attaque', 0.005, 0.001, 5, unite='s', courbe='log', groupe='Enveloppe')
    declin = Param('Déclin', 0.6, 0.005, 10, unite='s', courbe='log', groupe='Enveloppe')
    volume = Param('Volume', 0.5, 0, 1, cv=True)
    soutien = Param('Soutien', 0.4, 0, 1, groupe='Enveloppe')
    relache = Param('Relâche', 0.15, 0.005, 10, unite='s', courbe='log', groupe='Enveloppe')

    @noyau
    def calcule(e, s, p, z, m, ev, n, sr):
        Z0 = 8 * TAILLE_VOIX + TAILLE_COMMUNE
        bend = 8 * TAILLE_VOIX + Z_BEND
        suivant = 0
        for i in range(n):
            while suivant < len(ev) and ev[suivant, EV_DECALAGE] <= i:
                dsp.repartir(z, 8, ev[suivant, EV_TYPE], ev[suivant, EV_NOTE], ev[suivant, EV_LEVEL])
                suivant += 1
            n1_sortie = p[0]
            n2_sortie = p[1]
            n3_sortie = p[2]
            n4_sortie = p[4]
            n5_sortie = p[5]
            n12_sortie = 0.0
            for v in range(8):
                k = v * TAILLE_VOIX
                if z[k + V_ACTIVE] == 0.0:
                    continue
                n7_hauteur = dsp.note_vers_hauteur(z[k + V_NOTE]) + z[bend]
                n7_porte = z[k + V_PORTE]
                n7_level = z[k + V_LEVEL]
                n7_declenche = z[k + V_DECLENCHE]
                n8_sortie = dsp.oscillateur(z, Z0 + 0 + v * 1, dsp.hauteur_vers_hz(n7_hauteur + 0.0 / 120.0), n1_sortie, sr)
                n9_sortie = dsp.adsr(z, Z0 + 8 + v * 3, n7_porte, n7_declenche, n2_sortie, n3_sortie, n4_sortie, n5_sortie, sr)
                n10_sortie = n9_sortie * n7_level
                n11_sortie = n8_sortie * n10_sortie
                n12_sortie += n11_sortie
                if z[k + V_PORTE] == 0.0 and n9_sortie == 0.0:
                    z[k + V_ACTIVE] = z[k + V_PORTE] = 0.0
            n6_sortie = p[3]
            n13_sortie = n6_sortie * 0.5
            n14_sortie = n12_sortie * n13_sortie
            s[0, i] = n14_sortie
