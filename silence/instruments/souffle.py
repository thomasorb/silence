"""Souffle cosmique. Écrit par l'éditeur de Silence : modifie plutôt le schéma."""
from silence import dsp
from silence.dsp import *  # noqa: F401,F403
from silence.instrument import (  # noqa: F401
    Choix, EntreeAudio, EntreeCV, Fichier, Instrument, Param, Repete, SortieAudio, SortieCV, noyau)

SCHEMA = '{"nom":"Souffle cosmique","famille":"Instruments","voix":{"mode":"notes","nombre":3},"noeuds":[{"id":"n1","type":"bouton","x":0,"y":0,"reglages":{"nom":"Couleur","defaut":420,"mini":60,"maxi":6000,"unite":"Hz","courbe":"log","cv":true}},{"id":"n2","type":"bouton","x":0,"y":110,"reglages":{"nom":"Résonance","defaut":0.86}},{"id":"n3","type":"bouton","x":0,"y":220,"reglages":{"nom":"Dérive","defaut":0.05,"mini":0.005,"maxi":2,"unite":"Hz","courbe":"log"}},{"id":"n4","type":"note","x":0,"y":550,"reglages":{}},{"id":"n5","type":"bouton","x":0,"y":660,"reglages":{"nom":"Attaque","defaut":7,"mini":0.001,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n6","type":"bouton","x":0,"y":770,"reglages":{"nom":"Déclin","defaut":5,"mini":0.01,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n7","type":"bouton","x":0,"y":880,"reglages":{"nom":"Soutien","defaut":0.85,"groupe":"Enveloppe"}},{"id":"n8","type":"bouton","x":0,"y":990,"reglages":{"nom":"Relâche","defaut":8,"mini":0.01,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n9","type":"adsr","x":400,"y":660,"reglages":{}},{"id":"n10","type":"multiplication","x":600,"y":660,"reglages":{}},{"id":"n11","type":"multiplication","x":200,"y":0,"reglages":{"b":1}},{"id":"n12","type":"lfo","x":400,"y":0,"reglages":{}},{"id":"n13","type":"plage","x":600,"y":0,"reglages":{"bas":0,"haut":1,"vers_bas":0.5,"vers_haut":2.6}},{"id":"n14","type":"multiplication","x":800,"y":0,"reglages":{}},{"id":"n15","type":"bruit","x":600,"y":330,"reglages":{}},{"id":"n16","type":"filtre","x":1000,"y":0,"reglages":{}},{"id":"n17","type":"multiplication","x":1200,"y":0,"reglages":{}},{"id":"n18","type":"multiplication","x":200,"y":110,"reglages":{"b":1.37}},{"id":"n19","type":"lfo","x":400,"y":110,"reglages":{}},{"id":"n20","type":"plage","x":600,"y":110,"reglages":{"bas":0,"haut":1,"vers_bas":0.5,"vers_haut":2.6}},{"id":"n21","type":"multiplication","x":800,"y":110,"reglages":{}},{"id":"n22","type":"bruit","x":600,"y":440,"reglages":{}},{"id":"n23","type":"filtre","x":1000,"y":110,"reglages":{}},{"id":"n24","type":"multiplication","x":1200,"y":110,"reglages":{}},{"id":"n25","type":"bouton","x":0,"y":1100,"reglages":{"nom":"Volume","defaut":0.6,"cv":true}},{"id":"n26","type":"multiplication","x":1400,"y":1100,"reglages":{"b":0.3}},{"id":"n27","type":"somme_voix","x":1400,"y":0,"reglages":{}},{"id":"n28","type":"multiplication","x":1600,"y":0,"reglages":{}},{"id":"n29","type":"sortie_audio","x":1800,"y":0,"reglages":{"nom":"Gauche"}},{"id":"n30","type":"somme_voix","x":1400,"y":110,"reglages":{}},{"id":"n31","type":"multiplication","x":1600,"y":110,"reglages":{}},{"id":"n32","type":"sortie_audio","x":1800,"y":110,"reglages":{"nom":"Droite"}}],"fils":[["n4","porte","n9","porte"],["n4","declenche","n9","declenche"],["n5","sortie","n9","attaque"],["n6","sortie","n9","declin"],["n7","sortie","n9","soutien"],["n8","sortie","n9","relache"],["n9","sortie","n10","a"],["n4","level","n10","b"],["n3","sortie","n11","a"],["n11","sortie","n12","hz"],["n12","sortie","n13","entree"],["n1","sortie","n14","a"],["n13","sortie","n14","b"],["n15","sortie","n16","entree"],["n14","sortie","n16","coupure"],["n2","sortie","n16","resonance"],["n16","bande","n17","a"],["n10","sortie","n17","b"],["n3","sortie","n18","a"],["n18","sortie","n19","hz"],["n19","sortie","n20","entree"],["n1","sortie","n21","a"],["n20","sortie","n21","b"],["n22","sortie","n23","entree"],["n21","sortie","n23","coupure"],["n2","sortie","n23","resonance"],["n23","bande","n24","a"],["n10","sortie","n24","b"],["n25","sortie","n26","a"],["n17","sortie","n27","entree"],["n27","sortie","n28","a"],["n26","sortie","n28","b"],["n28","sortie","n29","entree"],["n24","sortie","n30","entree"],["n30","sortie","n31","a"],["n26","sortie","n31","b"],["n31","sortie","n32","entree"]]}'


class SouffleCosmique(Instrument):
    nom = 'Souffle cosmique'
    famille = 'Instruments'
    recoit_notes = True
    taille_etat = 3 * TAILLE_VOIX + TAILLE_COMMUNE + 17
    schema = SCHEMA

    couleur = Param('Couleur', 420, 60, 6000, unite='Hz', courbe='log', cv=True)
    sortie_gauche = SortieAudio('Gauche')
    resonance = Param('Résonance', 0.86, 0, 1)
    sortie_droite = SortieAudio('Droite')
    derive = Param('Dérive', 0.05, 0.005, 2, unite='Hz', courbe='log')
    attaque = Param('Attaque', 7, 0.001, 20, unite='s', courbe='log', groupe='Enveloppe')
    declin = Param('Déclin', 5, 0.01, 20, unite='s', courbe='log', groupe='Enveloppe')
    soutien = Param('Soutien', 0.85, 0, 1, groupe='Enveloppe')
    relache = Param('Relâche', 8, 0.01, 20, unite='s', courbe='log', groupe='Enveloppe')
    volume = Param('Volume', 0.6, 0, 1, cv=True)

    @noyau
    def calcule(e, s, p, z, m, ev, n, sr):
        Z0 = 3 * TAILLE_VOIX + TAILLE_COMMUNE
        bend = 3 * TAILLE_VOIX + Z_BEND
        suivant = 0
        for i in range(n):
            while suivant < len(ev) and ev[suivant, EV_DECALAGE] <= i:
                dsp.repartir(z, 3, ev[suivant, EV_TYPE], ev[suivant, EV_NOTE], ev[suivant, EV_LEVEL])
                suivant += 1
            n5_sortie = p[3]
            n6_sortie = p[4]
            n7_sortie = p[5]
            n8_sortie = p[6]
            n15_sortie = dsp.bruit(z, Z0 + 10)
            n1_sortie = p[0]
            n3_sortie = p[2]
            n11_sortie = n3_sortie * 1.0
            n12_sortie = dsp.lfo(z, Z0 + 9, n11_sortie, 2.0, sr)
            n13_sortie = dsp.convertir_plage(n12_sortie, 0.0, 1.0, 0.5, 2.6)
            n14_sortie = n1_sortie * n13_sortie
            n2_sortie = p[1]
            n16_grave, n16_bande, n16_aigu = dsp.filtre(z, Z0 + 11, n15_sortie, n14_sortie, n2_sortie, sr)
            n22_sortie = dsp.bruit(z, Z0 + 14)
            n18_sortie = n3_sortie * 1.37
            n19_sortie = dsp.lfo(z, Z0 + 13, n18_sortie, 2.0, sr)
            n20_sortie = dsp.convertir_plage(n19_sortie, 0.0, 1.0, 0.5, 2.6)
            n21_sortie = n1_sortie * n20_sortie
            n23_grave, n23_bande, n23_aigu = dsp.filtre(z, Z0 + 15, n22_sortie, n21_sortie, n2_sortie, sr)
            n27_sortie = 0.0
            n30_sortie = 0.0
            for v in range(3):
                k = v * TAILLE_VOIX
                if z[k + V_ACTIVE] == 0.0:
                    continue
                n4_hauteur = dsp.note_vers_hauteur(z[k + V_NOTE]) + z[bend]
                n4_porte = z[k + V_PORTE]
                n4_level = z[k + V_LEVEL]
                n4_declenche = z[k + V_DECLENCHE]
                n9_sortie = dsp.adsr(z, Z0 + 0 + v * 3, n4_porte, n4_declenche, n5_sortie, n6_sortie, n7_sortie, n8_sortie, sr)
                n10_sortie = n9_sortie * n4_level
                n17_sortie = n16_bande * n10_sortie
                n24_sortie = n23_bande * n10_sortie
                n27_sortie += n17_sortie
                n30_sortie += n24_sortie
                if z[k + V_PORTE] == 0.0 and n9_sortie == 0.0:
                    z[k + V_ACTIVE] = z[k + V_PORTE] = 0.0
            n25_sortie = p[7]
            n26_sortie = n25_sortie * 0.3
            n28_sortie = n27_sortie * n26_sortie
            s[0, i] = n28_sortie
            n31_sortie = n30_sortie * n26_sortie
            s[1, i] = n31_sortie
