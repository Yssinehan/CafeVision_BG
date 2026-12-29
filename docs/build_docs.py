"""Produit les livrables Word et PDF a partir des sources Markdown.

    .venv\\Scripts\\python docs\\build_docs.py            # tous les documents
Le PDF est exporte par Microsoft Word (table des matieres a jour, rendu identique au .docx).
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
ESP, CAR, MUT = RGBColor(0x3E, 0x27, 0x23), RGBColor(0x9C, 0x5F, 0x2F), RGBColor(0x6B, 0x5E, 0x57)
DOCS = [("docs/sources/fiche_proposition.md", "reports/fiche_proposition", "Fiche de proposition", 10.5),
        ("docs/sources/fiche_contribution.md", "reports/fiche_contribution", "Fiche de contribution", 11),
        ("docs/sources/rapport.md", "reports/rapport", "Rapport technique", 11),
        ("docs/demo.md", "reports/demo", "Démonstration", 10.5)]
INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\)|(?<![\w*])\*[^*\s][^*]*\*(?![\w*]))")


def field(run, code: str, placeholder: str = "") -> None:
    for kind, value in (("begin", None), (None, code), ("separate", None), ("text", placeholder), ("end", None)):
        if kind in ("begin", "separate", "end"):
            e = OxmlElement("w:fldChar")
            e.set(qn("w:fldCharType"), kind)
        else:
            e = OxmlElement("w:instrText" if kind is None else "w:t")
            e.set(qn("xml:space"), "preserve")
            e.text = value
        run._r.append(e)


def shade(element, color: str) -> None:
    s = OxmlElement("w:shd")
    for k, v in (("val", "clear"), ("color", "auto"), ("fill", color)):
        s.set(qn(f"w:{k}"), v)
    element.append(s)


def inline(par, text: str, size: float | None = None, bold: bool = False) -> None:
    for part in INLINE.split(text):
        if not part:
            continue
        run = None
        if part.startswith("**"):
            inline(par, part[2:-2], size, True)
            continue
        if part.startswith("`"):
            run = par.add_run(part[1:-1])
            run.font.name, run.font.size = "Consolas", Pt((size or 11) - 1.5)
        elif part.startswith("[") and "](" in part:
            label, url = re.match(r"\[([^\]]+)\]\(([^)]+)\)", part).groups()
            run = par.add_run(label)
            if url.startswith("http"):
                run.font.color.rgb = CAR
        elif part.startswith("*"):
            run = par.add_run(part[1:-1])
            run.italic = True
        else:
            run = par.add_run(part)
        run.bold = bold or None
        if size and not part.startswith("`"):
            run.font.size = Pt(size)


def table(doc, rows: list[list[str]], aligns: list[str], size: float) -> None:
    head, body = rows[0], rows[1:]
    if not any(head):  # tableau cle / valeur sans en-tete
        head = None
    n = len(rows[0])
    t = doc.add_table(rows=0, cols=n)
    t.style, t.alignment = "Table Grid", WD_TABLE_ALIGNMENT.CENTER
    weight = [max(4, min(45, max(len(re.sub(r"[*`]|\]\([^)]*\)", "", r[i])) for r in rows))) for i in range(n)]
    total = 16.6
    widths = [max(1.6, total * w / sum(weight)) for w in weight]
    widths = [w * total / sum(widths) for w in widths]
    for k, row in enumerate(([head] if head else []) + body):
        r = t.add_row()
        pr = r._tr.get_or_add_trPr()
        pr.append(OxmlElement("w:cantSplit"))
        header = bool(head) and k == 0
        if header:
            pr.append(OxmlElement("w:tblHeader"))
        for i, value in enumerate(row):
            c = r.cells[i]
            c.width = Cm(widths[i])
            p = c.paragraphs[0]
            p.paragraph_format.space_after = p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.keep_with_next = k < 2  # l'en-tete ne reste jamais seul en bas de page
            if aligns[i] == "right":
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            inline(p, value, size - 1.5, bold=header)
            if header:
                shade(c._tc.get_or_add_tcPr(), "3E2723")
                for run in p.runs:
                    run.font.color.rgb = RGBColor(255, 255, 255)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def setup(title: str, size: float) -> Document:
    doc = Document()
    s = doc.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin = s.right_margin = Cm(2.2)
    s.top_margin = s.bottom_margin = Cm(2.1)
    st = doc.styles
    st["Normal"].font.name, st["Normal"].font.size = "Calibri", Pt(size)
    st["Normal"].paragraph_format.space_after, st["Normal"].paragraph_format.line_spacing = Pt(6), 1.12
    for name, pt, before, after in (("Title", 26, 0, 6), ("Heading 1", 18, 18, 6), ("Heading 2", 13.5, 12, 4), ("Heading 3", 11.5, 8, 3)):
        h = st[name]
        h.font.name, h.font.size, h.font.bold, h.font.color.rgb = "Cambria", Pt(pt), True, ESP
        for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            h.element.get_or_add_rPr().get_or_add_rFonts().set(qn(a), "Cambria")
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            h.element.rPr.rFonts.attrib.pop(qn(a), None)
        h.paragraph_format.space_before, h.paragraph_format.space_after, h.paragraph_format.keep_with_next = Pt(before), Pt(after), True
    for old in st["Title"].element.findall(".//" + qn("w:pBdr")):
        old.getparent().remove(old)
    p = s.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"CaféVision Big Data Analytics, {title}   |   ")
    r2 = p.add_run()
    field(r2, "PAGE", "1")
    for x in (r, r2):
        x.font.size, x.font.color.rgb = Pt(9), MUT
    doc.core_properties.title, doc.core_properties.author, doc.core_properties.language = f"CaféVision Big Data Analytics : {title}", "Alaa BOUALI, Yahya CHEIKH LAHLOU, Yassine HANNAOUI", "fr-FR"
    lang = OxmlElement("w:lang")
    lang.set(qn("w:val"), "fr-FR")
    st["Normal"].element.get_or_add_rPr().append(lang)
    return doc


def filled(src: Path) -> str:
    """Remplace {{cle}} et {{table:nom}} par les mesures de docs/resultats.json ; une cle inconnue est une erreur."""
    data = json.loads((ROOT / "docs" / "resultats.json").read_text(encoding="utf-8")) if (ROOT / "docs" / "resultats.json").exists() else {}
    return re.sub(r"\{\{(table:)?(\w+)\}\}", lambda m: str(data["tables" if m[1] else "facts"][m[2]]), src.read_text(encoding="utf-8"))


def cover(doc, lines: list[str]) -> None:
    for k, line in enumerate(lines):
        style = "Title" if line.startswith("# ") else None
        p = doc.add_paragraph(style=style)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        inline(p, line.lstrip("# "), None if style else (16 if k <= 2 else 12.5))
        p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(150 if k == 0 else 60 if k == 3 else 0), Pt(10)
        if style:
            p.runs[0].font.size = Pt(34)
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def convert(src: Path, out: Path, title: str, size: float) -> None:
    doc, text, i, figure = setup(title, size), filled(src), 0, 0
    lines = text.splitlines()
    if "rapport" in src.name:  # version Markdown lisible sur GitHub, avec les valeurs
        out.with_suffix(".md").write_text(text.replace("](../images/", "](../docs/images/"), encoding="utf-8")
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
            continue
        if ln.startswith("```"):
            j = next(k for k in range(i + 1, len(lines)) if lines[k].startswith("```"))
            p = doc.add_paragraph()
            p.paragraph_format.line_spacing, p.paragraph_format.left_indent = 1.0, Cm(0.3)
            shade(p._p.get_or_add_pPr(), "F6F2ED")
            for k, code in enumerate(lines[i + 1:j]):
                run = p.add_run(code)
                run.font.name, run.font.size = "Consolas", Pt(8.5)
                if k < j - i - 2:
                    run.add_break()
            i = j + 1
        elif ln.startswith("<!-- pagebreak"):
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
            i += 1
        elif ln.startswith("<!-- toc"):
            field(doc.add_paragraph().add_run(), 'TOC \\o "1-1" \\h \\z \\u', "Table des matières : clic droit, Mettre à jour les champs.")
            i += 1
        elif ln.startswith("<!-- cover"):  # page de garde : lignes "Libelle : valeur" jusqu'a <!-- /cover -->
            j = next(k for k in range(i + 1, len(lines)) if lines[k].startswith("<!-- /cover"))
            cover(doc, [x for x in lines[i + 1:j] if x.strip()])
            i = j + 1
        elif ln.startswith("<!--"):
            i += 1
        elif m := re.match(r"(#{1,4}) (.+)", ln):
            level = len(m[1])
            if level == 1 and not any(p.style.name == "Title" for p in doc.paragraphs):
                doc.add_paragraph(m[2], style="Title")
            elif "<!-- toc" in "".join(lines[i + 1:i + 3]):  # paragraphe simple : le sommaire ne se cite pas lui-meme
                p = doc.add_paragraph()
                p.paragraph_format.space_before = Pt(18)
                run = p.add_run(m[2])
                run.font.name, run.font.size, run.bold, run.font.color.rgb = "Cambria", Pt(18), True, ESP
            else:
                doc.add_heading(m[2], max(1, level - 1))
            i += 1
        elif m := re.match(r"!\[(.*?)\]\((.+?)\)(?:<!--(\d+(?:\.\d+)?)-->)?", ln):
            img = (src.parent / m[2]).resolve()
            p = doc.add_paragraph()
            p.alignment, p.paragraph_format.keep_with_next = WD_ALIGN_PARAGRAPH.CENTER, True
            p.add_run().add_picture(str(img), width=Cm(float(m[3] or 16.4)))
            figure += 1
            c = doc.add_paragraph()
            c.alignment = WD_ALIGN_PARAGRAPH.CENTER
            inline(c, f"*Figure {figure}. {m[1]}*", 9.5)
            i += 1
        elif ln.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            table(doc, [block[0], *block[2:]], ["right" if c.endswith(":") and not c.startswith(":") else "left" for c in block[1]], size)
        elif ln.startswith(">"):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.4)
            shade(p._p.get_or_add_pPr(), "F6F2ED")
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(lines[i].lstrip("> "))
                i += 1
            inline(p, " ".join(buf))
        elif m := re.match(r"(\s*)([-*]|\d+\.) (.+)", ln):
            p = doc.add_paragraph(style="List Bullet" if m[2] in "-*" else "List Number")
            p.paragraph_format.space_after = Pt(3)
            inline(p, m[3])
            i += 1
        else:
            buf = []
            while i < len(lines) and lines[i].strip() and not re.match(r"(#|\||```|<!--|!\[|>|\s*[-*] |\s*\d+\. )", lines[i]):
                buf.append(lines[i].strip())
                i += 1
            p = doc.add_paragraph()
            p.paragraph_format.keep_with_next = buf[-1].endswith(":")  # une phrase d'annonce reste avec sa liste
            inline(p, " ".join(buf))
    _restart_numbering(doc)
    out.parent.mkdir(exist_ok=True)
    doc.save(out)


def _restart_numbering(doc) -> None:
    """Chaque liste numerotee repart a 1 (python-docx les enchaine par defaut)."""
    numbering = doc.part.numbering_part.numbering_definitions._numbering
    base = doc.styles["List Number"].element.pPr.numPr.numId.val
    abstract = next(n for n in numbering.num_lst if n.numId == base).abstractNumId.val
    previous, current = False, None
    for p in doc.paragraphs:
        is_list = p.style.name == "List Number"
        if is_list and not previous:
            num = numbering.add_num(abstract)
            num.add_lvlOverride(ilvl=0).add_startOverride(1)
            current = num.numId
        if is_list:
            pr = p._p.get_or_add_pPr().get_or_add_numPr()
            pr.get_or_add_ilvl().val = 0
            pr.get_or_add_numId().val = current
        previous = is_list


def to_pdf(paths: list[Path]) -> None:
    files = ",".join(f"'{p}'" for p in paths)
    ps = f"""$w = New-Object -ComObject Word.Application; $w.Visible = $false; $w.DisplayAlerts = 0
foreach ($f in {files}) {{ $d = $w.Documents.Open($f); foreach ($t in $d.TablesOfContents) {{ $t.Update() }}; $d.Save()
  $d.ExportAsFixedFormat([IO.Path]::ChangeExtension($f, 'pdf'), 17); "$([IO.Path]::GetFileName($f)) : $($d.ComputeStatistics(2)) page(s)"; $d.Close($false) }}
$w.Quit()"""
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


if __name__ == "__main__":
    done = []
    for source, target, name, pt in DOCS:
        if (ROOT / source).exists() and (len(sys.argv) < 2 or sys.argv[1] in source):
            convert(ROOT / source, ROOT / f"{target}.docx", name, pt)
            done.append(ROOT / f"{target}.docx")
    to_pdf(done)
