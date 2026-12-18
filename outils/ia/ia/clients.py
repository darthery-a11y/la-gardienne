"""Clients HTTP des services (bibliothèque standard seulement).

Formats : « openai » (Groq, Cloudflare /ai/v1), « gemini » (Google), « cloudflare » (/ai/run, pour Whisper).
Chaque fonction rend un dict : texte, tokens_entree, tokens_sortie (si le service les donne).
"""
import base64
import json
import mimetypes
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid

from . import DelaiDepasse, ErreurRequete, ErreurServeur, Quota
from .cles import cle, filtrer

AGENT = "aiguilleur-ia/1.0"


def _requete(url, corps=None, entetes=None, methode=None, delai=180, brut=False):
    """Délai maximum `delai` pour l'appel entier (le `timeout` d'urllib ne vaut que pour chaque lecture :
    un service qui répond au compte-gouttes le dépassait ; analyse restée bloquée > 10 min)."""
    fin = {}

    def travail():
        try:
            fin["r"] = _requete_brute(url, corps, entetes, methode, delai, brut)
        except BaseException as e:   # rendu au fil appelant
            fin["e"] = e

    fil = threading.Thread(target=travail, daemon=True)
    fil.start()
    fil.join(delai)
    if fil.is_alive():
        raise DelaiDepasse(f"délai dépassé ({delai:.0f} s)")
    if "e" in fin:
        raise fin["e"]
    return fin["r"]


def _requete_brute(url, corps, entetes, methode, delai, brut):
    entetes = dict(entetes or {})
    entetes.setdefault("User-Agent", AGENT)
    if corps is not None and not isinstance(corps, (bytes, bytearray)) and not hasattr(corps, "read"):
        corps = json.dumps(corps).encode("utf-8")
        entetes.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=corps, headers=entetes, method=methode)
    try:
        with urllib.request.urlopen(req, timeout=delai) as r:
            donnees = r.read()
            if os.environ.get("IA_ENTETES"):  # diagnostic : en-têtes de quota seulement
                for k, v in r.headers.items():
                    if any(m in k.lower() for m in ("ratelimit", "retry", "neuron", "cf-ai")):
                        print(f"[en-tête] {k}: {v}", file=sys.stderr)
            if brut:
                return r.status, dict(r.headers), donnees
            return json.loads(donnees.decode("utf-8")) if donnees else {}
    except urllib.error.HTTPError as e:
        texte = filtrer(e.read()[:400].decode("utf-8", "replace"))
        if e.code == 429:
            raise Quota(texte, _attente(e.headers, texte))
        if e.code >= 500:
            raise ErreurServeur(f"{e.code} {texte}")
        raise ErreurRequete(f"{e.code} {texte}")
    except TimeoutError:   # socket.timeout en est un alias
        raise DelaiDepasse(f"délai dépassé ({delai:.0f} s sans données)")
    except urllib.error.URLError as e:
        if isinstance(e.reason, TimeoutError):
            raise DelaiDepasse(f"délai dépassé ({delai:.0f} s sans réponse)")
        raise ErreurServeur(filtrer(f"réseau : {e}"))
    except ConnectionError as e:
        raise ErreurServeur(filtrer(f"réseau : {e}"))


def _attente(entetes, texte):
    """Secondes avant nouvel essai, si le service le dit (en-tête retry-after ou message Google)."""
    if "PerDay" in texte or "per day" in texte.lower() or "RPD" in texte:
        return None  # quota du jour : pause jusqu'à la remise à zéro
    v = entetes.get("retry-after") if entetes else None
    if v:
        try:
            return float(v)
        except ValueError:
            pass
    import re
    m = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', texte) or re.search(r"try again in (?:(\d+)m)?(\d+(?:\.\d+)?)s", texte)
    if m:
        if m.lastindex == 2:
            return float(m.group(1) or 0) * 60 + float(m.group(2))
        return float(m.group(1))
    # Google signale un quota du jour par "PerDay" dans le message : pas de délai court.
    return None


def _entetes(f):
    nom = f.get("cle", "")
    if not nom:
        return {}
    if f["format"] == "gemini":
        return {"x-goog-api-key": cle(nom)}
    return {"Authorization": "Bearer " + cle(nom)}


# ------------------------------------------------------------------ texte

def texte(m, systeme, message, json_attendu=False, max_tokens=None, pieces=None, delai=180):
    """Génération de texte. `pieces` : parties supplémentaires (audio, vidéo) pour Gemini."""
    f = m["f"]
    if f["format"] == "gemini":
        return _gemini(m, systeme, message, json_attendu, max_tokens, pieces, delai)
    if pieces:
        raise ErreurRequete("ce format ne prend pas de fichier joint")
    messages = []
    if systeme:
        messages.append({"role": "system", "content": systeme})
    messages.append({"role": "user", "content": message})
    corps = {"model": m["id"], "messages": messages}
    # Cloudflare limite la réponse à 256 tokens par défaut : toujours donner une limite explicite
    corps["max_tokens"] = max_tokens or m.get("max_tokens", 4096)
    if "gpt-oss" in m["id"]:
        corps["reasoning_effort"] = "low"
    t0 = time.time()
    r = _requete(f["adresse"] + "/chat/completions", corps, _entetes(f), delai=delai)
    try:
        contenu = r["choices"][0]["message"].get("content") or ""
    except (KeyError, IndexError):
        raise ErreurServeur("réponse illisible : " + filtrer(json.dumps(r)[:200]))
    u = r.get("usage", {}) or {}
    return {"texte": contenu.strip(), "tokens_entree": u.get("prompt_tokens"), "tokens_sortie": u.get("completion_tokens"),
            "duree": time.time() - t0}


def _gemini(m, systeme, message, json_attendu, max_tokens, pieces, delai):
    f = m["f"]
    separe = m.get("systeme_separe", True)
    parties = list(pieces or [])
    texte_user = message if (separe or not systeme) else f"{systeme}\n\n{message}"
    parties.append({"text": texte_user})
    corps = {"contents": [{"role": "user", "parts": parties}]}
    if systeme and separe:
        corps["systemInstruction"] = {"parts": [{"text": systeme}]}
    conf = {}
    if max_tokens:
        conf["maxOutputTokens"] = max_tokens
    if json_attendu and separe:
        conf["responseMimeType"] = "application/json"
    if conf:
        corps["generationConfig"] = conf
    t0 = time.time()
    url = f"{f['adresse']}/models/{m['id']}:generateContent"
    r = _requete(url, corps, _entetes(f), delai=delai)
    try:
        cand = r["candidates"][0]
        morceaux = [p.get("text", "") for p in cand.get("content", {}).get("parts", []) if not p.get("thought")]
    except (KeyError, IndexError):
        raise ErreurRequete("réponse vide ou bloquée : " + filtrer(json.dumps(r.get("promptFeedback", r))[:200]))
    u = r.get("usageMetadata", {})
    return {"texte": "".join(morceaux).strip(), "tokens_entree": u.get("promptTokenCount"),
            "tokens_sortie": u.get("candidatesTokenCount"), "duree": time.time() - t0}


# ------------------------------------------------------------------ fichiers pour Gemini

# Requête en ligne limitée à 20 Mo au total (documentation Gemini) ; le base64 grossit le fichier d'un tiers.
EN_LIGNE_MAX = 14_000_000


def piece_gemini(m, chemin, mime=None, envoyes=None):
    """Partie « fichier » pour Gemini : en ligne si petit, sinon envoi par l'API Files.
    `envoyes` reçoit le nom de chaque fichier envoyé, à supprimer après usage (`supprimer_fichiers`)."""
    mime = mime or mimetypes.guess_type(str(chemin))[0] or "application/octet-stream"
    taille = os.path.getsize(chemin)
    if taille <= EN_LIGNE_MAX:
        with open(chemin, "rb") as fh:
            return {"inline_data": {"mime_type": mime, "data": base64.b64encode(fh.read()).decode("ascii")}}
    return {"file_data": {"mime_type": mime, "file_uri": _envoi_fichier(m, chemin, taille, mime, envoyes)}}


def _envoi_fichier(m, chemin, taille, mime, envoyes=None):
    """Envoi en deux temps (ouverture, puis contenu lu au fil de l'eau : le fichier n'est pas chargé en mémoire)."""
    f = m["f"]
    base = f["adresse"].replace("/v1beta", "")
    ent = _entetes(f)
    debut = dict(ent, **{"X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
                         "X-Goog-Upload-Header-Content-Length": str(taille),
                         "X-Goog-Upload-Header-Content-Type": mime})
    _, h, _ = _requete(base + "/upload/v1beta/files", {"file": {"display_name": "entree"}}, debut, brut=True)
    url = {k.lower(): v for k, v in h.items()}.get("x-goog-upload-url")
    if not url:
        raise ErreurServeur("envoi de fichier : adresse d'envoi absente")
    fin = dict(ent, **{"X-Goog-Upload-Offset": "0", "X-Goog-Upload-Command": "upload, finalize",
                       "Content-Length": str(taille)})
    with open(chemin, "rb") as fh:
        r = _requete(url, fh, fin, delai=600)
    fichier = r["file"]
    if envoyes is not None:
        envoyes.append(fichier["name"])   # noté avant l'attente : supprimé même si le traitement échoue
    for _ in range(60):
        if fichier.get("state") in (None, "ACTIVE"):
            return fichier["uri"]
        if fichier.get("state") == "FAILED":
            raise ErreurRequete("le service n'a pas pu lire le fichier")
        time.sleep(5)
        fichier = _requete(f"{f['adresse']}/{fichier['name']}", None, ent)
    raise ErreurServeur("fichier toujours en traitement après 5 minutes")


def supprimer_fichiers(m, noms):
    """Supprime les fichiers envoyés par l'API Files. Rend la liste de ceux qui n'ont pas pu l'être."""
    f, restes = m["f"], []
    for nom in noms:
        try:
            _requete(f"{f['adresse']}/{nom}", None, _entetes(f), methode="DELETE", delai=60)
        except Exception:
            restes.append(nom)
    return restes


# ------------------------------------------------------------------ transcription

def transcrire(m, chemin, langue="fr"):
    """Rend {segments: [(début_s, fin_s, texte)], duree_audio, texte}."""
    f = m["f"]
    t0 = time.time()
    if f["format"] == "gemini":
        consigne = ("Transcris cet audio mot pour mot, dans sa langue. Une ligne par phrase, au format "
                    "[mm:ss] texte, où mm:ss est le début de la phrase. Rien d'autre.")
        envoyes = []
        try:
            r = _gemini(m, None, consigne, False, None, [piece_gemini(m, chemin, envoyes=envoyes)], 600)
        finally:
            if envoyes:
                supprimer_fichiers(m, envoyes)
        segments = []
        import re
        for ligne in r["texte"].splitlines():
            x = re.match(r"\[(\d+):(\d{2})(?::(\d{2}))?\]\s*(.*)", ligne.strip())
            if x:
                if x.group(3):
                    s = int(x.group(1)) * 3600 + int(x.group(2)) * 60 + int(x.group(3))
                else:
                    s = int(x.group(1)) * 60 + int(x.group(2))
                segments.append((float(s), None, x.group(4)))
        if not segments:   # réponse vide (vue sur 40 Mo de vidéo) ou hors format : erreur nommée
            debut = filtrer(r["texte"].strip()[:80])
            raise ErreurRequete(f"{m['id']} : réponse {'hors format : ' + repr(debut) if debut else 'vide'}")
        return {"segments": segments, "duree_audio": None, "duree": time.time() - t0}
    donnees = open(chemin, "rb").read()
    if "adresse_run" in f and m["id"].startswith("@cf/"):
        r = _requete(f"{f['adresse_run']}/{m['id']}", {"audio": base64.b64encode(donnees).decode("ascii"),
                                                       "language": langue}, _entetes(f), delai=600)
        res = r.get("result", r)
        segs = [(s.get("start"), s.get("end"), s.get("text", "").strip()) for s in res.get("segments", [])]
        duree = (res.get("transcription_info") or {}).get("duration")
        if not segs and res.get("text"):
            segs = [(0.0, duree, res["text"].strip())]
        return {"segments": segs, "duree_audio": duree, "duree": time.time() - t0}
    # format OpenAI : envoi en plusieurs parties
    frontiere = uuid.uuid4().hex
    champs = {"model": m["id"], "response_format": "verbose_json", "language": langue}
    corps = b""
    for k, v in champs.items():
        corps += f"--{frontiere}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
    mime = mimetypes.guess_type(str(chemin))[0] or "application/octet-stream"
    ext = str(chemin).rsplit(".", 1)[-1]
    corps += (f"--{frontiere}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"audio.{ext}\"\r\n"
              f"Content-Type: {mime}\r\n\r\n").encode() + donnees + f"\r\n--{frontiere}--\r\n".encode()
    ent = dict(_entetes(f), **{"Content-Type": f"multipart/form-data; boundary={frontiere}"})
    r = _requete(f["adresse"] + "/audio/transcriptions", corps, ent, delai=600)
    segs = [(s.get("start"), s.get("end"), s.get("text", "").strip()) for s in r.get("segments", []) or []]
    if not segs and r.get("text"):
        segs = [(0.0, r.get("duration"), r["text"].strip())]
    return {"segments": segs, "duree_audio": r.get("duration"), "duree": time.time() - t0}


def _mots_de(res):
    """Mots horodatés d'une réponse Whisper : liste `words` en tête (Groq, OpenAI) ou dans chaque segment."""
    brut = res.get("words") or [w for s in (res.get("segments") or []) for w in (s.get("words") or [])]
    return [(w.get("word", ""), w.get("start"), w.get("end")) for w in brut
            if w.get("start") is not None and w.get("end") is not None]


def transcrire_mots(m, chemin, langue="fr"):
    """Rend {mots: [(mot, début_s, fin_s)], texte, duree_audio}. Lève ErreurRequete si le service ne donne pas
    l'heure de chaque mot (le routage passe alors au suivant)."""
    f = m["f"]
    if f["format"] == "gemini":
        raise ErreurRequete("pas d'heure par mot chez Gemini")
    donnees = open(chemin, "rb").read()
    if "adresse_run" in f and m["id"].startswith("@cf/"):
        r = _requete(f"{f['adresse_run']}/{m['id']}", {"audio": base64.b64encode(donnees).decode("ascii"),
                                                       "language": langue}, _entetes(f), delai=600)
        res = r.get("result", r)
        texte = res.get("text") or (res.get("transcription_info") or {}).get("text", "")
        duree = (res.get("transcription_info") or {}).get("duration")
    else:
        frontiere = uuid.uuid4().hex
        champs = [("model", m["id"]), ("response_format", "verbose_json"), ("language", langue),
                  ("timestamp_granularities[]", "word"), ("timestamp_granularities[]", "segment")]
        corps = b"".join(f"--{frontiere}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
                         for k, v in champs)
        mime = mimetypes.guess_type(str(chemin))[0] or "application/octet-stream"
        ext = str(chemin).rsplit(".", 1)[-1]
        corps += (f"--{frontiere}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"audio.{ext}\"\r\n"
                  f"Content-Type: {mime}\r\n\r\n").encode() + donnees + f"\r\n--{frontiere}--\r\n".encode()
        ent = dict(_entetes(f), **{"Content-Type": f"multipart/form-data; boundary={frontiere}"})
        res = _requete(f["adresse"] + "/audio/transcriptions", corps, ent, delai=600)
        texte, duree = res.get("text", ""), res.get("duration")
    mots = _mots_de(res)
    if not mots:
        raise ErreurRequete(f"{m['id']} : réponse sans heure par mot")
    return {"mots": mots, "texte": texte, "duree_audio": duree}
