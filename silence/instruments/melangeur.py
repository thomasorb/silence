"""Mélangeur. Écrit par l'éditeur de Silence : modifie plutôt le schéma."""
from silence import dsp
from silence.dsp import *  # noqa: F401,F403
from silence.instrument import (  # noqa: F401
    Choix, EntreeAudio, EntreeCV, Fichier, Instrument, Param, Repete, SortieAudio, SortieCV, noyau)

SCHEMA = '{"nom":"Mélangeur","famille":"Effets","voix":{"mode":"pistes","nombre":8,"titre":"Piste"},"noeuds":[{"id":"n1","type":"entree_audio","x":0,"y":0,"reglages":{"nom":"Gauche","par_voix":true}},{"id":"n2","type":"entree_audio","x":0,"y":110,"reglages":{"nom":"Droite","par_voix":true}},{"id":"n3","type":"bouton","x":0,"y":220,"reglages":{"nom":"Volume","defaut":0.8,"par_voix":true,"cv":true}},{"id":"n4","type":"bouton","x":0,"y":330,"reglages":{"nom":"Panoramique","defaut":0.5,"par_voix":true}},{"id":"n5","type":"bouton","x":0,"y":440,"reglages":{"nom":"Envoi","defaut":0,"par_voix":true}},{"id":"n6","type":"soustraction","x":200,"y":330,"reglages":{"a":1}},{"id":"n7","type":"multiplication","x":400,"y":220,"reglages":{"b":2}},{"id":"n8","type":"multiplication","x":400,"y":330,"reglages":{"b":2}},{"id":"n9","type":"plage","x":600,"y":220,"reglages":{"bas":0,"haut":1,"vers_bas":0,"vers_haut":1}},{"id":"n10","type":"plage","x":600,"y":330,"reglages":{"bas":0,"haut":1,"vers_bas":0,"vers_haut":1}},{"id":"n11","type":"multiplication","x":800,"y":0,"reglages":{}},{"id":"n12","type":"multiplication","x":1000,"y":0,"reglages":{}},{"id":"n13","type":"somme_voix","x":1200,"y":0,"reglages":{}},{"id":"n14","type":"sortie_audio","x":1400,"y":0,"reglages":{"nom":"Gauche"}},{"id":"n15","type":"multiplication","x":1200,"y":220,"reglages":{}},{"id":"n16","type":"somme_voix","x":1400,"y":220,"reglages":{}},{"id":"n17","type":"sortie_audio","x":1600,"y":220,"reglages":{"nom":"Envoi gauche"}},{"id":"n18","type":"multiplication","x":800,"y":110,"reglages":{}},{"id":"n19","type":"multiplication","x":1000,"y":110,"reglages":{}},{"id":"n20","type":"somme_voix","x":1200,"y":110,"reglages":{}},{"id":"n21","type":"sortie_audio","x":1400,"y":110,"reglages":{"nom":"Droite"}},{"id":"n22","type":"multiplication","x":1200,"y":330,"reglages":{}},{"id":"n23","type":"somme_voix","x":1400,"y":330,"reglages":{}},{"id":"n24","type":"sortie_audio","x":1600,"y":330,"reglages":{"nom":"Envoi droite"}}],"fils":[["n4","sortie","n6","b"],["n6","sortie","n7","a"],["n4","sortie","n8","a"],["n7","sortie","n9","entree"],["n8","sortie","n10","entree"],["n1","sortie","n11","a"],["n9","sortie","n11","b"],["n11","sortie","n12","a"],["n3","sortie","n12","b"],["n12","sortie","n13","entree"],["n13","sortie","n14","entree"],["n12","sortie","n15","a"],["n5","sortie","n15","b"],["n15","sortie","n16","entree"],["n16","sortie","n17","entree"],["n2","sortie","n18","a"],["n10","sortie","n18","b"],["n18","sortie","n19","a"],["n3","sortie","n19","b"],["n19","sortie","n20","entree"],["n20","sortie","n21","entree"],["n19","sortie","n22","a"],["n5","sortie","n22","b"],["n22","sortie","n23","entree"],["n23","sortie","n24","entree"]]}'


class Melangeur(Instrument):
    nom = 'Mélangeur'
    famille = 'Effets'
    taille_etat = 0 + 0
    schema = SCHEMA

    sortie_gauche = SortieAudio('Gauche')
    sortie_droite = SortieAudio('Droite')
    sortie_envoi_gauche = SortieAudio('Envoi gauche')
    sortie_envoi_droite = SortieAudio('Envoi droite')
    voies = Repete(
        8, 'Piste',
        defauts={},
        entree_gauche=EntreeAudio('Gauche'),
        entree_droite=EntreeAudio('Droite'),
        volume=Param('Volume', 0.8, 0, 1, cv=True),
        panoramique=Param('Panoramique', 0.5, 0, 1),
        envoi=Param('Envoi', 0, 0, 1),
    )

    @noyau
    def calcule(e, s, p, z, m, ev, n, sr):
        for i in range(n):
            n13_sortie = 0.0
            n16_sortie = 0.0
            n20_sortie = 0.0
            n23_sortie = 0.0
            for v in range(8):
                n1_sortie = e[0 + v, i]
                n2_sortie = e[8 + v, i]
                n3_sortie = p[0 + v]
                n4_sortie = p[8 + v]
                n5_sortie = p[16 + v]
                n6_sortie = 1.0 - n4_sortie
                n7_sortie = n6_sortie * 2.0
                n8_sortie = n4_sortie * 2.0
                n9_sortie = dsp.convertir_plage(n7_sortie, 0.0, 1.0, 0.0, 1.0)
                n10_sortie = dsp.convertir_plage(n8_sortie, 0.0, 1.0, 0.0, 1.0)
                n11_sortie = n1_sortie * n9_sortie
                n12_sortie = n11_sortie * n3_sortie
                n13_sortie += n12_sortie
                n15_sortie = n12_sortie * n5_sortie
                n16_sortie += n15_sortie
                n18_sortie = n2_sortie * n10_sortie
                n19_sortie = n18_sortie * n3_sortie
                n20_sortie += n19_sortie
                n22_sortie = n19_sortie * n5_sortie
                n23_sortie += n22_sortie
            s[0, i] = n13_sortie
            s[2, i] = n16_sortie
            s[1, i] = n20_sortie
            s[3, i] = n23_sortie
