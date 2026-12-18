"""Cas construits pour ajout_contexte.py. Usage : python test_ajout_contexte.py
Les essais de lancement se font dans un dossier personnel factice (dossier temporaire, supprimé à la fin)."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import ajout_contexte as ac  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
reussis, total = 0, 0
SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def verifie(nom, condition, detail=""):
    global reussis, total
    total += 1
    reussis += bool(condition)
    print(("OK    " if condition else "ÉCHEC ") + nom + ("" if condition else f"  {detail}"))


REGLES = "# Titre\n\n## Installation\n- Règle A. [G-66]\n\n## Automatisation\n- Règle B.\n## Navigateur\n- Règle C. [G-29]\n"

# découpage du fichier de règles
verifie("partie Installation extraite", ac.extraire(REGLES, "Installation") == "- Règle A. [G-66]")
verifie("partie Navigateur extraite", ac.extraire(REGLES, "Navigateur") == "- Règle C. [G-29]")
verifie("partie absente → texte vide", ac.extraire(REGLES, "Inconnue") == "")
verifie("titre suivi d'une précision : partie extraite",
        ac.extraire("## Installation (exemple facultatif)\n- Règle D.\n## Autre\n- E.\n", "Installation")
        == "- Règle D.")
verifie("autre titre qui commence pareil : pas pris",
        ac.extraire("## Installations diverses\n- F.\n", "Installation") == "")
# fichier de règles livré (dépôt) : chaque partie visée par un mot clé existe et n'est pas vide
LIVRE = ICI / "comportement-general" / "regles-a-la-demande.md"
if LIVRE.is_file():
    texte_livre = LIVRE.read_text(encoding="utf-8")
    for partie in ac.MOTS:
        verifie(f"fichier livré : partie {partie} trouvée", ac.extraire(texte_livre, partie) != "")
# doivent déclencher
for message, attendu in (("Je veux installer WhisperX. Quelle version prendre ?", ["Installation"]),
                         ("Je suis sur le tableau de bord Cloudflare, guide-moi.", ["Navigateur"]),
                         ("Va sur le site de ma banque", ["Navigateur"]),
                         ("Où est ce RÉGLAGE dans Windows ?", ["Navigateur"]),
                         ("pip install puis ouvre Chrome", ["Installation", "Navigateur"])):
    verifie(f"déclenche : {message}", ac.parties_visees(message) == attendu, ac.parties_visees(message))
# ne doivent pas déclencher (fausses alertes)
for message in ("Écris une fonction Python qui trie une liste de dates.",
                "Résume le fichier horaires.txt du site de la mairie en trois lignes.",
                "Le menu de la cantine est dans menu.txt", "Bonjour"):
    verifie(f"ne déclenche pas : {message}", ac.parties_visees(message) == [], ac.parties_visees(message))
s = ac.construire("pip install torch", REGLES)
verifie("construire : seulement la partie visée", "Règle A" in s and "Règle C" not in s and "Règle B" not in s, s)
verifie("construire : rien sans mot clé", ac.construire("Bonjour", REGLES) == "")
message = "installe MOT-DU-MESSAGE-7c3 sur le site, clé SECRET-essai-91f"
s = ac.construire(message, REGLES)
verifie("construire : le texte du message n'est jamais recopié",
        s and message not in s and "MOT-DU-MESSAGE-7c3" not in s and "SECRET-essai-91f" not in s, s)


# lancement réel, comme Claude Code le fait : message en JSON sur l'entrée, dossier personnel factice
def lance(entree, regles=REGLES):
    with tempfile.TemporaryDirectory() as tmp:
        if regles is not None:
            (Path(tmp) / ".claude").mkdir()
            (Path(tmp) / ".claude" / "regles-a-la-demande.md").write_text(regles, encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        env.update({"HOME": tmp, "USERPROFILE": tmp})
        r = subprocess.run([sys.executable, "-I", "-B", str(ICI / "ajout_contexte.py")], input=entree,
                           capture_output=True, env=env, cwd=tmp, timeout=30, creationflags=SANS_FENETRE)
        avant = sorted(str(p.relative_to(tmp)) for p in Path(tmp).rglob("*"))
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace"), avant


def evenement(prompt):
    return json.dumps({"session_id": "x", "hook_event_name": "UserPromptSubmit", "prompt": prompt}).encode("utf-8")


secret = "SECRET-essai-91f"
c, out, err, fichiers = lance(evenement(f"Je dois installer CUDA, mon mot de passe est {secret}"))
verifie("lancement avec mot clé : code 0 et partie ajoutée", c == 0 and "Règle A. [G-66]" in out and "Règle C" not in out,
        (c, out, err))
verifie("lancement : la sortie ne contient jamais le texte du message",
        secret not in out + err and "mot de passe" not in out + err and "CUDA" not in out + err, out + err)
verifie("lancement : aucun fichier créé", fichiers == [".claude", os.path.join(".claude", "regles-a-la-demande.md")],
        fichiers)
c, out, err, _ = lance(evenement("Écris une fonction qui trie une liste."))
verifie("lancement sans mot clé : code 0, rien affiché", c == 0 and out == "" and err == "", (c, out, err))
c, out, err, _ = lance(evenement("ouvre le navigateur, accents éàù ✓"))
verifie("lancement : accents et caractères spéciaux", c == 0 and "Règle C. [G-29]" in out, (c, out, err))
for nom, entree in (("entrée illisible", f"pas du json {secret}".encode("utf-8")), ("entrée vide", b""),
                    ("prompt absent", b'{"autre": 1}'), ("prompt non texte", b'{"prompt": 5}'),
                    ("JSON non objet", b'["installer"]')):
    c, out, err, _ = lance(entree)
    verifie(f"{nom} : code 0, rien affiché, rien recopié", c == 0 and out == "" and secret not in err, (c, out, err))
c, out, err, _ = lance(evenement(f"installer {secret}"), regles=None)
verifie("fichier de règles absent : code 0, rien affiché, rien recopié",
        c == 0 and out == "" and secret not in err, (c, out, err))

print(f"\n{reussis}/{total} tests réussis")
sys.exit(0 if reussis == total else 1)
