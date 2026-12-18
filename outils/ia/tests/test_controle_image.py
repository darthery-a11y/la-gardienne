"""`ia controle-image` et `ia image --controle` (lot C6), sans appel réel : les requêtes HTTP sont simulées."""
import json
import time

import pytest
from PIL import Image

from ia import AucunService, EntreeInvalide, clients
from ia import controle_image as ci
from ia.__main__ import principal
from ia.compteurs import Compteurs, jour_du_service
from ia.reglages import Reglages
from ia.taches import Contexte
from test_medias import FausseAPI, jpeg, poser

CONSIGNE = "Minimalist 3D render of a red bicycle on a white background"


def reglages():
    cf = {"format": "openai", "adresse": "https://faux/v1", "adresse_run": "https://faux/run", "cle": "",
          "remise_a_zero": "UTC", "classes": ["A", "B"], "politique_verifiee": "2026-12-17"}
    g = {"format": "gemini", "adresse": "https://faux/v1beta", "cle": "", "remise_a_zero": "America/Los_Angeles",
         "classes": ["A", "B"], "politique_verifiee": "2026-12-17"}
    vue = {"fournisseur": "g", "capacites": ["texte", "video"], "par_jour": 500, "par_minute": 0}
    return Reglages({"fournisseurs": {"cf": cf, "g": g}, "modeles": {
        "flux": {"fournisseur": "cf", "id": "@cf/flux", "capacites": ["image"], "par_jour": 0, "par_minute": 0},
        "lite": dict(vue, id="lite"), "flash": dict(vue, id="flash", par_jour=20)},
        "taches": {"image": ["flux"], "controle_image": ["lite", "flash"]}})


@pytest.fixture
def ctx():
    return Contexte(reglages(), Compteurs(":memory:"))


def gemini(obj):
    texte = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)
    return {"candidates": [{"content": {"parts": [{"text": texte}]}}],
            "usageMetadata": {"promptTokenCount": 1300, "candidatesTokenCount": 120}}


def defaut(gravite, description="pédales absentes", correction="pedals attached to the crankset"):
    return {"categorie": "pièce manquante", "gravite": gravite, "description": description, "correction_en": correction}


def flux():
    return {"result": {"image": jpeg()}}


PIECES_VELO = [{"nom": "frein", "nombre": "2", "position": "un par roue", "coherence": "un type par roue"},
               {"nom": "pédale", "nombre": "2", "position": "au bout des manivelles"}]
LISTE = gemini({"objets": [{"type": "bicycle", "pieces": PIECES_VELO}]})


@pytest.fixture
def png(tmp_path):
    p = tmp_path / "velo.png"
    Image.new("RGB", (64, 64), (255, 255, 255)).save(p)
    return p


# ------------------------------------------------------------------ lecture du verdict

def test_verdict_normalise_et_trie():
    v = ci.lire_verdict("```json\n" + json.dumps({"defauts": [
        defaut("mineur", "ombre"), defaut("GRAVE"), defaut("inconnue", "frein"), {"gravite": "grave"}, "texte"],
        "resume": "r"}) + "\n```")
    assert [o["gravite"] for o in v["defauts"]] == ["grave", "moyen", "mineur"]   # sans description : ignoré
    assert v["graves"] == 1 and v["resume"] == "r"


@pytest.mark.parametrize("texte", ["", "pas de JSON", '{"resume": "sans liste"}', '{"defauts": "x"}'])
def test_verdict_non_conforme(texte):
    with pytest.raises(ValueError):
        ci.lire_verdict(texte)


def test_score_classe_les_graves_d_abord():
    un_grave = {"defauts": [defaut("grave")]}
    neuf_moyens = {"defauts": [defaut("moyen")] * 9}
    assert ci.score(neuf_moyens) < ci.score(un_grave)


def test_consigne_precisee_seulement_par_les_graves():
    v = ci.lire_verdict(json.dumps({"defauts": [defaut("grave"), defaut("moyen", correction="no shadow")]}))
    assert ci.consigne_precisee(CONSIGNE, v) == CONSIGNE + ". pedals attached to the crankset."
    assert ci.consigne_precisee(CONSIGNE, ci.lire_verdict('{"defauts": []}')) == CONSIGNE
    assert ci.consigne_precisee("x" * 2040, v) == "x" * 2040   # trop longue : consigne d'origine


# ------------------------------------------------------------------ ia controle-image

def test_controle_envoie_image_consigne_et_liste(ctx, png, monkeypatch):
    api = poser(monkeypatch, [gemini({"defauts": [defaut("grave")], "resume": "r"})])
    r = ci.controle_image(ctx, png, CONSIGNE)
    url, corps = api.requetes[0]
    assert url.endswith("/models/lite:generateContent")
    parties = corps["contents"][0]["parts"]
    assert parties[0]["inline_data"]["mime_type"] == "image/png"
    assert CONSIGNE in parties[1]["text"] and "mains et doigts" in parties[1]["text"]
    assert corps["generationConfig"]["responseMimeType"] == "application/json"
    assert json.loads(r.texte)["graves"] == 1 and r.mesures["defauts_graves"] == 1


def test_controle_bascule_si_json_non_conforme(ctx, png, monkeypatch):
    api = poser(monkeypatch, [gemini("je ne sais pas"), gemini({"defauts": []})])
    r = ci.controle_image(ctx, png, CONSIGNE)
    assert api.requetes[1][0].endswith("/models/flash:generateContent")
    assert r.trajets[0].modele == "flash" and json.loads(r.texte)["defauts"] == []


def test_controle_entrees_refusees(ctx, tmp_path, png):
    with pytest.raises(EntreeInvalide):
        ci.controle_image(ctx, tmp_path / "absente.png", CONSIGNE)
    with pytest.raises(EntreeInvalide):
        ci.controle_image(ctx, png, "  ")
    txt = tmp_path / "a.txt"
    txt.write_text("x")
    with pytest.raises(EntreeInvalide):
        ci.controle_image(ctx, txt, CONSIGNE)


def test_controle_modeles_sans_vision_ecartes(png, monkeypatch):
    reg = reglages()
    reg.modeles["lite"]["capacites"] = ["texte"]
    reg.modeles["flash"]["capacites"] = ["texte"]
    with pytest.raises(AucunService):
        ci.controle_image(Contexte(reg, Compteurs(":memory:")), png, CONSIGNE)


# ------------------------------------------------------------------ ia image --controle

def test_image_controlee_premier_essai_bon(ctx, tmp_path, monkeypatch):
    api = poser(monkeypatch, [flux(), gemini({"defauts": [defaut("mineur")]})])
    r = ci.image_controlee(ctx, CONSIGNE, tmp_path / "v.png")
    assert len(api.requetes) == 2 and r.mesures["essais"] == 1 and r.mesures["defauts_graves"] == 0
    assert Image.open(tmp_path / "v.png").size == (576, 1024)
    rapport = json.loads((tmp_path / "v.controle.json").read_text(encoding="utf-8"))
    assert rapport["meilleur_essai"] == 1 and len(rapport["essais"]) == 1


def test_image_controlee_refaite_puis_bonne(ctx, tmp_path, monkeypatch):
    api = poser(monkeypatch, [flux(), gemini({"defauts": [defaut("grave")]}), flux(), gemini({"defauts": []})])
    r = ci.image_controlee(ctx, CONSIGNE, tmp_path / "v.png")
    assert r.mesures["essais"] == 2 and r.mesures["meilleur_essai"] == 2
    assert api.requetes[2][1]["prompt"] == CONSIGNE + ". pedals attached to the crankset."   # consigne précisée
    assert CONSIGNE + "\n" in api.requetes[3][1]["contents"][0]["parts"][1]["text"]   # jugée sur l'originale
    assert r.mesures["unites_cf"] == 345.6 and r.mesures["tokens_entree"] == 2600


def test_image_controlee_limite_et_meilleure_gardee(ctx, tmp_path, monkeypatch):
    v1 = {"defauts": [defaut("grave"), defaut("grave", "frein")]}
    v2 = {"defauts": [defaut("grave")]}
    v3 = {"defauts": [defaut("grave"), defaut("moyen")]}
    api = poser(monkeypatch, [flux(), gemini(v1), flux(), gemini(v2), flux(), gemini(v3)])
    r = ci.image_controlee(ctx, CONSIGNE, tmp_path / "v.png", essais=3, garder_essais=True)
    assert len(api.requetes) == 6 and r.mesures["essais"] == 3
    assert r.mesures["meilleur_essai"] == 2 and r.mesures["defauts_graves"] == 1
    assert "1 défaut(s) grave(s) restant(s)" in r.texte
    assert all((tmp_path / f"v-essai-{k}.png").exists() for k in (1, 2, 3))


def test_image_controlee_egalite_garde_le_premier(ctx, tmp_path, monkeypatch):
    v = {"defauts": [defaut("grave")]}
    poser(monkeypatch, [flux(), gemini(v), flux(), gemini(v)])
    r = ci.image_controlee(ctx, CONSIGNE, tmp_path / "v.png", essais=2)
    assert r.mesures["meilleur_essai"] == 1


def test_image_controlee_jamais_ecrasee(ctx, tmp_path, monkeypatch):
    (tmp_path / "v.png").write_bytes(b"ancienne")
    poser(monkeypatch, [flux(), gemini({"defauts": []})])
    r = ci.image_controlee(ctx, CONSIGNE, tmp_path / "v.png")
    assert (tmp_path / "v.png").read_bytes() == b"ancienne" and (tmp_path / "v-2.png").exists()
    assert "v-2.png" in r.texte


def test_image_controlee_essais_bornes(ctx, tmp_path):
    for n in (0, 6):
        with pytest.raises(EntreeInvalide):
            ci.image_controlee(ctx, CONSIGNE, tmp_path / "v.png", essais=n)


# ------------------------------------------------------------------ ligne de commande

@pytest.fixture
def prive(tmp_path, monkeypatch):
    monkeypatch.setenv("IA_PRIVE", str(tmp_path))
    monkeypatch.setattr(clients, "_entetes", lambda f: {})   # aucune clé lue
    return tmp_path


def test_cli_controle_image_journal_sans_contenu(prive, png, capsys, monkeypatch):
    poser(monkeypatch, [LISTE, gemini({"defauts": [defaut("grave", "description secrète")]}), gemini({"defauts": []})])
    assert principal(["controle-image", "--classe", "A", "--entree", str(png), "--consigne", "consigne secrète", "--liste"]) == 0
    assert '"graves": 1' in capsys.readouterr().out
    journal = (prive / "journal.jsonl").read_text(encoding="utf-8")
    assert "secrète" not in journal and json.loads(journal.splitlines()[-1])["defauts_graves"] == 1
    assert json.loads(journal.splitlines()[-1])["avis"] == 2   # double contrôle par défaut (services.toml)


def test_cli_image_controle(prive, capsys, monkeypatch):
    poser(monkeypatch, [flux(), LISTE, gemini({"defauts": [defaut("grave")]}), gemini({"defauts": []}),
                        flux(), gemini({"defauts": []}), gemini({"defauts": []})])   # 2e essai : liste en cache
    sortie = prive / "v.png"
    assert principal(["image", "--classe", "A", "--consigne", "x", "--controle", "--essais", "2", "--liste",
                      "--sortie", str(sortie)]) == 0
    assert "2 essai(s)" in capsys.readouterr().out and (prive / "v.controle.json").exists()
    ligne = json.loads((prive / "journal.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert ligne["essais"] == 2 and ligne["unites_cf"] == 345.6


def test_cli_classes_et_options_refusees(prive, png):
    assert principal(["controle-image", "--classe", "B", "--entree", str(png), "--consigne", "x"]) == 3
    assert principal(["image", "--classe", "A", "--consigne", "x", "--essais", "2"]) == 6


# ------------------------------------------------------------------ double contrôle (deux modèles, défauts réunis)

@pytest.fixture
def ctx2():
    reg = reglages()
    reg.taches["controle_image"] = ["lite"]
    reg.taches["controle_image_2"] = ["flash"]
    return Contexte(reg, Compteurs(":memory:"))


def test_double_reunit_les_defauts_des_deux_modeles(ctx2, png, monkeypatch):
    api = poser(monkeypatch, [gemini({"defauts": [defaut("grave")], "resume": "a"}),
                              gemini({"defauts": [defaut("grave", "poignée sous la selle"), defaut("mineur", "ombre")],
                                      "resume": "b"})])
    r = ci.controle_image(ctx2, png, CONSIGNE)
    v = json.loads(r.texte)
    assert [u for u, _ in api.requetes][1].endswith("/models/flash:generateContent")
    assert v["graves"] == 2 and len(v["defauts"]) == 3 and v["avis"] == ["lite", "flash"]
    assert {o["modele"] for o in v["defauts"] if o["gravite"] == "grave"} == {"lite", "flash"}
    assert v["defauts"][-1]["gravite"] == "mineur" and v["resume"] == "a | b"
    assert r.mesures["avis"] == 2 and r.mesures["tokens_entree"] == 2600 and len(r.trajets) == 2


def test_double_second_avis_indisponible(ctx2, png, monkeypatch):
    ctx2.reg.modeles["flash"]["par_jour"] = 1
    ctx2.cpt.reserver("flash", jour_du_service("America/Los_Angeles", time.time()), 1, 0, time.time())
    api = poser(monkeypatch, [gemini({"defauts": [defaut("grave")]})])
    v = json.loads(ci.controle_image(ctx2, png, CONSIGNE).texte)
    assert len(api.requetes) == 1 and v["avis"] == ["lite"] and "indisponible" in v["second_avis"] and v["graves"] == 1


def test_double_desactive_par_simple_ou_modele_impose(ctx2, png, monkeypatch):
    api = poser(monkeypatch, [gemini({"defauts": []}), gemini({"defauts": []})])
    assert json.loads(ci.controle_image(ctx2, png, CONSIGNE, double=False).texte)["avis"] == ["lite"]
    ctx2.force = "flash"
    assert json.loads(ci.controle_image(ctx2, png, CONSIGNE).texte)["avis"] == ["flash"]
    assert len(api.requetes) == 2


def test_image_controlee_double(ctx2, tmp_path, monkeypatch):
    api = poser(monkeypatch, [flux(), gemini({"defauts": []}), gemini({"defauts": [defaut("grave")]}),
                              flux(), gemini({"defauts": []}), gemini({"defauts": []})])
    r = ci.image_controlee(ctx2, CONSIGNE, tmp_path / "v.png")
    assert len(api.requetes) == 6 and r.mesures["essais"] == 2 and r.mesures["avis"] == 2
    rapport = json.loads((tmp_path / "v.controle.json").read_text(encoding="utf-8"))
    assert rapport["essais"][0]["defauts"][0]["modele"] == "flash"


def test_cli_simple_sans_controle_refuse(prive):
    assert principal(["image", "--classe", "A", "--consigne", "x", "--simple"]) == 6
    assert principal(["image", "--classe", "A", "--consigne", "x", "--liste"]) == 6


# ------------------------------------------------------------------ lot C7 : contexte voulu et liste de pièces

GUITARE = "Minimalist 3D render of an acoustic guitar on a white background, studio lighting"
PHARE = "Watercolor illustration of a lighthouse on a rocky coast at sunset, soft pastel colors"


def test_contexte_voulu_tire_de_la_consigne():
    g, p = ci.contexte_voulu(GUITARE), ci.contexte_voulu(PHARE)
    assert [x.split(" ")[0] for x in g] == ["fond", "éclairage", "rendu"]
    assert not any(x.startswith("fond uni") for x in p) and any(x.startswith("style") for x in p)
    assert ci.contexte_voulu("a red fox in snow") == []


def test_message_objet_isole_ne_cherche_plus_qui_flotte():
    m = ci.message(GUITARE, ci.contexte_voulu(GUITARE))
    assert "qui flotte" not in m.split("Défauts à chercher")[1] and "Voulu exprès" in m
    assert "objet qui flotte" in ci.message(PHARE, ci.contexte_voulu(PHARE))   # pas de fond uni : cherché
    m = ci.message(CONSIGNE, [], [{"type": "bicycle", "pieces": PIECES_VELO}])
    assert "Liste de contrôle" in m and "- frein ; 2 ; un par roue ; un type par roue" in m


def test_lire_liste_normalise_et_refuse():
    o = ci.lire_liste(json.dumps({"objets": [{"type": " Mountain Bicycle ", "pieces": PIECES_VELO + [{"x": 1}, "y"]},
                                             {"type": "vide", "pieces": []}, {"pieces": PIECES_VELO}]}))
    assert [p["nom"] for p in o[0]["pieces"]] == ["frein (1 sur 2)", "frein (2 sur 2)", "pédale (1 sur 2)",
                                                   "pédale (2 sur 2)"]   # regroupés par le modèle : une ligne chacun
    assert o[0]["type"] == "mountain bicycle" and len(o) == 1
    assert o[0]["pieces"][1] == {"nom": "frein (2 sur 2)", "nombre": "1", "position": "un par roue",
                                 "coherence": "un type par roue"}
    assert ci.lire_liste('{"objets": []}') == []
    for t in ("", "rien", '{"objets": "x"}'):
        with pytest.raises(ValueError):
            ci.lire_liste(t)


def test_cache_par_consigne_et_par_type(tmp_path):
    c = ci.CachePieces(tmp_path / "p.json")
    assert c.chercher(CONSIGNE) is None
    c.garder(CONSIGNE, [{"type": "bicycle", "pieces": PIECES_VELO}])
    c.garder(PHARE, [])
    c = ci.CachePieces(tmp_path / "p.json")   # relu depuis le disque
    assert c.chercher(CONSIGNE)[0]["type"] == "bicycle"
    assert c.chercher("A blue Bicycle at night")[0]["pieces"] == PIECES_VELO   # type nommé : pas de nouvel appel
    assert c.chercher("two bicycles") is None and c.chercher("a motorbicycle") is None   # mots entiers seulement
    assert c.chercher(PHARE) == []   # consigne déjà vue, sans objet à vérifier
    assert c.d["version"] == ci.VERSION_PIECES
    (tmp_path / "abime.json").write_text("{", encoding="utf-8")
    assert ci.CachePieces(tmp_path / "abime.json").chercher(CONSIGNE) is None


def test_lire_liste_garde_exemplaires_et_nombres_hors_bornes():
    o = ci.lire_liste(json.dumps({"objets": [{"type": "bicycle", "pieces": [
        {"nom": "frein de la roue arrière", "nombre": "1"}, {"nom": "rayon", "nombre": "32"},
        {"nom": "selle", "nombre": "une"}]}]}))
    assert [p["nom"] for p in o[0]["pieces"]] == ["frein de la roue arrière", "rayon", "selle"]


def test_cache_d_une_autre_version_ignore(tmp_path):
    f = tmp_path / "p.json"
    f.write_text(json.dumps({"types": {"bicycle": PIECES_VELO}, "consignes": {}}), encoding="utf-8")   # forme C7
    c = ci.CachePieces(f)
    assert c.chercher(CONSIGNE) is None   # ancienne liste regroupée : redemandée
    c.garder(CONSIGNE, [{"type": "bicycle", "pieces": PIECES_VELO}])
    assert json.loads(f.read_text(encoding="utf-8"))["version"] == ci.VERSION_PIECES
    assert ci.CachePieces(f).chercher(CONSIGNE)[0]["type"] == "bicycle"


def test_piece_non_visible_n_est_pas_un_defaut():
    v = ci.lire_verdict(json.dumps({"defauts": [], "pieces": [
        {"piece": "tête", "statut": "non visible", "detail": "hors cadre"},
        {"piece": "frein arrière", "statut": "Non-Visible"}, {"piece": "pédale droite", "statut": "absent"}]}))
    assert [p["statut"] for p in v["pieces"]] == ["non_visible", "non_visible", "absent"]
    assert [o["description"] for o in v["defauts"]] == ["pédale droite : absent"] and v["graves"] == 1


@pytest.fixture
def ctx3(tmp_path):
    reg = reglages()
    reg.taches["liste_pieces"] = ["lite"]
    reg.dossier_prive = tmp_path
    return Contexte(reg, Compteurs(":memory:"))


def test_liste_demandee_une_fois_puis_en_cache(ctx3, png, monkeypatch):
    api = poser(monkeypatch, [LISTE, gemini({"defauts": []}), gemini({"defauts": []})])
    v = json.loads(ci.controle_image(ctx3, png, CONSIGNE, liste=True).texte)
    assert v["controle"]["liste_pieces"] == "modèle" and v["controle"]["objets"] == ["bicycle"]
    assert all("inline_data" not in p for p in api.requetes[0][1]["contents"][0]["parts"])   # liste : sans l'image
    corps = api.requetes[1][1]
    assert "Liste de contrôle" in corps["contents"][0]["parts"][1]["text"]
    assert "exemplaire par exemplaire" in json.dumps(corps, ensure_ascii=False)
    v = json.loads(ci.controle_image(ctx3, png, CONSIGNE, liste=True).texte)
    assert v["controle"]["liste_pieces"] == "cache" and len(api.requetes) == 3


def test_pieces_non_conformes_deviennent_des_defauts(ctx3, png, monkeypatch):
    rep = {"defauts": [], "resume": "r", "pieces": [
        {"objet": "bicycle", "piece": "frein arrière", "statut": "absent", "detail": "rien sur la roue arrière",
         "correction_en": "rear brake caliper"},
        {"piece": "pédale gauche", "statut": "mal placé", "gravite": "mineur"},
        {"piece": "selle", "statut": "present"}, {"piece": "chaîne", "statut": "bizarre"}, {"statut": "absent"}]}
    poser(monkeypatch, [LISTE, gemini(rep)])
    r = ci.controle_image(ctx3, png, CONSIGNE, liste=True)
    v = json.loads(r.texte)
    assert [(o["categorie"], o["gravite"]) for o in v["defauts"]] == [
        ("liste de pièces : absent", "grave"), ("liste de pièces : incoherent", "grave"),
        ("liste de pièces : mal place", "mineur")]
    assert v["defauts"][0]["description"] == "frein arrière : absent (rien sur la roue arrière)"
    assert v["defauts"][0]["correction_en"] == "rear brake caliper"
    assert len(v["pieces"]) == 4 and v["graves"] == 2 and r.mesures["defauts_graves"] == 2
    assert r.mesures["tokens_entree"] == 2600   # appel de la liste compté


def test_liste_indisponible_le_controle_continue(ctx3, png, monkeypatch):
    api = poser(monkeypatch, [gemini("pas de JSON"), gemini({"defauts": []})])
    v = json.loads(ci.controle_image(ctx3, png, CONSIGNE, liste=True).texte)
    assert v["controle"]["liste_pieces"] == "indisponible" and len(api.requetes) == 2
    assert "Liste de contrôle" not in api.requetes[1][1]["contents"][0]["parts"][1]["text"]
    assert not (ctx3.reg.dossier_prive / "pieces.json").exists()   # échec : rien en cache


def test_par_defaut_aucun_appel_de_liste(ctx3, png, monkeypatch):
    api = poser(monkeypatch, [gemini({"defauts": []})])
    v = json.loads(ci.controle_image(ctx3, png, CONSIGNE).texte)
    assert v["controle"]["liste_pieces"] == "désactivée" and len(api.requetes) == 1


def test_double_avis_reunit_les_pieces(ctx3, png, monkeypatch):
    ctx3.reg.taches["controle_image"] = ["lite"]
    ctx3.reg.taches["controle_image_2"] = ["flash"]
    p = {"piece": "frein arrière", "statut": "absent"}
    poser(monkeypatch, [LISTE, gemini({"defauts": [], "pieces": [p]}), gemini({"defauts": [], "pieces": [p]})])
    v = json.loads(ci.controle_image(ctx3, png, CONSIGNE, liste=True).texte)
    assert [x["modele"] for x in v["pieces"]] == ["lite", "flash"] and v["graves"] == 2
