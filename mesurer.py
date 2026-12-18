"""Mesure exacte de la consommation de la session qui le lance (outil commun, tenu par la gardienne).

Usage :
  python mesurer.py                 mesure la portion en cours de la session qui lance la commande
  python mesurer.py --json          même mesure, en JSON (utilisée par estimer.py)
  python mesurer.py --session <uuid>     une session précise (ex. session déléguée, uuid donné par sa note de fin)
  python mesurer.py --fichier <chemin.jsonl>    un fichier d'historique précis, seulement sous ~/.claude/projects
  python mesurer.py --depuis 2001-12-18T10:00:00    seulement les réponses à partir de cet horodatage (UTC)

Quelle session : celle dont l'identifiant est dans la variable CLAUDE_CODE_SESSION_ID, que l'application donne à
chaque session (jamais « le fichier le plus récent » : plusieurs sessions écrivent en même temps). Son historique est
cherché dans tous les dossiers de ~/.claude/projects (la session peut avoir changé de dossier). Un /clear ouvre un
nouveau fichier : la mesure porte donc sur la portion depuis le départ ou le dernier /clear.

Ce qui est compté (session principale, hors réponses des sous-agents et réponses fabriquées par l'application) :
  réponses  = messages du modèle, chacun une fois (un message écrit sur plusieurs lignes = une réponse) ;
  appels    = demandes d'outil (chacune une fois) ;
  contexte d'une réponse = entrée + cache lu + cache écrit ; début, fin, somme exacte ;
  sous-agents : somme exacte de leurs historiques (dossier <uuid>/subagents), ajoutée au total.
  total = somme exacte + sous-agents : c'est le « réel » d'estimer.py.

Confidentialité : ne lit que des champs numériques, des types et des identifiants ; n'affiche, n'écrit ni ne
renvoie jamais le texte d'un message (seule exception à la règle de ne pas lire les historiques de
sessions).
Sécurité : ne lit rien hors de ~/.claude/projects ; n'écrit aucun fichier, n'ouvre aucune connexion, ne lance aucun
programme. Contrôlé par verifier_mesurer.py (chaque jour par tâche planifiée, et par estimer.py avant chaque mesure) :
toute modification non enregistrée par la gardienne fait refuser la mesure.
Où : le dossier personnel est celui du système (USERPROFILE sous Windows, HOME ailleurs) ; les tests en donnent
un factice, avec des historiques fabriqués. Le vérifier soi-même : python verifier_mesurer.py (contrôle complet,
code 0 = bon), ou lire ce script, court et sans dépendance.
Codes de sortie : 0 bon ; 2 erreur (session inconnue, fichier absent ou introuvable, lecture hors du dossier).
Tests : python test_mesurer.py (historiques fabriqués, jamais un vrai)
"""
import argparse
import json
import os
import sys
from pathlib import Path

RACINE = Path.home() / ".claude" / "projects"
VARIABLE = "CLAUDE_CODE_SESSION_ID"


class ErreurMesure(Exception):
    pass


def trouver(uuid=None, racine=RACINE):
    """Chemin de l'historique de la session `uuid` (sinon celle de CLAUDE_CODE_SESSION_ID)."""
    uuid = uuid or os.environ.get(VARIABLE)
    if not uuid:
        raise ErreurMesure(f"identifiant de session inconnu : variable {VARIABLE} absente et --session non donné")
    if any(c in uuid for c in "/\\*?[]") or uuid in (".", ".."):
        raise ErreurMesure(f"identifiant de session invalide : {uuid!r}")
    trouves = sorted(Path(racine).glob(f"*/{uuid}.jsonl"))
    if len(trouves) != 1:
        raise ErreurMesure(f"{len(trouves)} historique(s) pour la session {uuid} dans {racine} (attendu : 1)")
    return trouves[0]


def _compter(chemin, depuis=None, garder_sidechain=False):
    """Renvoie (réponses, appels, liste des contextes dans l'ordre)."""
    vus, appels_vus, contextes = set(), set(), []
    appels_sans_id = 0
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            try:
                d = json.loads(ligne)
            except ValueError:
                continue
            if not isinstance(d, dict) or d.get("type") != "assistant":
                continue
            if d.get("isSidechain") and not garder_sidechain:
                continue
            if depuis and str(d.get("timestamp", "")) < depuis:
                continue
            m = d.get("message")
            if not isinstance(m, dict) or m.get("model") == "<synthetic>":
                continue
            for b in m.get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    if b.get("id"):
                        appels_vus.add(b["id"])
                    else:
                        appels_sans_id += 1
            mid = m.get("id")
            if mid and mid not in vus:
                vus.add(mid)
                u = m.get("usage") or {}
                contextes.append(sum(int(u.get(c) or 0) for c in
                                     ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")))
    return len(vus), len(appels_vus) + appels_sans_id, contextes


def mesurer(chemin, depuis=None, racine=None):
    """Mesure d'un historique et de ses sous-agents ; dict de nombres seulement.
    Refuse tout fichier hors de `racine` (défaut : ~/.claude/projects, relu à chaque appel)."""
    racine = Path(racine) if racine else Path.home() / ".claude" / "projects"
    chemin = Path(chemin)
    try:
        chemin.resolve().relative_to(racine.resolve())
    except ValueError:
        raise ErreurMesure(f"lecture refusée hors de {racine} : {chemin}")
    if not chemin.is_file():
        raise ErreurMesure(f"historique absent : {chemin}")
    reponses, appels, ctx = _compter(chemin, depuis)
    sous = 0
    dossier = chemin.with_suffix("") / "subagents"
    if dossier.is_dir():
        for f in sorted(dossier.glob("*.jsonl")):
            sous += sum(_compter(f, depuis, garder_sidechain=True)[2])
    somme = sum(ctx)
    return {"reponses": reponses, "appels": appels,
            "contexte_debut": ctx[0] if ctx else 0, "contexte_fin": ctx[-1] if ctx else 0,
            "somme_exacte": somme, "sous_agents": sous, "total": somme + sous}


def mesurer_session(uuid=None, fichier=None, depuis=None, racine=None):
    racine = racine or Path.home() / ".claude" / "projects"
    return mesurer(fichier if fichier else trouver(uuid, racine), depuis, racine)


def milliers(x):
    return f"{round(x):,}".replace(",", " ")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Mesure exacte de la consommation de la session courante.")
    p.add_argument("--session")
    p.add_argument("--fichier")
    p.add_argument("--depuis")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    try:
        m = mesurer_session(a.session, a.fichier, a.depuis)
    except ErreurMesure as e:
        print(f"Erreur : {e}")
        return 2
    if a.json:
        print(json.dumps(m))
    else:
        print(f"Réponses {milliers(m['reponses'])} · appels {milliers(m['appels'])} · contexte début "
              f"{milliers(m['contexte_debut'])} · fin {milliers(m['contexte_fin'])} · somme exacte "
              f"{milliers(m['somme_exacte'])} · sous-agents {milliers(m['sous_agents'])} · total {milliers(m['total'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
