"""Tâche `convertir` : documents construits pour l'occasion, convertis en local par MarkItDown (aucun appel)."""
import json
import zipfile

import pytest

from ia.__main__ import principal


@pytest.fixture(autouse=True)
def prive(tmp_path, monkeypatch):
    monkeypatch.setenv("IA_PRIVE", str(tmp_path / "prive"))
    return tmp_path / "prive"


def faire_docx(chemin, phrases):
    corps = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in phrases)
    with zipfile.ZipFile(chemin, "w") as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels",
                   '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml",
                   '<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                   f"<w:body>{corps}</w:body></w:document>")


def faire_pdf(chemin, phrase):
    """PDF d'une page, écrit à la main (table des positions calculée)."""
    flux = f"BT /F1 14 Tf 72 720 Td ({phrase}) Tj ET".encode("latin-1")
    objets = [b"<< /Type /Catalog /Pages 2 0 R >>",
              b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
              b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
              b"<< /Length %d >>\nstream\n" % len(flux) + flux + b"\nendstream",
              b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, positions = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objets, 1):
        positions.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objets) + 1)
    out += b"".join(b"%010d 00000 n \n" % p for p in positions)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objets) + 1, xref)
    chemin.write_bytes(bytes(out))


def faire_xlsx(chemin):
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Budget"
    ws.append(["Poste", "Montant"])
    ws.append(["Buvette", 420])
    ws.append(["Affiches", 35])
    wb.save(chemin)


def faire_pptx(chemin):
    from pptx import Presentation
    prs = Presentation()
    diapo = prs.slides.add_slide(prs.slide_layouts[1])
    diapo.shapes.title.text = "Vide-grenier de printemps"
    diapo.placeholders[1].text = "Quatre-vingts exposants attendus"
    prs.save(chemin)


def convertir(capsys, *argv):
    rc = principal(["convertir", *argv])
    return rc, capsys.readouterr()


def test_quatre_formats_et_html(tmp_path, capsys):
    faire_docx(tmp_path / "note.docx", ["Compte rendu de la réunion", "La buvette ouvrira à huit heures."])
    faire_pdf(tmp_path / "affiche.pdf", "Grand vide-grenier le dimanche matin")
    faire_xlsx(tmp_path / "budget.xlsx")
    faire_pptx(tmp_path / "plan.pptx")
    (tmp_path / "page.html").write_text("<html><body><h1>Horaires</h1><p>Ouverture <b>à 8 h</b>.</p>"
                                        "<script>alert(1)</script></body></html>", encoding="utf-8")
    attendus = {"note.docx": ["Compte rendu de la réunion", "huit heures"],
                "affiche.pdf": ["Grand vide-grenier le dimanche matin"],
                "budget.xlsx": ["Buvette", "420", "Affiches"],
                "plan.pptx": ["Vide-grenier de printemps", "Quatre-vingts exposants"],
                "page.html": ["# Horaires", "Ouverture"]}
    for nom, morceaux in attendus.items():
        rc, sortie = convertir(capsys, "--entree", str(tmp_path / nom))
        assert rc == 0, (nom, sortie.err)
        for m in morceaux:
            assert m in sortie.out, (nom, m, sortie.out)
        assert "— local ; id" in sortie.out


def test_toutes_classes_admises_et_journal(tmp_path, capsys, prive):
    faire_docx(tmp_path / "confidentiel.docx", ["Procès-verbal confidentiel"])
    for classe in ("A", "B", "C"):
        rc, sortie = convertir(capsys, "--entree", str(tmp_path / "confidentiel.docx"), "--classe", classe)
        assert rc == 0 and "Procès-verbal" in sortie.out
    rc, sortie = convertir(capsys, "--entree", str(tmp_path / "confidentiel.docx"))   # classe facultative
    assert rc == 0
    journal = (prive / "journal.jsonl").read_text(encoding="utf-8")
    assert "Procès" not in journal and "confidentiel" not in journal          # aucun contenu au journal
    lignes = [json.loads(l) for l in journal.splitlines()]
    assert [l["classe"] for l in lignes] == ["A", "B", "C", None]
    assert all(l["tache"] == "convertir" and l["statut"] == "ok" and l["modele"] == "" for l in lignes)


def test_texte_long_dans_un_fichier(tmp_path, capsys, prive):
    faire_docx(tmp_path / "long.docx", [f"Paragraphe numéro {i} du règlement intérieur." for i in range(200)])
    rc, sortie = convertir(capsys, "--entree", str(tmp_path / "long.docx"))
    assert rc == 0 and "Résultat long" in sortie.out
    fichiers = list((prive / "sorties").iterdir())
    assert len(fichiers) == 1 and "Paragraphe numéro 199" in fichiers[0].read_text(encoding="utf-8")
    rc, sortie = convertir(capsys, "--entree", str(tmp_path / "long.docx"), "--sortie", str(tmp_path / "r.txt"))
    assert rc == 0 and "Paragraphe numéro 0" in (tmp_path / "r.txt").read_text(encoding="utf-8")


def test_entrees_refusees(tmp_path, capsys):
    rc, sortie = convertir(capsys, "--entree", str(tmp_path / "absent.docx"))
    assert rc == 6 and "introuvable" in sortie.err
    (tmp_path / "image.png").write_bytes(b"\x89PNG")
    rc, sortie = convertir(capsys, "--entree", str(tmp_path / "image.png"))
    assert rc == 6 and "non pris en charge" in sortie.err
    (tmp_path / "abime.docx").write_bytes(b"PK\x03\x04" + bytes(range(256)) * 20)   # archive Word abîmée
    rc, sortie = convertir(capsys, "--entree", str(tmp_path / "abime.docx"))
    assert rc == 6 and "conversion impossible" in sortie.err
