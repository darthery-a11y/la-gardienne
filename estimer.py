"""Fourchette de coût en tokens d'une opération (méthode de la partie Estimation des règles lues à la demande).

Usage :
  python estimer.py --modele claude-opus-5-5 --type tests --tours 20 --appels 35 --lu 60000
                    [--depart 83000] [--attente 4] [--session "nom:tours:appels:lu[:départ]"]...
                    [--tests 3] [--par-question 150000] [--noter "section|tâche"]
  python estimer.py --en-cours "tâche"                      (avant chaque /clear ; mesure exacte par mesurer.py)
  python estimer.py --completer "tâche" [--a-part 450000]   (fin de travail, OBLIGATOIRE après --noter)
  Mesure exacte : celle de la session qui lance la commande (mesurer.py), ou --uuid <session> / --historique <fichier>.
  Avant chaque mesure, verifier_mesurer.py contrôle l'outil ; s'il échoue, la mesure est refusée (secours à la main).
  En secours, si la mesure échoue (calcul à la main) :
  python estimer.py --en-cours "tâche" --reponses 18 --contexte-debut 70000 --contexte-fin 120000 [--appels 22]
  python estimer.py --completer "tâche" --appels-reels 40 --tours-reels 25 --contexte-fin 140000 [--a-part 450000]
                    [--contexte-debut 65000]

« Tours » = réponses du modèle : un message du modèle compte pour une réponse, plusieurs outils lancés ensemble
aussi ; jamais les messages de l'utilisateur. --tours et --tours-reels gardent leur nom.

Méthode, pour chaque session qui travaille (la session principale, chaque session déléguée ou reprise) :
  contexte moyen = départ + moitié de ce qui sera lu et produit (--lu)
  bas            = tours prévus × contexte moyen
  haut sans k    = (appels prévus + 1) × contexte moyen
  Session principale : chaque message reçu pendant l'attente d'une session déléguée (--attente) = un tour de plus
  au contexte moyen, ajouté aux deux bornes.
  Départ : --depart (taille actuelle lue par get_usage), sinon 60 000 (session neuve dans une section) ;
  une session déléguée ou une reprise part de 60 000 sauf départ donné.
  Tests lancés à part (--tests) : nombre de questions × --par-question (150 000 par défaut, mesuré avec Opus),
  ajoutés aux deux bornes, sans k (déjà une mesure).
  haut = haut sans k des sessions × k + tests.
  k : celui du type de tâche s'il a au moins 5 mesures retenues dans estimations.md (moyenne de leurs r),
  sinon celui du modèle (valeur d'origine 1,5 pour tout modèle, à recalculer par recalcul_k.py). --k force une valeur.
Alerte : départ de la session principale au-delà de 150 000 → /clear ou délégation avant l'opération.

--noter "section|tâche" : ajoute en fin d'estimations.md une ligne provisoire (réel « à compléter »), sans relire le
fichier, et affiche la commande de fin de travail à lancer ; recalcul_k.py la signale tant qu'elle n'est pas complétée.
--en-cours "tâche" : avant un /clear, mesure la portion écoulée depuis le départ ou le dernier /clear (somme exacte
  de mesurer.py ; en secours : réponses × (contexte au début + contexte à la fin) ÷ 2) et l'ajoute au coût en cours de
  la tâche dans
  couts-en-cours.md (une ligne par tâche : tâche · réponses · appels · tokens · portions · date ; créée si absente,
  additionnée si présente). Refusé (code 2) sans ligne provisoire de cette tâche dans estimations.md.
  La ligne garde un repère de la dernière mesure exacte (session, total, réponses, appels) : une nouvelle mesure
  dans la même session (sans /clear entre les deux) ne compte que ce qui est venu depuis ; --completer de même.
--completer "tâche" : remplace la ligne provisoire de cette tâche par la ligne complète :
  réel = somme exacte de la dernière portion (mesurer.py ; en secours : tours réels × (contexte au début + contexte
         de fin) ÷ 2) + coût en cours des portions d'avant un /clear + --a-part (tests lancés à part ; une session
         déléguée complète elle-même sa ligne),
  contexte au début : --contexte-debut (début de la dernière portion), sinon le départ noté ;
  tours et appels réels notés = ceux de la dernière portion + ceux du coût en cours ;
  r = réel ÷ haut sans k. Efface ensuite la ligne de la tâche dans couts-en-cours.md.
Codes de sortie : 0 bon ; 1 alerte de contexte (estimation donnée quand même) ; 2 erreur.
Tests : python test_estimer.py
"""
import argparse
import datetime
import os
import re
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import recalcul_k as rk  # noqa: E402
import mesurer as me  # noqa: E402
import verifier_mesurer as vm  # noqa: E402

DEPART_NEUVE = 60_000
PAR_QUESTION = 150_000
SEUIL_CONTEXTE = 150_000
SEUIL_TYPE = 5
# k du modèle : valeurs d'origine, les mêmes pour tout modèle, à recalculer par recalcul_k.py (ORIGINE.md)
K_MODELE = (("opus", 1.5), ("sonnet", 1.5))
K_AUTRE = 1.5
A_COMPLETER = "à compléter"


def k_modele(modele):
    m = modele.lower()
    for nom, k in K_MODELE:
        if nom in m:
            return k
    return K_AUTRE


def session(tours, appels, lu, depart=DEPART_NEUVE, attente=0):
    """Renvoie (bas, haut sans k, contexte moyen) d'une session."""
    moyen = depart + lu / 2
    return (tours + attente) * moyen, (appels + 1 + attente) * moyen, moyen


def lire_session(texte):
    """« nom:tours:appels:lu[:départ] » → dict ; ValueError si mal formé."""
    p = texte.split(":")
    if len(p) not in (4, 5):
        raise ValueError(f"session mal formée : {texte!r} (attendu nom:tours:appels:lu[:départ])")
    v = [float(x.replace(" ", "").replace(",", ".")) for x in p[1:]]
    return {"nom": p[0], "tours": v[0], "appels": v[1], "lu": v[2],
            "depart": v[3] if len(v) == 4 else DEPART_NEUVE}


def k_type(lignes, type_tache, seuil=SEUIL_TYPE):
    """Moyenne des r retenus pour ce type s'il y en a au moins `seuil`, sinon None."""
    retenues = rk.recalculer(lignes)[2]
    r = [d["r"] for d in retenues if d.get("type", "").strip().lower() == type_tache.strip().lower()]
    return (sum(r) / len(r), len(r)) if len(r) >= seuil else None


def estimer(principale, sessions=(), tests=0, par_question=PAR_QUESTION, k=1.0):
    bas, haut, _ = session(**principale)
    for s in sessions:
        b, h, _ = session(s["tours"], s["appels"], s["lu"], s["depart"])
        bas, haut = bas + b, haut + h
    t = tests * par_question
    return {"bas": bas + t, "haut_sans_k": haut + t, "haut": haut * k + t, "tests": t}


def milliers(x):
    return f"{round(x):,}".replace(",", " ")


def ligne_provisoire(date, section, modele, type_tache, tache, appels, tours, depart, bas, haut_sans_k):
    return (f"{date} · {section} · {modele} · {type_tache} · {tache} · {milliers(appels)} / {A_COMPLETER} · "
            f"{milliers(tours)} / {A_COMPLETER} · {milliers(depart)} / {A_COMPLETER} · "
            f"{milliers(bas)} – {milliers(haut_sans_k)} · {A_COMPLETER} · r {A_COMPLETER}")


def provisoires(lignes, tache):
    """Indices des lignes provisoires (réel « à compléter ») de cette tâche."""
    return [i for i, l in enumerate(lignes)
            if A_COMPLETER in l and len(l.split("·")) >= 11 and l.split("·")[4].strip() == tache.strip()]


ENTETE_EN_COURS = ("# Coûts en cours (estimer.py --en-cours ; une ligne par tâche, effacée par --completer)\n"
                   "Format : tâche · réponses · appels · tokens · portions · date\n")


def lire_en_cours(lignes, tache):
    """Renvoie (indice, {réponses, appels, tokens, portions, repere}) de la ligne de cette tâche, ou (None, None).
    repere : (session, total, réponses, appels) de la dernière mesure exacte, ou None."""
    for i, l in enumerate(lignes):
        c = [x.strip() for x in l.split("·")]
        if len(c) in (6, 7) and c[0] == tache.strip() and not l.startswith(("#", "Format")):
            repere = None
            if len(c) == 7 and c[6].startswith("repère "):
                s, tot, rep, app = c[6][len("repère "):].rsplit("|", 3)
                repere = (s, rk.nombre(tot), rk.nombre(rep), rk.nombre(app))
            return i, {"reponses": rk.nombre(c[1]), "appels": rk.nombre(c[2]),
                       "tokens": rk.nombre(c[3]), "portions": rk.nombre(c[4]), "repere": repere}
    return None, None


def depuis_repere(m, session, d):
    """Mesure m de la session ramenée à ce qui est nouveau depuis la dernière mesure de cette même session
    (repère de la ligne d en cours) ; sinon m telle quelle (session neuve, donc après un /clear)."""
    r = d["repere"] if d else None
    if not r or r[0] != session or m["total"] < r[1]:
        return m["reponses"], m["appels"], m["total"]
    return m["reponses"] - r[2], m["appels"] - r[3], m["total"] - r[1]


def ajouter_en_cours(lignes, tache, reponses, appels, tokens, date, repere=None):
    """Renvoie (nouvelles lignes, ligne écrite) : ligne de la tâche créée ou additionnée.
    repere : (session, total, réponses, appels) de la mesure exacte qui vient d'être faite."""
    i, d = lire_en_cours(lignes, tache)
    if d:
        reponses, appels, tokens = reponses + d["reponses"], appels + d["appels"], tokens + d["tokens"]
        portions = d["portions"] + 1
    else:
        portions = 1
    ligne = (f"{tache.strip()} · {milliers(reponses)} · {milliers(appels)} · {milliers(tokens)} · "
             f"{milliers(portions)} · {date}")
    if repere:
        ligne += f" · repère {repere[0]}|{repere[1]}|{repere[2]}|{repere[3]}"
    if i is None:
        return lignes + [ligne], ligne
    return lignes[:i] + [ligne] + lignes[i + 1:], ligne


def completer(lignes, tache, appels_reels, tours_reels, contexte_fin, a_part=0, en_cours=None,
              contexte_debut=None, somme=None):
    """Renvoie (nouvelles lignes, ligne écrite) ; ValueError si la ligne provisoire n'est pas unique.
    en_cours : dict de lire_en_cours (portions d'avant un /clear), ajouté au réel, aux tours et aux appels.
    somme : somme exacte mesurée (mesurer.py) de la dernière portion, qui remplace le calcul à la main."""
    trouvees = provisoires(lignes, tache)
    if len(trouvees) != 1:
        raise ValueError(f"{len(trouvees)} ligne(s) provisoire(s) pour la tâche {tache!r} (attendu : 1)")
    i = trouvees[0]
    c = [x.strip() for x in lignes[i].split("·")]
    depart = rk.nombre(c[7])
    debut = depart if contexte_debut is None else contexte_debut
    haut = rk.nombre(re.split(r"\s[–-]\s", c[8])[-1])
    avant = en_cours["tokens"] if en_cours else 0
    portion = tours_reels * (debut + contexte_fin) / 2 if somme is None else somme
    reel = portion + avant + a_part
    if en_cours:
        appels_reels += en_cours["appels"]
        tours_reels += en_cours["reponses"]
    c[5] = c[5].replace(A_COMPLETER, milliers(appels_reels))
    c[6] = c[6].replace(A_COMPLETER, milliers(tours_reels))
    c[7] = c[7].replace(A_COMPLETER, milliers(contexte_fin))
    dont = ([f"{milliers(avant)} avant /clear"] if avant else []) + ([f"{milliers(a_part)} à part"] if a_part else [])
    c[9] = milliers(reel) + (f" (dont {', '.join(dont)})" if dont else "")
    c[10] = f"r = {rk.virgule(reel / haut)}"
    nouvelle = " · ".join(c)
    return lignes[:i] + [nouvelle] + lignes[i + 1:], nouvelle


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Fourchette de coût en tokens.")
    p.add_argument("--fichier", default=str(ICI / "estimations.md"))
    p.add_argument("--modele")
    p.add_argument("--type", dest="type_tache")
    p.add_argument("--tours", type=float)
    p.add_argument("--appels", type=float)
    p.add_argument("--lu", type=float, default=0)
    p.add_argument("--depart", type=float, default=DEPART_NEUVE)
    p.add_argument("--attente", type=float, default=0)
    p.add_argument("--session", action="append", default=[])
    p.add_argument("--tests", type=float, default=0)
    p.add_argument("--par-question", type=float, default=PAR_QUESTION)
    p.add_argument("--k", type=float)
    p.add_argument("--noter")
    p.add_argument("--completer")
    p.add_argument("--appels-reels", type=float)
    p.add_argument("--tours-reels", type=float)
    p.add_argument("--contexte-fin", type=float)
    p.add_argument("--a-part", type=float, default=0)
    p.add_argument("--contexte-debut", type=float)
    p.add_argument("--en-cours")
    p.add_argument("--reponses", type=float)
    p.add_argument("--fichier-en-cours", default=str(ICI / "couts-en-cours.md"))
    p.add_argument("--uuid", help="session à mesurer (défaut : la session qui lance la commande)")
    p.add_argument("--historique", help="fichier d'historique à mesurer (tests)")
    a = p.parse_args(argv)
    f = Path(a.fichier)
    fc = Path(a.fichier_en_cours)
    lignes_ec = fc.read_text(encoding="utf-8").splitlines() if fc.is_file() else ENTETE_EN_COURS.splitlines()

    def mesure():
        motifs = vm.verifier()
        if motifs:
            raise me.ErreurMesure("outil de mesure refusé par son contrôle (verifier_mesurer.py) : " + " ; ".join(motifs)
                                  + " ; prévenir la gardienne")
        jours = vm.anciennete_jours()
        if jours is None or jours > 2:
            print("Avertissement : le contrôle quotidien de l'outil de mesure n'a pas tourné depuis plus de 2 jours "
                  "(modele/verification-mesurer.md) ; prévenir la gardienne.")
        m = me.mesurer_session(a.uuid, a.historique)
        m["session"] = str(a.historique or a.uuid or os.environ.get(me.VARIABLE, ""))
        print(f"Mesure exacte : {m['reponses']} réponses, {m['appels']} appels, contexte de fin "
              f"{milliers(m['contexte_fin'])}, total {milliers(m['total'])} (dont sous-agents "
              f"{milliers(m['sous_agents'])})")
        return m

    if a.en_cours:
        if not f.is_file():
            print("Erreur : fichier d'estimations absent.")
            return 2
        if len(provisoires(f.read_text(encoding="utf-8").splitlines(), a.en_cours)) != 1:
            print(f"Erreur : pas de ligne provisoire unique pour la tâche {a.en_cours!r} dans {f.name} "
                  "(tâche sans estimation notée : rien à mesurer).")
            return 2
        repere = None
        if None in (a.reponses, a.contexte_debut, a.contexte_fin):
            try:
                m = mesure()
            except me.ErreurMesure as e:
                print(f"Erreur de mesure : {e}. En secours : --reponses, --contexte-debut, --contexte-fin.")
                return 2
            reponses, appels, portion = depuis_repere(m, m["session"], lire_en_cours(lignes_ec, a.en_cours)[1])
            repere = (m["session"], m["total"], m["reponses"], m["appels"])
        else:
            reponses, appels = a.reponses, a.appels or 0
            portion = a.reponses * (a.contexte_debut + a.contexte_fin) / 2
        date = datetime.date.today().strftime("%d/%m/%Y")
        lignes_ec, ligne = ajouter_en_cours(lignes_ec, a.en_cours, reponses, appels, portion, date, repere)
        fc.write_text("\n".join(lignes_ec) + "\n", encoding="utf-8")
        print(f"Portion : {milliers(portion)} ; coût en cours : {ligne}")
        return 0

    if a.completer:
        if not f.is_file():
            print("Erreur : fichier d'estimations absent.")
            return 2
        somme = None
        appels_r, tours_r, fin = a.appels_reels, a.tours_reels, a.contexte_fin
        i_ec, en_cours = lire_en_cours(lignes_ec, a.completer)
        if None in (appels_r, tours_r, fin):
            try:
                m = mesure()
            except me.ErreurMesure as e:
                print(f"Erreur de mesure : {e}. En secours : --appels-reels, --tours-reels, --contexte-fin.")
                return 2
            tours_r, appels_r, somme = depuis_repere(m, m["session"], en_cours)
            fin = m["contexte_fin"]
        try:
            lignes, nouvelle = completer(f.read_text(encoding="utf-8").splitlines(), a.completer,
                                         appels_r, tours_r, fin, a.a_part, en_cours, a.contexte_debut, somme)
        except ValueError as e:
            print(f"Erreur : {e}")
            return 2
        f.write_text("\n".join(lignes) + "\n", encoding="utf-8")
        print(f"Ligne complétée : {nouvelle}")
        if i_ec is not None:
            fc.write_text("\n".join(lignes_ec[:i_ec] + lignes_ec[i_ec + 1:]) + "\n", encoding="utf-8")
            print(f"Coût en cours effacé de {fc.name}.")
        return 0

    if None in (a.modele, a.type_tache, a.tours, a.appels):
        print("Erreur : --modele, --type, --tours et --appels sont requis.")
        return 2
    try:
        sessions = [lire_session(s) for s in a.session]
    except ValueError as e:
        print(f"Erreur : {e}")
        return 2

    if a.k is not None:
        k, source = a.k, "donné"
    else:
        kt = k_type(f.read_text(encoding="utf-8").splitlines(), a.type_tache) if f.is_file() else None
        if kt:
            k, source = kt[0], f"type « {a.type_tache} », {kt[1]} mesures"
        else:
            k, source = k_modele(a.modele), "modèle (moins de 5 mesures pour ce type)"

    principale = {"tours": a.tours, "appels": a.appels, "lu": a.lu, "depart": a.depart, "attente": a.attente}
    e = estimer(principale, sessions, a.tests, a.par_question, k)
    b, h, moyen = session(**principale)
    print(f"Session principale : contexte moyen {milliers(moyen)} · bas {milliers(b)} · haut sans k {milliers(h)}")
    for s in sessions:
        b, h, moyen = session(s["tours"], s["appels"], s["lu"], s["depart"])
        print(f"Session {s['nom']} : contexte moyen {milliers(moyen)} · bas {milliers(b)} · haut sans k {milliers(h)}")
    if e["tests"]:
        print(f"Tests à part : {milliers(e['tests'])}")
    print(f"Fourchette : {milliers(e['bas'])} – {milliers(e['haut'])} (haut sans k {milliers(e['haut_sans_k'])} ; "
          f"k = {rk.virgule(k)}, {source})")
    code = 0
    if a.depart > SEUIL_CONTEXTE:
        print(f"Alerte : contexte de départ {milliers(a.depart)} > {milliers(SEUIL_CONTEXTE)} : "
              "/clear ou délégation avant l'opération.")
        code = 1
    if a.noter:
        if "|" not in a.noter:
            print("Erreur : --noter attend « section|tâche ».")
            return 2
        section, tache = (x.strip() for x in a.noter.split("|", 1))
        date = datetime.date.today().strftime("%d/%m/%Y")
        # appels et tours : session principale seulement ; sessions déléguées et tests se mesurent à part (--a-part)
        ligne = ligne_provisoire(date, section, a.modele, a.type_tache, tache, a.appels, a.tours + a.attente,
                                 a.depart, e["bas"], e["haut_sans_k"])
        saut = ""
        if f.is_file() and f.stat().st_size:
            with f.open("rb") as entree:
                entree.seek(-1, 2)
                saut = "" if entree.read(1) == b"\n" else "\n"
        with f.open("a", encoding="utf-8") as sortie:
            sortie.write(saut + ligne + "\n")
        print(f"Ligne provisoire ajoutée : {ligne}")
        print("OBLIGATOIRE en fin de travail (coût réel), dans la session qui a travaillé :\n"
              f'  python "{ICI / "estimer.py"}" --completer "{tache}" [--a-part <tokens des tests lancés à part>]\n'
              f'Avant chaque /clear : python "{ICI / "estimer.py"}" --en-cours "{tache}"')
    return code


if __name__ == "__main__":
    sys.exit(main())
