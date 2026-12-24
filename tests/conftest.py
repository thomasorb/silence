import os

# Avant tout import de Numba : un indice hors limites devient une erreur visible.
os.environ["NUMBA_BOUNDSCHECK"] = "1"

import pytest  # noqa: E402

from silence.catalogue import Catalogue  # noqa: E402
from silence.rack import Rack  # noqa: E402


@pytest.fixture
def rack(tmp_path):
    return Rack(Catalogue(tmp_path / "instruments"))
