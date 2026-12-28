"""Cloches d'étoiles. Écrit par l'éditeur de Silence : modifie plutôt le schéma."""
from silence import dsp
from silence.dsp import *  # noqa: F401,F403
from silence.instrument import (  # noqa: F401
    Choix, EntreeAudio, EntreeCV, Fichier, Instrument, Param, Repete, SortieAudio, SortieCV, noyau)

SCHEMA = '{"nom":"Cloches d\'étoiles","famille":"Instruments","voix":{"mode":"notes","nombre":10},"noeuds":[{"id":"n1","type":"bouton","x":0,"y":0,"reglages":{"nom":"Éclat","defaut":0.35}},{"id":"n2","type":"bouton","x":0,"y":110,"reglages":{"nom":"Largeur","defaut":0.8}},{"id":"n3","type":"note","x":0,"y":550,"reglages":{}},{"id":"n4","type":"bouton","x":0,"y":660,"reglages":{"nom":"Attaque","defaut":0.006,"mini":0.001,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n5","type":"bouton","x":0,"y":770,"reglages":{"nom":"Déclin","defaut":6,"mini":0.01,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n6","type":"bouton","x":0,"y":880,"reglages":{"nom":"Soutien","defaut":0,"groupe":"Enveloppe"}},{"id":"n7","type":"bouton","x":0,"y":990,"reglages":{"nom":"Relâche","defaut":3.5,"mini":0.01,"maxi":20,"unite":"s","courbe":"log","groupe":"Enveloppe"}},{"id":"n8","type":"adsr","x":400,"y":660,"reglages":{}},{"id":"n9","type":"multiplication","x":600,"y":660,"reglages":{}},{"id":"n10","type":"adsr","x":400,"y":880,"reglages":{"attaque":0.002,"declin":1.1,"soutien":0,"relache":0.6}},{"id":"n11","type":"multiplication","x":600,"y":880,"reglages":{}},{"id":"n12","type":"oscillateur","x":400,"y":0,"reglages":{"forme":2}},{"id":"n13","type":"oscillateur","x":400,"y":110,"reglages":{"demi_tons":12.04,"forme":2}},{"id":"n14","type":"oscillateur","x":400,"y":220,"reglages":{"demi_tons":30.86,"forme":2}},{"id":"n15","type":"multiplication","x":600,"y":110,"reglages":{"b":0.3}},{"id":"n16","type":"multiplication","x":600,"y":220,"reglages":{}},{"id":"n17","type":"multiplication","x":800,"y":0,"reglages":{}},{"id":"n18","type":"lfo","x":200,"y":440,"reglages":{"hz":0.37,"forme":1}},{"id":"n19","type":"echantillonneur","x":400,"y":440,"reglages":{}},{"id":"n20","type":"soustraction","x":600,"y":440,"reglages":{"b":0.5}},{"id":"n21","type":"multiplication","x":800,"y":440,"reglages":{}},{"id":"n22","type":"addition","x":1000,"y":440,"reglages":{"b":0.5}},{"id":"n23","type":"panoramique","x":1000,"y":0,"reglages":{}},{"id":"n24","type":"bouton","x":0,"y":1100,"reglages":{"nom":"Volume","defaut":0.6,"cv":true}},{"id":"n25","type":"multiplication","x":1200,"y":1100,"reglages":{"b":0.4}},{"id":"n26","type":"somme_voix","x":1200,"y":0,"reglages":{}},{"id":"n27","type":"multiplication","x":1400,"y":0,"reglages":{}},{"id":"n28","type":"sortie_audio","x":1600,"y":0,"reglages":{"nom":"Gauche"}},{"id":"n29","type":"somme_voix","x":1200,"y":110,"reglages":{}},{"id":"n30","type":"multiplication","x":1400,"y":110,"reglages":{}},{"id":"n31","type":"sortie_audio","x":1600,"y":110,"reglages":{"nom":"Droite"}}],"fils":[["n3","porte","n8","porte"],["n3","declenche","n8","declenche"],["n4","sortie","n8","attaque"],["n5","sortie","n8","declin"],["n6","sortie","n8","soutien"],["n7","sortie","n8","relache"],["n8","sortie","n9","a"],["n3","level","n9","b"],["n3","porte","n10","porte"],["n3","declenche","n10","declenche"],["n10","sortie","n11","a"],["n1","sortie","n11","b"],["n3","hauteur","n12","hauteur"],["n3","hauteur","n13","hauteur"],["n3","hauteur","n14","hauteur"],["n13","sortie","n15","a"],["n14","sortie","n16","a"],["n11","sortie","n16","b"],["n12","sortie","n17","a"],["n15","sortie","n17","a"],["n16","sortie","n17","a"],["n9","sortie","n17","b"],["n18","sortie","n19","entree"],["n3","porte","n19","horloge"],["n19","sortie","n20","a"],["n20","sortie","n21","a"],["n2","sortie","n21","b"],["n21","sortie","n22","a"],["n17","sortie","n23","entree"],["n22","sortie","n23","position"],["n24","sortie","n25","a"],["n23","gauche","n26","entree"],["n26","sortie","n27","a"],["n25","sortie","n27","b"],["n27","sortie","n28","entree"],["n23","droite","n29","entree"],["n29","sortie","n30","a"],["n25","sortie","n30","b"],["n30","sortie","n31","entree"]]}'


class ClochesDEtoiles(Instrument):
    nom = "Cloches d'étoiles"
    famille = 'Instruments'
    recoit_notes = True
    taille_etat = 10 * TAILLE_VOIX + TAILLE_COMMUNE + 111
    schema = SCHEMA

    eclat = Param('Éclat', 0.35, 0, 1)
    sortie_gauche = SortieAudio('Gauche')
    largeur = Param('Largeur', 0.8, 0, 1)
    sortie_droite = SortieAudio('Droite')
    attaque = Param('Attaque', 0.006, 0.001, 20, unite='s', courbe='log', groupe='Enveloppe')
    declin = Param('Déclin', 6, 0.01, 20, unite='s', courbe='log', groupe='Enveloppe')
    soutien = Param('Soutien', 0, 0, 1, groupe='Enveloppe')
    relache = Param('Relâche', 3.5, 0.01, 20, unite='s', courbe='log', groupe='Enveloppe')
    volume = Param('Volume', 0.6, 0, 1, cv=True)

    @noyau
    def calcule(e, s, p, z, m, ev, n, sr):
        Z0 = 10 * TAILLE_VOIX + TAILLE_COMMUNE
        bend = 10 * TAILLE_VOIX + Z_BEND
        suivant = 0
        for i in range(n):
            while suivant < len(ev) and ev[suivant, EV_DECALAGE] <= i:
                dsp.repartir(z, 10, ev[suivant, EV_TYPE], ev[suivant, EV_NOTE], ev[suivant, EV_LEVEL])
                suivant += 1
            n4_sortie = p[2]
            n5_sortie = p[3]
            n6_sortie = p[4]
            n7_sortie = p[5]
            n1_sortie = p[0]
            n18_sortie = dsp.lfo(z, Z0 + 90, 0.37, 1.0, sr)
            n2_sortie = p[1]
            n26_sortie = 0.0
            n29_sortie = 0.0
            for v in range(10):
                k = v * TAILLE_VOIX
                if z[k + V_ACTIVE] == 0.0:
                    continue
                n3_hauteur = dsp.note_vers_hauteur(z[k + V_NOTE]) + z[bend]
                n3_porte = z[k + V_PORTE]
                n3_level = z[k + V_LEVEL]
                n3_declenche = z[k + V_DECLENCHE]
                n8_sortie = dsp.adsr(z, Z0 + 0 + v * 3, n3_porte, n3_declenche, n4_sortie, n5_sortie, n6_sortie, n7_sortie, sr)
                n9_sortie = n8_sortie * n3_level
                n10_sortie = dsp.adsr(z, Z0 + 30 + v * 3, n3_porte, n3_declenche, 0.002, 1.1, 0.0, 0.6, sr)
                n11_sortie = n10_sortie * n1_sortie
                n12_sortie = dsp.oscillateur(z, Z0 + 60 + v * 1, dsp.hauteur_vers_hz(n3_hauteur + 0.0 / 120.0), 2.0, sr)
                n13_sortie = dsp.oscillateur(z, Z0 + 70 + v * 1, dsp.hauteur_vers_hz(n3_hauteur + 12.04 / 120.0), 2.0, sr)
                n14_sortie = dsp.oscillateur(z, Z0 + 80 + v * 1, dsp.hauteur_vers_hz(n3_hauteur + 30.86 / 120.0), 2.0, sr)
                n15_sortie = n13_sortie * 0.3
                n16_sortie = n14_sortie * n11_sortie
                n17_sortie = (n12_sortie + n15_sortie + n16_sortie) * n9_sortie
                n19_sortie = dsp.echantillonneur(z, Z0 + 91 + v * 2, n18_sortie, n3_porte)
                n20_sortie = n19_sortie - 0.5
                n21_sortie = n20_sortie * n2_sortie
                n22_sortie = n21_sortie + 0.5
                n23_gauche, n23_droite = dsp.panoramique(n17_sortie, n22_sortie)
                n26_sortie += n23_gauche
                n29_sortie += n23_droite
                if z[k + V_PORTE] == 0.0 and n8_sortie == 0.0 and n10_sortie == 0.0:
                    z[k + V_ACTIVE] = z[k + V_PORTE] = 0.0
            n24_sortie = p[6]
            n25_sortie = n24_sortie * 0.4
            n27_sortie = n26_sortie * n25_sortie
            s[0, i] = n27_sortie
            n30_sortie = n29_sortie * n25_sortie
            s[1, i] = n30_sortie
