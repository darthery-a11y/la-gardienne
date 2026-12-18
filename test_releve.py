"""Cas construits pour releve_observations.py. Usage : python test_releve.py (dossier temporaire, supprimé à la fin)"""
import subprocess, sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")  # console Windows hors UTF-8 : accents et flèches

with tempfile.TemporaryDirectory() as d:
    T = Path(d)
    racine = T / "Claude Code"
    modele = racine / "gardienne" / "modele"
    for sous in ("comportement-general", "commun", "blocs"):
        (modele / sous).mkdir(parents=True)
    (modele / "comportement-general" / "CLAUDE-global.md").write_text("- a [G-01]\n- b [G-02]\n", encoding="utf-8")
    (modele / "comportement-general" / "regles-a-la-demande.md").write_text("- e [G-09]\n", encoding="utf-8")
    (modele / "commun" / "CLAUDE-commun.md").write_text("- c [C-01]\n", encoding="utf-8")
    (modele / "blocs" / "x.md").write_text("Clients : S1\n- d [B-X-01]\n", encoding="utf-8")
    (racine / "S1").mkdir()
    (racine / "S1" / "CLAUDE.local.md").write_text(
        "# S1\n- hors partie (01/01/2001) [L-09]\n## CLEARprob\n"
        "- r1 jeune (05/12/2001, x) [L-01]\n"
        "- r2 due 15 (25/11/2001, x) [L-02]\n"
        "- r3 due 30, 15 faite (10/11/2001, x ; ex. 15 j) [L-03]\n"
        "- r4 due 60 (01/10/2001, x ; ex. 30 j) [L-04]\n"
        "- r5 tout fait (01/01/2001, x ; ex. 60 j) [L-05]\n"
        "- r6 sans id (01/12/2001, x)\n"
        "- r7 sans date [L-07]\n"
        "@C:/bloc.md\n- après import (01/01/2001) [L-08]\n", encoding="utf-8")
    (racine / "S1" / "bot").mkdir()
    (racine / "S1" / "bot" / "CLAUDE.local.md").write_text("## CLEARprob\n- rb (20/11/2001, x) [L-01]\n", encoding="utf-8")
    (modele / "observations.md").write_text(
        "# en-tête\n"
        "- 10/12/2001 · S1 · G-01 · a servi\n"
        "- 11/12/2001 · S1 · L-02 · non respectée : reformuler\n"
        "- 11/12/2001 · S2 · L-02 · a gêné\n"
        "- 12/12/2001 · S1 · Z-99 · ?\n"
        # formats rencontrés : sans tiret ; règle locale en 5 champs ; règle du fichier à la demande
        "13/12/2001 · S1 · G-02 · non respectée, corrigée par moi : sans tiret\n"
        "13/12/2001 · S1 · S1/bot · L-01 · non respectée : règle locale d'un bot, 5 champs · suite\n"
        "\n"
        "- 13/12/2001 · S1 · G-09 · a servi\n"
        "note libre sans date\n"
        "- 13/12/2001 · S1 · pas d'identifiant ici\n", encoding="utf-8")

    # Faux lanceurs de l'outil ia (le vrai n'est jamais appelé) : bilan au format réel du 18/12/2001
    faux = T / "faux-ia"
    faux.mkdir()
    def faux_ia(nom, bilan=None, corps=None):
        if bilan is not None:
            (faux / f"{nom}.txt").write_text(bilan, encoding="utf-8")
            corps = f'@type "{faux / (nom + ".txt")}"'
        (faux / f"{nom}.cmd").write_text("@echo off\r\n" + corps + "\r\n", encoding="utf-8")
        return faux / f"{nom}.cmd"
    tete = "Bilan sur 15 jours : 40 appels.\n\nPar tâche : nom | appels | réussis | bascules | durée moyenne | utile / noté\n"
    ia_normal = faux_ia("normal", tete +
        "  classer | 7 | 5 | 5 | 140.6 s | 0 / 0\n"
        "  contredire | 4 | 4 | 1 | 11.4 s | 1 / 1\n"
        "  lire-page | 18 | 15 | 2 | 7.7 s | 13 / 19 | citations validées en moyenne : 88 %\n"
        "Réponse du modèle : texte secret de la requête\n"
        "\nPar modèle : nom | appels | réussis | échecs avant bascule | durée moyenne | utile / noté\n"
        "  gemini-3.5-flash-lite | 48 | 48 | 3 | 26.8 s | 2 / 2 | citations validées en moyenne : 86 %\n"
        "\nÉchecs : entree ×9, refus ×48\n")
    ia_seuils = faux_ia("seuils", tete +
        "  contredire | 25 | 25 | 0 | 9.0 s | 10 / 22\n"
        "  lire-page | 30 | 30 | 0 | 7.0 s | 12 / 20\n")
    ia_echec = faux_ia("echec", corps="echo erreur 1>&2\r\nexit /b 4")
    ia_lent = faux_ia("lent", corps=f'"{sys.executable}" -c "import time; time.sleep(5)"')

    def lance(*options, ia=ia_normal):
        r = subprocess.run([sys.executable, str(Path(__file__).parent / "releve_observations.py"), "--modele", str(modele),
                            "--date", "13/12/2001", "--ia", str(ia), "--ia-debut", "17/12/2001", *options], capture_output=True, text=True, encoding="utf-8")
        return r.stdout, r.stderr, r.returncode

    out, err, _ = lance("--jamais")
    court, _, _ = lance()
    seuil_out, _, _ = lance(ia=ia_seuils)
    absent_out, _, absent_code = lance(ia=faux / "inexistant.cmd")
    echec_out, _, echec_code = lance(ia=ia_echec)
    sys.path.insert(0, str(Path(__file__).parent))
    import releve_observations as R
    debut = __import__("time").monotonic()
    lent = R.partie_ia(ia_lent, delai=1)
    lent_duree = __import__("time").monotonic() - debut
    sans_lire = R.partie_ia(faux_ia("sans-lire", tete + "  contredire | 4 | 4 | 1 | 11.4 s | 1 / 1\n"))
    # configuration de l'installation (lanceur de l'outil ia, date de mise en service) lue par LA_GARDIENNE_CONFIG
    conf = T / "installation.json"
    conf.write_text(__import__("json").dumps({"atelier": str(T / "atelier"), "ia_debut": "17/12/2001"}), encoding="utf-8")
    conf_lue = subprocess.run([sys.executable, "-c", "import releve_observations as R; print(R.IA); print(R.IA_DEBUT)"],
                              cwd=Path(__file__).parent, capture_output=True, text=True, encoding="utf-8",
                              env=dict(__import__("os").environ, LA_GARDIENNE_CONFIG=str(conf))).stdout
    # outil ia absent de l'installation (configuration sans « atelier ») : partie sautée, relevé réussi
    sans_ia = subprocess.run([sys.executable, str(Path(__file__).parent / "releve_observations.py"), "--modele", str(modele),
                              "--date", "13/12/2001"], capture_output=True, text=True, encoding="utf-8",
                             env=dict(__import__("os").environ, LA_GARDIENNE_CONFIG=str(T / "absente.json")))
    ligne = lambda titre, texte=None: (texte or out).split(titre)[1].split("\n")[0]
    cas = {
        "compte local par section": "S1 · L-02=1" in out,
        "id local inconnu dans une autre section": "S2 · L-02" in ligne("Identifiants inconnus :"),
        "id de module inconnu": "Z-99" in ligne("Identifiants inconnus :"),
        "jamais citées sans G-01": "G-01" not in ligne("Jamais citées") and "B-X-01" in ligne("Jamais citées"),
        "non respectée relevée": "S1 · L-02 · non respectée" in out,
        "gêne relevée": "S2 · L-02 · a gêné" in out,
        "L-01 jeune non due": "S1 · L-01 · 8 j" not in out,
        "L-02 due à 15 j": "S1 · L-02 · 18 j · examen 15 j" in out,
        "L-03 due à 30 j": "S1 · L-03 · 33 j · examen 30 j" in out,
        "L-04 due à 60 j": "S1 · L-04 · 73 j · examen 60 j" in out,
        "L-05 tout fait": "L-05" not in out,
        "bot lu": "S1/bot · L-01 · 23 j · examen 15 j" in out,
        "sans id à compléter et due": "manque identifiant [L-nn] · r6" in out and "sans id · 12 j" not in out,
        "sans date à compléter": "manque date · r7" in out,
        "hors partie ignorée": "L-09" not in out and "L-08" not in out,
        "ligne sans tiret lue": "G-02=1" in out and "S1 · G-02 · non respectée, corrigée par moi" in out,
        "règle locale en 5 champs lue": "S1/bot · L-01=1" in out and "S1/bot · L-01" not in ligne("Identifiants inconnus :"),
        "effet contenant un séparateur gardé entier": "5 champs · suite" in out,
        "règle du fichier à la demande connue": "G-09=1" in out and "G-09" not in ligne("Identifiants inconnus :"),
        "total des observations": "observations : 7" in out,
        "lignes non comprises signalées": "non comprises, à corriger dans observations.md (2)" in out
                                          and "  - note libre sans date" in out and "  - - 13/12/2001 · S1 · pas d'identifiant ici" in out,
        "sans --jamais : nombre seul": "(2) ; liste : option --jamais" in ligne("Jamais citées", court) and "B-X-01" not in court,
        "ia : bilan normal repris": "Outil ia (ia bilan --depuis " in out and "cumul depuis le 17/12/2001" in out and "  classer | 7 | 5 | 5 | 140.6 s | 0 / 0" in out
                                     and "gemini-3.5-flash-lite | 48" in out and "Échecs : entree ×9" in out,
        "ia : ligne de contenu écartée": "texte secret" not in out and "(1 ligne(s) du bilan écartée(s)" in out,
        "ia : rappel du seuil et butoir": "60 % d'usages notés utiles après 20 usages notés" in out and "17/03/2002" in out and "cumul depuis le 17/12/2001" in seuil_out,
        "ia : moins de 20 usages": "contredire : 4 appels, 1 notés, 1 utiles (100 % utiles) → pas encore 20 usages" in out
                                   and "lire-page : 18 appels, 19 notés, 13 utiles (68 % utiles) → pas encore 20 usages" in out,
        "ia : sous le seuil": "contredire : 25 appels, 22 notés, 10 utiles (45 % utiles) → sous le seuil" in seuil_out,
        "ia : seuil atteint (60 % pile)": "lire-page : 30 appels, 20 notés, 12 utiles (60 % utiles) → seuil atteint" in seuil_out,
        "ia : tâche absente du bilan": any(l.startswith("  - lire-page : absente du bilan") for l in sans_lire),
        "ia absent : ligne, relevé réussi": "Outil ia : bilan indisponible (lanceur absent" in absent_out and absent_code == 0
                                            and "Règles CLEARprob à compléter" in absent_out,
        "ia en échec : ligne, relevé réussi": "Outil ia : bilan indisponible (code de sortie 4)" in echec_out and echec_code == 0
                                              and "Seuils d'utilité" not in echec_out,
        "ia : configuration lue (atelier, mise en service)": str(T / "atelier" / "aiguilleur" / "ia.cmd") in conf_lue
                                                             and "2001-12-17" in conf_lue,
        "ia non installé : partie sautée, relevé réussi": sans_ia.returncode == 0 and "partie sautée" in sans_ia.stdout
                                                          and "Règles CLEARprob à compléter" in sans_ia.stdout,
        "ia : mise en service non configurée": "30 derniers jours" in sans_lire[0]
                                               and any("90 jours après" in l for l in sans_lire),
        "ia trop lent : arrêté au délai": lent == ["Outil ia : bilan indisponible (délai de 1 s dépassé)"] and lent_duree < 4,
    }
    for nom, ok in cas.items():
        print(f"{nom} : {'RÉUSSI' if ok else 'ÉCHOUÉ'}")
    echec = sum(not ok for ok in cas.values())
    if echec:
        print(out, err)
    print(f"Total : {len(cas) - echec}/{len(cas)} réussis")
    sys.exit(1 if echec else 0)
