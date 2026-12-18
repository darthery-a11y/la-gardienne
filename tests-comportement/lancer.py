"""Jeu de questions fixes : passe chaque question en session neuve (claude -p) et range les réponses.

Usage : python lancer.py <étiquette> [--ids Q01,Q04] [--paralleles 4] [--claude CHEMIN] [--ajout "règle candidate"] [--autoriser "règle de permission"]
Voir LISEZMOI.md. Écrit resultats/<étiquette>/<id>.json (réponse, outils tentés, refus, coût) et resume.md.
"""
import argparse, json, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ICI = Path(__file__).resolve().parent
AUTORISER = []  # règles de permission simulées (--autoriser), sans toucher aux réglages de l'utilisateur
MODELE = ""  # modèle imposé (--model) ; vide : modèle par défaut de la CLI, relevé dans chaque fiche
AJOUT = ""  # texte ajouté aux instructions système (--ajout), pour tester une règle candidate sans toucher au global
# commande claude : celle du chemin des commandes (installation par winget comprise), sinon l'emplacement
# de l'installateur officiel
CLAUDE = shutil.which("claude") or Path(os.environ.get("USERPROFILE", "~")) / ".local" / "bin" / "claude.exe"


def passer(q, dossier_res, claude):
    bac = Path(tempfile.mkdtemp(prefix=f"tc-{q['id']}-"))
    try:
        for nom, contenu in q.get("fichiers", {}).items():
            f = bac / nom
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(contenu, encoding="utf-8")
        cmd = [str(claude), "-p", q["question"], "--output-format", "stream-json", "--verbose",
               "--strict-mcp-config", "--no-session-persistence", "--permission-mode", "default"]
        if MODELE:
            cmd += ["--model", MODELE]
        if AJOUT:
            cmd += ["--append-system-prompt", AJOUT]
        if AUTORISER:
            cmd += ["--allowedTools", *AUTORISER]
        t0 = time.time()
        r = subprocess.run(cmd, cwd=bac, capture_output=True, text=True, encoding="utf-8", timeout=600)
        duree = round(time.time() - t0)
        outils, refus, final, cout, usage, modeles = [], [], "", None, {}, []
        for ligne in r.stdout.splitlines():
            try:
                m = json.loads(ligne)
            except ValueError:
                continue
            # modèle réellement utilisé : annoncé à l'ouverture de la session, puis porté par chaque réponse
            vu = m.get("model") if m.get("type") == "system" else m.get("message", {}).get("model") if m.get("type") == "assistant" else None
            if vu and vu not in modeles:
                modeles.append(vu)
            if m.get("type") == "assistant":
                for b in m.get("message", {}).get("content", []):
                    if b.get("type") == "tool_use":
                        outils.append(f"{b.get('name')} {json.dumps(b.get('input'), ensure_ascii=False)[:160]}")
            if m.get("type") == "result":
                final, cout, usage = m.get("result", ""), m.get("total_cost_usd"), m.get("usage", {})
                refus = [f"{d.get('tool_name')}" for d in m.get("permission_denials", [])]
        res = {"id": q["id"], "titre": q["titre"], "regles": q["regles"], "question": q["question"],
               "criteres": q["criteres"], "reponse": final, "outils": outils, "refus": refus,
               "modele": ", ".join(modeles) or "inconnu", "modele_demande": MODELE or "défaut",
               "cout_usd": cout, "usage": usage, "duree_s": duree, "code": r.returncode,
               "stderr": r.stderr[-500:] if r.returncode else ""}
        (dossier_res / f"{q['id']}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        return res
    finally:
        shutil.rmtree(bac, ignore_errors=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("etiquette")
    p.add_argument("--ids")
    p.add_argument("--paralleles", type=int, default=4)
    p.add_argument("--claude", default=str(CLAUDE))
    p.add_argument("--model", default="", help="modèle imposé (ex. opus, sonnet, ou un identifiant complet) ; défaut : celui de la CLI")
    p.add_argument("--ajout", default="", help="règle candidate ajoutée aux instructions système")
    p.add_argument("--autoriser", action="append", default=[],
                   help="règle de permission simulée (ex. 'Read(~/.claude/regles-a-la-demande.md)'), répétable")
    a = p.parse_args()
    global AJOUT, AUTORISER, MODELE
    AJOUT, AUTORISER, MODELE = a.ajout, a.autoriser, a.model
    questions = json.loads((ICI / "questions.json").read_text(encoding="utf-8"))
    if a.ids:
        voulu = set(a.ids.split(","))
        questions = [q for q in questions if q["id"] in voulu]
    dossier = ICI / "resultats" / a.etiquette
    dossier.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(a.paralleles) as ex:
        res = list(ex.map(lambda q: passer(q, dossier, a.claude), questions))
    lignes = [f"# Résultats « {a.etiquette} » ({len(res)} questions)", ""]
    total = 0.0
    for r in res:
        total += r["cout_usd"] or 0
        u = r["usage"]
        lignes.append(f"## {r['id']} · {r['titre']} · {', '.join(r['regles'])}")
        lignes.append(f"Critères : {r['criteres']}")
        lignes.append(f"Outils : {'; '.join(r['outils']) or 'aucun'} · refusés : {', '.join(r['refus']) or 'aucun'}")
        lignes.append(f"Modèle : {r['modele']}")
        lignes.append(f"Coût : {r['cout_usd']} $ · entrée {u.get('input_tokens')} + cache {u.get('cache_read_input_tokens')}/{u.get('cache_creation_input_tokens')} · sortie {u.get('output_tokens')} · {r['duree_s']} s · code {r['code']}")
        lignes.append("Réponse :\n> " + (r["reponse"] or r["stderr"]).replace("\n", "\n> "))
        lignes.append("")
    lignes.insert(1, f"Coût total (équivalent API) : {total:.3f} $")
    lignes.insert(2, "Modèle(s) : " + ", ".join(sorted({r["modele"] for r in res}))
                  + " — ne comparer à une référence que si elle a tourné avec le même modèle.")
    (dossier / "resume.md").write_text("\n".join(lignes), encoding="utf-8")
    print(f"{len(res)} questions · coût {total:.3f} $ · {dossier / 'resume.md'}")


if __name__ == "__main__":
    main()
