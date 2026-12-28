"""Silence : un DAW modulaire pour Linux."""
import hashlib
import os
import shutil
import sys
from pathlib import Path

__version__ = "0.1.0"


def _choisir_cache():
    """Range le code compilé dans un dossier propre à cette version des sources.

    Numba ne remarque pas qu'une fonction appelée depuis un autre fichier a
    changé. Sans ce dossier, une mise à jour pourrait relancer l'ancien code.
    """
    if os.environ.get("NUMBA_CACHE_DIR") or "numba" in sys.modules:
        return
    empreinte = hashlib.sha1(str(Path(__file__).parent).encode())
    for fichier in sorted(Path(__file__).parent.rglob("*.py")):
        if fichier.parent.name in ("audio", "instruments") or fichier.stem in ("dsp", "instrument", "catalogue"):
            empreinte.update(fichier.read_bytes())
    nom = "numba-verifie" if os.environ.get("NUMBA_BOUNDSCHECK") else "numba"  # les tests ont leur propre code
    racine = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "silence" / nom
    dossier = racine / empreinte.hexdigest()[:12]
    try:
        if not dossier.is_dir():
            shutil.rmtree(racine, ignore_errors=True)  # versions précédentes
            dossier.mkdir(parents=True)
    except OSError:
        return
    os.environ["NUMBA_CACHE_DIR"] = str(dossier)


_choisir_cache()
