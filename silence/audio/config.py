"""Réglages de la sortie audio, enregistrés dans ~/.config/silence/audio.json."""
import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path

FREQUENCES = (44100, 48000, 88200, 96000)
BLOCS = (32, 64, 128, 256, 512, 1024, 2048)
PERIODES = (2, 3, 4)


@dataclass
class ConfigAudio:
    sortie: str = ""  # nom ALSA ; vide = première sortie trouvée
    frequence: int = 48000
    bloc: int = 256
    periodes: int = 3
    entree: bool = False  # ouvrir aussi l'entrée audio de la carte
    midi_entree: str = ""  # port MIDI à écouter ; vide = aucun
    midi_canal: int = 0  # canal donné aux notes reçues ; 0 = inchangé
    midi_sortie: str = ""  # port MIDI où envoyer le pilote ; vide = aucun

    @property
    def latence_ms(self):
        return 1000 * self.bloc * self.periodes / self.frequence


def chemin_config():
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "silence" / "audio.json"


def charger(chemin=None):
    """Lit les réglages. Un fichier absent ou abîmé redonne les valeurs par défaut."""
    try:
        lu = json.loads(Path(chemin or chemin_config()).read_text())
        config = ConfigAudio(**{c.name: lu[c.name] for c in fields(ConfigAudio) if c.name in lu})
    except (OSError, ValueError, TypeError):
        return ConfigAudio()
    valide = (
        isinstance(config.sortie, str)
        and config.frequence in FREQUENCES
        and config.bloc in BLOCS
        and config.periodes in PERIODES
        and isinstance(config.entree, bool)
        and isinstance(config.midi_entree, str)
        and isinstance(config.midi_sortie, str)
        and config.midi_canal in range(17)
    )
    return config if valide else ConfigAudio()


def enregistrer(config, chemin=None):
    chemin = Path(chemin or chemin_config())
    chemin.parent.mkdir(parents=True, exist_ok=True)
    temporaire = chemin.with_suffix(".tmp")
    temporaire.write_text(json.dumps(asdict(config), indent=2))
    temporaire.replace(chemin)
