"""Acceptance tests for the review-ready proposal profile."""
from pathlib import Path
import json
import shutil
import subprocess
import sys

import pytest
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Mm
from pypdf import PdfReader

STYLE = Path(__file__).resolve().parents[1] / "skills" / "cn-formal-style"
SAMPLE = STYLE / "assets/proposal-sample/content.json"
sys.path.insert(0, str(STYLE / "scripts"))
from formal_doc import compose  # noqa: E402
from navigation import audit_docx, inspect_pair  # noqa: E402


@pytest.fixture
def sample():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


def test_default_is_the_approved_layout(sample):
    doc, cached = compose(sample, SAMPLE.parent)
    cover, back = doc.sections
    assert cover.page_width.twips == Mm(210).twips
    assert cover.left_margin.twips == cover.right_margin.twips == Mm(26).twips
    assert cover.top_margin.twips == Mm(25).twips
    assert cover.bottom_margin.twips == Mm(23).twips
    assert cover.different_first_page_header_footer
    assert not cover.first_page_header.paragraphs[0].text
    assert not cover.first_page_footer.paragraphs[0].text
    assert not back.header.is_linked_to_previous and not back.footer.is_linked_to_previous
    assert not back.header.paragraphs[0].text and not back.footer.paragraphs[0].text
    assert cover.header.paragraphs[0].style.name == "Running"
    assert cover.footer.paragraphs[0]._p.xpath(".//w:instrText/text()")[0].strip() == "PAGE"
    assert doc.paragraphs[0].style.name == "Cover Role"
    assert doc.styles["Title"].paragraph_format.alignment == WD_ALIGN_PARAGRAPH.CENTER
    assert doc.styles["Proposal Body"].paragraph_format.line_spacing == 1.5
    assert not doc.styles["TOC Heading"].font.bold
    toc_title = next(p for p in doc.paragraphs if p.text == "目录")
    assert toc_title.style.name == "TOC Heading"
    assert toc_title.style.element.rPr.rFonts.get(qn("w:eastAsia")) == "Noto Sans CJK SC"
    assert len(cached) == 21
    for i in range(1, 5):
        st = doc.styles[f"Heading {i}"]
        assert st.paragraph_format.alignment == WD_ALIGN_PARAGRAPH.LEFT
        assert st.paragraph_format.keep_with_next
        assert st.element.pPr.numPr.ilvl.val == i - 1
    assert [p.text for p in doc.paragraphs if p.style.name == "Revision"] == ["修订记录"]
    assert len(doc.tables) == 5


def test_native_light_tables_figures_and_captions(sample):
    doc, _ = compose(sample, SAMPLE.parent)
    for t in doc.tables:
        pr = t._tbl.tblPr
        assert pr.xpath("./w:tblBorders/w:insideV/@w:val") == ["nil"]
        assert pr.xpath("./w:tblBorders/w:insideH/@w:val") == ["single"]
        assert t._tbl.xpath("./w:tr[1]/w:trPr/w:tblHeader")
    drawings = doc.element.xpath(".//wp:inline")
    assert len(drawings) == 2
    ns = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
    assert all(d.get("distL") == d.get("distR") == "0" for d in drawings)
    assert all(d.find(ns+"docPr").get("descr") for d in drawings)
    assert [p.text.split()[1] for p in doc.paragraphs if p.style.name == "Caption"] == ["1", "2"]
    assert [p.text.split()[1] for p in doc.paragraphs if p.style.name == "Table Title"] == [
        "1", "2", "3", "4", "5"
    ]
    assert len([c for c in doc.element.xpath(".//w:instrText/text()") if c.strip().startswith("SEQ ")]) == 7


def test_content_controls_and_edition_options(sample):
    sample["history"] = [["V0.9", "2026-12-12", "", "", "", "修订"],
                         ["V1.0", "2026-12-16", "编写人", "", "", "初稿"]]
    sample["depth"] = 4
    sample["back"] = False
    doc, pages = compose(sample, SAMPLE.parent)
    assert len(doc.sections) == 1
    assert len(pages) == 22
    assert [t.text for t in doc.tables[0].rows[2].cells][2] == "编写人"
    assert next(p for p in doc.paragraphs if p.style.name == "Revision").paragraph_format.page_break_before
    assert next(p for p in doc.paragraphs if p.style.name == "Heading 1").paragraph_format.page_break_before
    assert audit_docx(doc)[0] == 4
    assert not any(p.style.name == "Back Mark" for p in doc.paragraphs)


def test_long_revision_does_not_crowd_the_directory(sample):
    sample["history"][-1][5] = "较长的修订说明。" * 20
    doc, _ = compose(sample, SAMPLE.parent)
    assert doc.tables[0].rows[1].cells[-1].text == sample["history"][-1][-1]
    assert next(p for p in doc.paragraphs if p.style.name == "Revision").paragraph_format.page_break_before


def test_classic_available_in_json_and_as_an_override(sample):
    sample["profile"] = "classic"
    a, _ = compose(sample, SAMPLE.parent)
    b, _ = compose(sample, SAMPLE.parent, profile="proposal")
    assert a.paragraphs[0].style.name == "Cover Title"
    assert b.paragraphs[0].style.name == "Cover Role"
    assert a.sections[0].left_margin.twips == 1800
    assert b.sections[0].left_margin.twips == Mm(26).twips


@pytest.mark.parametrize("change", [
    {"profile": "unknown"},
    {"template": "example.docx"},
    {"mandatory_template": "bidding-template.docx"},
    {"tender_template": "bidding-template.docx"},
])
def test_does_not_substitute_profile_for_mandatory_template(sample, change):
    with pytest.raises(ValueError, match="Profile|mandatory"):
        compose(sample | change, SAMPLE.parent)


def test_documented_proposal_command(tmp_path):
    if not (shutil.which("soffice") or shutil.which("libreoffice")):
        pytest.skip("Needs LibreOffice for real pagination")
    if not shutil.which("fc-match"):
        pytest.skip("Needs fontconfig to confirm the exact-paging test fonts")
    for font in ("Noto Sans CJK SC", "Noto Serif CJK SC"):
        family = subprocess.check_output(["fc-match", "-f", "%{family}", font], text=True)
        if font not in family.split(","):
            pytest.skip(f"Exact-paging fixture requires {font}")
    out = tmp_path / "建设方案_V1.0.docx"
    subprocess.run([sys.executable, str(STYLE / "scripts/formal_doc.py"), str(SAMPLE), str(out)],
                   check=True)
    pdf = out.with_suffix(".pdf")
    assert inspect_pair(Document(out), pdf, 3) == [
        3, 3, 3, 4, 4, 4, 5, 5, 5, 6, 6, 7, 7, 7, 8, 8, 8, 9, 9, 9, 9
    ]
    reader = PdfReader(pdf)
    assert len(reader.pages) == 10
    assert len(reader.pages[1]["/Annots"]) == 21
    assert all(p.extract_text().strip() for p in reader.pages)
    assert "修订记录" in reader.pages[1].extract_text()
    assert "重点验收矩阵" in reader.pages[8].extract_text()
    assert "正式方案" not in reader.pages[9].extract_text()  # cover-specific label preserved
    assert "/StructTreeRoot" in reader.trailer["/Root"]
