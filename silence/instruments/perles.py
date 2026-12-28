"""Perles de verre. Écrit par l'éditeur de Silence : modifie plutôt le schéma."""
from silence import dsp
from silence.dsp import *  # noqa: F401,F403
from silence.instrument import (  # noqa: F401
    Choix, EntreeAudio, EntreeCV, Fichier, Instrument, Param, Repete, SortieAudio, SortieCV, noyau)

SCHEMA = '{"nom":"Perles de verre","famille":"Instruments","voix":{"mode":"notes","nombre":16},"noeuds":[{"id":"n1","type":"bouton","x":0,"y":0,"reglages":{"nom":"Brillance","defaut":1800,"mini":200,"maxi":9000,"unite":"Hz","courbe":"log","cv":true}},{"id":"n2","type":"bouton","x":0,"y":110,"reglages":{"nom":"Largeur","defaut":0.7}},{"id":"n3","type":"bouton","x":0,"y":220,"reglages":{"nom":"Grain","defaut":0.25}},{"id":"n4","type":"note","x":0,"y":550,"reglages":{}},{"id":"n5","type":"bouton","x":0,"y":660,"reglages":{"nom":"Attaque","defaut":0.004,"mini":0.001,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n6","type":"bouton","x":0,"y":770,"reglages":{"nom":"Déclin","defaut":1.8,"mini":0.01,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n7","type":"bouton","x":0,"y":880,"reglages":{"nom":"Soutien","defaut":0,"groupe":"Enveloppe"}},{"id":"n8","type":"bouton","x":0,"y":990,"reglages":{"nom":"Relâche","defaut":1.2,"mini":0.01,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n9","type":"adsr","x":400,"y":660,"reglages":{}},{"id":"n10","type":"multiplication","x":600,"y":660,"reglages":{}},{"id":"n11","type":"adsr","x":400,"y":880,"reglages":{"attaque":0.003,"declin":0.7,"soutien":0,"relache":0.5}},{"id":"n12","type":"multiplication","x":600,"y":880,"reglages":{}},{"id":"n13","type":"plage","x":600,"y":990,"reglages":{"bas":0,"haut":1,"vers_bas":0.25,"vers_haut":2}},{"id":"n14","type":"multiplication","x":800,"y":880,"reglages":{}},{"id":"n15","type":"oscillateur","x":200,"y":0,"reglages":{"forme":1}},{"id":"n16","type":"oscillateur","x":200,"y":110,"reglages":{"demi_tons":0.05,"forme":3}},{"id":"n17","type":"melange","x":400,"y":0,"reglages":{}},{"id":"n18","type":"filtre","x":600,"y":0,"reglages":{"resonance":0.3}},{"id":"n19","type":"multiplication","x":800,"y":0,"reglages":{}},{"id":"n20","type":"lfo","x":200,"y":440,"reglages":{"hz":0.23,"forme":1}},{"id":"n21","type":"echantillonneur","x":400,"y":440,"reglages":{}},{"id":"n22","type":"soustraction","x":600,"y":440,"reglages":{"b":0.5}},{"id":"n23","type":"multiplication","x":800,"y":440,"reglages":{}},{"id":"n24","type":"addition","x":1000,"y":440,"reglages":{"b":0.5}},{"id":"n25","type":"panoramique","x":1000,"y":0,"reglages":{}},{"id":"n26","type":"bouton","x":0,"y":1100,"reglages":{"nom":"Volume","defaut":0.6,"cv":true}},{"id":"n27","type":"multiplication","x":1200,"y":1100,"reglages":{"b":0.65}},{"id":"n28","type":"somme_voix","x":1200,"y":0,"reglages":{}},{"id":"n29","type":"multiplication","x":1400,"y":0,"reglages":{}},{"id":"n30","type":"sortie_audio","x":1600,"y":0,"reglages":{"nom":"Gauche"}},{"id":"n31","type":"somme_voix","x":1200,"y":110,"reglages":{}},{"id":"n32","type":"multiplication","x":1400,"y":110,"reglages":{}},{"id":"n33","type":"sortie_audio","x":1600,"y":110,"reglages":{"nom":"Droite"}}],"fils":[["n4","porte","n9","porte"],["n4","declenche","n9","declenche"],["n5","sortie","n9","attaque"],["n6","sortie","n9","declin"],["n7","sortie","n9","soutien"],["n8","sortie","n9","relache"],["n9","sortie","n10","a"],["n4","level","n10","b"],["n4","porte","n11","porte"],["n4","declenche","n11","declenche"],["n11","sortie","n12","a"],["n4","level","n12","b"],["n12","sortie","n13","entree"],["n1","sortie","n14","a"],["n13","sortie","n14","b"],["n4","hauteur","n15","hauteur"],["n4","hauteur","n16","hauteur"],["n15","sortie","n17","a"],["n16","sortie","n17","b"],["n3","sortie","n17","dosage"],["n17","sortie","n18","entree"],["n14","sortie","n18","coupure"],["n18","grave","n19","a"],["n10","sortie","n19","b"],["n20","sortie","n21","entree"],["n4","porte","n21","horloge"],["n21","sortie","n22","a"],["n22","sortie","n23","a"],["n2","sortie","n23","b"],["n23","sortie","n24","a"],["n19","sortie","n25","entree"],["n24","sortie","n25","position"],["n26","sortie","n27","a"],["n25","gauche","n28","entree"],["n28","sortie","n29","a"],["n27","sortie","n29","b"],["n29","sortie","n30","entree"],["n25","droite","n31","entree"],["n31","sortie","n32","a"],["n27","sortie","n32","b"],["n32","sortie","n33","entree"]]}'


class PerlesDeVerre(Instrument):
    nom = 'Perles de verre'
    famille = 'Instruments'
    recoit_notes = True
    taille_etat = 16 * TAILLE_VOIX + TAILLE_COMMUNE + 193
    schema = SCHEMA

    brillance = Param('Brillance', 1800, 200, 9000, unite='Hz', courbe='log', cv=True)
    sortie_gauche = SortieAudio('Gauche')
    largeur = Param('Largeur', 0.7, 0, 1)
    sortie_droite = SortieAudio('Droite')
    grain = Param('Grain', 0.25, 0, 1)
    attaque = Param('Attaque', 0.004, 0.001, 20, unite='s', courbe='log', groupe='Enveloppe')
    declin = Param('Déclin', 1.8, 0.01, 20, unite='s', courbe='log', groupe='Enveloppe')
    soutien = Param('Soutien', 0, 0, 1, groupe='Enveloppe')
    relache = Param('Relâche', 1.2, 0.01, 20, unite='s', courbe='log', groupe='Enveloppe')
    volume = Param('Volume', 0.6, 0, 1, cv=True)

    @noyau
    def calcule(e, s, p, z, m, ev, n, sr):
        Z0 = 16 * TAILLE_VOIX + TAILLE_COMMUNE
        bend = 16 * TAILLE_VOIX + Z_BEND
        suivant = 0
        for i in range(n):
            while suivant < len(ev) and ev[suivant, EV_DECALAGE] <= i:
                dsp.repartir(z, 16, ev[suivant, EV_TYPE], ev[suivant, EV_NOTE], ev[suivant, EV_LEVEL])
                suivant += 1
            n5_sortie = p[3]
            n6_sortie = p[4]
            n7_sortie = p[5]
            n8_sortie = p[6]
            n1_sortie = p[0]
            n3_sortie = p[2]
            n20_sortie = dsp.lfo(z, Z0 + 160, 0.23, 1.0, sr)
            n2_sortie = p[1]
            n28_sortie = 0.0
            n31_sortie = 0.0
            for v in range(16):
                k = v * TAILLE_VOIX
                if z[k + V_ACTIVE] == 0.0:
                    continue
                n4_hauteur = dsp.note_vers_hauteur(z[k + V_NOTE]) + z[bend]
                n4_porte = z[k + V_PORTE]
                n4_level = z[k + V_LEVEL]
                n4_declenche = z[k + V_DECLENCHE]
                n9_sortie = dsp.adsr(z, Z0 + 0 + v * 3, n4_porte, n4_declenche, n5_sortie, n6_sortie, n7_sortie, n8_sortie, sr)
                n10_sortie = n9_sortie * n4_level
                n11_sortie = dsp.adsr(z, Z0 + 48 + v * 3, n4_porte, n4_declenche, 0.003, 0.7, 0.0, 0.5, sr)
                n12_sortie = n11_sortie * n4_level
                n13_sortie = dsp.convertir_plage(n12_sortie, 0.0, 1.0, 0.25, 2.0)
                n14_sortie = n1_sortie * n13_sortie
                n15_sortie = dsp.oscillateur(z, Z0 + 96 + v * 1, dsp.hauteur_vers_hz(n4_hauteur + 0.0 / 120.0), 1.0, sr)
                n16_sortie = dsp.oscillateur(z, Z0 + 112 + v * 1, dsp.hauteur_vers_hz(n4_hauteur + 0.05 / 120.0), 3.0, sr)
                n17_sortie = n15_sortie * (1.0 - n3_sortie) + n16_sortie * n3_sortie
                n18_grave, n18_bande, n18_aigu = dsp.filtre(z, Z0 + 128 + v * 2, n17_sortie, n14_sortie, 0.3, sr)
                n19_sortie = n18_grave * n10_sortie
                n21_sortie = dsp.echantillonneur(z, Z0 + 161 + v * 2, n20_sortie, n4_porte)
                n22_sortie = n21_sortie - 0.5
                n23_sortie = n22_sortie * n2_sortie
                n24_sortie = n23_sortie + 0.5
                n25_gauche, n25_droite = dsp.panoramique(n19_sortie, n24_sortie)
                n28_sortie += n25_gauche
                n31_sortie += n25_droite
                if z[k + V_PORTE] == 0.0 and n9_sortie == 0.0 and n11_sortie == 0.0:
                    z[k + V_ACTIVE] = z[k + V_PORTE] = 0.0
            n26_sortie = p[7]
            n27_sortie = n26_sortie * 0.65
            n29_sortie = n28_sortie * n27_sortie
            s[0, i] = n29_sortie
            n32_sortie = n31_sortie * n27_sortie
            s[1, i] = n32_sortie
