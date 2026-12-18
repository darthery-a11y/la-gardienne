"""Ligne de commande `ia`. Voir MODE-EMPLOI.md."""
import argparse
import contextlib
import os
import datetime as dt
import sys
import time
from pathlib import Path

from . import (AUCUN_SERVICE, ENTREE_INVALIDE, ERREUR, OK, USAGE, AucunService, EntreeInvalide, ErreurIA, RefusClasse,
               plafond, taches)
from .cles import filtrer
from .compteurs import Compteurs, jour_du_service
from .entrees import convertir, lire_texte
from .fichiers import ecrire_nouveau, place, remplacer
from .journal import Journal, nouvel_id
from .reglages import charger

CLASSES_PAR_TACHE = {"demander": "AB", "contredire": "AB", "classer": "AB", "lire-page": "A", "transcrire": "A",
                     "regarder": "A", "convertir": "ABC",
                     "image": "A", "voix": "A", "sous-titres": "A", "controle-voix": "A",
                     "controle-image": "A"}


class Analyseur(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"ia : {message}", file=sys.stderr)
        sys.exit(USAGE)


def analyseur():
    p = Analyseur(prog="ia", description="Envoie une tâche vers une IA gratuite (voir MODE-EMPLOI.md).")
    s = p.add_subparsers(dest="tache", required=True, parser_class=Analyseur)

    def consigne(sp, requise=False, nom="--consigne", aide=None):
        # --consigne-fichier : texte sur plusieurs lignes, lu en UTF-8 (ia.cmd coupe un argument au premier saut de ligne)
        g = sp.add_mutually_exclusive_group(required=requise)
        g.add_argument(nom, dest=nom[2:], help=aide)
        g.add_argument("--consigne-fichier", dest="consigne_fichier",
                       help=f"fichier texte UTF-8 qui tient lieu de {nom} (plusieurs lignes possibles)")

    def avec_classe(sp):
        sp.add_argument("--classe", choices=["A", "B", "C"], help="A public, B personnel nettoyable, C sensible (refusé)")
        sp.add_argument("--sortie", help="fichier où écrire le résultat")
        sp.add_argument("--modele", help="imposer un seul modèle de services.toml (sans bascule)")
        return sp

    d = avec_classe(s.add_parser("demander", help="poser une question, avec un texte fourni ou non"))
    consigne(d, requise=True)
    d.add_argument("--entree")
    d.add_argument("--texte")
    d.add_argument("--difficile", action="store_true")

    c = avec_classe(s.add_parser("contredire", help="objections de deux modèles de familles différentes"))
    c.add_argument("--entree")
    c.add_argument("--texte")
    consigne(c)

    l = avec_classe(s.add_parser("lire-page", help="répondre d'après une page web, citations vérifiées"))
    l.add_argument("--url", required=True)
    consigne(l, requise=True, nom="--question")

    k = avec_classe(s.add_parser("classer", help="classer un fichier ligne par ligne"))
    consigne(k, requise=True)
    k.add_argument("--entree", required=True)
    k.add_argument("--lot", type=int, default=25)

    t = avec_classe(s.add_parser("transcrire", help="transcription horodatée d'un fichier audio"))
    t.add_argument("--entree", required=True)
    t.add_argument("--langue", default="fr")

    r = avec_classe(s.add_parser("regarder", help="décrire une vidéo (fichier ou lien YouTube public)"))
    r.add_argument("--entree", required=True)
    consigne(r, requise=True)
    r.add_argument("--double", action="store_true",
                   help="deux lectures par deux modèles vidéo ; valeurs décisives concordantes ou à confirmer (2 appels)")

    v = s.add_parser("convertir", help="Word, PDF, Excel, PowerPoint ou HTML en texte, en local (rien ne sort du PC)")
    v.add_argument("--entree", required=True)
    v.add_argument("--sortie", help="fichier où écrire le texte")
    v.add_argument("--classe", choices=["A", "B", "C"], help="facultatif : toutes les classes sont admises")

    im = avec_classe(s.add_parser("image", help="image PNG (FLUX.1 schnell sur Cloudflare), format vertical par défaut"))
    consigne(im, requise=True, aide="description de l'image, en anglais de préférence")
    im.add_argument("--format", default="9:16", choices=["9:16", "16:9", "1:1", "4:5"], dest="format_")
    im.add_argument("--agrandir", action="store_true", help="agrandir à 1080 px de large (1920 de haut en 9:16)")
    im.add_argument("--pas", type=int, default=4, help="étapes de calcul, 1 à 8 (défaut 4)")
    im.add_argument("--controle", action="store_true",
                    help="faire inspecter l'image par Gemini et la refaire tant qu'un défaut grave reste")
    im.add_argument("--essais", type=int, default=3, help="avec --controle : images générées au plus (1 à 5, défaut 3)")
    im.add_argument("--garder-essais", action="store_true", help="avec --controle : garder aussi chaque essai")
    im.add_argument("--simple", action="store_true",
                    help="avec --controle : un seul avis (par défaut, deux modèles d'analyse, défauts réunis)")
    im.add_argument("--liste", action="store_true",
                    help="avec --controle : avec la liste des pièces attendues (lot C7, en essai : non retenue par défaut)")

    ci = avec_classe(s.add_parser("controle-image", help="chercher les défauts d'une image (Gemini), verdict JSON"))
    ci.add_argument("--entree", required=True, help="image PNG, JPEG ou WebP")
    consigne(ci, requise=True, aide="ce que l'image doit montrer (sa consigne d'origine)")
    ci.add_argument("--simple", action="store_true", help="un seul avis (par défaut, deux modèles, défauts réunis)")
    ci.add_argument("--liste", action="store_true",
                    help="avec la liste des pièces attendues (lot C7, en essai : non retenue par défaut)")

    vx = avec_classe(s.add_parser("voix", help="lire un texte français à voix haute (Gemini TTS), fichier WAV"))
    vx.add_argument("--texte")
    vx.add_argument("--entree", help="fichier texte à lire")
    vx.add_argument("--voix", default="Kore", dest="voix_", help="nom de voix (voir --liste)")
    vx.add_argument("--style", help="ton de lecture, ex. « calme et chaleureux »")
    vx.add_argument("--liste", action="store_true", help="lister les voix disponibles en français")
    vx.add_argument("--local", action="store_true", help="voix produite sur le PC (étape C4 : pas encore disponible)")

    st = avec_classe(s.add_parser("sous-titres", help="sous-titres SRT et ASS calés au mot près (Groq Whisper)"))
    st.add_argument("--entree", required=True, help="fichier audio ou vidéo")
    st.add_argument("--script", help="texte exact : les mots affichés viennent du script, les heures de l'audio")
    st.add_argument("--mots", type=int, default=4, help="mots par ligne au plus (défaut 4)")
    st.add_argument("--caracteres", type=int, default=24, help="caractères par ligne au plus (défaut 24)")
    st.add_argument("--duree", type=float, default=2.5, help="durée d'une ligne au plus, en secondes (défaut 2,5)")
    st.add_argument("--langue", default="fr")

    cv = avec_classe(s.add_parser("controle-voix", help="écarts entre une voix enregistrée et son script"))
    cv.add_argument("--audio", required=True)
    cv.add_argument("--script", required=True, help="fichier texte du script")
    cv.add_argument("--langue", default="fr")

    s.add_parser("etat", help="quotas restants aujourd'hui")
    b = s.add_parser("bilan", help="synthèse du journal")
    b.add_argument("--depuis", default="30j")
    n = s.add_parser("noter", help="noter l'utilité d'un appel")
    n.add_argument("identifiant")
    n.add_argument("note", choices=["utile", "partiel", "inutile"])
    return p


def resoudre_consigne(a):
    """Remplit --consigne (ou --question) depuis --consigne-fichier, et refuse une consigne coupée par ia.cmd.

    cmd.exe arrête la ligne de commande au premier saut de ligne d'un argument : Python ne reçoit que la première
    ligne de la consigne, et rien des arguments suivants. ia.cmd transmet sa ligne de commande complète dans
    IA_LIGNE_CMD ; si elle contient un saut de ligne, la consigne reçue est tronquée : refus avant tout appel."""
    champ = "question" if a.tache == "lire-page" else "consigne"
    ligne = os.environ.get("IA_LIGNE_CMD", "")
    if "\n" in ligne or "\r" in ligne:
        recu = getattr(a, champ, None)
        raise EntreeInvalide(
            "argument tronqué : un argument contient un saut de ligne, et ia.cmd s'arrête à la première ligne "
            "(les arguments suivants sont perdus aussi)"
            + (f" ; --{champ} reçue : « {recu[:60]} »" if recu else "")
            + ". Rien n'a été envoyé. Passer la consigne par --consigne-fichier (fichier UTF-8), "
            "un long texte par --entree, ou tout mettre sur une seule ligne.")
    fichier = getattr(a, "consigne_fichier", None)
    if fichier:
        p = Path(fichier)
        if not p.is_file():
            raise EntreeInvalide(f"--consigne-fichier : fichier introuvable : {fichier}")
        texte = p.read_text(encoding="utf-8-sig").strip()
        if not texte:
            raise EntreeInvalide(f"--consigne-fichier : fichier vide : {fichier}")
        setattr(a, champ, texte)


def verifier_classe(tache, classe, reg):
    if not classe:
        raise RefusClasse("--classe est obligatoire (A public, B personnel nettoyable, C sensible).")
    if classe == "C":
        raise RefusClasse("classe C : ces données ne partent jamais vers une IA gratuite. Traiter par Claude ou en local.")
    if classe not in CLASSES_PAR_TACHE[tache]:
        raise RefusClasse(f"la tâche {tache} n'admet que la classe A (contenu public).")
    if classe == "B" and not reg.classe_B_ouverte:
        raise RefusClasse("classe B fermée : le nettoyeur n'a pas atteint ses seuils de test (services.toml, "
                          "classe_B_ouverte = false). Traiter par Claude.")


def appliquer_plafond(classe, reg, mesure):
    """Plafond de la section qui appelle (ia/plafond.py). Allumé : refus code 3 ; éteint : trace au journal seulement.
    Rend True si la seconde passe du nettoyeur doit bloquer un appel déclaré A."""
    try:
        d = plafond.decider(classe, refusees=reg.sections_refusees)
    except Exception as e:   # contrôle en panne : refus, jamais un envoi
        d = plafond.Decision("inconnu", refus=f"appel refusé : contrôle du plafond en erreur ({type(e).__name__}).")
    if not reg.plafond_actif:
        mesure["plafond"] = "éteint, aurait décidé : " + d.journal()
        return False
    mesure["plafond"] = d.journal()
    if d.refus:
        raise RefusClasse(d.refus)
    return d.seconde_passe_A


def rendre(texte, reg, ident, sortie=None):
    if sortie:   # chemin imposé : remplacé en une opération (à chaque session son chemin)
        remplacer(sortie, texte)
        return f"Résultat écrit dans {sortie} ({len(texte)} caractères)."
    if len(texte) > reg.sortie_max:   # fichier neuf, jamais écrasé, même pour deux appels dans la même seconde
        chemin = ecrire_nouveau(reg.dossier_prive / "sorties" / f"{ident}.txt", texte)
        return f"Résultat long ({len(texte)} caractères) écrit dans {chemin}"
    return texte


def principal(argv=None):
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8")
    a = analyseur().parse_args(argv)
    try:
        resoudre_consigne(a)
    except EntreeInvalide as e:
        print(f"ia : {e}", file=sys.stderr)
        return e.code
    reg = charger()
    journal = Journal(reg.dossier_prive / "journal.jsonl")
    cpt = Compteurs(reg.dossier_prive / "compteurs.sqlite")

    if a.tache == "etat":
        print(etat(reg, cpt))
        return OK
    if a.tache == "bilan":
        jours = int("".join(ch for ch in a.depuis if ch.isdigit()) or 30)
        print(journal.bilan(jours))
        return OK
    if a.tache == "noter":
        if a.identifiant not in journal.ids():
            print(f"ia : identifiant inconnu : {a.identifiant}", file=sys.stderr)
            return USAGE
        journal.ecrire(type="note", id=a.identifiant, note=a.note)
        return OK

    if a.tache == "voix" and a.liste:
        from .medias import liste_voix
        print(filtrer(liste_voix(reg)))
        return OK

    ident = nouvel_id()
    a.ident = ident
    t0 = time.time()
    mesure = {"id": ident, "tache": a.tache, "classe": a.classe}
    try:
        if a.tache != "convertir":   # conversion locale : rien ne sort du PC, toutes les classes
            verifier_classe(a.tache, a.classe, reg)
            seconde_passe_A = appliquer_plafond(a.classe, reg, mesure)
        else:
            seconde_passe_A = False
        ctx = taches.Contexte(reg, cpt, seconde_passe_A=seconde_passe_A)
        if getattr(a, "modele", None):
            if a.modele in reg.retires:
                raise ErreurIA(f"modèle retiré : {a.modele} ({reg.retires[a.modele]})")
            if a.modele not in reg.modeles:
                raise ErreurIA(f"modèle inconnu : {a.modele} (voir ia etat)")
            ctx.force = a.modele
        with contextlib.ExitStack() as pile:
            if (a.classe == "B" or seconde_passe_A) and a.tache != "convertir":
                # Le modèle de détection prend environ 2,9 Go par processus : au plus N appels en classe B à la fois,
                # les suivants attendent leur tour (verrous dans le dossier privé).
                n = reg.classe_B_simultanes
                pile.enter_context(place([reg.dossier_prive / f"classe-B-{k}.verrou" for k in range(1, n + 1)],
                                         delai=900, pas=0.5))
                from .nettoyeur import Nettoyeur
                ctx.nettoyeur = Nettoyeur(reg.dossier_prive / "noms.txt", seuil=reg.seuil_detection)
            for champ in ("consigne", "question", "texte", "description", "paroles"):   # textes de toutes les tâches A
                valeur = getattr(a, champ, None)
                if isinstance(valeur, str):
                    ctx.controle_A(a.classe, valeur)
            res, entree_car = executer_tache(a, ctx)
        texte = rendre(res.texte, reg, ident, getattr(a, "sortie", None))
        modeles = [t.modele for t in res.trajets if t.modele]
        journal.ecrire(**mesure, **{k: v for k, v in res.mesures.items() if v is not None},
                       service=",".join(sorted({reg.modeles[m]["fournisseur"] for m in modeles})),
                       modele=",".join(modeles), duree=round(time.time() - t0, 2), entree_car=entree_car,
                       sortie_car=len(res.texte), statut="ok", code=OK, masques=ctx.masques,
                       bascules=[f"{n} : {motif_court(m)}" for t in res.trajets for n, m in t.bascules],
                       ecartes=len([1 for t in res.trajets for _ in t.ecartes]))
        print(filtrer(texte))
        bascules = [f"{n} ({motif_court(m)})" for t in res.trajets for n, m in t.bascules]
        pied = f"— {', '.join(modeles) or 'local'} ; id {ident}"
        if bascules:
            pied += f" ; bascule depuis {', '.join(bascules)}"
        print(pied)
        return OK
    except ErreurIA as e:
        statut = {3: "refus", 4: "aucun_service", 5: "bloque", 6: "entree"}.get(e.code, "erreur")
        if isinstance(e, AucunService):
            # raison de chaque service écarté ou refusé : catégorie et code, sans contenu (comme pour les bascules)
            mesure["refus"] = [f"{n} : {motif_court(m)}" for t in e.trajets for n, m in t.ecartes + t.bascules]
        journal.ecrire(**mesure, duree=round(time.time() - t0, 2), statut=statut, code=e.code)
        print(filtrer(f"ia : {e}"), file=sys.stderr)
        return e.code
    except Exception as e:  # rien ne doit fuiter, pas même une clé dans une trace
        journal.ecrire(**mesure, duree=round(time.time() - t0, 2), statut="erreur", code=ERREUR)
        print(filtrer(f"ia : erreur inattendue : {type(e).__name__} : {e}"), file=sys.stderr)
        return ERREUR


def motif_court(motif):
    """Motif de bascule pour le journal : catégorie et code seulement, jamais le message du service
    (qui pourrait citer l'entrée)."""
    import re
    if "réponse non conforme" in motif:
        return "réponse non conforme"
    cat = motif.split(" : ")[0]
    code = re.search(r"\b([45]\d{2})\b", motif)
    return f"{cat} {code.group(1)}" if code and code.group(1) not in cat else cat


def executer_tache(a, ctx):
    if a.tache == "demander":
        entree = lire_texte(a.entree, a.texte) if (a.entree or a.texte) else ""
        return taches.demander(ctx, a.classe, a.consigne, entree, a.difficile), len(entree) + len(a.consigne)
    if a.tache == "contredire":
        entree = lire_texte(a.entree, a.texte)
        return taches.contredire(ctx, a.classe, entree, a.consigne), len(entree)
    if a.tache == "lire-page":
        return taches.lire_page(ctx, a.url, a.question), len(a.question)
    if a.tache == "classer":
        lignes = lire_texte(a.entree).splitlines()
        impose = bool(a.sortie)
        sortie = Path(a.sortie) if impose else Path(a.entree).with_suffix(".classe.tsv")
        a.sortie = None  # le résultat court reste affiché ; le fichier détaillé est `sortie`
        return (taches.classer(ctx, a.classe, a.consigne, lignes, sortie, lot=a.lot, remplacer=impose),
                sum(map(len, lignes)))
    if a.tache == "transcrire":
        p = Path(a.entree)
        impose = bool(a.sortie)
        sortie = Path(a.sortie) if impose else p.with_suffix(".transcription.txt")
        a.sortie = None
        return (taches.transcrire(ctx, p, sortie, a.langue, remplacer=impose),
                p.stat().st_size if p.exists() else 0)
    if a.tache == "convertir":
        texte = convertir(a.entree)
        return taches.Resultat(texte), Path(a.entree).stat().st_size
    if a.tache == "regarder":
        return taches.regarder(ctx, a.entree, a.consigne, double=a.double), 0
    if a.tache == "sous-titres":
        from . import sous_titres as st
        p = Path(a.entree)
        impose = bool(a.sortie)
        base = Path(a.sortie).with_suffix("") if impose else p.with_suffix("")
        a.sortie = None   # fichiers écrits par la tâche (.srt, .ass, .mots.tsv) ; seul le message s'affiche
        script = lire_texte(a.script) if a.script else None
        reglage = st.Reglage(mots=a.mots, caracteres=a.caracteres, duree=a.duree)
        return (st.sous_titres(ctx, p, base, reglage, script, a.langue, remplacer=impose),
                p.stat().st_size if p.exists() else 0)
    if a.tache == "controle-voix":
        from . import sous_titres as st
        p = Path(a.audio)
        return st.controle_voix(ctx, p, lire_texte(a.script), a.langue), p.stat().st_size if p.exists() else 0
    if a.tache == "controle-image":
        from .controle_image import controle_image
        p = Path(a.entree)
        return controle_image(ctx, p, a.consigne, not a.simple, a.liste), p.stat().st_size if p.exists() else 0
    if a.tache in ("image", "voix"):
        from . import medias
        impose = bool(a.sortie)
        ext = "png" if a.tache == "image" else "wav"
        sortie = Path(a.sortie) if impose else Path.cwd() / f"{a.tache}-{a.ident}.{ext}"
        a.sortie = None   # le fichier est écrit par la tâche ; seul le message s'affiche
        if a.tache == "image" and a.controle:
            from .controle_image import image_controlee
            return (image_controlee(ctx, a.consigne, sortie, a.format_, a.agrandir, a.pas, a.essais, remplacer=impose,
                                    garder_essais=a.garder_essais, double=not a.simple, liste=a.liste),
                    len(a.consigne))
        if a.tache == "image":
            if a.essais != 3 or a.garder_essais or a.simple or a.liste:
                from . import EntreeInvalide
                raise EntreeInvalide("--essais, --garder-essais, --simple et --liste vont avec --controle")
            return (medias.image(ctx, a.consigne, sortie, a.format_, a.agrandir, a.pas, remplacer=impose),
                    len(a.consigne))
        texte = "" if a.local else lire_texte(a.entree, a.texte)
        return medias.voix(ctx, texte, sortie, a.voix_, a.style, a.local, remplacer=impose), len(texte)
    raise ValueError(a.tache)


def etat(reg, cpt):
    lignes = ["Modèle | utilisés aujourd'hui / quota | état"]
    maintenant = time.time()
    for nom, m in reg.modeles.items():
        f = reg.fournisseurs[m["fournisseur"]]
        jour = jour_du_service(f.get("remise_a_zero", "UTC"), maintenant)
        n = cpt.compte_jour(nom, jour)
        quota = m.get("par_jour") or 0
        q = f"{n} / {quota}" if quota else f"{n} / non compté"
        p = cpt.pause(nom, maintenant)
        e = f"en pause jusqu'à {dt.datetime.fromtimestamp(p):%d/%m %H:%M}" if p else "disponible"
        lignes.append(f"{nom} | {q} | {e}")
    lignes.append("Cloudflare : quota commun de 10 000 unités par jour, non compté localement.")
    lignes.append(f"Classe B : {'ouverte' if reg.classe_B_ouverte else 'fermée (verrou du nettoyeur)'}.")
    return "\n".join(lignes)


if __name__ == "__main__":
    sys.exit(principal())
