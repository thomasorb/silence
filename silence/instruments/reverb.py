"""Reverb. Écrit par l'éditeur de Silence : modifie plutôt le schéma."""
from silence import dsp
from silence.dsp import *  # noqa: F401,F403
from silence.instrument import (  # noqa: F401
    Choix, EntreeAudio, EntreeCV, Fichier, Instrument, Param, Repete, SortieAudio, SortieCV, noyau)

SCHEMA = '{"nom":"Reverb","famille":"Effets","voix":{"mode":"notes","nombre":8},"noeuds":[{"id":"n1","type":"bouton","x":0,"y":330,"reglages":{"nom":"Taille","defaut":0.6,"cv":true}},{"id":"n2","type":"bouton","x":0,"y":440,"reglages":{"nom":"Amortissement","defaut":0.35,"cv":true}},{"id":"n3","type":"bouton","x":0,"y":550,"reglages":{"nom":"Mix","defaut":0.25,"cv":true}},{"id":"n4","type":"plage","x":200,"y":330,"reglages":{"bas":0,"haut":1,"vers_bas":0.7,"vers_haut":0.98}},{"id":"n5","type":"multiplication","x":200,"y":440,"reglages":{"b":0.7}},{"id":"n6","type":"entree_audio","x":0,"y":0,"reglages":{"nom":"Gauche"}},{"id":"n7","type":"entree_audio","x":0,"y":110,"reglages":{"nom":"Droite"}},{"id":"n8","type":"multiplication","x":200,"y":0,"reglages":{"b":0.03}},{"id":"n9","type":"peigne","x":400,"y":0,"reglages":{"duree":25.31}},{"id":"n10","type":"peigne","x":400,"y":110,"reglages":{"duree":26.94}},{"id":"n11","type":"peigne","x":400,"y":220,"reglages":{"duree":28.96}},{"id":"n12","type":"peigne","x":400,"y":330,"reglages":{"duree":30.75}},{"id":"n13","type":"peigne","x":400,"y":440,"reglages":{"duree":32.24}},{"id":"n14","type":"peigne","x":400,"y":550,"reglages":{"duree":33.81}},{"id":"n15","type":"peigne","x":400,"y":660,"reglages":{"duree":35.31}},{"id":"n16","type":"peigne","x":400,"y":770,"reglages":{"duree":36.67}},{"id":"n17","type":"passe_tout","x":600,"y":0,"reglages":{"retour":0.5,"duree":12.61}},{"id":"n18","type":"passe_tout","x":800,"y":0,"reglages":{"retour":0.5,"duree":10.0}},{"id":"n19","type":"passe_tout","x":1000,"y":0,"reglages":{"retour":0.5,"duree":7.73}},{"id":"n20","type":"passe_tout","x":1200,"y":0,"reglages":{"retour":0.5,"duree":5.1}},{"id":"n21","type":"melange","x":1400,"y":0,"reglages":{}},{"id":"n22","type":"sortie_audio","x":1600,"y":0,"reglages":{"nom":"Gauche"}},{"id":"n23","type":"peigne","x":400,"y":880,"reglages":{"duree":25.83}},{"id":"n24","type":"peigne","x":400,"y":990,"reglages":{"duree":27.46}},{"id":"n25","type":"peigne","x":400,"y":1100,"reglages":{"duree":29.48}},{"id":"n26","type":"peigne","x":400,"y":1210,"reglages":{"duree":31.27}},{"id":"n27","type":"peigne","x":400,"y":1320,"reglages":{"duree":32.76}},{"id":"n28","type":"peigne","x":400,"y":1430,"reglages":{"duree":34.33}},{"id":"n29","type":"peigne","x":400,"y":1540,"reglages":{"duree":35.83}},{"id":"n30","type":"peigne","x":400,"y":1650,"reglages":{"duree":37.19}},{"id":"n31","type":"passe_tout","x":600,"y":110,"reglages":{"retour":0.5,"duree":13.13}},{"id":"n32","type":"passe_tout","x":800,"y":110,"reglages":{"retour":0.5,"duree":10.52}},{"id":"n33","type":"passe_tout","x":1000,"y":110,"reglages":{"retour":0.5,"duree":8.25}},{"id":"n34","type":"passe_tout","x":1200,"y":110,"reglages":{"retour":0.5,"duree":5.62}},{"id":"n35","type":"melange","x":1400,"y":110,"reglages":{}},{"id":"n36","type":"sortie_audio","x":1600,"y":110,"reglages":{"nom":"Droite"}}],"fils":[["n1","sortie","n4","entree"],["n2","sortie","n5","a"],["n6","sortie","n8","a"],["n7","sortie","n8","a"],["n8","sortie","n9","entree"],["n4","sortie","n9","retour"],["n5","sortie","n9","amorti"],["n8","sortie","n10","entree"],["n4","sortie","n10","retour"],["n5","sortie","n10","amorti"],["n8","sortie","n11","entree"],["n4","sortie","n11","retour"],["n5","sortie","n11","amorti"],["n8","sortie","n12","entree"],["n4","sortie","n12","retour"],["n5","sortie","n12","amorti"],["n8","sortie","n13","entree"],["n4","sortie","n13","retour"],["n5","sortie","n13","amorti"],["n8","sortie","n14","entree"],["n4","sortie","n14","retour"],["n5","sortie","n14","amorti"],["n8","sortie","n15","entree"],["n4","sortie","n15","retour"],["n5","sortie","n15","amorti"],["n8","sortie","n16","entree"],["n4","sortie","n16","retour"],["n5","sortie","n16","amorti"],["n9","sortie","n17","entree"],["n10","sortie","n17","entree"],["n11","sortie","n17","entree"],["n12","sortie","n17","entree"],["n13","sortie","n17","entree"],["n14","sortie","n17","entree"],["n15","sortie","n17","entree"],["n16","sortie","n17","entree"],["n17","sortie","n18","entree"],["n18","sortie","n19","entree"],["n19","sortie","n20","entree"],["n6","sortie","n21","a"],["n20","sortie","n21","b"],["n3","sortie","n21","dosage"],["n21","sortie","n22","entree"],["n8","sortie","n23","entree"],["n4","sortie","n23","retour"],["n5","sortie","n23","amorti"],["n8","sortie","n24","entree"],["n4","sortie","n24","retour"],["n5","sortie","n24","amorti"],["n8","sortie","n25","entree"],["n4","sortie","n25","retour"],["n5","sortie","n25","amorti"],["n8","sortie","n26","entree"],["n4","sortie","n26","retour"],["n5","sortie","n26","amorti"],["n8","sortie","n27","entree"],["n4","sortie","n27","retour"],["n5","sortie","n27","amorti"],["n8","sortie","n28","entree"],["n4","sortie","n28","retour"],["n5","sortie","n28","amorti"],["n8","sortie","n29","entree"],["n4","sortie","n29","retour"],["n5","sortie","n29","amorti"],["n8","sortie","n30","entree"],["n4","sortie","n30","retour"],["n5","sortie","n30","amorti"],["n23","sortie","n31","entree"],["n24","sortie","n31","entree"],["n25","sortie","n31","entree"],["n26","sortie","n31","entree"],["n27","sortie","n31","entree"],["n28","sortie","n31","entree"],["n29","sortie","n31","entree"],["n30","sortie","n31","entree"],["n31","sortie","n32","entree"],["n32","sortie","n33","entree"],["n33","sortie","n34","entree"],["n7","sortie","n35","a"],["n34","sortie","n35","b"],["n3","sortie","n35","dosage"],["n35","sortie","n36","entree"]]}'


class Reverb(Instrument):
    nom = 'Reverb'
    famille = 'Effets'
    taille_etat = 0 + 40
    schema = SCHEMA

    entree_gauche = EntreeAudio('Gauche')
    sortie_gauche = SortieAudio('Gauche')
    entree_droite = EntreeAudio('Droite')
    sortie_droite = SortieAudio('Droite')
    taille = Param('Taille', 0.6, 0, 1, cv=True)
    amortissement = Param('Amortissement', 0.35, 0, 1, cv=True)
    mix = Param('Mix', 0.25, 0, 1, cv=True)

    @classmethod
    def taille_memoire(cls, sr):
        return (int(25.31 * sr / 1000.0) + 1) * 1 + (int(26.94 * sr / 1000.0) + 1) * 1 + (int(28.96 * sr / 1000.0) + 1) * 1 + (int(30.75 * sr / 1000.0) + 1) * 1 + (int(32.24 * sr / 1000.0) + 1) * 1 + (int(33.81 * sr / 1000.0) + 1) * 1 + (int(35.31 * sr / 1000.0) + 1) * 1 + (int(36.67 * sr / 1000.0) + 1) * 1 + (int(12.61 * sr / 1000.0) + 1) * 1 + (int(10.0 * sr / 1000.0) + 1) * 1 + (int(7.73 * sr / 1000.0) + 1) * 1 + (int(5.1 * sr / 1000.0) + 1) * 1 + (int(25.83 * sr / 1000.0) + 1) * 1 + (int(27.46 * sr / 1000.0) + 1) * 1 + (int(29.48 * sr / 1000.0) + 1) * 1 + (int(31.27 * sr / 1000.0) + 1) * 1 + (int(32.76 * sr / 1000.0) + 1) * 1 + (int(34.33 * sr / 1000.0) + 1) * 1 + (int(35.83 * sr / 1000.0) + 1) * 1 + (int(37.19 * sr / 1000.0) + 1) * 1 + (int(13.13 * sr / 1000.0) + 1) * 1 + (int(10.52 * sr / 1000.0) + 1) * 1 + (int(8.25 * sr / 1000.0) + 1) * 1 + (int(5.62 * sr / 1000.0) + 1) * 1

    @noyau
    def calcule(e, s, p, z, m, ev, n, sr):
        libre = int(m[0])
        longueur_n9 = int(25.31 * sr / 1000.0) + 1
        memoire_n9 = libre
        libre += longueur_n9 * 1
        longueur_n10 = int(26.94 * sr / 1000.0) + 1
        memoire_n10 = libre
        libre += longueur_n10 * 1
        longueur_n11 = int(28.96 * sr / 1000.0) + 1
        memoire_n11 = libre
        libre += longueur_n11 * 1
        longueur_n12 = int(30.75 * sr / 1000.0) + 1
        memoire_n12 = libre
        libre += longueur_n12 * 1
        longueur_n13 = int(32.24 * sr / 1000.0) + 1
        memoire_n13 = libre
        libre += longueur_n13 * 1
        longueur_n14 = int(33.81 * sr / 1000.0) + 1
        memoire_n14 = libre
        libre += longueur_n14 * 1
        longueur_n15 = int(35.31 * sr / 1000.0) + 1
        memoire_n15 = libre
        libre += longueur_n15 * 1
        longueur_n16 = int(36.67 * sr / 1000.0) + 1
        memoire_n16 = libre
        libre += longueur_n16 * 1
        longueur_n17 = int(12.61 * sr / 1000.0) + 1
        memoire_n17 = libre
        libre += longueur_n17 * 1
        longueur_n18 = int(10.0 * sr / 1000.0) + 1
        memoire_n18 = libre
        libre += longueur_n18 * 1
        longueur_n19 = int(7.73 * sr / 1000.0) + 1
        memoire_n19 = libre
        libre += longueur_n19 * 1
        longueur_n20 = int(5.1 * sr / 1000.0) + 1
        memoire_n20 = libre
        libre += longueur_n20 * 1
        longueur_n23 = int(25.83 * sr / 1000.0) + 1
        memoire_n23 = libre
        libre += longueur_n23 * 1
        longueur_n24 = int(27.46 * sr / 1000.0) + 1
        memoire_n24 = libre
        libre += longueur_n24 * 1
        longueur_n25 = int(29.48 * sr / 1000.0) + 1
        memoire_n25 = libre
        libre += longueur_n25 * 1
        longueur_n26 = int(31.27 * sr / 1000.0) + 1
        memoire_n26 = libre
        libre += longueur_n26 * 1
        longueur_n27 = int(32.76 * sr / 1000.0) + 1
        memoire_n27 = libre
        libre += longueur_n27 * 1
        longueur_n28 = int(34.33 * sr / 1000.0) + 1
        memoire_n28 = libre
        libre += longueur_n28 * 1
        longueur_n29 = int(35.83 * sr / 1000.0) + 1
        memoire_n29 = libre
        libre += longueur_n29 * 1
        longueur_n30 = int(37.19 * sr / 1000.0) + 1
        memoire_n30 = libre
        libre += longueur_n30 * 1
        longueur_n31 = int(13.13 * sr / 1000.0) + 1
        memoire_n31 = libre
        libre += longueur_n31 * 1
        longueur_n32 = int(10.52 * sr / 1000.0) + 1
        memoire_n32 = libre
        libre += longueur_n32 * 1
        longueur_n33 = int(8.25 * sr / 1000.0) + 1
        memoire_n33 = libre
        libre += longueur_n33 * 1
        longueur_n34 = int(5.62 * sr / 1000.0) + 1
        memoire_n34 = libre
        libre += longueur_n34 * 1
        Z0 = 0
        for i in range(n):
            n1_sortie = p[0]
            n2_sortie = p[1]
            n3_sortie = p[2]
            n4_sortie = dsp.convertir_plage(n1_sortie, 0.0, 1.0, 0.7, 0.98)
            n5_sortie = n2_sortie * 0.7
            n6_sortie = e[0, i]
            n7_sortie = e[1, i]
            n8_sortie = (n6_sortie + n7_sortie) * 0.03
            n9_sortie = dsp.peigne(z, Z0 + 0, m, memoire_n9, longueur_n9, n8_sortie, n4_sortie, n5_sortie)
            n10_sortie = dsp.peigne(z, Z0 + 2, m, memoire_n10, longueur_n10, n8_sortie, n4_sortie, n5_sortie)
            n11_sortie = dsp.peigne(z, Z0 + 4, m, memoire_n11, longueur_n11, n8_sortie, n4_sortie, n5_sortie)
            n12_sortie = dsp.peigne(z, Z0 + 6, m, memoire_n12, longueur_n12, n8_sortie, n4_sortie, n5_sortie)
            n13_sortie = dsp.peigne(z, Z0 + 8, m, memoire_n13, longueur_n13, n8_sortie, n4_sortie, n5_sortie)
            n14_sortie = dsp.peigne(z, Z0 + 10, m, memoire_n14, longueur_n14, n8_sortie, n4_sortie, n5_sortie)
            n15_sortie = dsp.peigne(z, Z0 + 12, m, memoire_n15, longueur_n15, n8_sortie, n4_sortie, n5_sortie)
            n16_sortie = dsp.peigne(z, Z0 + 14, m, memoire_n16, longueur_n16, n8_sortie, n4_sortie, n5_sortie)
            n17_sortie = dsp.passe_tout(z, Z0 + 16, m, memoire_n17, longueur_n17, (n9_sortie + n10_sortie + n11_sortie + n12_sortie + n13_sortie + n14_sortie + n15_sortie + n16_sortie), 0.5)
            n18_sortie = dsp.passe_tout(z, Z0 + 17, m, memoire_n18, longueur_n18, n17_sortie, 0.5)
            n19_sortie = dsp.passe_tout(z, Z0 + 18, m, memoire_n19, longueur_n19, n18_sortie, 0.5)
            n20_sortie = dsp.passe_tout(z, Z0 + 19, m, memoire_n20, longueur_n20, n19_sortie, 0.5)
            n21_sortie = n6_sortie * (1.0 - n3_sortie) + n20_sortie * n3_sortie
            s[0, i] = n21_sortie
            n23_sortie = dsp.peigne(z, Z0 + 20, m, memoire_n23, longueur_n23, n8_sortie, n4_sortie, n5_sortie)
            n24_sortie = dsp.peigne(z, Z0 + 22, m, memoire_n24, longueur_n24, n8_sortie, n4_sortie, n5_sortie)
            n25_sortie = dsp.peigne(z, Z0 + 24, m, memoire_n25, longueur_n25, n8_sortie, n4_sortie, n5_sortie)
            n26_sortie = dsp.peigne(z, Z0 + 26, m, memoire_n26, longueur_n26, n8_sortie, n4_sortie, n5_sortie)
            n27_sortie = dsp.peigne(z, Z0 + 28, m, memoire_n27, longueur_n27, n8_sortie, n4_sortie, n5_sortie)
            n28_sortie = dsp.peigne(z, Z0 + 30, m, memoire_n28, longueur_n28, n8_sortie, n4_sortie, n5_sortie)
            n29_sortie = dsp.peigne(z, Z0 + 32, m, memoire_n29, longueur_n29, n8_sortie, n4_sortie, n5_sortie)
            n30_sortie = dsp.peigne(z, Z0 + 34, m, memoire_n30, longueur_n30, n8_sortie, n4_sortie, n5_sortie)
            n31_sortie = dsp.passe_tout(z, Z0 + 36, m, memoire_n31, longueur_n31, (n23_sortie + n24_sortie + n25_sortie + n26_sortie + n27_sortie + n28_sortie + n29_sortie + n30_sortie), 0.5)
            n32_sortie = dsp.passe_tout(z, Z0 + 37, m, memoire_n32, longueur_n32, n31_sortie, 0.5)
            n33_sortie = dsp.passe_tout(z, Z0 + 38, m, memoire_n33, longueur_n33, n32_sortie, 0.5)
            n34_sortie = dsp.passe_tout(z, Z0 + 39, m, memoire_n34, longueur_n34, n33_sortie, 0.5)
            n35_sortie = n7_sortie * (1.0 - n3_sortie) + n34_sortie * n3_sortie
            s[1, i] = n35_sortie
