"""Fichiers sûrs quand plusieurs sessions lancent `ia` en même temps : verrou entre processus,
fichiers neufs jamais écrasés, remplacement en une seule opération."""
import contextlib
import os
import time
import uuid
from pathlib import Path


def _prendre(fd) -> bool:
    """Essaie de verrouiller le fichier ouvert `fd`, sans attendre."""
    try:
        if os.name == "nt":
            import msvcrt
            os.lseek(fd, 0, 0)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _rendre(fd):
    if os.name == "nt":
        import msvcrt
        os.lseek(fd, 0, 0)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_UN)


@contextlib.contextmanager
def place(chemins, delai=30.0, pas=0.01):
    """Prend le premier verrou libre parmi `chemins` (un seul : verrou exclusif ; N : au plus N détenteurs).
    Attend son tour ; lève TimeoutError après `delai` s. Le verrou tombe aussi si le processus meurt."""
    chemins = [Path(c) for c in chemins]
    chemins[0].parent.mkdir(parents=True, exist_ok=True)
    fds = [os.open(c, os.O_RDWR | os.O_CREAT) for c in chemins]
    pris = None
    try:
        fin = time.monotonic() + delai
        while pris is None:
            pris = next((fd for fd in fds if _prendre(fd)), None)
            if pris is None:
                if time.monotonic() > fin:
                    raise TimeoutError(f"verrou toujours pris après {delai:.0f} s : {chemins[0].name}")
                time.sleep(pas)
        try:
            yield
        finally:
            _rendre(pris)
    finally:
        for fd in fds:
            os.close(fd)


def verrou(chemin, delai=30.0):
    """Verrou exclusif entre processus, posé sur un petit fichier à part."""
    return place([chemin], delai)


def ecrire_nouveau(chemin, texte: str) -> Path:
    """Écrit dans un fichier qui n'existait pas : `nom.ext`, sinon `nom-2.ext`, `nom-3.ext`…
    La création est exclusive (mode « x ») : deux appels simultanés n'obtiennent jamais le même fichier."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    for n in range(1, 10_000):
        essai = chemin if n == 1 else chemin.with_name(f"{chemin.stem}-{n}{chemin.suffix}")
        try:
            with open(essai, "x", encoding="utf-8") as fh:
                fh.write(texte)
            return essai
        except FileExistsError:
            continue
    raise FileExistsError(f"aucun nom libre pour {chemin}")


def remplacer(chemin, texte: str) -> Path:
    """Écrit un chemin imposé (--sortie) : fichier temporaire unique, puis remplacement en une opération.
    Un lecteur voit l'ancien contenu ou le nouveau, jamais un mélange."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_name(f".{chemin.name}.{uuid.uuid4().hex}.tmp")
    try:
        with open(tmp, "x", encoding="utf-8") as fh:
            fh.write(texte)
        os.replace(tmp, chemin)
    finally:
        if tmp.exists():
            tmp.unlink()
    return chemin
