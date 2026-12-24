"""Rack de départ : de quoi entendre une grille dès le premier lancement."""
from .pilote.accompagnement import CANAL_BASSE, CANAL_BATTERIE, CANAL_PIANO


def rack_de_depart(rack):
    """Remplace le contenu du rack par un trio branché : piano, basse, batterie."""
    rack.vider()
    piano, basse = rack.ajouter("synthe", "Piano"), rack.ajouter("synthe", "Basse")
    batterie = rack.ajouter("sampleur", "Batterie")
    melangeur, delay, reverb = rack.ajouter("melangeur"), rack.ajouter("delay"), rack.ajouter("reverb")
    sortie = rack.ajouter("sortie")
    piano.canal, basse.canal, batterie.canal = CANAL_PIANO, CANAL_BASSE, CANAL_BATTERIE
    reglages = {
        piano: dict(onde=1, attaque=0.004, declin=0.9, soutien=0.12, relache=0.18, volume=0.75),
        basse: dict(onde=1, attaque=0.004, declin=0.5, soutien=0.35, relache=0.06, volume=0.7),
        melangeur: dict(volume_1=0.6, volume_2=0.95, volume_3=1.0, envoi_1=0.45, envoi_3=0.25, panoramique_1=0.4),
        batterie: dict(volume_general=1.0),
        delay: dict(temps=0.12, retour=0.1, mix=0.15), reverb: dict(taille=0.5, amortissement=0.45, mix=1.0),
    }
    for appareil, valeurs in reglages.items():
        for cle, valeur in valeurs.items():
            appareil.regler(cle, valeur)
        appareil.positions[:] = appareil.cibles
    for piste, (appareil, gauche, droite) in enumerate((
            (piano, "sortie", "sortie"), (basse, "sortie", "sortie"), (batterie, "sortie_gauche", "sortie_droite")), 1):
        rack.relier(appareil.id, gauche, melangeur.id, f"entree_gauche_{piste}")
        rack.relier(appareil.id, droite, melangeur.id, f"entree_droite_{piste}")
    for cote in ("gauche", "droite"):
        rack.relier(melangeur.id, f"sortie_{cote}", sortie.id, f"entree_{cote}")
        rack.relier(melangeur.id, f"sortie_envoi_{cote}", delay.id, f"entree_{cote}")
        rack.relier(delay.id, f"sortie_{cote}", reverb.id, f"entree_{cote}")
        rack.relier(reverb.id, f"sortie_{cote}", sortie.id, f"entree_{cote}")
