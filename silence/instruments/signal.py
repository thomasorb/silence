"""Signal lointain. Écrit par l'éditeur de Silence : modifie plutôt le schéma."""
from silence import dsp
from silence.dsp import *  # noqa: F401,F403
from silence.instrument import (  # noqa: F401
    Choix, EntreeAudio, EntreeCV, Fichier, Instrument, Param, Repete, SortieAudio, SortieCV, noyau)

SCHEMA = '{"nom":"Signal lointain","famille":"Instruments","voix":{"mode":"notes","nombre":1},"noeuds":[{"id":"n1","type":"bouton","x":0,"y":0,"reglages":{"nom":"Glissé","defaut":0.12,"mini":0.001,"maxi":2,"unite":"s","courbe":"log"}},{"id":"n2","type":"bouton","x":0,"y":110,"reglages":{"nom":"Vibrato","defaut":0.14,"mini":0,"maxi":1,"unite":"demi-tons"}},{"id":"n3","type":"bouton","x":0,"y":220,"reglages":{"nom":"Air","defaut":0.15}},{"id":"n4","type":"note","x":0,"y":550,"reglages":{}},{"id":"n5","type":"bouton","x":0,"y":660,"reglages":{"nom":"Attaque","defaut":1.1,"mini":0.001,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n6","type":"bouton","x":0,"y":770,"reglages":{"nom":"Déclin","defaut":4,"mini":0.01,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n7","type":"bouton","x":0,"y":880,"reglages":{"nom":"Soutien","defaut":0.75,"groupe":"Enveloppe"}},{"id":"n8","type":"bouton","x":0,"y":990,"reglages":{"nom":"Relâche","defaut":2.5,"mini":0.01,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n9","type":"adsr","x":400,"y":660,"reglages":{}},{"id":"n10","type":"multiplication","x":600,"y":660,"reglages":{}},{"id":"n11","type":"lissage","x":200,"y":0,"reglages":{}},{"id":"n12","type":"lfo","x":200,"y":110,"reglages":{"hz":4.6}},{"id":"n13","type":"plage","x":400,"y":110,"reglages":{"bas":0,"haut":1,"vers_bas":-1,"vers_haut":1}},{"id":"n14","type":"lissage","x":400,"y":440,"reglages":{"temps":1.2}},{"id":"n15","type":"multiplication","x":600,"y":110,"reglages":{}},{"id":"n16","type":"multiplication","x":600,"y":440,"reglages":{}},{"id":"n17","type":"oscillateur","x":800,"y":0,"reglages":{"forme":2}},{"id":"n18","type":"oscillateur","x":800,"y":110,"reglages":{"forme":1}},{"id":"n19","type":"melange","x":1000,"y":0,"reglages":{"dosage":0.35}},{"id":"n20","type":"bruit","x":800,"y":330,"reglages":{}},{"id":"n21","type":"filtre","x":1000,"y":330,"reglages":{"coupure":2200,"resonance":0.5}},{"id":"n22","type":"multiplication","x":1200,"y":330,"reglages":{}},{"id":"n23","type":"multiplication","x":1200,"y":0,"reglages":{}},{"id":"n24","type":"bouton","x":0,"y":1100,"reglages":{"nom":"Volume","defaut":0.6,"cv":true}},{"id":"n25","type":"multiplication","x":1400,"y":1100,"reglages":{"b":0.4}},{"id":"n26","type":"somme_voix","x":1400,"y":0,"reglages":{}},{"id":"n27","type":"multiplication","x":1600,"y":0,"reglages":{}},{"id":"n28","type":"sortie_audio","x":1800,"y":0,"reglages":{"nom":"Gauche"}},{"id":"n29","type":"somme_voix","x":1400,"y":110,"reglages":{}},{"id":"n30","type":"multiplication","x":1600,"y":110,"reglages":{}},{"id":"n31","type":"sortie_audio","x":1800,"y":110,"reglages":{"nom":"Droite"}}],"fils":[["n4","porte","n9","porte"],["n4","declenche","n9","declenche"],["n5","sortie","n9","attaque"],["n6","sortie","n9","declin"],["n7","sortie","n9","soutien"],["n8","sortie","n9","relache"],["n9","sortie","n10","a"],["n4","level","n10","b"],["n4","hauteur","n11","entree"],["n1","sortie","n11","temps"],["n12","sortie","n13","entree"],["n9","sortie","n14","entree"],["n13","sortie","n15","a"],["n2","sortie","n15","b"],["n15","sortie","n16","a"],["n14","sortie","n16","b"],["n11","sortie","n17","hauteur"],["n16","sortie","n17","demi_tons"],["n11","sortie","n18","hauteur"],["n16","sortie","n18","demi_tons"],["n17","sortie","n19","a"],["n18","sortie","n19","b"],["n20","sortie","n21","entree"],["n21","bande","n22","a"],["n3","sortie","n22","b"],["n19","sortie","n23","a"],["n22","sortie","n23","a"],["n10","sortie","n23","b"],["n24","sortie","n25","a"],["n23","sortie","n26","entree"],["n26","sortie","n27","a"],["n25","sortie","n27","b"],["n27","sortie","n28","entree"],["n23","sortie","n29","entree"],["n29","sortie","n30","a"],["n25","sortie","n30","b"],["n30","sortie","n31","entree"]]}'


class SignalLointain(Instrument):
    nom = 'Signal lointain'
    famille = 'Instruments'
    recoit_notes = True
    taille_etat = 1 * TAILLE_VOIX + TAILLE_COMMUNE + 11
    schema = SCHEMA

    glisse = Param('Glissé', 0.12, 0.001, 2, unite='s', courbe='log')
    sortie_gauche = SortieAudio('Gauche')
    vibrato = Param('Vibrato', 0.14, 0, 1, unite='demi-tons')
    sortie_droite = SortieAudio('Droite')
    air = Param('Air', 0.15, 0, 1)
    attaque = Param('Attaque', 1.1, 0.001, 20, unite='s', courbe='log', groupe='Enveloppe')
    declin = Param('Déclin', 4, 0.01, 20, unite='s', courbe='log', groupe='Enveloppe')
    soutien = Param('Soutien', 0.75, 0, 1, groupe='Enveloppe')
    relache = Param('Relâche', 2.5, 0.01, 20, unite='s', courbe='log', groupe='Enveloppe')
    volume = Param('Volume', 0.6, 0, 1, cv=True)

    @noyau
    def calcule(e, s, p, z, m, ev, n, sr):
        Z0 = 1 * TAILLE_VOIX + TAILLE_COMMUNE
        bend = 1 * TAILLE_VOIX + Z_BEND
        suivant = 0
        for i in range(n):
            while suivant < len(ev) and ev[suivant, EV_DECALAGE] <= i:
                dsp.repartir(z, 1, ev[suivant, EV_TYPE], ev[suivant, EV_NOTE], ev[suivant, EV_LEVEL])
                suivant += 1
            n5_sortie = p[3]
            n6_sortie = p[4]
            n7_sortie = p[5]
            n8_sortie = p[6]
            n1_sortie = p[0]
            n12_sortie = dsp.lfo(z, Z0 + 4, 4.6, 2.0, sr)
            n13_sortie = dsp.convertir_plage(n12_sortie, 0.0, 1.0, -1.0, 1.0)
            n2_sortie = p[1]
            n15_sortie = n13_sortie * n2_sortie
            n20_sortie = dsp.bruit(z, Z0 + 8)
            n21_grave, n21_bande, n21_aigu = dsp.filtre(z, Z0 + 9, n20_sortie, 2200.0, 0.5, sr)
            n3_sortie = p[2]
            n22_sortie = n21_bande * n3_sortie
            n26_sortie = 0.0
            n29_sortie = 0.0
            for v in range(1):
                k = v * TAILLE_VOIX
                if z[k + V_ACTIVE] == 0.0:
                    continue
                n4_hauteur = dsp.note_vers_hauteur(z[k + V_NOTE]) + z[bend]
                n4_porte = z[k + V_PORTE]
                n4_level = z[k + V_LEVEL]
                n4_declenche = z[k + V_DECLENCHE]
                n9_sortie = dsp.adsr(z, Z0 + 0, n4_porte, n4_declenche, n5_sortie, n6_sortie, n7_sortie, n8_sortie, sr)
                n10_sortie = n9_sortie * n4_level
                n11_sortie = dsp.lissage(z, Z0 + 3, n4_hauteur, n1_sortie, sr)
                n14_sortie = dsp.lissage(z, Z0 + 5, n9_sortie, 1.2, sr)
                n16_sortie = n15_sortie * n14_sortie
                n17_sortie = dsp.oscillateur(z, Z0 + 6, dsp.hauteur_vers_hz(n11_sortie + n16_sortie / 120.0), 2.0, sr)
                n18_sortie = dsp.oscillateur(z, Z0 + 7, dsp.hauteur_vers_hz(n11_sortie + n16_sortie / 120.0), 1.0, sr)
                n19_sortie = n17_sortie * (1.0 - 0.35) + n18_sortie * 0.35
                n23_sortie = (n19_sortie + n22_sortie) * n10_sortie
                n26_sortie += n23_sortie
                n29_sortie += n23_sortie
                if z[k + V_PORTE] == 0.0 and n9_sortie == 0.0:
                    z[k + V_ACTIVE] = z[k + V_PORTE] = 0.0
            n24_sortie = p[7]
            n25_sortie = n24_sortie * 0.4
            n27_sortie = n26_sortie * n25_sortie
            s[0, i] = n27_sortie
            n30_sortie = n29_sortie * n25_sortie
            s[1, i] = n30_sortie
