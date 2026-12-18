"""Inventaire d'un environnement Claude Code déjà utilisé, avant sa régularisation par La gardienne.

Lecture seule : le script ne modifie rien ; il n'écrit que dans le dossier donné par --sortie.
Procédure qui s'en sert : REGULARISATION.md (même dossier). Tests : python test_inventaire.py

Usage :
  python inventaire.py --sortie DIR [--home DIR] [--racine DIR]... [--gardienne DIR]
                       [--seuil 0.6] [--recentes 30] [--essai] [--oui]

  --sortie DIR     dossier où écrire les trois fichiers produits (créé s'il manque).
  --home DIR       dossier personnel à examiner (défaut : celui de l'utilisateur).
  --racine DIR     dossier qui contient les projets (répétable). Défaut : clé « racine » de
                   ~/.la-gardienne/installation.json (ou du fichier nommé par LA_GARDIENNE_CONFIG).
  --gardienne DIR  dossier de la section de la gardienne (défaut : clé « gardienne » de la même
                   configuration). Sert à repérer les règles qui redisent déjà son global ou son commun
                   (<GARDIENNE>/modele/comportement-general/CLAUDE-global.md, <GARDIENNE>/modele/commun/CLAUDE-commun.md) ;
                   ce dossier et celui de l'atelier ne sont pas inventoriés (ils viennent de l'installation).
  --seuil S        ressemblance minimale (0 à 1) pour dire que deux règles disent la même chose (défaut 0.6).
                   Deux règles courtes (moins de 6 mots porteurs de sens) de même forme, qui ne diffèrent que par
                   des mots échangés, ne sont pas rapprochées ; un texte identique (casse et espaces ignorés) est
                   toujours un doublon.
  --recentes J     une session est « active » si son historique a bougé depuis J jours (défaut 30).
  --essai          montre ce qui serait écrit, sans rien écrire.
  --oui            écrit sans poser la question de confirmation.

Fichiers produits dans --sortie (un fichier déjà présent est d'abord copié en <nom>.<date-heure>.bak) :
  inventaire.md          tableau par projet, lisible par un non-spécialiste, puis le détail ;
  regles-existantes.tsv  une ligne par règle trouvée, avec un niveau suggéré (seulement une suggestion) ;
  point-de-retour.txt    liste des fichiers de règles et des mémoires, pour
                         « restaurer.py creer <nom> --sources point-de-retour.txt --tag <marqueur> ».

Où le script cherche les projets :
  1. les sous-dossiers de chaque racine, et tout dossier (profondeur 5 au plus) qui contient CLAUDE.md,
     CLAUDE.local.md ou .claude/CLAUDE.md ;
  2. les historiques de sessions (~/.claude/projects/<dossier>/*.jsonl) : seules les premières lignes de
     chaque fichier sont lues (dossier de travail, identifiant, date), jamais le fichier entier ;
  3. les dossiers parents (sous le dossier personnel) qui contiennent un CLAUDE.md, chargé aussi par les sessions.
Dans chaque projet et au niveau utilisateur, les fichiers .claude/rules/*.md sont lus comme des règles (Claude Code
les charge) : l'ancien global (~/.claude/rules/anciennes-regles-globales.md) et l'ancien commun
(<RACINE>/.claude/rules/anciennes-regles-communes.md), gardés actifs par l'installation, y sont donc inventoriés.

Sécurité : les fichiers dont le nom évoque un secret (.env, clés, mots de passe…) ne sont jamais ouverts ;
dans les réglages, seules les autorisations et les hooks sont repris, jamais les valeurs de « env » ;
toute valeur qui ressemble à une clé ou à un jeton est remplacée par [MASQUÉ].

Codes de sortie : 0 fait (ou essai montré), 1 arrêté (refus, confirmation absente), 2 erreur d'usage.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import sys
import tempfile
import unicodedata

FICHIERS_REGLES = ("CLAUDE.md", "CLAUDE.local.md", os.path.join(".claude", "CLAUDE.md"))
REGLAGES = ("settings.json", "settings.local.json")
EXCLUS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next",
          ".pytest_cache", ".mypy_cache", ".idea", ".vscode"}
PROFONDEUR = 5
MAX_LIGNES_HISTORIQUE = 10      # lignes lues au plus dans un historique de session
MAX_OCTETS_LIGNE = 200_000      # octets lus au plus par ligne d'historique
PROFONDEUR_IMPORTS = 5
MIN_MOTS = 3                    # en dessous, une règle est trop courte pour être rapprochée
MOTS_COURTE = 6                 # en dessous, deux règles de même forme qui ne diffèrent que par des mots échangés
                                # (même nombre de mots propres de chaque côté) ne sont pas rapprochées

SECRET_NOM = re.compile(
    r"(^\.env($|\.)|\.(pem|key|pfx|p12|kdbx|token|keystore)$|^id_(rsa|dsa|ecdsa|ed25519)"
    r"|secret|credential|password|passwd|mot-de-passe|motdepasse|cle-api|api-key|apikey|^\.netrc$|^\.npmrc$|^\.pypirc$)",
    re.I)

MOTIFS_CLES = [
    re.compile(r"sk-(?:ant-|proj-)?[A-Za-z0-9_\-]{16,}"),
    re.compile(r"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),
    re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{4,}"),
]
MOTIF_PREFIXE = [
    re.compile(r"(?i)(\bbearer\s+)([A-Za-z0-9._~+/=\-]{12,})"),
    re.compile(r"(?i)(\b(?:api[_\- ]?key|apikey|token|secret|password|passwd|mot de passe|cl[ée](?: d'api)?)"
               r"\s*[:=]\s*[\"']?)([^\s`'\"]{8,})"),
]
LONGUE_SUITE = re.compile(r"(?<![A-Za-z0-9_\-])[A-Za-z0-9_\-+=]{32,}(?![A-Za-z0-9_\-])")

VIDES = set("""
le la les un une des de du et ou au aux en dans par pour sur avec sans ce cet cette ces se sa son ses
sont est etre pas ne que qui quoi dont il elle on je tu nous vous ils elles leur leurs lui mon ma mes ton ta tes
plus moins tout tous toute toutes comme mais donc car si fait faire meme aussi tres bien deja avoir
rien jamais toujours aucun aucune
the an of to and or in on for with is are be not do does don it this that as at by from you your never always
""".split())  # négations et « toujours » ôtés : une règle contraire reste proche, donc signalée

MARQUES_CONDUITE = re.compile(
    r"(?i)\b(toujours|jamais|ne pas|n'|avant de|avant tout|sans (mon|son|leur) accord|interdit|évite|éviter|"
    r"prefer|always|never|don't|do not|must|should)\b")

EXPLICATIONS = {
    "absent": "le dossier n'existe plus",
    "dossier temporaire": "dossier de travail provisoire : ses règles et sa mémoire risquent d'être perdues",
    "hors racine": "en dehors des dossiers de projets : ne charge pas le fichier commun",
    "sans session": "aucune conversation n'a été ouverte dans ce dossier",
    "plusieurs sessions actives": "plusieurs conversations récentes dans le même dossier : vérifier qu'elles ont le même rôle",
    "session dont le dossier n'existe plus": "des conversations travaillaient ici, mais le dossier a disparu",
    "mémoire en dossier temporaire": "mémoire rangée sous un chemin provisoire : à recopier avant tout",
    "import introuvable": "une ligne d'import vise un fichier qui n'existe pas",
    "sans fichier de règles": "ni CLAUDE.md ni CLAUDE.local.md",
}


# ---------------------------------------------------------------- outils généraux

def norm(chemin):
    return os.path.normcase(os.path.normpath(os.path.abspath(chemin)))


def sous(chemin, parent):
    """Vrai si chemin est parent ou se trouve en dessous."""
    c, p = norm(chemin), norm(parent)
    return c == p or c.startswith(p.rstrip("\\/") + os.sep)


def encoder(chemin):
    """Nom du dossier d'historique de Claude Code pour un dossier de travail."""
    return re.sub(r"[^A-Za-z0-9]", "-", chemin)


def date_fr(dt):
    return dt.strftime("%d/%m/%Y")


def date_iso_fr(texte):
    try:
        return date_fr(datetime.datetime.fromisoformat(str(texte).replace("Z", "+00:00")))
    except ValueError:
        return ""


def nom_secret(nom):
    return bool(SECRET_NOM.search(nom))


def masquer(texte):
    if not texte:
        return texte
    for m in MOTIFS_CLES:
        texte = m.sub("[MASQUÉ]", texte)
    for m in MOTIF_PREFIXE:
        texte = m.sub(lambda r: r.group(1) + "[MASQUÉ]", texte)

    def longue(r):
        s = r.group(0)
        chiffres = any(c.isdigit() for c in s)
        casse = any(c.isupper() for c in s) and any(c.islower() for c in s)
        hexa = re.fullmatch(r"[0-9a-fA-F]{32,}", s) is not None
        return "[MASQUÉ]" if hexa or (chiffres and casse) else s
    return LONGUE_SUITE.sub(longue, texte)


def lire_texte(chemin):
    if nom_secret(os.path.basename(chemin)):
        return None
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def lire_config(home):
    chemin = os.environ.get("LA_GARDIENNE_CONFIG") or os.path.join(home, ".la-gardienne", "installation.json")
    try:
        with open(chemin, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def est_temporaire(chemin, home):
    if sous(chemin, home):
        rel = os.path.relpath(norm(chemin), norm(home))
    else:
        if sous(chemin, tempfile.gettempdir()):
            return True
        rel = chemin
    for part in re.split(r"[\\/]+", rel.lower()):
        if part.startswith("scratch-") or part in ("temp", "tmp"):
            return True
    return False


# ---------------------------------------------------------------- lecture des règles

IMPORT = re.compile(r"(?:(?<=\s)|^)@((?:\\ |[^\s`])+)")
LIGNE_IMPORT_SEULE = re.compile(r"^@(?:\\ |\S)+$")


def lignes_hors_code(texte):
    """(numéro, ligne) hors blocs de code et hors en-tête YAML."""
    lignes = texte.splitlines()
    debut = 0
    if lignes and lignes[0].strip() == "---":
        for i in range(1, len(lignes)):
            if lignes[i].strip() == "---":
                debut = i + 1
                break
    en_code = False
    for i in range(debut, len(lignes)):
        s = lignes[i].strip()
        if s.startswith("```") or s.startswith("~~~"):
            en_code = not en_code
            continue
        if not en_code:
            yield i + 1, lignes[i]


def imports_de(texte, dossier, home):
    """Liste de (ligne, texte de l'import, cible résolue)."""
    res = []
    for n, l in lignes_hors_code(texte):
        sans_code = re.sub(r"`[^`]*`", " ", l)
        for m in IMPORT.finditer(sans_code):
            brut = m.group(1).rstrip(".,;:)")
            if not any(c in brut for c in "/\\.~"):
                continue  # mention (@nom), pas un fichier
            chemin = brut.replace("\\ ", " ")
            if chemin.startswith("~"):
                chemin = os.path.join(home, chemin[1:].lstrip("/\\"))
            elif not os.path.isabs(chemin):
                chemin = os.path.join(dossier, chemin)
            res.append((n, brut, os.path.normpath(chemin)))
    return res


def regles_de(texte):
    """Liste de (numéro de ligne, texte) : une règle par puce, paragraphe ou ligne de tableau."""
    res = []
    lignes = list(lignes_hors_code(texte))
    for k, (n, l) in enumerate(lignes):
        s = l.strip()
        if not s or s.startswith("#") or s.startswith("<!--") or LIGNE_IMPORT_SEULE.match(s):
            continue
        if s.startswith("|"):
            if re.fullmatch(r"\|[\s:\-|]+\|?", s):
                continue
            suivante = lignes[k + 1][1].strip() if k + 1 < len(lignes) else ""
            if re.fullmatch(r"\|[\s:\-|]+\|?", suivante):
                continue  # ligne d'en-tête de tableau
            s = " · ".join(c.strip() for c in s.strip("|").split("|") if c.strip())
        else:
            s = re.sub(r"^([-*+]|\d+[.)])\s+", "", s)
        if s and mots(s):
            res.append((n, s))
    return res


def mots(texte):
    t = unicodedata.normalize("NFKD", texte.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    res = set()
    for m in re.findall(r"[a-z0-9]+", t):
        if len(m) <= 2 or m in VIDES:
            continue
        if len(m) > 4 and m[-1] in "sx":
            m = m[:-1]
        res.add(m[:6])  # début du mot : vérifier / vérifié, installer / installation
    return res


def ressemblance(a, b):
    """Coefficient de Dice entre deux ensembles de mots normalisés (0 à 1)."""
    if not a or not b:
        return 0.0
    return 2 * len(a & b) / (len(a) + len(b))


def meme_regle(a, b, seuil):
    """Vrai si deux ensembles de mots disent sans doute la même chose : ressemblance au moins égale au seuil, sauf
    pour deux règles courtes (la plus courte a moins de MOTS_COURTE mots) de même forme, où des mots ont seulement été
    échangés (autant de mots propres de chaque côté, au moins un) : sur une ligne courte, ces mots-là portent le sens
    (« Mot de contrôle de l'ancien global : ANANAS » / « … de l'ancien commun : BANANE » ne sont pas des doublons).
    Une règle courte dont l'autre ajoute ou retire des mots reste rapprochée (règle proche ou contraire à relire)."""
    if ressemblance(a, b) < seuil:
        return False
    propres_a, propres_b = len(a - b), len(b - a)
    echange = propres_a == propres_b >= 1
    return not (min(len(a), len(b)) < MOTS_COURTE and echange)


def conduite_generale(texte, noms_projets):
    """Vrai pour une règle de conduite qui ne cite ni chemin, ni fichier, ni projet."""
    if re.search(r"[`@\\/]|\.(md|py|json|txt|ps1)\b", texte):
        return False
    bas = texte.lower()
    if any(n and n.lower() in bas for n in noms_projets):
        return False
    return bool(MARQUES_CONDUITE.search(texte))


# ---------------------------------------------------------------- réglages, skills, mémoire

def lire_reglages(chemin):
    """Autorisations et hooks d'un fichier de réglages ; jamais les valeurs de env."""
    texte = lire_texte(chemin)
    if texte is None:
        return {"erreur": "non lu"}
    try:
        d = json.loads(texte)
    except ValueError:
        return {"erreur": "illisible (JSON invalide)"}
    if not isinstance(d, dict):
        return {"erreur": "illisible"}
    res = {"autorisations": {}, "hooks": [], "env": 0, "autres": []}
    perm = d.get("permissions")
    if isinstance(perm, dict):
        for k in ("allow", "ask", "deny"):
            v = perm.get(k)
            if isinstance(v, list):
                res["autorisations"][k] = [masquer(str(x)) for x in v]
        for k, v in perm.items():
            if k not in ("allow", "ask", "deny"):
                res["autres"].append(f"permissions.{k}")
    hooks = d.get("hooks")
    if isinstance(hooks, dict):
        for evenement, liste in hooks.items():
            for groupe in liste if isinstance(liste, list) else []:
                if not isinstance(groupe, dict):
                    continue
                filtre = groupe.get("matcher", "")
                for h in groupe.get("hooks", []) if isinstance(groupe.get("hooks"), list) else []:
                    if isinstance(h, dict):
                        res["hooks"].append((evenement, masquer(str(filtre)), masquer(str(h.get("command", h.get("type", ""))))))
    if isinstance(d.get("env"), dict):
        res["env"] = len(d["env"])
    res["autres"] += [k for k in d if k not in ("permissions", "hooks", "env")]
    return res


def lister_md(dossier):
    try:
        return sorted(e.name for e in os.scandir(dossier) if e.is_file() and e.name.endswith(".md"))
    except OSError:
        return []


def skills_application(dossier):
    """Vrai pour un dossier que l'application Claude range elle-même dans skills/ (« synced » : skills fournis par
    l'application) ; un dossier « synced » qui contient un SKILL.md reste un vrai skill."""
    return os.path.basename(dossier) == "synced" and not os.path.isfile(os.path.join(dossier, "SKILL.md"))


def skills_de(dossier_claude):
    """Noms des skills, commandes et agents rangés dans un dossier .claude."""
    res = {"skills": [], "commandes": [], "agents": []}
    sk = os.path.join(dossier_claude, "skills")
    if os.path.isdir(sk):
        res["skills"] = sorted(e.name for e in os.scandir(sk) if e.is_dir() and not skills_application(e.path))
    for cle, nom in (("commandes", "commands"), ("agents", "agents")):
        d = os.path.join(dossier_claude, nom)
        if os.path.isdir(d):
            for r, ds, fs in os.walk(d):
                ds[:] = [x for x in ds if x not in EXCLUS]
                res[cle] += sorted(os.path.relpath(os.path.join(r, f), d) for f in fs if f.endswith(".md"))
    return res


def fichiers_skills(dossier_claude):
    """Fichiers .md des skills, commandes et agents (pour le point de retour)."""
    res = []
    for nom in ("skills", "commands", "agents"):
        d = os.path.join(dossier_claude, nom)
        for r, ds, fs in os.walk(d):
            ds[:] = [x for x in ds if x not in EXCLUS and not (nom == "skills" and r == d and skills_application(os.path.join(r, x)))]
            res += [os.path.join(r, f) for f in fs if f.endswith(".md") and not nom_secret(f)]
    return sorted(res)


def entrees_dossier(dossier):
    """Le dossier entier s'il ne contient aucun fichier de secret, sinon ses autres fichiers un par un."""
    tous, secrets = [], []
    for r, ds, fs in os.walk(dossier):
        ds[:] = [x for x in ds if x not in EXCLUS]
        for f in fs:
            (secrets if nom_secret(f) else tous).append(os.path.join(r, f))
    return ([dossier] if not secrets else sorted(tous)), secrets


# ---------------------------------------------------------------- historiques de sessions

def lire_entete_session(chemin):
    """Dossier de travail, identifiant et date d'une session, lus dans les premières lignes seulement."""
    infos = {}
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            for _ in range(MAX_LIGNES_HISTORIQUE):
                l = f.readline(MAX_OCTETS_LIGNE)
                if not l:
                    break
                try:
                    d = json.loads(l)
                except ValueError:
                    d = {}
                    for cle in ("cwd", "sessionId", "timestamp"):
                        m = re.search(r'"%s"\s*:\s*"((?:[^"\\]|\\.)*)"' % cle, l)
                        if m:
                            try:
                                d[cle] = json.loads('"%s"' % m.group(1))
                            except ValueError:
                                pass
                if isinstance(d, dict):
                    for cle in ("cwd", "sessionId", "timestamp"):
                        if cle in d and cle not in infos and isinstance(d[cle], str):
                            infos[cle] = d[cle]
                if len(infos) == 3:
                    break
    except OSError:
        return None
    infos.setdefault("sessionId", os.path.splitext(os.path.basename(chemin))[0])
    try:
        infos["activite"] = datetime.datetime.fromtimestamp(os.path.getmtime(chemin))
    except OSError:
        infos["activite"] = None
    return infos


# ---------------------------------------------------------------- inventaire

class Projet:
    def __init__(self, chemin, sorte):
        self.chemin = os.path.normpath(chemin)
        self.sorte = sorte            # racine, section, sous-projet, dossier parent, hors racine
        self.origines = set()
        self.sessions = []
        self.section = None           # projet de premier niveau sous la racine (ou lui-même)
        self.fichiers = []            # (chemin, nb lignes, nb règles)
        self.imports = []             # (fichier, ligne, texte, cible, existe, note)
        self.reglages = {}            # chemin -> résultat de lire_reglages
        self.outils = {"skills": [], "commandes": [], "agents": []}
        self.memoire = None
        self.memoire_fichiers = []
        self.etats = []
        self.exclu = None             # raison si non inventorié (gardienne, atelier)

    @property
    def nom(self):
        return os.path.basename(self.chemin.rstrip("\\/")) or self.chemin


class Inventaire:
    def __init__(self, home, racines, gardienne=None, atelier=None, seuil=0.6, recentes=30, maintenant=None):
        self.home = os.path.abspath(home)
        self.racines = [os.path.abspath(r) for r in racines]
        self.gardienne = os.path.abspath(gardienne) if gardienne else None
        self.atelier = os.path.abspath(atelier) if atelier else None
        self.seuil = seuil
        self.recentes = recentes
        self.maintenant = maintenant or datetime.datetime.now()
        self.projets = {}
        self.regles = []              # dicts
        self.memoires_orphelines = []
        self.non_lus = []             # fichiers de secrets non ouverts
        self.racines_absentes = [r for r in self.racines if not os.path.isdir(r)]
        self.niveau_utilisateur = None
        self.regles_gardienne = []    # (référence, ensemble de mots, texte)
        self.sources_gardienne = []
        self.retour = set()
        self.dossier_historiques = os.path.join(self.home, ".claude", "projects")

    # -- collecte
    def projet(self, chemin, sorte, origine):
        cle = norm(chemin)
        p = self.projets.get(cle)
        if p is None:
            p = self.projets[cle] = Projet(chemin, sorte)
        elif sorte == "racine":
            p.sorte = "racine"
        p.origines.add(origine)
        return p

    def trouver_projets(self):
        for r in self.racines:
            if not os.path.isdir(r):
                continue
            self.projet(r, "racine", "racine")
            for e in sorted(os.scandir(r), key=lambda e: e.name.lower()):
                if e.is_dir() and not e.name.startswith(".") and e.name not in EXCLUS:
                    self.projet(e.path, "section", "sous-dossier de la racine")
            base = r.rstrip("\\/").count(os.sep)
            for d, ds, fs in os.walk(r):
                ds[:] = sorted(x for x in ds if x not in EXCLUS and not x.startswith("."))
                if d.count(os.sep) - base >= PROFONDEUR:
                    ds[:] = []
                if d != r and any(os.path.isfile(os.path.join(d, f)) for f in FICHIERS_REGLES):
                    self.projet(d, "sous-projet", "fichier de règles")
        if os.path.isdir(self.dossier_historiques):
            for e in sorted(os.scandir(self.dossier_historiques), key=lambda e: e.name):
                if not e.is_dir():
                    continue
                for f in sorted(os.scandir(e.path), key=lambda f: f.name):
                    if not (f.is_file() and f.name.endswith(".jsonl")):
                        continue
                    infos = lire_entete_session(f.path)
                    if not infos or not infos.get("cwd"):
                        continue
                    p = self.projet(infos["cwd"], "section", "historique de sessions")
                    if infos["sessionId"] not in {s["sessionId"] for s in p.sessions}:
                        p.sessions.append(infos)
        # dossiers parents (sous le dossier personnel) qui portent un CLAUDE.md
        for p in list(self.projets.values()):
            d = os.path.dirname(p.chemin)
            while d and sous(d, self.home) and norm(d) != norm(p.chemin):
                if norm(d) not in self.projets and any(os.path.isfile(os.path.join(d, f)) for f in ("CLAUDE.md", "CLAUDE.local.md")) \
                        and norm(d) != norm(self.home):
                    self.projet(d, "dossier parent", "dossier parent avec CLAUDE.md")
                if norm(d) == norm(self.home):
                    break
                d2 = os.path.dirname(d)
                if d2 == d:
                    break
                d = d2
        # sortes et sections
        for p in self.projets.values():
            if p.sorte == "racine":
                p.section = p
                continue
            racine = next((r for r in self.racines if sous(p.chemin, r)), None)
            if racine is None:
                if p.sorte != "dossier parent":
                    p.sorte = "hors racine"
                p.section = p
            else:
                rel = os.path.relpath(norm(p.chemin), norm(racine)).split(os.sep)
                premier = self.projets.get(norm(os.path.join(racine, rel[0])))
                p.section = premier or p
                p.sorte = "section" if len(rel) == 1 else "sous-projet"
            for nom, chemin in (("section de La gardienne", self.gardienne), ("atelier de La gardienne", self.atelier)):
                if chemin and sous(p.chemin, chemin):
                    p.exclu = nom
        # Sous-dossiers de la gardienne et de l'atelier (modele/, modèles de l'accueil, sauvegardes) : pas des
        # projets ; une seule ligne pour chacun des deux dossiers.
        for cle, p in list(self.projets.items()):
            if any(c and sous(p.chemin, c) and norm(p.chemin) != norm(c) for c in (self.gardienne, self.atelier)):
                del self.projets[cle]

    def lire_fichiers(self, p):
        for rel in FICHIERS_REGLES:
            f = os.path.join(p.chemin, rel)
            if os.path.isfile(f):
                self.lire_fichier_regles(f, p, profondeur=0)
        dc = os.path.join(p.chemin, ".claude")
        # .claude/rules/*.md : chargés par Claude Code comme le CLAUDE.md du dossier ; l'ancien fichier commun y est
        # gardé actif pendant la régularisation (<RACINE>/.claude/rules/anciennes-regles-communes.md).
        regles_dir = os.path.join(dc, "rules")
        if os.path.isdir(regles_dir):
            for nom in lister_md(regles_dir):
                self.lire_fichier_regles(os.path.join(regles_dir, nom), p, profondeur=0)
        if os.path.isdir(dc):
            for nom in REGLAGES:
                f = os.path.join(dc, nom)
                if os.path.isfile(f):
                    p.reglages[f] = lire_reglages(f)
            p.outils = skills_de(dc)
            self.retour.update(fichiers_skills(dc))
            for r, ds, fs in os.walk(dc):
                ds[:] = [x for x in ds if x not in EXCLUS]
                self.non_lus += [os.path.join(r, f) for f in fs if nom_secret(f)]
        mem = os.path.join(self.dossier_historiques, encoder(p.chemin), "memory")
        if os.path.isdir(mem):
            p.memoire = mem
            entrees, secrets = entrees_dossier(mem)
            self.retour.update(entrees)
            self.non_lus += secrets
            for nom in lister_md(mem):
                p.memoire_fichiers.append(nom)
                if nom == "MEMORY.md":
                    continue  # index : ses lignes renvoient aux autres fichiers
                f = os.path.join(mem, nom)
                texte = lire_texte(f)
                if texte is not None:
                    self.ajouter_regles(texte, f, p, "mémoire")

    def lire_fichier_regles(self, f, p, profondeur, importe_par=None):
        if nom_secret(os.path.basename(f)):
            self.non_lus.append(f)
            return
        texte = lire_texte(f)
        if texte is None:
            return
        self.retour.add(f)
        p.fichiers.append((f, len(texte.splitlines()), len(regles_de(texte)), importe_par))
        self.ajouter_regles(texte, f, p, "règles")
        for n, brut, cible in imports_de(texte, os.path.dirname(f), self.home):
            existe = os.path.isfile(cible)
            note = ""
            if self.gardienne and sous(cible, self.gardienne):
                note = "fichier de La gardienne"
            elif existe and profondeur < PROFONDEUR_IMPORTS and cible.lower().endswith(".md") \
                    and all(norm(cible) != norm(x[0]) for x in p.fichiers):
                self.lire_fichier_regles(cible, p, profondeur + 1, importe_par=f)
            p.imports.append((f, n, masquer(brut), cible, existe, note))

    def ajouter_regles(self, texte, f, p, sorte):
        copie_installee = p.sorte in ("racine", "utilisateur")
        for n, t in regles_de(texte):
            m = mots(t)
            if copie_installee and self.est_regle_gardienne(m):
                continue  # ligne de la gardienne déjà installée : pas une règle d'avant
            self.regles.append({"fichier": f, "projet": p, "ligne": n, "texte": masquer(t), "mots": m, "sorte": sorte})

    def charger_gardienne(self):
        if not self.gardienne:
            return
        for rel in (("modele", "comportement-general", "CLAUDE-global.md"), ("modele", "commun", "CLAUDE-commun.md")):
            f = os.path.join(self.gardienne, *rel)
            texte = lire_texte(f) if os.path.isfile(f) else None
            if texte is None:
                continue
            self.sources_gardienne.append(f)
            for n, t in regles_de(texte):
                ident = re.findall(r"\[([A-Z]-\d+)\]", t)
                ref = ident[-1] if ident else f"{rel[-1]}:{n}"
                self.regles_gardienne.append((ref, mots(t), t))

    def est_regle_gardienne(self, m):
        return any(m == g for _, g, _ in self.regles_gardienne if m)

    def niveau_user(self):
        u = Projet(os.path.join(self.home, ".claude"), "utilisateur")
        u.section = u
        f = os.path.join(u.chemin, "CLAUDE.md")
        if os.path.isfile(f):
            self.lire_fichier_regles(f, u, 0)
        regles_dir = os.path.join(u.chemin, "rules")
        if os.path.isdir(regles_dir):
            for nom in lister_md(regles_dir):
                self.lire_fichier_regles(os.path.join(regles_dir, nom), u, 0)
        for nom in REGLAGES:
            fr = os.path.join(u.chemin, nom)
            if os.path.isfile(fr):
                u.reglages[fr] = lire_reglages(fr)
        u.outils = skills_de(u.chemin)
        self.retour.update(fichiers_skills(u.chemin))
        self.niveau_utilisateur = u

    def etats(self, p):
        e = []
        existe = os.path.isdir(p.chemin)
        if not existe:
            e.append("session dont le dossier n'existe plus" if p.sessions else "absent")
        else:
            e.append("existe")
        if est_temporaire(p.chemin, self.home):
            e.append("dossier temporaire")
            if p.memoire:
                e.append("mémoire en dossier temporaire")
        if p.sorte == "hors racine" and self.racines:
            e.append("hors racine")
        if not p.sessions and p.sorte in ("section", "hors racine"):
            e.append("sans session")
        limite = self.maintenant - datetime.timedelta(days=self.recentes)
        actives = [s for s in p.sessions if s.get("activite") and s["activite"] >= limite]
        if len(actives) >= 2:
            e.append("plusieurs sessions actives")
        if existe and not p.fichiers and p.sorte != "dossier parent":
            e.append("sans fichier de règles")
        if any(not i[4] for i in p.imports):
            e.append("import introuvable")
        p.etats = e

    def orphelines(self):
        connus = {encoder(p.chemin).lower() for p in self.projets.values()}
        if not os.path.isdir(self.dossier_historiques):
            return
        for e in sorted(os.scandir(self.dossier_historiques), key=lambda e: e.name):
            mem = os.path.join(e.path, "memory")
            if e.is_dir() and os.path.isdir(mem) and e.name.lower() not in connus:
                entrees, secrets = entrees_dossier(mem)
                self.retour.update(entrees)
                self.non_lus += secrets
                self.memoires_orphelines.append((mem, lister_md(mem)))

    def rapprocher(self):
        """Groupes de doublons, rapprochement avec la gardienne, niveau suggéré."""
        regles = self.regles
        index = {}
        for i, r in enumerate(regles):
            for m in r["mots"]:
                index.setdefault(m, []).append(i)
        trop = max(20, len(regles) // 2)
        parent = list(range(len(regles)))

        def chef(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        # Textes identiques (casse et espaces ignorés) : doublons quelle que soit leur longueur.
        premiers = {}
        for i, r in enumerate(regles):
            cle_texte = " ".join(r["texte"].casefold().split())
            if cle_texte in premiers:
                parent[chef(i)] = chef(premiers[cle_texte])
            else:
                premiers[cle_texte] = i
        for i, r in enumerate(regles):
            if len(r["mots"]) < MIN_MOTS:
                continue
            candidats = set()
            for m in r["mots"]:
                liste = index[m]
                if len(liste) <= trop:
                    candidats.update(j for j in liste if j > i)
            for j in candidats:
                if len(regles[j]["mots"]) >= MIN_MOTS and meme_regle(r["mots"], regles[j]["mots"], self.seuil):
                    parent[chef(j)] = chef(i)
        groupes = {}
        for i in range(len(regles)):
            groupes.setdefault(chef(i), []).append(i)
        num = 0
        # sections sous une racine : seules concernées par le fichier commun
        sections_regles = {r["projet"].section.chemin for r in regles if r["projet"].sorte in ("section", "sous-projet")}
        noms = {p.nom for p in self.projets.values()}
        for membres in sorted((g for g in groupes.values() if len(g) > 1), key=lambda g: g[0]):
            num += 1
            for i in membres:
                regles[i]["groupe"] = f"D{num:02d}"
        self.nb_groupes = num
        for i, r in enumerate(regles):
            r["id"] = f"R{i + 1:03d}"
            meilleur, ref = 0.0, ""
            if len(r["mots"]) >= MIN_MOTS:
                for gref, gm, _ in self.regles_gardienne:
                    s = ressemblance(r["mots"], gm)
                    if s > meilleur and meme_regle(r["mots"], gm, self.seuil):
                        meilleur, ref = s, gref
            r["proche"] = f"{ref} ({meilleur:.2f})" if meilleur >= self.seuil else ""
            membres = groupes[chef(i)]
            sections = {regles[j]["projet"].section.chemin for j in membres
                        if regles[j]["projet"].sorte not in ("racine", "utilisateur", "dossier parent")}
            sorte = r["projet"].sorte
            if r["proche"]:
                niveau = "doublon-gardienne?"
            elif len(sections_regles) >= 2 and sections_regles <= sections:
                niveau = "commun?"
            elif len(sections) >= 2:
                niveau = "bloc?"
            elif sorte == "utilisateur":
                niveau = "global?"
            elif sorte == "racine":
                niveau = "commun?"
            elif conduite_generale(r["texte"], noms):
                niveau = "global?"
            else:
                niveau = "local"
            r["niveau"] = niveau
            r.setdefault("groupe", "")

    def lancer(self):
        self.charger_gardienne()
        self.trouver_projets()
        for p in sorted(self.projets.values(), key=lambda p: norm(p.chemin)):
            if p.exclu:
                continue
            self.lire_fichiers(p)
        self.niveau_user()
        for p in self.projets.values():
            self.etats(p)
        self.orphelines()
        self.rapprocher()
        return self

    # -- sorties
    def nom_affiche(self, p):
        for r in self.racines:
            if sous(p.chemin, r) and norm(p.chemin) != norm(r):
                return os.path.relpath(os.path.abspath(p.chemin), r).replace(os.sep, " / ")
        return p.nom

    def tsv(self):
        lignes = ["identifiant\tfichier\tprojet\tligne\ttexte\tgroupe\tniveau\tproche_gardienne"]
        for r in self.regles:
            p = r["projet"]
            projet = "(niveau utilisateur)" if p.sorte == "utilisateur" else \
                "(racine)" if p.sorte == "racine" else self.nom_affiche(p)
            champs = [r["id"], r["fichier"], projet, str(r["ligne"]), r["texte"], r["groupe"], r["niveau"], r["proche"]]
            lignes.append("\t".join(c.replace("\t", " ").replace("\n", " ") for c in champs))
        return "\n".join(lignes) + "\n"

    def point_de_retour(self):
        entete = [
            f"# Point de retour avant régularisation ({date_fr(self.maintenant)}), produit par inventaire.py",
            "# Usage : python restaurer.py creer <nom> --sources point-de-retour.txt --tag <marqueur>",
            "# Fichiers de règles, fichiers importés, skills, commandes, agents et dossiers de mémoire.",
            "# Réglages (settings*.json) exclus : ils peuvent contenir des secrets et ne sont pas modifiés.",
        ]
        if self.non_lus:
            entete.append(f"# Fichiers de secrets laissés de côté : {len(set(self.non_lus))} (voir inventaire.md)")
        return "\n".join(entete + sorted(self.retour, key=norm)) + "\n"

    def markdown(self):
        L = []
        projets = sorted((p for p in self.projets.values() if p.sorte != "racine"), key=lambda p: (norm(p.section.chemin), norm(p.chemin)))
        racines = [p for p in self.projets.values() if p.sorte == "racine"]
        inventories = [p for p in projets if not p.exclu]
        niveaux = {}
        for r in self.regles:
            niveaux[r["niveau"]] = niveaux.get(r["niveau"], 0) + 1
        nb_sessions = sum(len(p.sessions) for p in self.projets.values())
        L.append(f"# Inventaire de l'environnement ({date_fr(self.maintenant)})")
        L.append("")
        L.append("Produit par `inventaire.py`, en lecture seule : rien n'a été modifié. Les niveaux proposés pour chaque règle "
                 "ne sont que des suggestions ; Claude les juge, l'utilisateur décide (voir `REGULARISATION.md`).")
        L.append("")
        L.append("## En bref")
        L.append(f"- Dossier personnel examiné : `{self.home}`")
        L.append("- Dossiers de projets : " + (", ".join(f"`{r}`" for r in self.racines) or "aucun indiqué"))
        for r in self.racines_absentes:
            L.append(f"- Dossier de projets introuvable : `{r}`")
        L.append(f"- Projets trouvés : {len(inventories)} ; conversations (sessions) trouvées : {nb_sessions}")
        L.append(f"- Règles trouvées : {len(self.regles)} (détail : `regles-existantes.tsv`) ; groupes de doublons : {self.nb_groupes}")
        if niveaux:
            L.append("- Niveaux suggérés : " + ", ".join(f"{k} {v}" for k, v in sorted(niveaux.items())))
        if self.gardienne:
            L.append("- Règles de La gardienne comparées : " + (", ".join(f"`{s}`" for s in self.sources_gardienne) or "aucune trouvée"))
        else:
            L.append("- Règles de La gardienne : dossier non indiqué, pas de comparaison (niveau `doublon-gardienne?` jamais proposé)")
        L.append("")
        L.append("## Points à regarder")
        points = 0
        for p in inventories + racines + [self.niveau_utilisateur]:
            nom = self.nom_affiche(p) if p.sorte not in ("racine", "utilisateur") else p.chemin
            for e in p.etats if p.sorte not in ("racine", "utilisateur") else (["import introuvable"] if any(not i[4] for i in p.imports) else []):
                if e in EXPLICATIONS:
                    L.append(f"- **{nom}** — {e} : {EXPLICATIONS[e]}.")
                    points += 1
        for mem, fichiers in self.memoires_orphelines:
            L.append(f"- Mémoire sans projet connu : `{mem}` ({len(fichiers)} fichier(s)) : retrouver à quel projet elle appartient.")
            points += 1
        if not points:
            L.append("- Rien de particulier.")
        L.append("")
        L.append("## Projets")
        L.append("| Projet | Sorte | État | Sessions (dernière activité) | Fichiers de règles | Imports | Réglages | Skills, commandes, agents | Mémoire |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for p in projets:
            if p.exclu:
                L.append(f"| {self.nom_affiche(p)} | {p.exclu} | non inventorié | — | — | — | — | — | — |")
                continue
            derniere = max((s["activite"] for s in p.sessions if s.get("activite")), default=None)
            sess = f"{len(p.sessions)}" + (f" ({date_fr(derniere)})" if derniere else "")
            fich = ", ".join(f"{os.path.relpath(f, p.chemin) if sous(f, p.chemin) else os.path.basename(f)} ({nr} règles)"
                             for f, _, nr, _ in p.fichiers) or "aucun"
            imp = f"{len(p.imports)}" + (f", dont {sum(1 for i in p.imports if not i[4])} introuvable(s)" if any(not i[4] for i in p.imports) else "")
            reg = ", ".join(self.resume_reglages(r) for r in p.reglages.values()) or "—"
            out = ", ".join(f"{len(v)} {k}" for k, v in p.outils.items() if v) or "—"
            mem = f"{len([m for m in p.memoire_fichiers if m != 'MEMORY.md'])} fichier(s)" if p.memoire else "—"
            L.append(f"| {self.nom_affiche(p)} | {p.sorte} | {', '.join(p.etats)} | {sess} | {fich} | {imp} | {reg} | {out} | {mem} |")
        L.append("")
        L.append("## Fichiers communs à plusieurs projets")
        for p in sorted(racines, key=lambda p: norm(p.chemin)) + [p for p in projets if p.sorte == "dossier parent"]:
            L.append(f"- `{p.chemin}` ({'dossier de projets' if p.sorte == 'racine' else 'dossier parent'}) : "
                     + (", ".join(f"{os.path.basename(f)} ({nr} règles)" for f, _, nr, _ in p.fichiers) or "aucun fichier de règles"))
        L.append("")
        u = self.niveau_utilisateur
        L.append("## Niveau utilisateur (chargé par toutes les sessions)")
        L += self.detail(u)
        L.append("")
        L.append("## Détail par projet")
        for p in projets + sorted(racines, key=lambda p: norm(p.chemin)):
            if p.exclu:
                continue
            L.append(f"### {self.nom_affiche(p) if p.sorte != 'racine' else p.chemin}")
            L += self.detail(p)
            L.append("")
        L.append("## Doublons (règles qui disent la même chose)")
        groupes = {}
        for r in self.regles:
            if r["groupe"]:
                groupes.setdefault(r["groupe"], []).append(r)
        if not groupes:
            L.append("- Aucun.")
        for g, rs in sorted(groupes.items()):
            ou = sorted({self.nom_affiche(r["projet"]) if r["projet"].sorte not in ("utilisateur", "racine") else
                         ("niveau utilisateur" if r["projet"].sorte == "utilisateur" else "racine") for r in rs})
            L.append(f"- {g} ({len(rs)} règles, {', '.join(ou)}) : « {rs[0]['texte'][:160]} »")
        L.append("")
        if self.memoires_orphelines:
            L.append("## Mémoires sans projet connu")
            for mem, fichiers in self.memoires_orphelines:
                L.append(f"- `{mem}` : {', '.join(fichiers) or 'vide'}")
            L.append("")
        if self.non_lus:
            L.append("## Fichiers de secrets laissés de côté (jamais ouverts)")
            for f in sorted(set(self.non_lus)):
                L.append(f"- `{f}`")
            L.append("")
        return "\n".join(L) + "\n"

    @staticmethod
    def resume_reglages(r):
        if "erreur" in r:
            return r["erreur"]
        a = r["autorisations"]
        morceaux = [f"{len(a.get(k, []))} {n}" for k, n in (("allow", "autorisées"), ("ask", "à demander"), ("deny", "refusées")) if a.get(k)]
        if r["hooks"]:
            morceaux.append(f"{len(r['hooks'])} hook(s)")
        return " / ".join(morceaux) or "vide"

    def detail(self, p):
        L = [f"- Dossier : `{p.chemin}`"]
        if p.sorte not in ("utilisateur", "racine"):
            L.append(f"- Trouvé par : {', '.join(sorted(p.origines))} ; état : {', '.join(p.etats)}")
            if p.section is not p:
                L.append(f"- Fait partie de : {self.nom_affiche(p.section)} (en hérite les fichiers de règles)")
        for f, nl, nr, par in p.fichiers:
            L.append(f"- Fichier de règles : `{f}` ({nl} lignes, {nr} règles)" + (f", importé par `{os.path.basename(par)}`" if par else ""))
        for f, n, brut, cible, existe, note in p.imports:
            etat = "existe" if existe else "INTROUVABLE"
            L.append(f"- Import `@{brut}` ({os.path.basename(f)}, ligne {n}) → `{cible}` : {etat}" + (f" ({note})" if note else ""))
        for f, r in p.reglages.items():
            if "erreur" in r:
                L.append(f"- Réglages `{f}` : {r['erreur']}")
                continue
            L.append(f"- Réglages `{f}` : {self.resume_reglages(r)} ; variables d'environnement : {r['env']} (valeurs non lues)"
                     + (f" ; autres clés : {', '.join(r['autres'])}" if r["autres"] else ""))
            for k, n in (("allow", "autorisé"), ("ask", "à demander"), ("deny", "refusé")):
                for x in r["autorisations"].get(k, []):
                    L.append(f"  - {n} : `{x}`")
            for ev, filtre, cmd in r["hooks"]:
                L.append(f"  - hook {ev}" + (f" ({filtre})" if filtre else "") + f" : `{cmd}`")
        for k, v in p.outils.items():
            if v:
                L.append(f"- {k.capitalize()} : {', '.join(v)}")
        if p.memoire:
            L.append(f"- Mémoire : `{p.memoire}` : {', '.join(p.memoire_fichiers) or 'vide'}")
        for s in sorted(p.sessions, key=lambda s: s.get("activite") or datetime.datetime.min):
            debut = date_iso_fr(s.get("timestamp", ""))
            fin = date_fr(s["activite"]) if s.get("activite") else "?"
            L.append(f"- Session {s['sessionId'][:8]}… : commencée le {debut or '?'}, dernière activité le {fin}")
        return L


# ---------------------------------------------------------------- écriture

def ecrire(sortie, contenus, maintenant):
    os.makedirs(sortie, exist_ok=True)
    horo = maintenant.strftime("%Y%m%d-%H%M%S")
    for nom, texte in contenus.items():
        cible = os.path.join(sortie, nom)
        if os.path.exists(cible):
            sauve = f"{cible}.{horo}.bak"
            shutil.copy2(cible, sauve)
            print(f"SAUVÉ  {cible} → {sauve}")
        with open(cible, "w", encoding="utf-8", newline="\n") as f:
            f.write(texte)
        print(f"ÉCRIT  {cible}")


def main(argv=None, entree=input):
    for flux in (sys.stdout, sys.stderr):
        try:
            flux.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap =argparse.ArgumentParser(description="Inventaire d'un environnement Claude Code déjà utilisé (lecture seule).")
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--home", default=os.path.expanduser("~"))
    ap.add_argument("--racine", action="append", default=[])
    ap.add_argument("--gardienne")
    ap.add_argument("--seuil", type=float, default=0.6)
    ap.add_argument("--recentes", type=int, default=30)
    ap.add_argument("--essai", action="store_true")
    ap.add_argument("--oui", action="store_true")
    a = ap.parse_args(argv)
    if not 0 < a.seuil <= 1:
        print("--seuil doit être entre 0 et 1.", file=sys.stderr)
        return 2
    if not os.path.isdir(a.home):
        print(f"Dossier personnel introuvable : {a.home}", file=sys.stderr)
        return 2
    conf = lire_config(a.home)
    racines = a.racine or ([conf["racine"]] if isinstance(conf.get("racine"), str) else [])
    gardienne = a.gardienne or (conf.get("gardienne") if isinstance(conf.get("gardienne"), str) else None)
    atelier = conf.get("atelier") if isinstance(conf.get("atelier"), str) else None
    if sous(a.sortie, os.path.join(a.home, ".claude")) or any(sous(a.sortie, r) and not (gardienne and sous(a.sortie, gardienne)) for r in racines if os.path.isdir(r)):
        print("Refus : le dossier de sortie doit être hors de ~/.claude et hors des projets "
              "(le dossier de La gardienne est admis).", file=sys.stderr)
        return 1
    if not racines:
        print("Aucun dossier de projets indiqué (--racine ou configuration) : seuls les historiques de sessions "
              "et le niveau utilisateur sont examinés.")
    inv = Inventaire(a.home, racines, gardienne, atelier, a.seuil, a.recentes).lancer()
    contenus = {"inventaire.md": inv.markdown(), "regles-existantes.tsv": inv.tsv(), "point-de-retour.txt": inv.point_de_retour()}
    print(f"{len([p for p in inv.projets.values() if not p.exclu and p.sorte != 'racine'])} projet(s), "
          f"{len(inv.regles)} règle(s), {inv.nb_groupes} groupe(s) de doublons.")
    if a.essai:
        for nom, texte in contenus.items():
            print(f"ESSAI  écrirait {os.path.join(a.sortie, nom)} ({len(texte.splitlines())} lignes)")
        print("\n" + contenus["inventaire.md"])
        return 0
    if not a.oui:
        try:
            rep = entree(f"Écrire {len(contenus)} fichiers dans {a.sortie} ? (o/N) : ").strip().lower()
        except EOFError:
            rep = ""
        if rep not in ("o", "oui", "y", "yes"):
            print("Rien n'a été écrit.")
            return 1
    ecrire(a.sortie, contenus, inv.maintenant)
    return 0


if __name__ == "__main__":
    sys.exit(main())
