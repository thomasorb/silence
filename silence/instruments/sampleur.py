"""Sampleur de batterie. Écrit par l'éditeur de Silence : modifie plutôt le schéma."""
from silence import dsp
from silence.dsp import *  # noqa: F401,F403
from silence.instrument import (  # noqa: F401
    Choix, EntreeAudio, EntreeCV, Fichier, Instrument, Param, Repete, SortieAudio, SortieCV, noyau)

SCHEMA = '{"nom":"Sampleur de batterie","famille":"Instruments","voix":{"mode":"sons","nombre":12,"titre":"Son","noms":["Grosse caisse","Caisse claire","Rimshot","Charleston fermée","Charleston au pied","Charleston ouverte","Ride","Cloche de ride","Crash","Tom basse","Tom médium","Tom aigu"],"notes":[36,38,37,42,44,46,51,53,49,41,45,48],"groupes":[0,0,0,1,1,1,0,0,0,0,0,0]},"noeuds":[{"id":"n1","type":"bouton","x":0,"y":0,"reglages":{"nom":"Volume","defaut":0.8,"par_voix":true,"defauts":[0.75,0.75,0.55,0.35,0.35,0.35,0.4,0.45,0.5,0.75,0.75,0.75]}},{"id":"n2","type":"bouton","x":0,"y":110,"reglages":{"nom":"Hauteur","defaut":0,"mini":-24,"maxi":24,"unite":"demi-tons","par_voix":true}},{"id":"n3","type":"bouton","x":0,"y":220,"reglages":{"nom":"Panoramique","defaut":0.5,"par_voix":true,"defauts":[0.5,0.5,0.45,0.65,0.65,0.65,0.35,0.35,0.7,0.3,0.5,0.65]}},{"id":"n4","type":"bouton","x":0,"y":330,"reglages":{"nom":"Attaque","defaut":0.0005,"mini":0.0005,"maxi":2,"unite":"s","courbe":"log","par_voix":true}},{"id":"n5","type":"bouton","x":0,"y":440,"reglages":{"nom":"Déclin","defaut":0.5,"mini":0.005,"maxi":10,"unite":"s","courbe":"log","par_voix":true}},{"id":"n6","type":"bouton","x":0,"y":550,"reglages":{"nom":"Soutien","defaut":1,"mini":0,"maxi":1,"unite":"","courbe":"lin","par_voix":true}},{"id":"n7","type":"bouton","x":0,"y":660,"reglages":{"nom":"Relâche","defaut":0.06,"mini":0.005,"maxi":5,"unite":"s","courbe":"log","par_voix":true}},{"id":"n8","type":"bouton","x":800,"y":440,"reglages":{"nom":"Volume général","defaut":0.8,"cv":true}},{"id":"n9","type":"note","x":200,"y":0,"reglages":{}},{"id":"n10","type":"lecteur","x":400,"y":0,"reglages":{"nom":"Fichier","par_voix":true,"defauts":["silence:grosse caisse","silence:caisse claire","silence:rimshot","silence:charleston fermée","silence:charleston au pied","silence:charleston ouverte","silence:ride","silence:cloche de ride","silence:crash","silence:tom basse","silence:tom médium","silence:tom aigu"]}},{"id":"n11","type":"adsr","x":400,"y":330,"reglages":{}},{"id":"n12","type":"multiplication","x":600,"y":220,"reglages":{}},{"id":"n13","type":"multiplication","x":600,"y":110,"reglages":{}},{"id":"n14","type":"multiplication","x":800,"y":0,"reglages":{}},{"id":"n15","type":"panoramique","x":1000,"y":0,"reglages":{}},{"id":"n16","type":"somme_voix","x":1200,"y":0,"reglages":{}},{"id":"n17","type":"multiplication","x":1400,"y":0,"reglages":{}},{"id":"n18","type":"sortie_audio","x":1600,"y":0,"reglages":{"nom":"Gauche"}},{"id":"n19","type":"somme_voix","x":1200,"y":110,"reglages":{}},{"id":"n20","type":"multiplication","x":1400,"y":110,"reglages":{}},{"id":"n21","type":"sortie_audio","x":1600,"y":110,"reglages":{"nom":"Droite"}}],"fils":[["n9","declenche","n10","declenche"],["n2","sortie","n10","demi_tons"],["n9","porte","n11","porte"],["n9","declenche","n11","declenche"],["n4","sortie","n11","attaque"],["n5","sortie","n11","declin"],["n6","sortie","n11","soutien"],["n7","sortie","n11","relache"],["n11","sortie","n12","a"],["n9","level","n12","b"],["n12","sortie","n13","a"],["n1","sortie","n13","b"],["n10","sortie","n14","a"],["n13","sortie","n14","b"],["n14","sortie","n15","entree"],["n3","sortie","n15","position"],["n15","gauche","n16","entree"],["n16","sortie","n17","a"],["n8","sortie","n17","b"],["n17","sortie","n18","entree"],["n15","droite","n19","entree"],["n19","sortie","n20","a"],["n8","sortie","n20","b"],["n20","sortie","n21","entree"]]}'


class SampleurDeBatterie(Instrument):
    nom = 'Sampleur de batterie'
    famille = 'Instruments'
    recoit_notes = True
    taille_etat = 12 * TAILLE_VOIX + TAILLE_COMMUNE + 96
    schema = SCHEMA

    sortie_gauche = SortieAudio('Gauche')
    sortie_droite = SortieAudio('Droite')
    volume_general = Param('Volume général', 0.8, 0, 1, cv=True)
    tenue = Choix('Mode', ('Coup entier', 'Tenu'))
    voies = Repete(
        12, 'Son',
        defauts={'volume': [0.75, 0.75, 0.55, 0.35, 0.35, 0.35, 0.4, 0.45, 0.5, 0.75, 0.75, 0.75], 'fichier': ['silence:grosse caisse', 'silence:caisse claire', 'silence:rimshot', 'silence:charleston fermée', 'silence:charleston au pied', 'silence:charleston ouverte', 'silence:ride', 'silence:cloche de ride', 'silence:crash', 'silence:tom basse', 'silence:tom médium', 'silence:tom aigu'], 'panoramique': [0.5, 0.5, 0.45, 0.65, 0.65, 0.65, 0.35, 0.35, 0.7, 0.3, 0.5, 0.65], 'note': [36, 38, 37, 42, 44, 46, 51, 53, 49, 41, 45, 48], 'etouffe': [0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0]},
        noms=('Grosse caisse', 'Caisse claire', 'Rimshot', 'Charleston fermée', 'Charleston au pied', 'Charleston ouverte', 'Ride', 'Cloche de ride', 'Crash', 'Tom basse', 'Tom médium', 'Tom aigu'),
        volume=Param('Volume', 0.8, 0, 1),
        fichier=Fichier('Fichier', defaut=''),
        hauteur=Param('Hauteur', 0, -24, 24, unite='demi-tons'),
        panoramique=Param('Panoramique', 0.5, 0, 1),
        attaque=Param('Attaque', 0.0005, 0.0005, 2, unite='s', courbe='log'),
        declin=Param('Déclin', 0.5, 0.005, 10, unite='s', courbe='log'),
        soutien=Param('Soutien', 1, 0, 1),
        relache=Param('Relâche', 0.06, 0.005, 5, unite='s', courbe='log'),
        note=Param('Note', 36, 0, 127, courbe='entier'),
        etouffe=Param('Étouffe', 0, 0, 8, courbe='entier'),
    )

    @noyau
    def calcule(e, s, p, z, m, ev, n, sr):
        Z0 = 12 * TAILLE_VOIX + TAILLE_COMMUNE
        bend = 12 * TAILLE_VOIX + Z_BEND
        suivant = 0
        for i in range(n):
            while suivant < len(ev) and ev[suivant, EV_DECALAGE] <= i:
                dsp.declencher(z, 12, ev[suivant, EV_TYPE], ev[suivant, EV_NOTE], ev[suivant, EV_LEVEL], p, 86, 98, p[1])
                suivant += 1
            n16_sortie = 0.0
            n19_sortie = 0.0
            for v in range(12):
                k = v * TAILLE_VOIX
                if z[k + V_ACTIVE] == 0.0:
                    continue
                n1_sortie = p[2 + v]
                n2_sortie = p[14 + v]
                n3_sortie = p[26 + v]
                n4_sortie = p[38 + v]
                n5_sortie = p[50 + v]
                n6_sortie = p[62 + v]
                n7_sortie = p[74 + v]
                n9_hauteur = dsp.note_vers_hauteur(z[k + V_NOTE]) + z[bend]
                n9_porte = z[k + V_PORTE]
                n9_level = z[k + V_LEVEL]
                n9_declenche = z[k + V_DECLENCHE]
                n10_sortie = dsp.lecteur(z, Z0 + 0 + v * 5, m, m[3 * (0 + v)], m[3 * (0 + v) + 1], m[3 * (0 + v) + 2], n9_declenche, n2_sortie, sr)
                n11_sortie = dsp.adsr(z, Z0 + 60 + v * 3, n9_porte, n9_declenche, n4_sortie, n5_sortie, n6_sortie, n7_sortie, sr)
                n12_sortie = n11_sortie * n9_level
                n13_sortie = n12_sortie * n1_sortie
                n14_sortie = n10_sortie * n13_sortie
                n15_gauche, n15_droite = dsp.panoramique(n14_sortie, n3_sortie)
                n16_sortie += n15_gauche
                n19_sortie += n15_droite
                if (z[k + V_PORTE] == 0.0 and n11_sortie == 0.0) or (z[Z0 + 0 + v * 5 + 4] == 0.0 and z[Z0 + 0 + v * 5 + 2] == 0.0):
                    z[k + V_ACTIVE] = z[k + V_PORTE] = 0.0
            n8_sortie = p[0]
            n17_sortie = n16_sortie * n8_sortie
            s[0, i] = n17_sortie
            n20_sortie = n19_sortie * n8_sortie
            s[1, i] = n20_sortie
