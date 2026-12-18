"""Préparation du son pour `transcrire` (correctif).

Constat : une vidéo de 40 Mo dépassait la limite des services Whisper (25 Mo) ; seul restait `gemini-transcribe-1`,
qui rendait une réponse vide, affichée « transcription vide ». Désormais :
1. une vidéo, un format non accepté ou un fichier trop gros passe par ffmpeg (son seul, mono, 16 kHz, 32 kbit/s :
   environ 14 Mo par heure) ;
2. si le son reste trop gros, il est découpé en morceaux qui se recouvrent de quelques secondes, puis recollé.
"""
import shutil
import subprocess
from pathlib import Path

from . import EntreeInvalide

FORMATS_DIRECTS = {"flac", "mp3", "mpeg", "mpga", "m4a", "ogg", "wav"}   # son seul, accepté tel quel par Whisper
LIMITE = 24 * 1000 * 1000          # Groq et Cloudflare gratuits : 25 Mo ; marge de 1 Mo
RECOUVREMENT = 4.0                 # secondes communes à deux morceaux voisins


def _outil(nom):
    chemin = shutil.which(nom)
    if not chemin:
        raise EntreeInvalide(f"{nom} introuvable : impossible d'extraire ou de découper le son. "
                             "Installer ffmpeg, ou fournir un fichier son de moins de 24 Mo.")
    return chemin


def preparer(chemin: Path, dossier: Path, limite=LIMITE) -> Path:
    """Rend un fichier son envoyable : l'original s'il convient, sinon le son extrait par ffmpeg."""
    ext = chemin.suffix.lower().lstrip(".")
    if ext in FORMATS_DIRECTS and chemin.stat().st_size <= limite:
        return chemin
    sortie = dossier / "son.mp3"
    r = subprocess.run([_outil("ffmpeg"), "-v", "error", "-y", "-i", str(chemin), "-vn", "-ac", "1", "-ar", "16000",
                        "-b:a", "32k", str(sortie)], capture_output=True, text=True)
    if r.returncode != 0 or not sortie.is_file() or sortie.stat().st_size == 0:
        raise EntreeInvalide(f"extraction du son impossible (fichier sans piste son ?) : {r.stderr.strip()[:200]}")
    return sortie


def duree(chemin: Path) -> float:
    r = subprocess.run([_outil("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of",
                        "default=noprint_wrappers=1:nokey=1", str(chemin)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        raise EntreeInvalide(f"durée du son illisible : {r.stderr.strip()[:200]}")


def plan_morceaux(duree_s: float, octets: int, limite=LIMITE, recouvrement=RECOUVREMENT):
    """Débuts et longueurs des morceaux : chacun sous la limite (marge de 10 %), voisins recouverts."""
    if octets <= limite:
        return [(0.0, duree_s)]
    pas = max(30.0, duree_s * limite / octets * 0.9 - recouvrement)
    morceaux, debut = [], 0.0
    while debut < duree_s:
        morceaux.append((debut, min(pas + recouvrement, duree_s - debut)))
        debut += pas
    return morceaux


def decouper(son: Path, dossier: Path, limite=LIMITE):
    """Rend [(début_s, fichier)] ; un seul élément si le son tient sous la limite."""
    octets = son.stat().st_size
    if octets <= limite:
        return [(0.0, son)]
    res = []
    for i, (debut, longueur) in enumerate(plan_morceaux(duree(son), octets, limite)):
        p = dossier / f"morceau{i:03d}.mp3"
        r = subprocess.run([_outil("ffmpeg"), "-v", "error", "-y", "-ss", f"{debut:.2f}", "-t", f"{longueur:.2f}",
                            "-i", str(son), "-c", "copy", str(p)], capture_output=True, text=True)
        if r.returncode != 0 or not p.is_file():
            raise EntreeInvalide(f"découpe du son impossible : {r.stderr.strip()[:200]}")
        res.append((debut, p))
    return res


def recoller(parts, recouvrement=RECOUVREMENT):
    """parts : [(début_du_morceau_s, [(début, fin, texte)] relatifs au morceau)].
    Rend les segments en temps absolu ; dans la zone commune, la frontière est au milieu du recouvrement."""
    res = []
    for i, (debut, segs) in enumerate(parts):
        bas = debut + recouvrement / 2 if i else float("-inf")
        haut = parts[i + 1][0] + recouvrement / 2 if i + 1 < len(parts) else float("inf")
        for d, f, t in segs:
            a = debut + float(d or 0.0)
            if bas <= a < haut:
                res.append((a, None if f is None else debut + float(f), t))
    return res
