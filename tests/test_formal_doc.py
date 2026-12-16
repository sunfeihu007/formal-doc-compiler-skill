"""Regression cases for the documented JSON → Word + PDF path. No client files."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from pypdf import PdfReader

STYLE = Path(__file__).resolve().parents[1] / "skills" / "cn-formal-style"
sys.path.insert(0, str(STYLE / "scripts"))
from formal_doc import build, compose  # noqa: E402
from navigation import audit_docx, check_pdf, element, headings, inspect_pair, read_outline  # noqa: E402

needs_office = pytest.mark.skipif(
    not (shutil.which("soffice") or shutil.which("libreoffice")),
    reason="LibreOffice required for actual pagination and PDF navigation",
)


@pytest.fixture
def spec():
    example = (STYLE / "references/full-script-example.md").read_text(encoding="utf-8")
    return json.loads(re.search(r"```json\n(.*?)\n```", example, re.S)[1])


def rows(doc):
    return [p for p in doc.paragraphs if re.fullmatch("TOC[1-4]", p.style.style_id)]


def test_sections_fonts_numbering_and_outline(spec, tmp_path):
    doc, pages = compose(spec, tmp_path)
    assert len(doc.sections) == 2
    assert doc.sections[0].different_first_page_header_footer
    assert not doc.sections[-1].footer.is_linked_to_previous
    assert doc.paragraphs[0].style.name == "Cover Title"
    assert doc.paragraphs[-1].style.name == "End Note"
    assert [c.text for c in doc.tables[0].rows[0].cells] == [
        "版本号", "修改日期", "编写", "评审", "批准", "修改内容"
    ]
    assert len(pages) == 7
    assert [p.style.style_id for p in rows(doc)] == [
        "TOC1", "TOC2", "TOC3", "TOC3", "TOC1", "TOC2", "TOC3"
    ]
    assert not doc.styles["TOC Heading"].font.bold
    for name in ("TOC Heading", "TOC 1", "TOC 2", "TOC 3", "Body Text"):
        s = doc.styles[name]
        assert s.element.rPr.rFonts.get(qn("w:eastAsia"))
        assert s.paragraph_format.line_spacing == 1.5
    ids = set()
    for i in range(4):
        s = doc.styles[f"Heading {i+1}"]
        assert s.paragraph_format.alignment == WD_ALIGN_PARAGRAPH.LEFT
        assert s.element.pPr.numPr.ilvl.val == i
        ids.add(s.element.pPr.numPr.numId.val)
        assert s.element.xpath("./w:pPr/w:outlineLvl/@w:val") == [str(i)]
    assert len(ids) == 1
    assert doc.element.body.xpath(".//w:instrText/text()")[0].strip() == r'TOC \o "1-3" \h \z \u'


def test_rebuild_after_delete_reorder_and_rename(spec, tmp_path):
    spec["blocks"] = [
        {"type": "h1", "text": "甲"}, {"type": "h2", "text": "同名"},
        {"type": "h1", "text": "乙"}, {"type": "h2", "text": "同名"},
    ]
    spec["back"] = False
    spec.pop("history")
    before, _ = compose(spec, tmp_path)
    assert len(before.sections) == 1 and not before.tables
    assert len(set(before.element.body.xpath(".//w:hyperlink/@w:anchor"))) == 4
    spec["blocks"] = spec["blocks"][2:] + spec["blocks"][:1]
    spec["blocks"][0]["text"] = "新版"
    after, _ = compose(spec, tmp_path)
    assert [p._p.xpath(".//w:t/text()")[0] for p in rows(after)] == ["1 新版", "1.1 同名", "2 甲"]


@pytest.mark.parametrize("patch", [
    {"blocks": []},
    {"blocks": [{"type": "h1", "text": "章"}, {"type": "h3", "text": "跳级"}]},
    {"blocks": [{"type": "h1", "text": "1.1 重复编号"}]},
    {"month": "2026年12月5日"},
    {"depth": 5},
    {"version": "V2.0"},  # history still says V1.0
])
def test_inconsistent_editions_rejected(spec, patch, tmp_path):
    with pytest.raises(ValueError):
        compose(spec | patch, tmp_path)


def test_word_content_control_and_field_damage(spec, tmp_path):
    doc, _ = compose(spec, tmp_path)
    toc = rows(doc)
    sdt, content = element("sdt"), element("sdtContent")
    sdt.append(content)
    toc[0]._p.addprevious(sdt)
    for p in toc:
        content.append(p._p)
    assert len(audit_docx(doc)[1]) == 7
    # Preserve all the visual results but detach the live directory field.
    instr = toc[0]._p.xpath(".//w:instrText")[0]
    instr.text = r' TOC \o "1-3" '
    with pytest.raises(ValueError, match="hyperlinked"):
        audit_docx(doc)
    instr.text = ""
    with pytest.raises(ValueError, match="populated"):
        audit_docx(doc)


def test_never_overwrite_old_edition(spec, tmp_path):
    source = tmp_path / "input.json"
    source.write_text(json.dumps(spec))
    original = tmp_path / "操作手册_V1.0.docx"
    original.write_bytes(b"original")
    with pytest.raises(FileExistsError):
        build(source, original)
    assert original.read_bytes() == b"original"


@needs_office
def test_documented_cli_and_misdirected_links(spec, tmp_path):
    source = tmp_path / "input.json"
    source.write_text(json.dumps(spec))
    out = tmp_path / "操作手册_V1.0.docx"
    subprocess.run([sys.executable, str(STYLE / "scripts/formal_doc.py"), str(source), str(out)],
                   check=True)
    pdf = out.with_suffix(".pdf")
    doc = Document(out)
    pages = inspect_pair(doc, pdf, 3)
    assert pages == [3, 3, 3, 3, 4, 4, 4]
    reader = PdfReader(pdf)
    assert len(reader.pages) == 5
    # Keep the correct page, but send one link to a different heading lower on it.
    items = headings(doc)
    entries = [(h, d) for h, d in zip(items, read_outline(reader, items)) if h.level <= 3]
    links = sorted((ref.get_object() for ref in reader.pages[1]["/Annots"]),
                   key=lambda a: -float(a["/Rect"][3]))
    links[1]["/Dest"][3] = links[3]["/Dest"][3]
    with pytest.raises(ValueError, match="PDF link"):
        check_pdf(reader, entries)
    link = rows(doc)[1]._p.xpath("./w:hyperlink")[0]
    link.set(qn("w:anchor"), items[2].anchor)
    with pytest.raises(ValueError, match="DOCX link"):
        inspect_pair(doc, pdf, 3)
    doc = Document(out)
    rows(doc)[1]._p.xpath(".//w:t")[-1].text = "99"
    with pytest.raises(ValueError, match="Stale"):
        inspect_pair(doc, pdf, 3)


@needs_office
def test_multi_page_toc_wrapped_and_repeated_headings(spec, tmp_path):
    spec["depth"] = 4
    spec["blocks"] = []
    for i in range(10):
        spec["blocks"].extend([
            {"type": "h1", "text": f"服务类别{i+1}", "new_page": True},
            {"type": "h2", "text": "操作流程"},
            {"type": "h3", "text": "记录查询"},
            {"type": "h4", "text": "核实用户输入和系统自动带出的数据，检查处理状态、分配记录和最近一次回复时间"},
            {"type": "p", "text": "核实受理时间。"},
        ])
    source = tmp_path / "content.json"
    source.write_text(json.dumps(spec))
    out = tmp_path / "压力测试_V1.0.docx"
    build(source, out)
    pages = inspect_pair(Document(out), out.with_suffix(".pdf"), 4)
    assert len(pages) == 40 and pages[0] >= 4 and pages[-1] >= 13
