"""Chœur de glace. Écrit par l'éditeur de Silence : modifie plutôt le schéma."""
from silence import dsp
from silence.dsp import *  # noqa: F401,F403
from silence.instrument import (  # noqa: F401
    Choix, EntreeAudio, EntreeCV, Fichier, Instrument, Param, Repete, SortieAudio, SortieCV, noyau)

SCHEMA = '{"nom":"Chœur de glace","famille":"Instruments","voix":{"mode":"notes","nombre":12},"noeuds":[{"id":"n1","type":"bouton","x":0,"y":0,"reglages":{"nom":"Voyelle","defaut":0.35,"cv":true}},{"id":"n2","type":"bouton","x":0,"y":110,"reglages":{"nom":"Mouvement","defaut":0.4}},{"id":"n3","type":"bouton","x":0,"y":220,"reglages":{"nom":"Vibrato","defaut":0.1,"mini":0,"maxi":1,"unite":"demi-tons"}},{"id":"n4","type":"bouton","x":0,"y":330,"reglages":{"nom":"Largeur","defaut":0.9}},{"id":"n5","type":"note","x":0,"y":550,"reglages":{}},{"id":"n6","type":"bouton","x":0,"y":660,"reglages":{"nom":"Attaque","defaut":2.5,"mini":0.001,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n7","type":"bouton","x":0,"y":770,"reglages":{"nom":"Déclin","defaut":5,"mini":0.01,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n8","type":"bouton","x":0,"y":880,"reglages":{"nom":"Soutien","defaut":0.85,"groupe":"Enveloppe"}},{"id":"n9","type":"bouton","x":0,"y":990,"reglages":{"nom":"Relâche","defaut":4,"mini":0.01,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n10","type":"adsr","x":400,"y":660,"reglages":{}},{"id":"n11","type":"multiplication","x":600,"y":660,"reglages":{}},{"id":"n12","type":"lfo","x":200,"y":110,"reglages":{"hz":0.057}},{"id":"n13","type":"multiplication","x":400,"y":110,"reglages":{}},{"id":"n14","type":"addition","x":600,"y":110,"reglages":{}},{"id":"n15","type":"lfo","x":200,"y":220,"reglages":{"hz":5.1}},{"id":"n16","type":"plage","x":400,"y":220,"reglages":{"bas":0,"haut":1,"vers_bas":-1,"vers_haut":1}},{"id":"n17","type":"multiplication","x":600,"y":220,"reglages":{}},{"id":"n18","type":"soustraction","x":600,"y":330,"reglages":{"a":-0.05}},{"id":"n19","type":"oscillateur","x":800,"y":220,"reglages":{"forme":3}},{"id":"n20","type":"oscillateur","x":800,"y":330,"reglages":{"forme":3}},{"id":"n21","type":"plage","x":800,"y":660,"reglages":{"bas":0,"haut":1,"vers_bas":320,"vers_haut":720}},{"id":"n22","type":"filtre","x":1000,"y":660,"reglages":{"resonance":0.88}},{"id":"n23","type":"multiplication","x":1200,"y":660,"reglages":{"b":0.5}},{"id":"n24","type":"plage","x":800,"y":770,"reglages":{"bas":0,"haut":1,"vers_bas":780,"vers_haut":1150}},{"id":"n25","type":"filtre","x":1000,"y":770,"reglages":{"resonance":0.88}},{"id":"n26","type":"multiplication","x":1200,"y":770,"reglages":{"b":0.35}},{"id":"n27","type":"plage","x":800,"y":880,"reglages":{"bas":0,"haut":1,"vers_bas":2300,"vers_haut":2700}},{"id":"n28","type":"filtre","x":1000,"y":880,"reglages":{"resonance":0.88}},{"id":"n29","type":"multiplication","x":1200,"y":880,"reglages":{"b":0.1}},{"id":"n30","type":"multiplication","x":1400,"y":0,"reglages":{}},{"id":"n31","type":"lfo","x":200,"y":440,"reglages":{"hz":0.31,"forme":1}},{"id":"n32","type":"echantillonneur","x":400,"y":440,"reglages":{}},{"id":"n33","type":"soustraction","x":600,"y":440,"reglages":{"b":0.5}},{"id":"n34","type":"multiplication","x":800,"y":440,"reglages":{}},{"id":"n35","type":"addition","x":1000,"y":440,"reglages":{"b":0.5}},{"id":"n36","type":"panoramique","x":1600,"y":0,"reglages":{}},{"id":"n37","type":"bouton","x":0,"y":1100,"reglages":{"nom":"Volume","defaut":0.6,"cv":true}},{"id":"n38","type":"multiplication","x":1800,"y":1100,"reglages":{"b":0.12}},{"id":"n39","type":"somme_voix","x":1800,"y":0,"reglages":{}},{"id":"n40","type":"multiplication","x":2000,"y":0,"reglages":{}},{"id":"n41","type":"sortie_audio","x":2200,"y":0,"reglages":{"nom":"Gauche"}},{"id":"n42","type":"somme_voix","x":1800,"y":110,"reglages":{}},{"id":"n43","type":"multiplication","x":2000,"y":110,"reglages":{}},{"id":"n44","type":"sortie_audio","x":2200,"y":110,"reglages":{"nom":"Droite"}}],"fils":[["n5","porte","n10","porte"],["n5","declenche","n10","declenche"],["n6","sortie","n10","attaque"],["n7","sortie","n10","declin"],["n8","sortie","n10","soutien"],["n9","sortie","n10","relache"],["n10","sortie","n11","a"],["n5","level","n11","b"],["n12","sortie","n13","a"],["n2","sortie","n13","b"],["n1","sortie","n14","a"],["n13","sortie","n14","b"],["n15","sortie","n16","entree"],["n16","sortie","n17","a"],["n3","sortie","n17","b"],["n17","sortie","n18","b"],["n5","hauteur","n19","hauteur"],["n17","sortie","n19","demi_tons"],["n5","hauteur","n20","hauteur"],["n18","sortie","n20","demi_tons"],["n14","sortie","n21","entree"],["n19","sortie","n22","entree"],["n20","sortie","n22","entree"],["n21","sortie","n22","coupure"],["n22","bande","n23","a"],["n14","sortie","n24","entree"],["n19","sortie","n25","entree"],["n20","sortie","n25","entree"],["n24","sortie","n25","coupure"],["n25","bande","n26","a"],["n14","sortie","n27","entree"],["n19","sortie","n28","entree"],["n20","sortie","n28","entree"],["n27","sortie","n28","coupure"],["n28","bande","n29","a"],["n23","sortie","n30","a"],["n26","sortie","n30","a"],["n29","sortie","n30","a"],["n11","sortie","n30","b"],["n31","sortie","n32","entree"],["n5","porte","n32","horloge"],["n32","sortie","n33","a"],["n33","sortie","n34","a"],["n4","sortie","n34","b"],["n34","sortie","n35","a"],["n30","sortie","n36","entree"],["n35","sortie","n36","position"],["n37","sortie","n38","a"],["n36","gauche","n39","entree"],["n39","sortie","n40","a"],["n38","sortie","n40","b"],["n40","sortie","n41","entree"],["n36","droite","n42","entree"],["n42","sortie","n43","a"],["n38","sortie","n43","b"],["n43","sortie","n44","entree"]]}'


class ChurDeGlace(Instrument):
    nom = 'Chœur de glace'
    famille = 'Instruments'
    recoit_notes = True
    taille_etat = 12 * TAILLE_VOIX + TAILLE_COMMUNE + 159
    schema = SCHEMA

    voyelle = Param('Voyelle', 0.35, 0, 1, cv=True)
    sortie_gauche = SortieAudio('Gauche')
    mouvement = Param('Mouvement', 0.4, 0, 1)
    sortie_droite = SortieAudio('Droite')
    vibrato = Param('Vibrato', 0.1, 0, 1, unite='demi-tons')
    largeur = Param('Largeur', 0.9, 0, 1)
    attaque = Param('Attaque', 2.5, 0.001, 20, unite='s', courbe='log', groupe='Enveloppe')
    declin = Param('Déclin', 5, 0.01, 20, unite='s', courbe='log', groupe='Enveloppe')
    soutien = Param('Soutien', 0.85, 0, 1, groupe='Enveloppe')
    relache = Param('Relâche', 4, 0.01, 20, unite='s', courbe='log', groupe='Enveloppe')
    volume = Param('Volume', 0.6, 0, 1, cv=True)

    @noyau
    def calcule(e, s, p, z, m, ev, n, sr):
        Z0 = 12 * TAILLE_VOIX + TAILLE_COMMUNE
        bend = 12 * TAILLE_VOIX + Z_BEND
        suivant = 0
        for i in range(n):
            while suivant < len(ev) and ev[suivant, EV_DECALAGE] <= i:
                dsp.repartir(z, 12, ev[suivant, EV_TYPE], ev[suivant, EV_NOTE], ev[suivant, EV_LEVEL])
                suivant += 1
            n6_sortie = p[4]
            n7_sortie = p[5]
            n8_sortie = p[6]
            n9_sortie = p[7]
            n15_sortie = dsp.lfo(z, Z0 + 37, 5.1, 2.0, sr)
            n16_sortie = dsp.convertir_plage(n15_sortie, 0.0, 1.0, -1.0, 1.0)
            n3_sortie = p[2]
            n17_sortie = n16_sortie * n3_sortie
            n18_sortie = -0.05 - n17_sortie
            n1_sortie = p[0]
            n12_sortie = dsp.lfo(z, Z0 + 36, 0.057, 2.0, sr)
            n2_sortie = p[1]
            n13_sortie = n12_sortie * n2_sortie
            n14_sortie = n1_sortie + n13_sortie
            n21_sortie = dsp.convertir_plage(n14_sortie, 0.0, 1.0, 320.0, 720.0)
            n24_sortie = dsp.convertir_plage(n14_sortie, 0.0, 1.0, 780.0, 1150.0)
            n27_sortie = dsp.convertir_plage(n14_sortie, 0.0, 1.0, 2300.0, 2700.0)
            n31_sortie = dsp.lfo(z, Z0 + 134, 0.31, 1.0, sr)
            n4_sortie = p[3]
            n39_sortie = 0.0
            n42_sortie = 0.0
            for v in range(12):
                k = v * TAILLE_VOIX
                if z[k + V_ACTIVE] == 0.0:
                    continue
                n5_hauteur = dsp.note_vers_hauteur(z[k + V_NOTE]) + z[bend]
                n5_porte = z[k + V_PORTE]
                n5_level = z[k + V_LEVEL]
                n5_declenche = z[k + V_DECLENCHE]
                n10_sortie = dsp.adsr(z, Z0 + 0 + v * 3, n5_porte, n5_declenche, n6_sortie, n7_sortie, n8_sortie, n9_sortie, sr)
                n11_sortie = n10_sortie * n5_level
                n19_sortie = dsp.oscillateur(z, Z0 + 38 + v * 1, dsp.hauteur_vers_hz(n5_hauteur + n17_sortie / 120.0), 3.0, sr)
                n20_sortie = dsp.oscillateur(z, Z0 + 50 + v * 1, dsp.hauteur_vers_hz(n5_hauteur + n18_sortie / 120.0), 3.0, sr)
                n22_grave, n22_bande, n22_aigu = dsp.filtre(z, Z0 + 62 + v * 2, (n19_sortie + n20_sortie), n21_sortie, 0.88, sr)
                n23_sortie = n22_bande * 0.5
                n25_grave, n25_bande, n25_aigu = dsp.filtre(z, Z0 + 86 + v * 2, (n19_sortie + n20_sortie), n24_sortie, 0.88, sr)
                n26_sortie = n25_bande * 0.35
                n28_grave, n28_bande, n28_aigu = dsp.filtre(z, Z0 + 110 + v * 2, (n19_sortie + n20_sortie), n27_sortie, 0.88, sr)
                n29_sortie = n28_bande * 0.1
                n30_sortie = (n23_sortie + n26_sortie + n29_sortie) * n11_sortie
                n32_sortie = dsp.echantillonneur(z, Z0 + 135 + v * 2, n31_sortie, n5_porte)
                n33_sortie = n32_sortie - 0.5
                n34_sortie = n33_sortie * n4_sortie
                n35_sortie = n34_sortie + 0.5
                n36_gauche, n36_droite = dsp.panoramique(n30_sortie, n35_sortie)
                n39_sortie += n36_gauche
                n42_sortie += n36_droite
                if z[k + V_PORTE] == 0.0 and n10_sortie == 0.0:
                    z[k + V_ACTIVE] = z[k + V_PORTE] = 0.0
            n37_sortie = p[8]
            n38_sortie = n37_sortie * 0.12
            n40_sortie = n39_sortie * n38_sortie
            s[0, i] = n40_sortie
            n43_sortie = n42_sortie * n38_sortie
            s[1, i] = n43_sortie
