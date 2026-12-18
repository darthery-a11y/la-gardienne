"""Médias (lot C, étape 2) : `ia image` (FLUX.1 schnell sur Cloudflare) et `ia voix` (Gemini TTS).

Classe A seulement : une consigne d'image ou un texte à lire est destiné à être publié.
Fichiers écrits en binaire : création exclusive (jamais d'écrasement), ou remplacement en une opération si --sortie.
"""
import base64
import io
import os
import re
import struct
import uuid
import wave
from pathlib import Path

from . import AucunService, EntreeInvalide, ErreurIA, ErreurRequete, ErreurServeur, Quota, AUCUN_SERVICE, clients
from .cles import filtrer
from .routage import executer
from .taches import Resultat

# ------------------------------------------------------------------ écriture binaire


def ecrire_octets(chemin, donnees: bytes, remplacer=False) -> Path:
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    if remplacer:
        tmp = chemin.with_name(f".{chemin.name}.{uuid.uuid4().hex}.tmp")
        try:
            with open(tmp, "xb") as fh:
                fh.write(donnees)
            os.replace(tmp, chemin)
        finally:
            if tmp.exists():
                tmp.unlink()
        return chemin
    for n in range(1, 10_000):
        essai = chemin if n == 1 else chemin.with_name(f"{chemin.stem}-{n}{chemin.suffix}")
        try:
            with open(essai, "xb") as fh:
                fh.write(donnees)
            return essai
        except FileExistsError:
            continue
    raise FileExistsError(f"aucun nom libre pour {chemin}")


def _quota_dans(e: AucunService):
    return any("429" in motif or "quota" in motif for t in e.trajets for _, motif in t.ecartes + t.bascules)


# ------------------------------------------------------------------ image

# Format demandé -> (rapport largeur/hauteur, taille agrandie pour la vidéo)
FORMATS = {"9:16": (9 / 16, (1080, 1920)), "16:9": (16 / 9, (1920, 1080)), "1:1": (1.0, (1080, 1080)),
           "4:5": (4 / 5, (1080, 1350))}
TUILE_NEURONES, PAS_NEURONES = 4.80, 9.60   # tarif Cloudflare de FLUX.1 schnell (page des prix, lue)


def cout_image(largeur, hauteur, pas):
    """Unités de calcul (neurons) : tuiles de 512 × 512 entamées, et chaque pas compté pour chaque tuile.
    Vérifié sur l'en-tête cf-ai-neurons : 1024², 4 pas = 172,80 ; 1024², 2 pas = 96,00."""
    tuiles = -(-largeur // 512) * -(-hauteur // 512)
    return round(tuiles * (TUILE_NEURONES + pas * PAS_NEURONES), 2)


def recadrer(img, rapport):
    """Recadrage centré au rapport largeur/hauteur demandé (le modèle rend une image carrée)."""
    l, h = img.size
    if abs(l / h - rapport) < 0.01:
        return img
    if l / h > rapport:                 # trop large : on coupe les côtés
        nl = round(h * rapport)
        x = (l - nl) // 2
        return img.crop((x, 0, x + nl, h))
    nh = round(l / rapport)             # trop haute : on coupe en haut et en bas
    y = (h - nh) // 2
    return img.crop((0, y, l, y + nh))


def client_image(m, consigne, pas):
    """Rend les octets de l'image (JPEG ou PNG selon le service).
    Pas de graine : Cloudflare refuse le champ « seed » pour FLUX.1 schnell (essai réel)."""
    f = m["f"]
    corps = {"prompt": consigne, "steps": pas}
    try:
        r = clients._requete(f"{f['adresse_run']}/{m['id']}", corps, clients._entetes(f), delai=180)
    except ErreurRequete as e:
        # Cloudflare signale l'allocation gratuite du jour épuisée par le code 4006 (« daily free allocation »)
        if "4006" in str(e) or "daily free allocation" in str(e).lower():
            raise Quota(str(e), None)
        raise
    res = r.get("result", r) if isinstance(r, dict) else {}
    donnees = res.get("image") if isinstance(res, dict) else None
    if not donnees:
        raise ErreurServeur("réponse sans image : " + filtrer(str(r)[:200]))
    try:
        return base64.b64decode(donnees)
    except ValueError:
        raise ErreurServeur("image illisible (base64)")


def image(ctx, consigne, sortie=None, format_="9:16", agrandir=False, pas=4, remplacer=False):
    from PIL import Image
    if not consigne or not consigne.strip():
        raise EntreeInvalide("consigne vide")
    if len(consigne) > 2048:
        raise EntreeInvalide(f"consigne trop longue ({len(consigne)} caractères ; 2048 au plus)")
    if format_ not in FORMATS:
        raise EntreeInvalide(f"format inconnu : {format_} (choix : {', '.join(FORMATS)})")
    if not 1 <= pas <= 8:
        raise EntreeInvalide("--pas doit être entre 1 et 8")
    try:
        brut, trajet = executer(ctx.reg, ctx.cpt, ctx.ordre("image"), "A",
                                lambda m: client_image(m, consigne, pas), capacite="image")
    except AucunService as e:
        if _quota_dans(e):
            raise AucunService("quota d'images épuisé : Cloudflare donne 10 000 unités de calcul par jour, communes à "
                               "tous ses modèles ; remise à zéro à minuit UTC (1 h, heure de Paris en hiver). "
                               "Réessayer après, ou utiliser le secours local (étape C4).\n" + str(e), e.trajets)
        raise
    try:
        img = Image.open(io.BytesIO(brut))
        img.load()
    except Exception:
        raise ErreurServeur("le service a rendu un fichier qui n'est pas une image")
    origine = img.size
    rapport, grande = FORMATS[format_]
    img = recadrer(img.convert("RGB"), rapport)
    if agrandir:
        img = img.resize(grande, Image.LANCZOS)
    tampon = io.BytesIO()
    img.save(tampon, "PNG")
    chemin = ecrire_octets(sortie, tampon.getvalue(), remplacer)
    cout = cout_image(*origine, pas)
    texte = (f"Image : {chemin}\n{img.size[0]} × {img.size[1]} px, format {format_}"
             f"{' (agrandie par calcul, sans détail ajouté)' if agrandir else ''} ; "
             f"coût calculé : {cout} unités Cloudflare sur 10 000 par jour.")
    mesures = {"format": format_, "largeur": img.size[0], "hauteur": img.size[1], "pas": pas, "unites_cf": cout}
    return Resultat(texte, mesures, [trajet])


# ------------------------------------------------------------------ voix

# Les 30 voix « studio » de Gemini TTS : toutes multilingues, donc utilisables en français.
# Style indiqué par la documentation Google (traduit).
VOIX_STUDIO = {
    "Zephyr": "claire", "Puck": "enjouée", "Charon": "informative", "Kore": "ferme", "Fenrir": "vive",
    "Leda": "jeune", "Orus": "ferme", "Aoede": "légère", "Callirrhoe": "détendue", "Autonoe": "claire",
    "Enceladus": "soufflée", "Iapetus": "nette", "Umbriel": "détendue", "Algieba": "douce", "Despina": "douce",
    "Erinome": "nette", "Algenib": "rocailleuse", "Rasalgethi": "informative", "Laomedeia": "enjouée",
    "Achernar": "feutrée", "Alnilam": "ferme", "Schedar": "égale", "Gacrux": "mûre", "Pulcherrima": "affirmée",
    "Achird": "amicale", "Zubenelgenubi": "décontractée", "Vindemiatrix": "délicate", "Sadachbia": "animée",
    "Sadaltager": "savante", "Sulafat": "chaleureuse",
}
VOIX_DEFAUT = "Kore"
TEXTE_MAX = 5000   # caractères : la limite par minute des modèles de voix est de 10 000 tokens


def _wav_depuis_pcm(pcm: bytes, frequence=24000, canaux=1, octets=2) -> bytes:
    tampon = io.BytesIO()
    with wave.open(tampon, "wb") as w:
        w.setnchannels(canaux)
        w.setsampwidth(octets)
        w.setframerate(frequence)
        w.writeframes(pcm)
    return tampon.getvalue()


def en_wav(donnees: bytes, mime: str) -> bytes:
    """Les modèles 3.8 rendent un WAV complet ; les anciens, du PCM 16 bits brut (« audio/L16;rate=24000 »)."""
    if donnees[:4] == b"RIFF":
        return donnees
    m = re.search(r"rate=(\d+)", mime or "")
    return _wav_depuis_pcm(donnees, int(m.group(1)) if m else 24000)


def duree_wav(donnees: bytes) -> float:
    with wave.open(io.BytesIO(donnees), "rb") as w:
        return w.getnframes() / w.getframerate()


def client_voix(m, texte, voix, style=None):
    """Rend les octets WAV."""
    f = m["f"]
    partie = {"text": texte}
    if m.get("voix_format") == "prebuilt":   # anciens modèles (3.1, 2.5)
        conf_voix = {"prebuiltVoiceConfig": {"voiceName": voix}}
        if style:
            partie = {"text": f"Lis ce texte d'un ton {style} : {texte}"}
    else:
        conf_voix = {"voice": voix}
        if style:
            partie["speech_metadata"] = {"style": style}
    corps = {"contents": [{"role": "user", "parts": [partie]}],
             "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": conf_voix}}}
    r = clients._requete(f"{f['adresse']}/models/{m['id']}:generateContent", corps, clients._entetes(f), delai=300)
    try:
        piece = next(p["inlineData"] for p in r["candidates"][0]["content"]["parts"] if "inlineData" in p)
        brut = base64.b64decode(piece["data"])
    except (KeyError, IndexError, StopIteration, ValueError):
        raise ErreurRequete("réponse sans audio : " + filtrer(str(r.get("promptFeedback", r))[:200]))
    wav = en_wav(brut, piece.get("mimeType", ""))
    try:
        if duree_wav(wav) <= 0:
            raise ErreurServeur("audio vide")
    except (wave.Error, EOFError, struct.error):
        raise ErreurServeur("audio illisible")
    return wav


def voix(ctx, texte, sortie=None, voix_=VOIX_DEFAUT, style=None, local=False, remplacer=False):
    if local:
        raise AucunServiceLocal()
    if not texte or not texte.strip():
        raise EntreeInvalide("texte vide")
    if len(texte) > TEXTE_MAX:
        raise EntreeInvalide(f"texte trop long ({len(texte)} caractères ; {TEXTE_MAX} au plus) : le couper en parties")
    ordre = ctx.ordre("voix")
    if voix_ not in VOIX_STUDIO:
        # voix de la bibliothèque étendue : seulement les modèles qui la connaissent
        ordre = [n for n in ordre if ctx.reg.modeles.get(n, {}).get("voix_etendues")]
    try:
        wav, trajet = executer(ctx.reg, ctx.cpt, ordre, "A", lambda m: client_voix(m, texte, voix_, style),
                               capacite="voix", attendre_minute=True)
    except AucunService as e:
        if _quota_dans(e):
            raise AucunService("quota de voix épuisé : 10 voix par jour pour chacun des modèles de voix de Gemini ; "
                               "remise à zéro à minuit, heure du Pacifique (9 h, heure de Paris). "
                               "Réessayer après, ou utiliser la voix locale (--local, étape C4).\n" + str(e), e.trajets)
        raise
    chemin = ecrire_octets(sortie, wav, remplacer)
    d = duree_wav(wav)
    txt = f"Voix : {chemin}\nDurée : {d:.1f} s ; voix {voix_}{f', ton {style}' if style else ''}."
    return Resultat(txt, {"voix": voix_, "duree_audio": round(d, 2)}, [trajet])


class AucunServiceLocal(ErreurIA):
    code = AUCUN_SERVICE

    def __init__(self):
        super().__init__("voix locale non disponible : elle sera branchée à l'étape C4 (Pocket TTS ou Kokoro).")


def liste_voix(reg):
    """Voix studio (multilingues), puis voix françaises de la bibliothèque étendue si le service répond.
    La liste ne consomme pas le quota de voix (aucune génération)."""
    lignes = [f"Voix studio (toutes parlent français ; défaut {VOIX_DEFAUT}) :"]
    lignes += [f"  {n} : {s}" for n, s in VOIX_STUDIO.items()]
    f = reg.fournisseurs.get("google", {})
    try:
        r = clients._requete(f"{f['adresse']}/voices?language_code=fr-FR&page_size=200", None,
                             clients._entetes(f), delai=60)
        fr = [v for v in r.get("voices", []) if v.get("id")]
        if fr:
            lignes.append("Bibliothèque étendue, français (modèles 3.8 seulement ; passer l'identifiant à --voix) :")
            for v in fr:
                desc = " ; ".join(str(v[k]) for k in ("display_name", "gender", "pitch", "accent") if v.get(k))
                lignes.append(f"  {v['id']} : {desc}")
        else:
            lignes.append("Bibliothèque étendue : aucune voix française rendue par le service.")
    except Exception as e:
        lignes.append(f"Bibliothèque étendue : liste non obtenue ({filtrer(str(e))[:120]}).")
    return "\n".join(lignes)
