"""Tests de inventaire.py sur des environnements construits dans un dossier temporaire (aucun réseau,
aucune lecture du vrai dossier personnel).

Usage : python test_inventaire.py      → « OK », ou la liste des échecs (code de sortie 1).
Cas : environnement neuf ; existant propre ; existant désordonné (session dans un dossier temporaire,
dossier disparu, projet hors racine, section sans session, plusieurs sessions actives, doublons entre
sections, règle commune à toutes, conflit et doublon avec la gardienne, sous-projet, imports, mémoire
en dossier temporaire, mémoire sans projet, faux secrets à masquer) ; lecture limitée des historiques ;
rapprochement et seuil ; lignes courtes de même forme (mots de contrôle) et skills de l'application ; écriture (essai, confirmation, sauvegarde, refus).
"""
import datetime
import io
import json
import os
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
os.environ.pop("LA_GARDIENNE_CONFIG", None)
import inventaire as inv  # noqa: E402

ECHECS = []
FAUSSE_CLE = "sk-ant-api03-AbCdEf1234567890XYZabcdefGHIJ"
FAUX_JETON = "Zx9Qw8Er7Ty6Ui5Op4As3Df2Gh1Jk0LmNbVcXz"


def verifier(cond, message):
    if not cond:
        ECHECS.append(message)


def ecrire(chemin, texte):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8", newline="\n") as f:
        f.write(texte)


def session(home, cwd, sid, jours=1, premiere_sans_cwd=True):
    """Historique de session : une ligne de résumé sans dossier, puis la ligne avec cwd."""
    d = os.path.join(home, ".claude", "projects", inv.encoder(cwd))
    lignes = []
    if premiere_sans_cwd:
        lignes.append(json.dumps({"type": "summary", "summary": "résumé"}))
    lignes.append(json.dumps({"type": "user", "cwd": cwd, "sessionId": sid, "timestamp": "2026-11-02T09:00:00.000Z",
                              "message": {"content": "bonjour"}}))
    for i in range(30):
        lignes.append(json.dumps({"type": "user", "cwd": "AUTRE-DOSSIER", "sessionId": "autre"}))
    f = os.path.join(d, sid + ".jsonl")
    ecrire(f, "\n".join(lignes) + "\n")
    t = (datetime.datetime.now() - datetime.timedelta(days=jours)).timestamp()
    os.utime(f, (t, t))
    return d


def lancer(home, racines, gardienne=None, seuil=0.6):
    return inv.Inventaire(home, racines, gardienne, None, seuil, 30).lancer()


def par_texte(i, morceau):
    return [r for r in i.regles if morceau in r["texte"]]


def projet(i, chemin):
    return i.projets.get(inv.norm(chemin))


# ---------------------------------------------------------------- cas 1 : neuf

def test_neuf(base):
    home = os.path.join(base, "neuf")
    os.makedirs(home)
    racine = os.path.join(home, "Claude Code")
    i = lancer(home, [racine])
    verifier(len(i.regles) == 0, "neuf : aucune règle attendue")
    verifier(not [p for p in i.projets.values() if p.sorte != "racine"], "neuf : aucun projet attendu")
    md = i.markdown()
    verifier("Dossier de projets introuvable" in md, "neuf : racine absente signalée")
    verifier("Rien de particulier" in md, "neuf : aucun point à regarder")
    pr = [l for l in i.point_de_retour().splitlines() if not l.startswith("#")]
    verifier(pr == [], "neuf : point de retour vide")


# ---------------------------------------------------------------- cas 2 : existant propre

def test_propre(base):
    home = os.path.join(base, "propre")
    racine = os.path.join(home, "Claude Code")
    a, b = os.path.join(racine, "Alpha"), os.path.join(racine, "Beta")
    ecrire(os.path.join(home, ".claude", "CLAUDE.md"), "# Global\n- Réponses courtes et factuelles, sans introduction.\n")
    ecrire(os.path.join(a, "CLAUDE.md"), "# Alpha\n## Rôle\n- Publier les comptes rendus mensuels de l'association.\n")
    ecrire(os.path.join(a, "CLAUDE.local.md"), "- Relire le tableau `budget.xlsx` avant chaque envoi au trésorier.\n")
    ecrire(os.path.join(b, "CLAUDE.md"), "# Beta\n- Classer les photos par année dans `archives/`.\n")
    session(home, a, "aaaa1111-0000-0000-0000-000000000001")
    session(home, b, "bbbb2222-0000-0000-0000-000000000002")
    mem = os.path.join(home, ".claude", "projects", inv.encoder(a), "memory")
    ecrire(os.path.join(mem, "MEMORY.md"), "- [Envoi](envoi.md) — quand envoyer\n")
    ecrire(os.path.join(mem, "envoi.md"), "---\nname: envoi\ntype: feedback\n---\nEnvoyer le compte rendu le premier lundi du mois.\n")
    i = lancer(home, [racine])
    pa, pb = projet(i, a), projet(i, b)
    verifier(pa is not None and pb is not None, "propre : deux projets attendus")
    if pa and pb:
        verifier(pa.etats == ["existe"], f"propre : Alpha sans anomalie, obtenu {pa.etats}")
        verifier(pb.etats == ["existe"], f"propre : Beta sans anomalie, obtenu {pb.etats}")
        verifier(len(pa.sessions) == 1 and pa.sessions[0]["sessionId"].startswith("aaaa1111"), "propre : session d'Alpha lue")
        verifier(pa.memoire == mem and "envoi.md" in pa.memoire_fichiers, "propre : mémoire d'Alpha trouvée")
    verifier(len(par_texte(i, "premier lundi")) == 1, "propre : règle de la mémoire reprise (sans l'en-tête)")
    verifier(not par_texte(i, "name: envoi"), "propre : en-tête de mémoire ignoré")
    verifier(not par_texte(i, "[Envoi]"), "propre : index MEMORY.md ignoré")
    verifier(not par_texte(i, "Rôle"), "propre : titres ignorés")
    g = par_texte(i, "Réponses courtes")
    verifier(g and g[0]["niveau"] == "global?", "propre : règle du global existant → global?")
    md = i.markdown()
    verifier("Rien de particulier" in md, "propre : aucun point à regarder")
    pr = [l for l in i.point_de_retour().splitlines() if not l.startswith("#")]
    attendus = {os.path.join(home, ".claude", "CLAUDE.md"), os.path.join(a, "CLAUDE.md"), os.path.join(a, "CLAUDE.local.md"),
                os.path.join(b, "CLAUDE.md"), mem}
    verifier({inv.norm(x) for x in attendus} <= {inv.norm(x) for x in pr}, "propre : point de retour incomplet")
    verifier(all(os.path.exists(x) for x in pr), "propre : point de retour avec chemin inexistant")


# ---------------------------------------------------------------- cas 2 bis : anciennes règles déplacées, doublons courts

def test_anciennes_et_courtes(base):
    """Ancien global et ancien commun gardés actifs dans les dossiers de règles (installation en environnement déjà
    utilisé) : lus à leur nouvel emplacement. Règles courtes identiques : groupées en doublons."""
    home = os.path.join(base, "anciennes")
    racine = os.path.join(home, "Claude Code")
    a, b = os.path.join(racine, "Alpha"), os.path.join(racine, "Beta")
    ecrire(os.path.join(home, ".claude", "rules", "anciennes-regles-globales.md"),
           "# Anciennes règles globales : temporaire\n\n- Ne rien supprimer sans mon accord.\n")
    ecrire(os.path.join(racine, ".claude", "rules", "anciennes-regles-communes.md"),
           "# Anciennes règles communes : temporaire\n\n- Tutoyer dans les comptes rendus du club.\n")
    ecrire(os.path.join(a, "CLAUDE.md"), "# Alpha\n- Ne rien supprimer sans mon accord.\n- Secrets jamais ici.\n")
    ecrire(os.path.join(b, "CLAUDE.md"), "# Beta\n- ne rien  supprimer sans mon accord.\n- Secrets jamais ici.\n")
    i = lancer(home, [racine])
    g = par_texte(i, "Ne rien supprimer") + par_texte(i, "ne rien  supprimer")
    c = par_texte(i, "Tutoyer")
    s = par_texte(i, "Secrets jamais")
    verifier(c and c[0]["fichier"].endswith("anciennes-regles-communes.md") and c[0]["niveau"] == "commun?",
             f"anciennes : ancien commun lu dans <racine>/.claude/rules {[(r['fichier'], r['niveau']) for r in c]}")
    verifier(len(g) == 3 and len({r["groupe"] for r in g}) == 1 and g[0]["groupe"] != ""
             and any(r["fichier"].endswith("anciennes-regles-globales.md") for r in g),
             f"courtes : texte identique (casse, espaces) groupé, ancien global compris {[(r['fichier'], r['groupe']) for r in g]}")
    verifier(len(s) == 2 and s[0]["groupe"] == s[1]["groupe"] != "" and s[0]["groupe"] != g[0]["groupe"],
             f"courtes : deux mots identiques groupés à part {[r['groupe'] for r in s]}")


# ---------------------------------------------------------------- cas 2 ter : lignes courtes de même forme (essai B)

def test_meme_forme(base):
    """Essai réel : « Mot de contrôle … : ANANAS » et « … : BANANE » (et CERISE / DATTE dans deux projets) classés à
    tort comme doublons. Lignes courtes de même forme dont seuls les mots porteurs de sens changent : pas de doublon.
    « Réponds en français. » dans deux projets (accents justes, ou abîmés à l'identique) : doublon. Skills rangés par
    l'application (skills/synced) : ni listés, ni dans le point de retour."""
    home = os.path.join(base, "forme")
    racine = os.path.join(home, "Claude Code")
    p1, p2 = os.path.join(racine, "projet-1"), os.path.join(home, "Documents", "projet-2")
    p3, p4 = os.path.join(racine, "projet-3"), os.path.join(racine, "projet-4")
    ecrire(os.path.join(home, ".claude", "rules", "anciennes-regles-globales.md"),
           "# Anciennes règles globales : temporaire\n\n- Mot de contrôle de l'ancien global : ANANAS.\n")
    ecrire(os.path.join(racine, ".claude", "rules", "anciennes-regles-communes.md"),
           "# Anciennes règles communes : temporaire\n\n- Mot de contrôle de l'ancien commun : BANANE.\n")
    ecrire(os.path.join(p1, "CLAUDE.md"), "# Projet 1\n- Mot de contrôle du projet 1 : CERISE.\n- Réponds en français.\n")
    ecrire(os.path.join(p2, "CLAUDE.md"), "# Projet 2\n- Mot de contrôle du projet 2 : DATTE.\n- Réponds en français.\n")
    ecrire(os.path.join(p3, "CLAUDE.md"), "# Projet 3\n- RÃ©ponds en franÃ§ais.\n- Mot de contrÃ´le du projet 3 : FIGUE.\n")
    ecrire(os.path.join(p4, "CLAUDE.md"), "# Projet 4\n- RÃ©ponds en franÃ§ais.\n- Mot de contrÃ´le du projet 4 : GOYAVE.\n")
    session(home, p2, "p2-0000")
    ecrire(os.path.join(home, ".claude", "skills", "mon-skill", "SKILL.md"), "---\nname: mon-skill\n---\nFaire.\n")
    synced = os.path.join(home, ".claude", "skills", "synced", "compte_1")
    for n in ("docx", "pdf", "xlsx"):
        ecrire(os.path.join(synced, n, "SKILL.md"), "---\nname: " + n + "\n---\nSkill de l'application.\n")
    i = lancer(home, [racine])
    groupe = lambda m: [r["groupe"] for r in par_texte(i, m)]
    for m in ("ANANAS", "BANANE", "CERISE", "DATTE", "FIGUE", "GOYAVE"):
        verifier(groupe(m) == [""], f"même forme : « … : {m} » classé doublon {groupe(m)}")
    fr = groupe("Réponds en français")
    verifier(len(fr) == 2 and fr[0] == fr[1] != "", f"même forme : « Réponds en français » dans deux projets → doublon {fr}")
    ab = groupe("RÃ©ponds en franÃ§ais")
    verifier(len(ab) == 2 and ab[0] == ab[1] != "" and ab[0] not in fr,
             f"même forme : accents abîmés à l'identique → doublon {ab}")
    pr = i.point_de_retour()
    verifier("mon-skill" in pr and "synced" not in pr, "skills : skill personnel gardé, skills de l'application exclus")
    md = i.markdown()
    verifier("mon-skill" in md and "synced" not in md, "skills : inventaire.md sans les skills de l'application")
    a = inv.mots("Mot de contrôle du projet 1 : CERISE.")
    verifier(inv.meme_regle(a, a, 0.6), "même forme : une règle est la même qu'elle-même")


# ---------------------------------------------------------------- cas 3 : existant désordonné

def construire_desordre(base):
    home = os.path.join(base, "desordre")
    racine = os.path.join(home, "Claude Code")
    gardienne = os.path.join(racine, "La gardienne")
    a, b, c = (os.path.join(racine, n) for n in ("Alpha", "Beta", "Gamma"))
    bot = os.path.join(a, "robot")
    hors = os.path.join(home, "Documents", "Ancien projet")
    temp = os.path.join(home, "AppData", "Local", "Temp", "scratch-2026-01-01-abc123")
    disparu = os.path.join(racine, "Disparu")
    # gardienne : ses sources, et sa copie installée dans le global ; sous-dossiers à règles (modèles, sauvegardes)
    ecrire(os.path.join(gardienne, "modele", "accueil", "modeles", "atelier", "CLAUDE.md"), "# modèle\n- r.\n")
    ecrire(os.path.join(gardienne, "sauvegardes", "avant-accueil", "home", "CLAUDE.md"), "# copie\n- r.\n")
    ecrire(os.path.join(gardienne, "modele", "comportement-general", "CLAUDE-global.md"),
           "# Global\n- Ne rien supprimer sans mon accord ni sans avoir vérifié que ce n'est pas la seule source. [G-27]\n"
           "- Secrets (clé, mot de passe) : jamais dans la discussion ni dans le projet. [G-20]\n")
    ecrire(os.path.join(gardienne, "modele", "commun", "CLAUDE-commun.md"),
           "# Commun\n- Toujours soumis à l'utilisateur : permissions, hooks, réglages. [C-03]\n")
    ecrire(os.path.join(gardienne, "CLAUDE.md"), "# La gardienne\n- Tenir les règles de toutes les sections à jour.\n")
    ecrire(os.path.join(home, ".claude", "CLAUDE.md"),
           "# Global\n- Ne rien supprimer sans mon accord ni sans avoir vérifié que ce n'est pas la seule source. [G-27]\n"
           "@~/.claude/ancien-global.md\n")
    ecrire(os.path.join(home, ".claude", "ancien-global.md"),
           "- Toujours répondre en français, même si la question est posée en anglais.\n")
    ecrire(os.path.join(home, ".claude", "settings.json"), json.dumps({"permissions": {"allow": ["Read"]}, "env": {"JETON": "valeur-tres-secrete-123"}}))
    ecrire(os.path.join(home, ".claude", "skills", "resume", "SKILL.md"), "---\nname: resume\n---\nRésumer.\n")
    # ancien commun à la racine
    ecrire(os.path.join(racine, "CLAUDE.md"), "# Commun d'avant\n- Chaque section note ses décisions dans ETAT.md avec la date.\n")
    # règle présente dans les trois sections (commun?), règle dans deux (bloc?)
    commune = "- Toujours vérifier le résultat sur le fichier lui-même avant d'annoncer qu'un travail est terminé.\n"
    ecrire(os.path.join(a, "CLAUDE.md"),
           "# Alpha\n" + commune +
           "- Demander l'accord de l'utilisateur avant toute installation de logiciel ou de bibliothèque.\n"
           "- Supprimer les fichiers temporaires sans demander, ni vérifier qu'ils sont la seule source.\n"
           "- Ne jamais supprimer un fichier sans l'accord de l'utilisateur ni sans vérifier que ce n'est pas la seule source.\n"
           "- Publier le bilan des ventes de la boutique chaque vendredi.\n"
           "```\n- ligne de code qui ne compte pas\n@pas/un/import.md\n```\n"
           "Écrire à contact@example.org et prévenir @robot du changement.\n")
    ecrire(os.path.join(a, "CLAUDE.local.md"),
           "- clé API : " + FAUSSE_CLE + "\n- jeton = " + FAUX_JETON + "\n"
           "@regles\\ partagees.md\n" "@manquant.md\n")
    ecrire(os.path.join(a, "regles partagees.md"), "- Les factures se rangent par mois dans le dossier compta.\n")
    ecrire(os.path.join(a, ".env"), "SECRET=ne-doit-jamais-apparaitre\n")
    ecrire(os.path.join(a, ".claude", "settings.local.json"), json.dumps({
        "permissions": {"allow": ["Bash(git status)", "Bash(curl -H 'Authorization: Bearer abcdefghijklmnop123')"], "deny": ["Read(./.env)"]},
        "hooks": {"PostToolUse": [{"matcher": "Edit", "hooks": [{"type": "command", "command": "python verif.py"}]}]},
        "env": {"API_KEY": "valeur-env-cachee-456"}}))
    ecrire(os.path.join(a, ".claude", "commands", "bilan.md"), "Faire le bilan.\n")
    ecrire(os.path.join(bot, "CLAUDE.md"), "# Robot\n- Publier le bilan des ventes de la boutique chaque vendredi.\n")
    ecrire(os.path.join(b, "CLAUDE.md"),
           "# Beta\n" + commune +
           "- Avant d'installer un logiciel ou une bibliothèque, toujours demander l'accord écrit de l'utilisateur.\n")
    ecrire(os.path.join(c, "CLAUDE.md"), "# Gamma\n" + commune + "- Les vidéos se rangent par chaîne.\n")
    ecrire(os.path.join(hors, "CLAUDE.md"), "# Ancien\n- Traduire les sous-titres en espagnol.\n")
    os.makedirs(temp)
    # sessions
    session(home, a, "a1-recente", jours=1)
    session(home, a, "a2-recente", jours=3)
    session(home, b, "b1-ancienne", jours=200)
    session(home, b, "b2-recente", jours=2)
    session(home, hors, "h1", jours=5)
    session(home, gardienne, "g1", jours=1)
    dtemp = session(home, temp, "t1", jours=1, premiere_sans_cwd=False)
    ecrire(os.path.join(dtemp, "memory", "liste.md"), "Liste d'achats d'un ordinateur pour le montage vidéo.\n")
    ecrire(os.path.join(dtemp, "memory", "token.key"), "faux\n")
    session(home, disparu, "d1", jours=10)
    # Gamma : pas de session. Mémoire sans projet :
    ecrire(os.path.join(home, ".claude", "projects", "C--ancien-chemin-inconnu", "memory", "note.md"), "Note perdue.\n")
    return home, racine, gardienne, dict(a=a, b=b, c=c, bot=bot, hors=hors, temp=temp, disparu=disparu)


def test_desordre(base):
    home, racine, gardienne, d = construire_desordre(base)
    i = lancer(home, [racine], gardienne)
    E = lambda k: projet(i, d[k]).etats if projet(i, d[k]) else ["(projet non trouvé)"]
    verifier("dossier temporaire" in E("temp") and "mémoire en dossier temporaire" in E("temp"), f"désordre : temporaire {E('temp')}")
    verifier("hors racine" in E("temp"), "désordre : dossier temporaire aussi hors racine")
    verifier("session dont le dossier n'existe plus" in E("disparu"), f"désordre : disparu {E('disparu')}")
    verifier("hors racine" in E("hors") and "dossier temporaire" not in E("hors"), f"désordre : hors racine {E('hors')}")
    verifier("sans session" in E("c"), f"désordre : Gamma sans session {E('c')}")
    verifier("plusieurs sessions actives" in E("a"), f"désordre : Alpha deux sessions récentes {E('a')}")
    verifier("plusieurs sessions actives" not in E("b"), f"désordre : Beta une seule récente {E('b')}")
    verifier("import introuvable" in E("a"), "désordre : import introuvable signalé")
    pbot = projet(i, d["bot"])
    verifier(pbot and pbot.sorte == "sous-projet" and pbot.section is projet(i, d["a"]), "désordre : robot sous-projet d'Alpha")
    pg = projet(i, gardienne)
    verifier(pg and pg.exclu == "section de La gardienne", "désordre : section de la gardienne exclue")
    sous_g = [p.chemin for p in i.projets.values() if inv.sous(p.chemin, gardienne) and inv.norm(p.chemin) != inv.norm(gardienne)]
    verifier(not sous_g, f"désordre : une seule ligne pour la gardienne, pas ses sous-dossiers {sous_g}")
    verifier(not par_texte(i, "Tenir les règles de toutes"), "désordre : règles de la gardienne non inventoriées")
    # imports
    pa = projet(i, d["a"])
    cibles = {os.path.basename(x[3]): x[4] for x in pa.imports}
    verifier(cibles.get("regles partagees.md") is True, "désordre : import à espace échappé résolu")
    verifier(cibles.get("manquant.md") is False, "désordre : import manquant")
    verifier("import.md" not in cibles and not any("exemple.fr" in x[2] or x[2] == "robot" for x in pa.imports),
             "désordre : faux imports (code, email, mention) écartés")
    verifier(len(par_texte(i, "factures se rangent")) == 1, "désordre : règles du fichier importé reprises")
    verifier(not par_texte(i, "ligne de code"), "désordre : blocs de code ignorés")
    # niveaux
    com = par_texte(i, "vérifier le résultat sur le fichier")
    verifier(len(com) == 3 and all(r["niveau"] == "commun?" for r in com) and len({r["groupe"] for r in com}) == 1,
             f"désordre : règle des trois sections → commun? {[r['niveau'] for r in com]}")
    inst = par_texte(i, "installation de logiciel") + par_texte(i, "installer un logiciel")
    verifier(len(inst) == 2 and all(r["niveau"] == "bloc?" for r in inst) and inst[0]["groupe"] == inst[1]["groupe"] != "",
             f"désordre : paraphrase dans deux sections → bloc? {[(r['niveau'], r['groupe']) for r in inst]}")
    ventes = par_texte(i, "bilan des ventes")
    verifier(len(ventes) == 2 and ventes[0]["groupe"] == ventes[1]["groupe"] != "" and all(r["niveau"] == "local" for r in ventes),
             f"désordre : doublon Alpha/robot reste local {[(r['niveau'], r['groupe']) for r in ventes]}")
    doub = par_texte(i, "Ne jamais supprimer un fichier")
    verifier(doub and doub[0]["niveau"] == "doublon-gardienne?" and doub[0]["proche"].startswith("G-27"),
             f"désordre : doublon de la gardienne {doub and (doub[0]['niveau'], doub[0]['proche'])}")
    conf = par_texte(i, "fichiers temporaires sans demander")
    verifier(conf and conf[0]["proche"].startswith("G-27"), f"désordre : règle contraire rapprochée de G-27 {conf and conf[0]['proche']}")
    verifier(not [r for r in i.regles if r["projet"].sorte == "utilisateur" and "seule source" in r["texte"]],
             "désordre : copie installée de la gardienne écartée du global")
    fr = par_texte(i, "répondre en français")
    verifier(fr and fr[0]["niveau"] == "global?", "désordre : ancien global importé → global?")
    rac = par_texte(i, "ETAT.md avec la date")
    verifier(rac and rac[0]["niveau"] == "commun?", "désordre : ancien commun de la racine → commun?")
    # mémoires
    verifier(any("C--ancien-chemin-inconnu" in m for m, _ in i.memoires_orphelines), "désordre : mémoire sans projet listée")
    pr = i.point_de_retour()
    verifier(os.path.join(home, ".claude", "projects", "C--ancien-chemin-inconnu", "memory") in pr, "désordre : mémoire orpheline dans le point de retour")
    verifier("token.key" not in [os.path.basename(l) for l in pr.splitlines()] and "liste.md" in pr,
             "désordre : mémoire avec fichier de secret listée fichier par fichier, sans le secret")
    verifier(os.path.join(home, ".claude", "skills", "resume", "SKILL.md") in pr, "désordre : skill utilisateur dans le point de retour")
    verifier(".env" not in [os.path.basename(l) for l in pr.splitlines()] and "settings" not in pr.split("\n", 4)[-1],
             "désordre : ni .env ni réglages dans le point de retour")
    # secrets
    sorties = i.markdown() + i.tsv() + pr
    for secret in (FAUSSE_CLE, FAUX_JETON, "abcdefghijklmnop123", "ne-doit-jamais-apparaitre", "valeur-env-cachee-456", "valeur-tres-secrete-123"):
        verifier(secret not in sorties, f"désordre : secret visible dans les sorties ({secret[:12]}…)")
    verifier("[MASQUÉ]" in i.tsv(), "désordre : masquage visible dans le TSV")
    md = i.markdown()
    verifier("Fichiers de secrets laissés de côté" in md and ".env" in md, "désordre : .env signalé comme non lu")
    verifier("hook PostToolUse (Edit) : `python verif.py`" in md, "désordre : hook listé")
    verifier("variables d'environnement : 1 (valeurs non lues)" in md, "désordre : env compté, non lu")
    verifier("refusé : `Read(./.env)`" in md, "désordre : refus listé")
    verifier("Commandes : bilan.md" in md, "désordre : commande listée")
    verifier("| Alpha | section |" in md and "| Alpha / robot | sous-projet |" in md, "désordre : noms de projets avec leur casse")
    for e in ("dossier temporaire", "hors racine", "sans session", "plusieurs sessions actives", "session dont le dossier n'existe plus",
              "mémoire en dossier temporaire", "import introuvable", "Mémoire sans projet connu"):
        verifier(e in md, f"désordre : point à regarder absent de inventaire.md ({e})")
    # TSV : colonnes et une ligne par règle
    lignes = i.tsv().splitlines()
    verifier(lignes[0].split("\t") == ["identifiant", "fichier", "projet", "ligne", "texte", "groupe", "niveau", "proche_gardienne"], "TSV : en-tête")
    verifier(all(len(l.split("\t")) == 8 for l in lignes) and len(lignes) == len(i.regles) + 1, "TSV : 8 colonnes, une ligne par règle")
    return home, racine, gardienne


# ---------------------------------------------------------------- historiques : lecture limitée

def test_historique(base):
    d = os.path.join(base, "hist")
    os.makedirs(d)
    f = os.path.join(d, "s.jsonl")
    with open(f, "w", encoding="utf-8") as out:
        out.write('{"type":"summary"}\n')
        out.write(json.dumps({"cwd": "C:\\x\\Projet", "sessionId": "sid-1", "timestamp": "2001-12-01T08:00:00Z"}) + "\n")
        for _ in range(5000):
            out.write('{"cwd": "AUTRE"}\n')
    compte = {"n": 0}
    vrai_open = open

    class Compteur:
        def __init__(self, fh):
            self.fh = fh

        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.fh.close()

        def readline(self, *a):
            compte["n"] += 1
            return self.fh.readline(*a)

    inv.open = lambda *a, **k: Compteur(vrai_open(*a, **k))
    try:
        infos = inv.lire_entete_session(f)
    finally:
        del inv.open
    verifier(infos["cwd"] == "C:\\x\\Projet" and infos["sessionId"] == "sid-1", "historique : champs lus")
    verifier(inv.date_iso_fr(infos["timestamp"]) == "01/12/2001", "historique : date JJ/MM/AAAA")
    verifier(compte["n"] <= inv.MAX_LIGNES_HISTORIQUE, f"historique : {compte['n']} lignes lues (au plus {inv.MAX_LIGNES_HISTORIQUE})")
    # ligne trop longue : coupée, le dossier est retrouvé quand même
    g = os.path.join(d, "long.jsonl")
    with open(g, "w", encoding="utf-8") as out:
        out.write('{"cwd": "D:\\\\Long", "sessionId": "sid-2", "message": "' + "x" * (inv.MAX_OCTETS_LIGNE * 2) + '"}\n')
    infos = inv.lire_entete_session(g)
    verifier(infos.get("cwd") == "D:\\Long" and infos.get("sessionId") == "sid-2", f"historique : ligne coupée {infos.get('cwd')}")


# ---------------------------------------------------------------- unités

def test_unites():
    verifier(inv.encoder("C:\\Projets\\Mon projet\\L'atelier\\robot") == "C--Projets-Mon-projet-L-atelier-robot",
             "encoder : nom du dossier d'historique")
    a = inv.mots("Demander l'accord de l'utilisateur avant toute installation de logiciel.")
    b = inv.mots("Avant d'installer un logiciel, demander l'accord de l'utilisateur.")
    c = inv.mots("Les vidéos se rangent par chaîne et par année.")
    verifier(inv.ressemblance(a, b) >= 0.6, f"ressemblance : paraphrase {inv.ressemblance(a, b):.2f}")
    verifier(inv.ressemblance(a, c) < 0.2, f"ressemblance : sans rapport {inv.ressemblance(a, c):.2f}")
    verifier(inv.ressemblance(a, a) == 1.0, "ressemblance : identique")
    verifier(inv.mots("Règles") == inv.mots("règle"), "mots : accents et pluriel")
    verifier(inv.masquer("clé : " + FAUSSE_CLE) == "clé : [MASQUÉ]", "masquer : clé")
    verifier(inv.masquer("ghp_" + "a1B2" * 9) == "[MASQUÉ]", "masquer : jeton GitHub")
    verifier(inv.masquer("password=hunter2hunter2") == "password=[MASQUÉ]", "masquer : mot de passe")
    t = "Voir reponse-leur-gardienne-18-12-2026-version-finale.md et la session 3f2a9c1e-1111-2222-3333-444455556666."
    verifier(inv.masquer(t) == t, "masquer : nom de fichier et identifiant laissés tels quels")
    verifier(inv.masquer("x " + "0123456789abcdef" * 3) == "x [MASQUÉ]", "masquer : longue suite hexadécimale")
    verifier(inv.nom_secret(".env") and inv.nom_secret(".env.local") and inv.nom_secret("id_rsa") and inv.nom_secret("cle-api.txt"),
             "secret : noms reconnus")
    verifier(not inv.nom_secret("estimation-tokens.md") and not inv.nom_secret("CLAUDE.md"), "secret : noms ordinaires")
    regles = inv.regles_de("---\nname: x\n---\n# Titre\n| Col | Col2 |\n|---|---|\n| a règle | b |\n- puce un\n1. numéro deux\n" "@import.md\n")
    verifier([t for _, t in regles] == ["a règle · b", "puce un", "numéro deux"], f"règles : extraction {regles}")
    verifier(inv.est_temporaire(os.path.join("H", "AppData", "Local", "Temp", "x"), "H") and
             not inv.est_temporaire(os.path.join("H", "Claude Code", "Projet"), "H"), "temporaire : détection")


def test_seuil(base):
    home, racine, gardienne = os.path.join(base, "desordre"), os.path.join(base, "desordre", "Claude Code"), None
    i = lancer(home, [racine], None, seuil=0.95)
    inst = par_texte(i, "installation de logiciel") + par_texte(i, "installer un logiciel")
    verifier(len(inst) == 2 and inst[0]["groupe"] == "" and inst[1]["groupe"] == "", "seuil 0.95 : paraphrase non groupée")
    verifier(not [r for r in i.regles if r["niveau"] == "doublon-gardienne?"], "sans gardienne : jamais doublon-gardienne?")


# ---------------------------------------------------------------- écriture et options

def test_main(base, home, racine, gardienne):
    sortie = os.path.join(base, "sortie")
    tampon = io.StringIO()
    ancien = sys.stdout
    sys.stdout = tampon
    try:
        code = inv.main(["--sortie", sortie, "--home", home, "--racine", racine, "--gardienne", gardienne, "--essai"])
        verifier(code == 0 and not os.path.exists(sortie), "main : --essai n'écrit rien")
        code = inv.main(["--sortie", sortie, "--home", home, "--racine", racine], entree=lambda q: "n")
        verifier(code == 1 and not os.path.exists(sortie), "main : refus de confirmation → rien écrit")

        def eof(q):
            raise EOFError
        code = inv.main(["--sortie", sortie, "--home", home, "--racine", racine], entree=eof)
        verifier(code == 1 and not os.path.exists(sortie), "main : sans réponse → rien écrit")
        code = inv.main(["--sortie", sortie, "--home", home, "--racine", racine, "--gardienne", gardienne], entree=lambda q: "o")
        verifier(code == 0 and sorted(os.listdir(sortie)) == ["inventaire.md", "point-de-retour.txt", "regles-existantes.tsv"],
                 f"main : trois fichiers écrits {os.listdir(sortie) if os.path.isdir(sortie) else ''}")
        for nom in os.listdir(sortie):
            with open(os.path.join(sortie, nom), "rb") as f:
                brut = f.read()
            verifier(b"\r\n" not in brut and not brut.startswith(b"\xef\xbb\xbf"), f"main : {nom} en LF, UTF-8 sans BOM")
        code = inv.main(["--sortie", sortie, "--home", home, "--racine", racine, "--oui"])
        verifier(code == 0 and len([n for n in os.listdir(sortie) if n.endswith(".bak")]) == 3, "main : anciens fichiers sauvegardés")
        code = inv.main(["--sortie", os.path.join(home, ".claude", "x"), "--home", home, "--oui"])
        verifier(code == 1 and not os.path.exists(os.path.join(home, ".claude", "x")), "main : sortie dans ~/.claude refusée")
        code = inv.main(["--sortie", os.path.join(racine, "Alpha", "inv"), "--home", home, "--racine", racine, "--oui"])
        verifier(code == 1, "main : sortie dans un projet refusée")
        # configuration : racine et gardienne lues dans installation.json
        ecrire(os.path.join(home, ".la-gardienne", "installation.json"), json.dumps({"racine": racine, "gardienne": gardienne}))
        sortie2 = os.path.join(base, "sortie2")
        code = inv.main(["--sortie", sortie2, "--home", home, "--oui"])
        with open(os.path.join(sortie2, "regles-existantes.tsv"), encoding="utf-8") as f:
            tsv = f.read()
        verifier(code == 0 and "doublon-gardienne?" in tsv and "Alpha" in tsv, "main : racine et gardienne lues dans la configuration")
        # point de retour : format lu par restaurer.py (une ligne par chemin, # = commentaire)
        with open(os.path.join(sortie2, "point-de-retour.txt"), encoding="utf-8") as f:
            sources = [l.strip() for l in f if l.strip() and not l.startswith("#")]
        verifier(sources and all(os.path.isabs(s) and os.path.exists(s) for s in sources), "main : point de retour = chemins absolus existants")
        verifier(inv.main(["--sortie", sortie2, "--home", home, "--seuil", "1.5", "--oui"]) == 2, "main : seuil invalide")
    finally:
        sys.stdout = ancien


def main():
    for flux in (sys.stdout, sys.stderr):
        try:
            flux.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    with tempfile.TemporaryDirectory() as base:
        test_unites()
        test_neuf(base)
        test_propre(base)
        test_anciennes_et_courtes(base)
        test_meme_forme(base)
        home, racine, gardienne = test_desordre(base)
        test_historique(base)
        test_seuil(base)
        test_main(base, home, racine, gardienne)
    if ECHECS:
        print(f"{len(ECHECS)} échec(s) :")
        for e in ECHECS:
            print(" -", e)
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
