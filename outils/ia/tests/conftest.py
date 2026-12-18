import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def isolement(tmp_path, monkeypatch):
    """Aucun test n'écrit dans le vrai dossier privé ni ne lit le vrai fichier d'installation : par défaut, dossier
    privé et fichier d'installation pris dans le dossier temporaire du test (un test peut les remplacer)."""
    monkeypatch.setenv("IA_PRIVE", str(tmp_path / "prive-defaut"))
    monkeypatch.setenv("LA_GARDIENNE_CONFIG", str(tmp_path / "installation-absente.json"))
    # Coffre d'identifiants jamais lu : valeur factice pour chaque nom (les appels réseau sont simulés).
    try:
        import keyring
    except ImportError:
        return
    monkeypatch.setattr(keyring, "get_password", lambda service, nom: f"faux-{nom}")
