"""Contrôle d'image (lot C, étapes 6 et 7) : `ia controle-image` et `ia image --controle`.

Lot C7 (option --liste, non retenue par défaut après mesure) : avant l'analyse, un modèle de texte (groupe `liste_pieces`) dresse la liste des éléments que chaque objet
de la consigne doit comporter (gardée dans `pieces.json` du dossier privé) ; l'analyse vérifie chaque élément.
Le contexte voulu par la consigne (fond blanc, studio, style) est transmis pour ne pas être signalé comme défaut.

Un modèle Gemini qui lit les images reçoit l'image, la consigne d'origine et une liste de défauts à chercher ;
il rend un verdict JSON. `image_controlee` génère, contrôle et refait l'image tant qu'un défaut grave reste,
N fois au plus, et garde la meilleure. Classe A seulement (image et consigne destinées à être publiées).
"""
import json
import re
import shutil
import tempfile
from pathlib import Path

from . import AucunService, EntreeInvalide, ErreurRequete, clients
from .routage import executer
from .taches import Resultat

GRAVITES = ("grave", "moyen", "mineur")
DELAI_ANALYSE = 120   # s, appel entier ; au-delà, service suivant (journal : « délai dépassé »)
POIDS = {"grave": 100, "moyen": 10, "mineur": 1}   # classement des essais : le moins de défauts graves d'abord

DEFAUTS_A_CHERCHER = [
    "pièces en trop, en double ou manquantes (ex. : pédale, roue, corde, doigt, pied de meuble)",
    "objet technique ou mécanique incohérent (pièces mal reliées, qui ne peuvent pas fonctionner, "
    "deux systèmes incompatibles réunis, ex. frein à disque et frein à patins sur la même roue)",
    "mains et doigts (nombre, forme, prise d'un objet)",
    "membres et corps (nombre, articulations, proportions)",
    "texte illisible, déformé ou faux",
    "physique impossible (objet qui flotte, ombre ou reflet incohérent, perspective impossible)",
    "écart avec la consigne (élément demandé absent, couleur ou style différent, élément non demandé gênant)",
]
PHYSIQUE_SANS_SUPPORT = "physique impossible (ombre ou reflet incohérent, perspective impossible)"

# Contexte voulu (lot C7) : ce que la consigne demande exprès n'est pas un défaut. (expression, phrase pour le modèle)
CONTEXTES_VOULUS = [
    (r"white background|plain background|isolated|fond (blanc|uni)|sur fond",
     "fond uni voulu : l'objet est isolé, sans sol ni support ; ne pas signaler qu'il flotte ni qu'il manque un support"),
    (r"studio",
     "éclairage de studio voulu : lumière douce, ombre légère ou absente"),
    (r"minimalis",
     "rendu minimaliste voulu : surfaces lisses et détails simplifiés acceptés, mais les pièces qui font fonctionner "
     "l'objet restent attendues"),
    (r"watercolou?r|aquarelle|flat vector|vectoriel|illustration|cartoon|dessin",
     "style d'illustration voulu : aplats, contours simplifiés, ciel ou fond peu détaillé ne sont pas des défauts"),
    (r"pastel|soft colou?rs|couleurs douces",
     "couleurs douces voulues : faible contraste et teintes uniformes ne sont pas des défauts"),
]
STATUTS = ("present", "non_visible", "absent", "double", "mal_place", "incoherent")
SANS_DEFAUT = ("present", "non_visible")   # non visible = caché ou hors cadre : pas un défaut (essai 2 du lot C7)
VERSION_PIECES = 2   # forme de la liste ; un cache d'une autre version est ignoré
GRAVITE_STATUT = {"absent": "grave", "double": "grave", "incoherent": "grave", "mal_place": "moyen"}

SYSTEME = (
    "Tu es un contrôleur qualité exigeant pour des images produites par une IA. Examine l'image pièce par pièce, "
    "en particulier chaque mécanisme, et cherche les défauts de la liste fournie. Ne signale que ce qui est visible ; "
    "un choix de style (dessin simplifié, couleurs) n'est pas un défaut s'il respecte la consigne. "
    "Gravité : « grave » = défaut qu'un spectateur attentif remarque et qui rend l'image fausse ou inutilisable "
    "(pièce manquante ou impossible, main déformée, texte faux) ; « moyen » = visible mais secondaire ; "
    "« mineur » = détail. Réponds uniquement en JSON, en français, sous la forme : "
    '{"defauts": [{"categorie": "...", "gravite": "grave|moyen|mineur", "description": "une phrase", '
    '"correction_en": "short English phrase to add to the image prompt to avoid this defect"}], '
    '"resume": "une phrase"}. Liste vide si l\'image est correcte.'
)
SYSTEME_VOULU = " Ce que la consigne demande exprès (fond, éclairage, style, cadrage, objet isolé) n'est jamais un défaut."
SYSTEME_PIECES = (
    " Une liste de contrôle est fournie : vérifie chaque élément un par un sur l'image, exemplaire par exemplaire "
    "(ex. : roue avant, puis roue arrière), sans supposer qu'une pièce est là parce qu'elle devrait l'être. "
    'Ajoute au JSON la clé "pieces" : [{"objet": "...", "piece": "...", "statut": "present|non_visible|absent|double|'
    'mal_place|incoherent", "gravite": "grave|moyen|mineur", "detail": "ce que tu vois à cet endroit précis", '
    '"correction_en": "short English phrase"}], un élément par ligne de la liste. « present » seulement si tu vois '
    "cet exemplaire-là à sa position (le frein avant ne prouve pas le frein arrière) ; « absent » si l'endroit où il "
    "devrait être est visible et vide ; « non_visible » s'il est caché par une autre pièce ou hors du cadre. "
    "Ne répète pas dans « defauts » un problème déjà noté dans « pieces »."
)
SYSTEME_LISTE = (
    "Tu prépares le contrôle qualité d'une image produite par une IA. À partir de sa consigne, repère seulement les "
    "objets techniques dont la structure se vérifie pièce par pièce : machine, véhicule, instrument, appareil, outil, "
    "meuble. Jamais d'animal, de personne, de plante, de paysage, ni de bâtiment ou de décor vu de loin. Pour chacun, "
    "liste les éléments visibles qu'un objet de ce type doit comporter, UNE LIGNE PAR EXEMPLAIRE, nommé par sa "
    "position (ex. : « frein de la roue avant », « frein de la roue arrière », « pédale gauche », « pédale droite » ; "
    "jamais « freins : 2 »), avec la règle de cohérence utile (ex. : frein à disque = disque + étrier, sans patins sur "
    "la jante). 4 à 20 lignes par objet, seulement ce qu'un spectateur peut vérifier ; pas de couleur ni de style. "
    'Réponds uniquement en JSON, en français : {"objets": [{"type": "mots exacts de la consigne qui nomment l\'objet, '
    'en minuscules", "pieces": [{"nom": "...", "nombre": "1", "position": "...", "coherence": "..."}]}]}. '
    "Liste vide si aucun objet technique."
)


def contexte_voulu(consigne):
    """Phrases du contexte voulu tirées de la consigne (sans appel)."""
    c = (consigne or "").lower()
    return [phrase for expr, phrase in CONTEXTES_VOULUS if re.search(expr, c)]


def message(consigne, voulu=(), objets=None):
    isole = any(p.startswith("fond uni") for p in voulu)
    defauts = [PHYSIQUE_SANS_SUPPORT if isole and d.startswith("physique") else d for d in DEFAUTS_A_CHERCHER]
    texte = f"Consigne d'origine de l'image :\n{consigne}\n\n"
    if voulu:
        texte += "Voulu exprès par la consigne (pas des défauts) :\n" + "\n".join(f"- {p}" for p in voulu) + "\n\n"
    texte += "Défauts à chercher :\n" + "\n".join(f"- {d}" for d in defauts)
    if objets:
        texte += "\n\nListe de contrôle (vérifier chaque élément) :"
        for o in objets:
            texte += f"\n{o['type']} :"
            for p in o["pieces"]:
                texte += "\n- " + " ; ".join(str(p[k]) for k in ("nom", "nombre", "position", "coherence") if p.get(k))
    return texte


# ------------------------------------------------------------------ liste de pièces (lot C7), avec cache local

def _norme(texte):
    return " ".join(re.findall(r"[\w-]+", (texte or "").lower()))


def lire_liste(texte):
    """Texte du modèle -> [{"type", "pieces": [...]}]. ValueError si le JSON n'a pas la forme attendue."""
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", (texte or "").strip())
    d = json.loads(t[t.find("{"): t.rfind("}") + 1])
    if not isinstance(d, dict) or not isinstance(d.get("objets"), list):
        raise ValueError("forme inattendue")
    objets = []
    for o in d["objets"]:
        if not isinstance(o, dict) or not _norme(o.get("type")) or not isinstance(o.get("pieces"), list):
            continue
        pieces = []
        for p in o["pieces"]:
            if isinstance(p, dict) and str(p.get("nom", "")).strip():
                pieces += _exemplaires({k: str(p.get(k, "")).strip() for k in ("nom", "nombre", "position", "coherence")})
        if pieces:
            objets.append({"type": _norme(o["type"]), "pieces": pieces[:25]})
    return objets


def _exemplaires(p):
    """Une ligne par exemplaire : « frein ; 2 » devient deux lignes (1 sur 2, 2 sur 2), au cas où le modèle regroupe."""
    m = re.fullmatch(r"(\d+)", p.get("nombre", ""))
    n = int(m.group(1)) if m else 1
    if not 2 <= n <= 6:
        return [p]
    return [dict(p, nom=f"{p['nom']} ({k} sur {n})", nombre="1") for k in range(1, n + 1)]


class CachePieces:
    """Fichier JSON du dossier privé : {"types": {type: pieces}, "consignes": {consigne normée: [types]}}."""

    def __init__(self, chemin):
        self.chemin = Path(chemin)
        try:
            self.d = json.loads(self.chemin.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.d = {}
        if not isinstance(self.d, dict) or self.d.get("version") != VERSION_PIECES:
            self.d = {}   # ancienne forme de liste : ignorée, réécrite au prochain appel
        self.d["version"] = VERSION_PIECES
        self.d.setdefault("types", {})
        self.d.setdefault("consignes", {})

    def chercher(self, consigne):
        """Objets connus pour cette consigne, ou None s'il faut demander au modèle.
        Consigne déjà vue : sa liste (même vide). Sinon, types du cache nommés dans la consigne (mots entiers)."""
        c = _norme(consigne)
        if c in self.d["consignes"]:
            types = self.d["consignes"][c]
        else:
            types = [t for t in self.d["types"] if re.search(rf"(?<![\w-]){re.escape(t)}(?![\w-])", c)]
            if not types:
                return None
        return [{"type": t, "pieces": self.d["types"][t]} for t in types if t in self.d["types"]]

    def garder(self, consigne, objets):
        for o in objets:
            self.d["types"][o["type"]] = o["pieces"]
        self.d["consignes"][_norme(consigne)] = [o["type"] for o in objets]
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        self.chemin.write_text(json.dumps(self.d, ensure_ascii=False, indent=1), encoding="utf-8")


def liste_pieces(ctx, consigne):
    """Rend (objets, source, mesures, trajets) ; source = « cache », « modèle » ou « indisponible ».
    Sans groupe `liste_pieces` dans services.toml : pas de liste (contrôle comme avant)."""
    ordre = ctx.reg.ordre("liste_pieces")   # --modele impose le modèle d'analyse, pas celui de la liste
    if not ordre:
        return [], "indisponible", {}, []
    cache = CachePieces(ctx.reg.dossier_prive / "pieces.json")
    objets = cache.chercher(consigne)
    if objets is not None:
        return objets, "cache", {}, []

    def appel(m):
        r = clients.texte(m, SYSTEME_LISTE, f"Consigne de l'image :\n{consigne}", json_attendu=True, delai=DELAI_ANALYSE)
        try:
            r["objets"] = lire_liste(r["texte"])
        except (ValueError, json.JSONDecodeError):
            raise ErreurRequete("réponse non conforme (JSON attendu)")
        return r

    try:
        r, trajet = executer(ctx.reg, ctx.cpt, ordre, "A", appel)
    except AucunService as e:
        return [], "indisponible", {}, e.trajets
    cache.garder(consigne, r["objets"])
    return r["objets"], "modèle", _mes(r), [trajet]


def lire_verdict(texte):
    """Texte du modèle -> verdict normalisé. ValueError si le JSON manque ou n'a pas la forme attendue."""
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", (texte or "").strip())
    d = json.loads(t[t.find("{"): t.rfind("}") + 1])
    if not isinstance(d, dict) or not isinstance(d.get("defauts"), list):
        raise ValueError("forme inattendue")
    defauts = []
    for o in d["defauts"]:
        if not isinstance(o, dict) or not str(o.get("description", "")).strip():
            continue
        g = str(o.get("gravite", "")).strip().lower()
        g = g if g in GRAVITES else "moyen"   # gravité absente ou inconnue : ni ignorée, ni bloquante
        defauts.append({"categorie": str(o.get("categorie", "")).strip(), "gravite": g,
                        "description": str(o["description"]).strip(),
                        "correction_en": str(o.get("correction_en", "")).strip()})
    pieces = []   # liste de contrôle (lot C7) : chaque élément non conforme devient un défaut
    for p in d.get("pieces") or []:
        if not isinstance(p, dict) or not str(p.get("piece", "")).strip():
            continue
        s = re.sub(r"[\s-]+", "_", str(p.get("statut", "")).strip().lower().replace("é", "e"))
        s = s if s in STATUTS else "incoherent"
        pieces.append({"objet": str(p.get("objet", "")).strip(), "piece": str(p["piece"]).strip(), "statut": s,
                       "detail": str(p.get("detail", "")).strip()})
        if s not in SANS_DEFAUT:
            g = str(p.get("gravite", "")).strip().lower()
            g = g if g in GRAVITES else GRAVITE_STATUT[s]
            desc = f"{p['piece']}".strip() + f" : {s.replace('_', ' ')}"
            if pieces[-1]["detail"]:
                desc += f" ({pieces[-1]['detail']})"
            defauts.append({"categorie": f"liste de pièces : {s.replace('_', ' ')}", "gravite": g,
                            "description": desc, "correction_en": str(p.get("correction_en", "")).strip()})
    defauts.sort(key=lambda o: GRAVITES.index(o["gravite"]))
    v = {"defauts": defauts, "resume": str(d.get("resume", "")).strip(),
         "graves": sum(o["gravite"] == "grave" for o in defauts)}
    if pieces:
        v["pieces"] = pieces
    return v


def score(verdict):
    return sum(POIDS[o["gravite"]] for o in verdict["defauts"])


def _un_avis(ctx, chemin, consigne, ordre, voulu=(), objets=None):
    systeme = SYSTEME + (SYSTEME_VOULU if voulu else "") + (SYSTEME_PIECES if objets else "")

    def appel(m):
        r = clients.texte(m, systeme, message(consigne, voulu, objets), json_attendu=True,
                          pieces=[clients.piece_gemini(m, chemin)], delai=DELAI_ANALYSE)
        try:
            r["verdict"] = lire_verdict(r["texte"])
        except (ValueError, json.JSONDecodeError):
            raise ErreurRequete("réponse non conforme (JSON attendu)")
        return r

    # « video » : capacité des modèles Gemini qui lisent les images et les vidéos
    return executer(ctx.reg, ctx.cpt, ordre, "A", appel, capacite="video")


def reunir(v1, m1, v2, m2):
    """Double contrôle : union des défauts des deux avis, chacun marqué de son modèle (pas de fusion des doublons)."""
    defauts = [dict(o, modele=m1) for o in v1["defauts"]] + [dict(o, modele=m2) for o in v2["defauts"]]
    defauts.sort(key=lambda o: GRAVITES.index(o["gravite"]))
    v = {"defauts": defauts, "resume": " | ".join(x for x in (v1["resume"], v2["resume"]) if x),
         "graves": sum(o["gravite"] == "grave" for o in defauts)}
    pieces = [dict(p, modele=m1) for p in v1.get("pieces", [])] + [dict(p, modele=m2) for p in v2.get("pieces", [])]
    if pieces:
        v["pieces"] = pieces
    return v


def analyser(ctx, chemin, consigne, double=True, liste=False):
    """Rend (verdict, mesures de tokens, trajets). Double contrôle (défaut) : un avis par groupe
    (`controle_image`, puis `controle_image_2`, modèles qui ne relèvent pas les mêmes défauts), défauts réunis.
    Second groupe indisponible (quota de 20 par jour) : le premier avis seul, signalé dans `second_avis`."""
    chemin = Path(chemin)
    if not chemin.is_file():
        raise EntreeInvalide(f"fichier introuvable : {chemin}")
    if chemin.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
        raise EntreeInvalide("image PNG, JPEG ou WebP attendue")
    if not consigne or not consigne.strip():
        raise EntreeInvalide("consigne vide : dire ce que l'image doit montrer")
    voulu, objets, source, mes0, trajets = contexte_voulu(consigne), [], "désactivée", {}, []
    if liste:
        objets, source, mes0, trajets = liste_pieces(ctx, consigne)
    r, trajet = _un_avis(ctx, chemin, consigne, ctx.ordre("controle_image"), voulu, objets)
    trajets = trajets + [trajet]
    verdict, mes = dict(r["verdict"], avis=[trajet.modele]), _mes(r)
    if mes0:   # appel de la liste de pièces compté avec l'analyse
        mes = {c: (mes[c] or 0) + (mes0.get(c) or 0) for c in mes}
    second = [n for n in ctx.reg.ordre("controle_image_2") if n != trajet.modele]
    if double and second and not ctx.force:
        try:
            r2, t2 = _un_avis(ctx, chemin, consigne, second, voulu, objets)
        except AucunService as e:
            trajets += e.trajets
            verdict["second_avis"] = "indisponible (quota ou panne) : premier avis seul"
        else:
            trajets.append(t2)
            verdict = dict(reunir(r["verdict"], trajet.modele, r2["verdict"], t2.modele), avis=[trajet.modele, t2.modele])
            for c in mes:
                mes[c] = (mes[c] or 0) + (r2.get(c) or 0)
    if liste or voulu:
        verdict["controle"] = {"liste_pieces": source, "objets": [o["type"] for o in objets], "voulu": voulu}
    return verdict, mes, trajets


def _mes(r):
    return {"tokens_entree": r.get("tokens_entree"), "tokens_sortie": r.get("tokens_sortie")}


def controle_image(ctx, entree, consigne, double=True, liste=False):
    verdict, mes, trajets = analyser(ctx, entree, consigne, double, liste)
    texte = json.dumps(verdict, ensure_ascii=False, indent=2)
    return Resultat(texte, dict(mes, defauts=len(verdict["defauts"]), defauts_graves=verdict["graves"],
                                avis=len(verdict["avis"])), trajets)


def consigne_precisee(consigne, verdict, limite=2048):
    """Ajoute à la consigne d'origine les corrections des défauts graves (en anglais, langue de FLUX)."""
    ajouts = [o["correction_en"].rstrip(". ") for o in verdict["defauts"] if o["gravite"] == "grave" and o["correction_en"]]
    if not ajouts:
        return consigne
    texte = consigne.rstrip(". ") + ". " + ". ".join(ajouts) + "."
    return texte if len(texte) <= limite else consigne


def resume_defauts(verdict):
    if not verdict["defauts"]:
        return "aucun défaut signalé"
    return "\n".join(f"  - [{o['gravite']}] {o['categorie']} : {o['description']}" for o in verdict["defauts"])


def image_controlee(ctx, consigne, sortie, format_="9:16", agrandir=False, pas=4, essais=3, remplacer=False,
                    garder_essais=False, double=True, liste=False):
    from . import medias
    if not 1 <= essais <= 5:
        raise EntreeInvalide("--essais doit être entre 1 et 5")
    sortie = Path(sortie)
    trajets, essais_faits, cout = [], [], 0.0
    tokens = {"tokens_entree": 0, "tokens_sortie": 0}
    courante = consigne
    with tempfile.TemporaryDirectory(prefix="ia-controle-") as dossier:
        for k in range(1, essais + 1):
            chemin = Path(dossier) / f"essai-{k}.png"
            res = medias.image(ctx, courante, chemin, format_, agrandir, pas, remplacer=True)
            trajets += res.trajets
            cout += res.mesures.get("unites_cf", 0)
            verdict, mes, t = analyser(ctx, chemin, consigne, double, liste)   # liste en cache après le 1er essai ; jugée sur la consigne d'origine
            trajets += t
            for c in tokens:
                tokens[c] += mes.get(c) or 0
            essais_faits.append({"essai": k, "chemin": chemin, "consigne": courante, "verdict": verdict})
            if verdict["graves"] == 0:
                break
            courante = consigne_precisee(consigne, verdict)
        meilleur = min(essais_faits, key=lambda e: (score(e["verdict"]), e["essai"]))
        chemin_final = medias.ecrire_octets(sortie, meilleur["chemin"].read_bytes(), remplacer)
        gardes = []
        if garder_essais:
            for e in essais_faits:
                gardes.append(medias.ecrire_octets(
                    chemin_final.with_name(f"{chemin_final.stem}-essai-{e['essai']}.png"), e["chemin"].read_bytes()))
    rapport = {"consigne": consigne, "meilleur_essai": meilleur["essai"], "essais": [
        {"essai": e["essai"], "consigne": e["consigne"], **e["verdict"]} for e in essais_faits]}
    chemin_json = medias.ecrire_octets(chemin_final.with_suffix(".controle.json"),
                                       json.dumps(rapport, ensure_ascii=False, indent=2).encode("utf-8"), remplacer)
    v = meilleur["verdict"]
    etat = "aucun défaut grave" if v["graves"] == 0 else f"{v['graves']} défaut(s) grave(s) restant(s)"
    texte = (f"Image : {chemin_final}\nContrôle : {len(essais_faits)} essai(s) sur {essais} au plus ; "
             f"image gardée : essai {meilleur['essai']} ({etat}).\n"
             f"Défauts de l'image gardée :\n{resume_defauts(v)}\n"
             f"Coût calculé : {round(cout, 1)} unités Cloudflare sur 10 000 par jour. Verdict détaillé : {chemin_json}")
    if gardes:
        texte += "\nEssais gardés : " + ", ".join(str(p) for p in gardes)
    mesures = dict(tokens, essais=len(essais_faits), meilleur_essai=meilleur["essai"], defauts_graves=v["graves"],
                   avis=len(v["avis"]),
                   unites_cf=round(cout, 1), format=format_)
    return Resultat(texte, mesures, trajets)
