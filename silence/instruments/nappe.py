"""Nappe orbitale. Écrit par l'éditeur de Silence : modifie plutôt le schéma."""
from silence import dsp
from silence.dsp import *  # noqa: F401,F403
from silence.instrument import (  # noqa: F401
    Choix, EntreeAudio, EntreeCV, Fichier, Instrument, Param, Repete, SortieAudio, SortieCV, noyau)

SCHEMA = '{"nom":"Nappe orbitale","famille":"Instruments","voix":{"mode":"notes","nombre":16},"noeuds":[{"id":"n1","type":"bouton","x":0,"y":0,"reglages":{"nom":"Brillance","defaut":900,"mini":100,"maxi":8000,"unite":"Hz","courbe":"log","cv":true}},{"id":"n2","type":"bouton","x":0,"y":110,"reglages":{"nom":"Mouvement","defaut":0.6,"cv":true}},{"id":"n3","type":"bouton","x":0,"y":220,"reglages":{"nom":"Désaccord","defaut":0.06,"mini":0,"maxi":0.5,"unite":"demi-tons"}},{"id":"n4","type":"bouton","x":0,"y":330,"reglages":{"nom":"Corps","defaut":0.5}},{"id":"n5","type":"note","x":0,"y":550,"reglages":{}},{"id":"n6","type":"bouton","x":0,"y":660,"reglages":{"nom":"Attaque","defaut":3.5,"mini":0.001,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n7","type":"bouton","x":0,"y":770,"reglages":{"nom":"Déclin","defaut":6,"mini":0.01,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n8","type":"bouton","x":0,"y":880,"reglages":{"nom":"Soutien","defaut":0.8,"groupe":"Enveloppe"}},{"id":"n9","type":"bouton","x":0,"y":990,"reglages":{"nom":"Relâche","defaut":5,"mini":0.01,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n10","type":"adsr","x":400,"y":660,"reglages":{}},{"id":"n11","type":"multiplication","x":600,"y":660,"reglages":{}},{"id":"n12","type":"plage","x":600,"y":770,"reglages":{"bas":0,"haut":1,"vers_bas":0.45,"vers_haut":1}},{"id":"n13","type":"oscillateur","x":200,"y":330,"reglages":{"forme":1}},{"id":"n14","type":"multiplication","x":400,"y":330,"reglages":{}},{"id":"n15","type":"lfo","x":200,"y":0,"reglages":{"hz":0.061}},{"id":"n16","type":"multiplication","x":400,"y":880,"reglages":{}},{"id":"n17","type":"plage","x":600,"y":880,"reglages":{"bas":0,"haut":1,"vers_bas":0.6,"vers_haut":2.4}},{"id":"n18","type":"multiplication","x":800,"y":880,"reglages":{}},{"id":"n19","type":"multiplication","x":800,"y":440,"reglages":{}},{"id":"n20","type":"multiplication","x":200,"y":550,"reglages":{"b":-1}},{"id":"n21","type":"oscillateur","x":400,"y":0,"reglages":{"forme":3}},{"id":"n22","type":"filtre","x":800,"y":0,"reglages":{"resonance":0.22}},{"id":"n23","type":"multiplication","x":1000,"y":0,"reglages":{}},{"id":"n24","type":"lfo","x":200,"y":110,"reglages":{"hz":0.043}},{"id":"n25","type":"multiplication","x":400,"y":990,"reglages":{}},{"id":"n26","type":"plage","x":600,"y":990,"reglages":{"bas":0,"haut":1,"vers_bas":0.6,"vers_haut":2.4}},{"id":"n27","type":"multiplication","x":800,"y":990,"reglages":{}},{"id":"n28","type":"multiplication","x":800,"y":550,"reglages":{}},{"id":"n29","type":"multiplication","x":200,"y":660,"reglages":{"b":1}},{"id":"n30","type":"oscillateur","x":400,"y":110,"reglages":{"forme":3}},{"id":"n31","type":"filtre","x":800,"y":110,"reglages":{"resonance":0.22}},{"id":"n32","type":"multiplication","x":1000,"y":110,"reglages":{}},{"id":"n33","type":"bouton","x":0,"y":1100,"reglages":{"nom":"Volume","defaut":0.6,"cv":true}},{"id":"n34","type":"multiplication","x":1200,"y":1100,"reglages":{"b":0.16}},{"id":"n35","type":"somme_voix","x":1200,"y":0,"reglages":{}},{"id":"n36","type":"multiplication","x":1400,"y":0,"reglages":{}},{"id":"n37","type":"sortie_audio","x":1600,"y":0,"reglages":{"nom":"Gauche"}},{"id":"n38","type":"somme_voix","x":1200,"y":110,"reglages":{}},{"id":"n39","type":"multiplication","x":1400,"y":110,"reglages":{}},{"id":"n40","type":"sortie_audio","x":1600,"y":110,"reglages":{"nom":"Droite"}}],"fils":[["n5","porte","n10","porte"],["n5","declenche","n10","declenche"],["n6","sortie","n10","attaque"],["n7","sortie","n10","declin"],["n8","sortie","n10","soutien"],["n9","sortie","n10","relache"],["n10","sortie","n11","a"],["n5","level","n11","b"],["n10","sortie","n12","entree"],["n5","hauteur","n13","hauteur"],["n13","sortie","n14","a"],["n4","sortie","n14","b"],["n15","sortie","n16","a"],["n2","sortie","n16","b"],["n16","sortie","n17","entree"],["n1","sortie","n18","a"],["n17","sortie","n18","b"],["n18","sortie","n19","a"],["n12","sortie","n19","b"],["n3","sortie","n20","a"],["n5","hauteur","n21","hauteur"],["n20","sortie","n21","demi_tons"],["n21","sortie","n22","entree"],["n14","sortie","n22","entree"],["n19","sortie","n22","coupure"],["n22","grave","n23","a"],["n11","sortie","n23","b"],["n24","sortie","n25","a"],["n2","sortie","n25","b"],["n25","sortie","n26","entree"],["n1","sortie","n27","a"],["n26","sortie","n27","b"],["n27","sortie","n28","a"],["n12","sortie","n28","b"],["n3","sortie","n29","a"],["n5","hauteur","n30","hauteur"],["n29","sortie","n30","demi_tons"],["n30","sortie","n31","entree"],["n14","sortie","n31","entree"],["n28","sortie","n31","coupure"],["n31","grave","n32","a"],["n11","sortie","n32","b"],["n33","sortie","n34","a"],["n23","sortie","n35","entree"],["n35","sortie","n36","a"],["n34","sortie","n36","b"],["n36","sortie","n37","entree"],["n32","sortie","n38","entree"],["n38","sortie","n39","a"],["n34","sortie","n39","b"],["n39","sortie","n40","entree"]]}'


class NappeOrbitale(Instrument):
    nom = 'Nappe orbitale'
    famille = 'Instruments'
    recoit_notes = True
    taille_etat = 16 * TAILLE_VOIX + TAILLE_COMMUNE + 162
    schema = SCHEMA

    brillance = Param('Brillance', 900, 100, 8000, unite='Hz', courbe='log', cv=True)
    sortie_gauche = SortieAudio('Gauche')
    mouvement = Param('Mouvement', 0.6, 0, 1, cv=True)
    sortie_droite = SortieAudio('Droite')
    desaccord = Param('Désaccord', 0.06, 0, 0.5, unite='demi-tons')
    corps = Param('Corps', 0.5, 0, 1)
    attaque = Param('Attaque', 3.5, 0.001, 20, unite='s', courbe='log', groupe='Enveloppe')
    declin = Param('Déclin', 6, 0.01, 20, unite='s', courbe='log', groupe='Enveloppe')
    soutien = Param('Soutien', 0.8, 0, 1, groupe='Enveloppe')
    relache = Param('Relâche', 5, 0.01, 20, unite='s', courbe='log', groupe='Enveloppe')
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
            n6_sortie = p[4]
            n7_sortie = p[5]
            n8_sortie = p[6]
            n9_sortie = p[7]
            n4_sortie = p[3]
            n1_sortie = p[0]
            n15_sortie = dsp.lfo(z, Z0 + 64, 0.061, 2.0, sr)
            n2_sortie = p[1]
            n16_sortie = n15_sortie * n2_sortie
            n17_sortie = dsp.convertir_plage(n16_sortie, 0.0, 1.0, 0.6, 2.4)
            n18_sortie = n1_sortie * n17_sortie
            n3_sortie = p[2]
            n20_sortie = n3_sortie * -1.0
            n24_sortie = dsp.lfo(z, Z0 + 113, 0.043, 2.0, sr)
            n25_sortie = n24_sortie * n2_sortie
            n26_sortie = dsp.convertir_plage(n25_sortie, 0.0, 1.0, 0.6, 2.4)
            n27_sortie = n1_sortie * n26_sortie
            n29_sortie = n3_sortie * 1.0
            n35_sortie = 0.0
            n38_sortie = 0.0
            for v in range(16):
                k = v * TAILLE_VOIX
                if z[k + V_ACTIVE] == 0.0:
                    continue
                n5_hauteur = dsp.note_vers_hauteur(z[k + V_NOTE]) + z[bend]
                n5_porte = z[k + V_PORTE]
                n5_level = z[k + V_LEVEL]
                n5_declenche = z[k + V_DECLENCHE]
                n10_sortie = dsp.adsr(z, Z0 + 0 + v * 3, n5_porte, n5_declenche, n6_sortie, n7_sortie, n8_sortie, n9_sortie, sr)
                n11_sortie = n10_sortie * n5_level
                n12_sortie = dsp.convertir_plage(n10_sortie, 0.0, 1.0, 0.45, 1.0)
                n13_sortie = dsp.oscillateur(z, Z0 + 48 + v * 1, dsp.hauteur_vers_hz(n5_hauteur + 0.0 / 120.0), 1.0, sr)
                n14_sortie = n13_sortie * n4_sortie
                n19_sortie = n18_sortie * n12_sortie
                n21_sortie = dsp.oscillateur(z, Z0 + 65 + v * 1, dsp.hauteur_vers_hz(n5_hauteur + n20_sortie / 120.0), 3.0, sr)
                n22_grave, n22_bande, n22_aigu = dsp.filtre(z, Z0 + 81 + v * 2, (n21_sortie + n14_sortie), n19_sortie, 0.22, sr)
                n23_sortie = n22_grave * n11_sortie
                n28_sortie = n27_sortie * n12_sortie
                n30_sortie = dsp.oscillateur(z, Z0 + 114 + v * 1, dsp.hauteur_vers_hz(n5_hauteur + n29_sortie / 120.0), 3.0, sr)
                n31_grave, n31_bande, n31_aigu = dsp.filtre(z, Z0 + 130 + v * 2, (n30_sortie + n14_sortie), n28_sortie, 0.22, sr)
                n32_sortie = n31_grave * n11_sortie
                n35_sortie += n23_sortie
                n38_sortie += n32_sortie
                if z[k + V_PORTE] == 0.0 and n10_sortie == 0.0:
                    z[k + V_ACTIVE] = z[k + V_PORTE] = 0.0
            n33_sortie = p[8]
            n34_sortie = n33_sortie * 0.16
            n36_sortie = n35_sortie * n34_sortie
            s[0, i] = n36_sortie
            n39_sortie = n38_sortie * n34_sortie
            s[1, i] = n39_sortie
