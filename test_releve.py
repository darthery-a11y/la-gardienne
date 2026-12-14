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

    def lance(*options):
        r = subprocess.run([sys.executable, str(Path(__file__).parent / "releve_observations.py"), "--modele", str(modele),
                            "--date", "13/12/2001", *options], capture_output=True, text=True, encoding="utf-8")
        return r.stdout, r.stderr

    out, err = lance("--jamais")
    court, _ = lance()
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
    }
    for nom, ok in cas.items():
        print(f"{nom} : {'RÉUSSI' if ok else 'ÉCHOUÉ'}")
    echec = sum(not ok for ok in cas.values())
    if echec:
        print(out, err)
    print(f"Total : {len(cas) - echec}/{len(cas)} réussis")
    sys.exit(1 if echec else 0)
