"""Cas construits pour publier_module.py (sans git ni contrôle). Usage : python test_publier.py"""
import contextlib
import io
import pathlib
import sys
import tempfile
from datetime import date
sys.stdout.reconfigure(encoding="utf-8")  # console Windows hors UTF-8 : accents et flèches

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import publier_module as pm  # noqa: E402

ok = ko = 0


def verifie(nom, cond):
    global ok, ko
    print(("OK   " if cond else "ÉCHEC") + " " + nom)
    ok, ko = ok + bool(cond), ko + (not cond)


def monde(t):
    m, h, r = t / "modele", t / "home", t / "racine"
    (m / "comportement-general").mkdir(parents=True)
    (m / "commun").mkdir()
    (m / "clearprob").mkdir()
    (m / "comportement-general" / "CLAUDE-global.md").write_text("# G\nModule comportement-general v2.3, tenu\n- r\n", encoding="utf-8")
    (m / "comportement-general" / "regles-a-la-demande.md").write_text("# à la demande\n", encoding="utf-8")
    (m / "comportement-general" / "MODULE.md").write_text("# fiche\n- Version : v2.3 (déployée le 01/12/2001)\n", encoding="utf-8")
    (m / "commun" / "CLAUDE-commun.md").write_text("# commun\n", encoding="utf-8")
    (m / "clearprob" / "SKILL.md").write_text("# CLEARprob\nSkill utilisateur v4.1, tenu par v0.0\n", encoding="utf-8")
    (m / "clearprob" / "MODULE.md").write_text("- Version : v4.1 (13/12/2001 ; v4.0 le 13/12/2001)\n", encoding="utf-8")
    (h / ".claude").mkdir(parents=True)
    (h / ".claude" / "CLAUDE.md").write_text("ancien\n", encoding="utf-8")
    r.mkdir()
    return m, h, r


def lance(t, *args):
    m, h, r = t / "modele", t / "home", t / "racine"
    with contextlib.redirect_stdout(io.StringIO()) as out:
        code = pm.main([*args, "-m", "test", "--sans-commit", "--sans-controle",
                        "--modele", str(m), "--home", str(h), "--racine", str(r)])
    return code, out.getvalue()


auj = date.today().strftime("%d/%m/%Y")
with tempfile.TemporaryDirectory() as d:
    t = pathlib.Path(d)
    m, h, r = monde(t)

    code, _ = lance(t, "global", "--dry-run", "--version", "v2.4")
    verifie("simulation : rien ne change", code == 0 and (h / ".claude" / "CLAUDE.md").read_text(encoding="utf-8") == "ancien\n"
            and "v2.3" in (m / "comportement-general" / "CLAUDE-global.md").read_text(encoding="utf-8"))

    code, _ = lance(t, "global", "--version", "v2.4")
    src = (m / "comportement-general" / "CLAUDE-global.md").read_text(encoding="utf-8")
    verifie("global : code 0", code == 0)
    verifie("global : version dans l'en-tête", "comportement-general v2.4, tenu" in src)
    verifie("global : copie identique", (h / ".claude" / "CLAUDE.md").read_text(encoding="utf-8") == src)
    verifie("global : fichier à la demande copié", (h / ".claude" / "regles-a-la-demande.md").exists())
    verifie("global : MODULE.md version et date",
            f"- Version : v2.4 (déployée le {auj})" in (m / "comportement-general" / "MODULE.md").read_text(encoding="utf-8"))

    code, _ = lance(t, "clearprob", "--version", "v4.2")
    fiche = (m / "clearprob" / "MODULE.md").read_text(encoding="utf-8")
    skill = (m / "clearprob" / "SKILL.md").read_text(encoding="utf-8")
    verifie("clearprob : version dans l'en-tête du skill, une seule fois", skill == "# CLEARprob\nSkill utilisateur v4.2, tenu par v0.0\n")
    verifie("clearprob : copie dans skills/ identique", (h / ".claude" / "skills" / "clearprob" / "SKILL.md").read_text(encoding="utf-8") == skill)
    (m / "clearprob" / "SKILL.md").write_text("# sans en-tête\n", encoding="utf-8")
    code3, out = lance(t, "clearprob", "--version", "v4.3")
    verifie("clearprob : en-tête sans version → échec avant toute copie", code3 == 1 and "introuvable" in out
            and (h / ".claude" / "skills" / "clearprob" / "SKILL.md").read_text(encoding="utf-8") == skill)
    verifie("clearprob : seule la première version et la première date changent",
            code == 0 and fiche == f"- Version : v4.2 ({auj} ; v4.0 le 13/12/2001)\n")

    code, _ = lance(t, "commun")
    verifie("commun : copie à la racine", code == 0 and (r / "CLAUDE.md").read_text(encoding="utf-8") == "# commun\n")

    code, out = lance(t, "global", "--version", "2.5")
    verifie("version mal formée refusée", code == 1 and "mal formée" in out)

    (m / "commun" / "CLAUDE-commun.md").unlink()
    code, out = lance(t, "commun")
    verifie("source absente : échec", code == 1 and "source absente" in out)

    (m / "comportement-general" / "CLAUDE-global.md").write_text("# sans en-tête\n", encoding="utf-8")
    code, out = lance(t, "global", "--version", "v2.6")
    verifie("en-tête sans version : échec avant toute copie", code == 1 and "introuvable" in out)

print(f"{ok} OK, {ko} échec(s)")
sys.exit(1 if ko else 0)
