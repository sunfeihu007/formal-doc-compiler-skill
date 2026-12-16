#!/usr/bin/env python3
"""Build a new, editable Chinese client document. Never rewrite a source DOCX."""
import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor, Twips

from navigation import add_toc, element, field, headings, inspect_pair

TEXT_WIDTH = 11906 - 2 * 1800  # A4, 1.25" side margins; twips


def typography(doc, sans, serif):
    """Remove template themes that otherwise override the Chinese fonts in Word."""
    def style(name, size, face=sans, bold=False, align=Align.LEFT, before=0, after=0):
        s = (doc.styles[name] if name in doc.styles else
             doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH))
        if name != "Normal":
            s.base_style = doc.styles["Normal"]
        f = s.paragraph_format
        f.alignment, f.line_spacing = align, 1.5
        f.space_before, f.space_after = Pt(before), Pt(after)
        f.widow_control = True
        rpr = s.element.get_or_add_rPr()
        for old in list(rpr):
            rpr.remove(old)
        s.font.name, s.font.size, s.font.bold = face, Pt(size), bold
        s.font.color.rgb = RGBColor.from_string("202124")
        rpr.rFonts.set(qn("w:eastAsia"), face)
        return f

    style("Normal", 12, serif, align=Align.JUSTIFY, after=4)
    style("Body Text", 12, serif, align=Align.JUSTIFY, after=4).first_line_indent = Pt(24)
    style("Cover Title", 26, bold=True, align=Align.CENTER)
    style("Cover Edition", 22, bold=True, align=Align.CENTER)
    style("Revision Label", 14, bold=True, before=24, after=6).keep_with_next = True
    style("End Title", 18, bold=True, align=Align.CENTER, after=6)
    style("End Note", 12, align=Align.CENTER, after=4)
    style("Page Folio", 9, align=Align.CENTER)
    style("Table Text", 10.5)
    style("Table Label", 10.5, bold=True, align=Align.CENTER)
    style("Figure Note", 10.5, align=Align.CENTER, after=6)
    style("Clause", 12, serif, align=Align.JUSTIFY, after=4)
    style("TOC Heading", 18, after=12).keep_with_next = True
    for level, pt in enumerate((22, 16, 14, 12), 1):
        f = style(f"Heading {level}", pt, bold=True, before=14, after=6)
        f.keep_together = f.keep_with_next = True
        f = style(f"TOC {level}", 12 if level == 1 else 11, bold=(level == 1))
        f.keep_together, f.widow_control = True, False
        f.left_indent = Pt((level - 1) * 24)
        f.tab_stops.add_tab_stop(Twips(TEXT_WIDTH - 10), WD_TAB_ALIGNMENT.RIGHT,
                                 WD_TAB_LEADER.DOTS)


def numbering(doc):
    """Bind a single multi-level list to Heading 1–4. Do not type the numbers."""
    nums = doc.part.numbering_part.element
    aid = max(int(e.get(qn("w:abstractNumId"))) for e in nums.findall(qn("w:abstractNum"))) + 1
    abstract = element("abstractNum", abstractNumId=aid)
    nums.insert_element_before(abstract, "w:num")
    abstract.append(element("multiLevelType", val="multilevel"))
    num_id = nums.add_num(aid).numId
    for i in range(4):
        s = doc.styles[f"Heading {i+1}"]
        lvl = element("lvl", ilvl=i)
        for tag, val in (("start", 1), ("numFmt", "decimal"), ("pStyle", s.style_id),
                         ("suff", "space"), ("lvlText", ".".join(f"%{j+1}" for j in range(i+1))),
                         ("lvlJc", "left")):
            lvl.append(element(tag, val=val))
        abstract.append(lvl)
        num = s.element.get_or_add_pPr().get_or_add_numPr()
        num.get_or_add_ilvl().val = i
        num.get_or_add_numId().val = num_id


def table(doc, headers, rows, widths=None):
    if not headers or not rows or any(len(row) != len(headers) for row in rows):
        raise ValueError("Provide a header and rectangular table rows")
    if widths is None:
        widths = [1] * len(headers)
    if len(widths) != len(headers) or min(widths) <= 0:
        raise ValueError("Give a positive relative width for each column")
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.style, t.autofit = "Table Grid", False
    for col, width in zip(t.columns, widths):
        col.width = Twips(round(width / sum(widths) * TEXT_WIDTH))
    for i, (row, data) in enumerate(zip(t.rows, [headers, *rows])):
        if not i:
            row._tr.get_or_add_trPr().append(element("tblHeader"))
        for cell, col, value in zip(row.cells, t.columns, data):
            cell.width = col.width
            p = cell.paragraphs[0]
            p.style = "Table Text" if i else "Table Label"
            p.add_run(str(value))
            if not i:
                cell._tc.get_or_add_tcPr().append(element("shd", fill="E7EBEF"))
                p.paragraph_format.keep_with_next = True


def cover(doc, spec):
    title = spec["title"].strip()
    kind = spec["kind"].strip()
    version = spec["version"]
    if not title or not kind or not re.fullmatch(r"V\d+(?:\.\d+)+", version):
        raise ValueError("Expected title, kind and version (e.g. V1.0)")
    if not re.fullmatch(r"\d{4}年(?:0?[1-9]|1[0-2])月", spec["month"]):
        raise ValueError("Use YYYY年M月 on the cover, not a day")
    rows = spec.get("history", [])
    if rows and (not rows[-1] or rows[-1][0] != version):
        raise ValueError("Last revision must match the cover version")
    doc.core_properties.title = f"{title} {kind}"
    doc.core_properties.author = spec.get("issuer", "")
    doc.core_properties.comments = ""
    doc.add_paragraph(title, "Cover Title").paragraph_format.space_before = Pt(48)
    doc.add_paragraph(kind, "Cover Title")
    if spec.get("issuer"):
        doc.add_paragraph(spec["issuer"], "End Note").paragraph_format.space_before = Pt(24)
    doc.add_paragraph(version, "Cover Edition").paragraph_format.space_before = Pt(84)
    doc.add_paragraph(spec["month"], "Cover Edition")
    if rows:
        label = doc.add_paragraph("文档修改历史", "Revision Label")
        label.paragraph_format.page_break_before = len(rows) > 3
        table(doc, ["版本号", "修改日期", "编写", "评审", "批准", "修改内容"],
              rows, [13, 20, 12, 12, 12, 31])


def body(doc, blocks, root):
    for b in blocks:
        kind = b["type"]
        if re.fullmatch(r"h[1-4]", kind):
            p = doc.add_heading(b["text"].strip(), level=int(kind[1]))
            if b.get("new_page"):
                p.paragraph_format.page_break_before = True
        elif kind == "p":
            doc.add_paragraph(b["text"], "Body Text")
        elif kind == "req":
            p = doc.add_paragraph(f"（{b['num']}）{b['text']}", "Clause")
            p.paragraph_format.left_indent = Pt(36)
            p.paragraph_format.first_line_indent = Pt(-36)
        elif kind == "table":
            table(doc, b["headers"], b["rows"], b.get("widths"))
        elif kind == "figure":
            image = (root / b["file"]).resolve(strict=True)
            if not image.is_relative_to(root) or image.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                raise ValueError("Use a PNG or JPEG under the JSON directory")
            p = doc.add_paragraph()
            p.alignment, p.paragraph_format.keep_with_next = Align.CENTER, True
            shape = p.add_run().add_picture(str(image), width=Twips(TEXT_WIDTH))
            if shape.height > Mm(195):
                shape.width = round(shape.width * Mm(195) / shape.height)
                shape.height = Mm(195)
            shape._inline.docPr.set("descr", b["caption"])
            doc.add_paragraph(b["caption"], "Figure Note")
        else:
            raise ValueError(f"Unknown block type {kind!r}")


def compose(spec, root):
    doc = Document()
    typography(doc, spec.get("sans", "Microsoft YaHei"), spec.get("serif", "宋体"))
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.top_margin = sec.bottom_margin = Twips(1440)
    sec.left_margin = sec.right_margin = Twips(1800)
    sec.different_first_page_header_footer = True
    folio = sec.footer.paragraphs[0]
    folio.style = "Page Folio"
    field(folio, "PAGE", "1")
    numbering(doc)
    cover(doc, spec)
    toc_heading = doc.add_paragraph("目录", "TOC Heading")
    toc_heading.paragraph_format.page_break_before = True
    if not spec["blocks"] or spec["blocks"][0]["type"] != "h1":
        raise ValueError("Start the body with h1")
    body(doc, spec["blocks"], root)
    items = headings(doc)
    items[0].paragraph.paragraph_format.page_break_before = True
    if spec.get("back", True):
        last = doc.add_section(WD_SECTION.NEW_PAGE)
        last.different_first_page_header_footer = False
        last.footer.is_linked_to_previous = False
        p = doc.add_paragraph(spec["title"], "End Title")
        p.paragraph_format.space_before = Pt(210)
        doc.add_paragraph(spec["kind"], "End Title")
        if spec.get("issuer"):
            doc.add_paragraph(spec["issuer"], "End Note")
        doc.add_paragraph(spec["version"] + "　" + spec["month"], "End Note")
    depth = spec.get("depth", 3)
    if type(depth) is not int or not 1 <= depth <= 4:
        raise ValueError("TOC depth must be 1–4")
    return doc, add_toc(doc, toc_heading, items, depth)


def build(source, output):
    spec = json.loads(source.read_text(encoding="utf-8"))
    doc, pages = compose(spec, source.resolve().parent)
    depth = spec.get("depth", 3)
    stem = output.stem
    if output.suffix != ".docx" or not stem.endswith("_" + spec["version"]):
        raise ValueError("Use a versioned output name ending in _" + spec["version"] + ".docx")
    pdf = output.with_suffix(".pdf")
    if output.exists() or pdf.exists():
        raise FileExistsError("Use a new path; existing versions are never overwritten")
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if not office:
        raise RuntimeError("LibreOffice required to measure pages and verify links")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for i in range(5):
            scratch = root / f"render{i}.docx"
            doc.save(scratch)
            subprocess.run([office, "-env:UserInstallation=" + (root / "profile").as_uri(),
                            "--headless", "--convert-to", "pdf:writer_pdf_Export",
                            "--outdir", str(root), str(scratch)], check=True, timeout=180)
            proof = scratch.with_suffix(".pdf")
            saved = Document(scratch)
            current = inspect_pair(saved, proof, depth, measure_only=True)
            if current == [int(p.text) for p in pages]:
                inspect_pair(saved, proof, depth)
                output.parent.mkdir(parents=True, exist_ok=True)
                for src, dst in ((scratch, output), (proof, pdf)):
                    with src.open("rb") as f, dst.open("xb") as out:
                        shutil.copyfileobj(f, out)
                print(f"Verified {len(pages)} entries in {i+1} renders: {output}, {pdf}")
                return
            for run, page in zip(pages, current):
                run.text = str(page)
        raise ValueError("Pagination did not converge; no deliverable saved")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="UTF-8 JSON specification")
    parser.add_argument("output", type=Path, help="New output file, e.g. 方案_V1.0.docx")
    build(**vars(parser.parse_args()))
