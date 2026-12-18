"""Lecture des entrées : seul le texte extrait est utilisé, jamais le fichier d'origine."""
import sys
from pathlib import Path

from . import EntreeInvalide

TEXTE_SIMPLE = {".txt", ".md", ".csv", ".tsv", ".json", ".toml", ".yaml", ".yml", ".py", ".log", ".html", ".xml"}


def lire_texte(entree: str | None, texte: str | None = None) -> str:
    if texte:
        return texte
    if not entree:
        raise EntreeInvalide("aucune entrée : donner --entree <fichier>, --entree - (lecture au clavier) ou --texte")
    if entree == "-":
        sys.stdin.reconfigure(encoding="utf-8")
        return sys.stdin.read()
    p = Path(entree)
    if not p.is_file():
        raise EntreeInvalide(f"fichier introuvable : {entree}")
    if p.suffix.lower() in TEXTE_SIMPLE:
        for enc in ("utf-8-sig", "cp1252"):
            try:
                return p.read_text(encoding=enc)
            except UnicodeDecodeError:
                continue
        raise EntreeInvalide("fichier texte illisible (encodage)")
    # PDF, Word, etc. : extraction du texte seul (les données cachées du document ne partent pas)
    from markitdown import MarkItDown
    try:
        return MarkItDown().convert(str(p)).text_content
    except Exception as e:
        raise EntreeInvalide(f"extraction du texte impossible : {type(e).__name__}")


CONVERTIBLES = {".docx", ".pdf", ".xlsx", ".xls", ".pptx", ".html", ".htm", ".csv", ".json", ".xml", ".epub", ".msg"}


def convertir(entree: str) -> str:
    """Tâche `convertir` : document en texte (Markdown), en local avec MarkItDown. Rien ne sort du PC."""
    p = Path(entree)
    if not p.is_file():
        raise EntreeInvalide(f"fichier introuvable : {entree}")
    if p.suffix.lower() not in CONVERTIBLES:
        raise EntreeInvalide(f"format non pris en charge : {p.suffix or 'sans extension'} "
                             f"(admis : {', '.join(sorted(CONVERTIBLES))})")
    from markitdown import MarkItDown
    try:
        texte = MarkItDown().convert(str(p)).text_content
    except Exception as e:
        raise EntreeInvalide(f"conversion impossible : {type(e).__name__}")
    if not (texte or "").strip():
        raise EntreeInvalide("conversion vide (document scanné sans texte, ou document vide)")
    return texte
