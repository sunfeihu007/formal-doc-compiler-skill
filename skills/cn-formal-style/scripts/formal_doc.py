#!/usr/bin/env python3
"""Build a new, versioned Chinese Word document and verify its companion PDF."""
import argparse
import json
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.text.paragraph import Paragraph
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor, Twips

import classic_style as classic
import proposal_style as proposal
from navigation import add_toc, element, field, headings, inspect_pair

PROFILES = ("proposal", "classic")
EXPORT = 'pdf:writer_pdf_Export:' + json.dumps({
    "UseTaggedPDF": {"type": "boolean", "value": "true"},
    "ExportBookmarks": {"type": "boolean", "value": "true"},
    "ReduceImageResolution": {"type": "boolean", "value": "false"},
}, separators=(",", ":"))


def numbering(doc, accent=None, sans=None):
    """Bind one multi-level list to Heading 1–4, not their visible text."""
    nums = doc.part.numbering_part.element
    aid = max(int(e.get(qn("w:abstractNumId"))) for e in nums.findall(qn("w:abstractNum"))) + 1
    abstract = element("abstractNum", abstractNumId=aid)
    nums.insert_element_before(abstract, "w:num")
    abstract.append(element("multiLevelType", val="multilevel"))
    num_id = nums.add_num(aid).numId
    for i in range(4):
        style = doc.styles[f"Heading {i+1}"]
        lvl = element("lvl", ilvl=i)
        for tag, val in (("start", 1), ("numFmt", "decimal"), ("pStyle", style.style_id),
                         ("suff", "space"), ("lvlText", ".".join(f"%{j+1}" for j in range(i+1))),
                         ("lvlJc", "left")):
            lvl.append(element(tag, val=val))
        if accent:
            ppr, rpr = element("pPr"), element("rPr")
            ppr.append(element("ind", left=0, firstLine=0))
            rpr.append(element("rFonts", ascii=sans, hAnsi=sans, eastAsia=sans, cs=sans))
            rpr.append(element("color", val=accent))
            lvl.extend([ppr, rpr])
        abstract.append(lvl)
        num = style.element.get_or_add_pPr().get_or_add_numPr()
        num.get_or_add_ilvl().val = i
        num.get_or_add_numId().val = num_id


def table(doc, modern, headers, rows, widths=None):
    if (not headers or not rows or isinstance(headers, str)
            or any(not isinstance(row, (list, tuple)) or len(row) != len(headers) for row in rows)):
        raise ValueError("Provide a header and rectangular table rows")
    if widths is None:
        widths = [1] * len(headers)
    if (len(widths) != len(headers)
            or any(type(w) not in (float, int) or not math.isfinite(w) or w <= 0 for w in widths)):
        raise ValueError("Give a positive finite relative width for each column")
    fn = proposal.light_table if modern else classic.table
    return fn(doc, headers, rows, widths)


def validate(spec, profile):
    if profile not in PROFILES:
        raise ValueError("Profile must be proposal or classic")
    if any(spec.get(key) for key in ("template", "mandatory_template", "tender_template")):
        raise ValueError("Use the supplied mandatory template directly, not a built-in profile")
    for key in ("title", "kind"):
        if not isinstance(spec.get(key), str) or not spec[key].strip():
            raise ValueError(f"Supply a nonempty {key}")
    if not re.fullmatch(r"V\d+(?:\.\d+)+", spec.get("version", "")):
        raise ValueError("Expected a version such as V1.0")
    if not re.fullmatch(r"\d{4} *年 *(?:0?[1-9]|1[0-2]) *月", spec.get("month", "")):
        raise ValueError("Use a year and month on the cover, not a day")
    history = spec.get("history") or []
    if any(not isinstance(row, list) or len(row) != 6 for row in history):
        raise ValueError("Each revision requires six fields; use empty strings for unknown signoffs")
    if history and history[-1][0] != spec["version"]:
        raise ValueError("Last revision must match the cover version")
    depth = spec.get("depth", 3)
    if type(depth) is not int or not 1 <= depth <= 4:
        raise ValueError("TOC depth must be 1–4")
    if not spec.get("blocks") or spec["blocks"][0].get("type") != "h1":
        raise ValueError("Start the body with h1")


def main_title(spec):
    return spec["title"].strip() + spec["kind"].strip()


def setup(doc, spec, modern):
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.different_first_page_header_footer = True
    if modern:
        sans = spec.get("sans", proposal.SANS)
        proposal.apply(doc, sans=sans, serif=spec.get("serif", proposal.SERIF))
        sec.left_margin = sec.right_margin = Mm(26)
        sec.top_margin, sec.bottom_margin = Mm(25), Mm(23)
        sec.header_distance = sec.footer_distance = Mm(11)
        head = sec.header.paragraphs[0]
        head.style = "Running"
        head.add_run(spec.get("short_title", main_title(spec)))
        head.add_run().add_tab()
        head.add_run(spec.get("label", "正式方案"))
        folio = sec.footer.paragraphs[0]
        folio.style = "Folio"
        folio.add_run(spec["version"])
        folio.add_run().add_tab()
        numbering(doc, accent=proposal.ACCENT, sans=sans)
    else:
        classic.typography(doc, spec.get("sans", "Microsoft YaHei"), spec.get("serif", "宋体"))
        sec.top_margin = sec.bottom_margin = Twips(1440)
        sec.left_margin = sec.right_margin = Twips(1800)
        folio = sec.footer.paragraphs[0]
        folio.style = "Page Folio"
        numbering(doc)
    field(folio, "PAGE", "1")
    core = doc.core_properties
    core.title = main_title(spec)
    core.author = spec.get("issuer", "")
    core.last_modified_by = core.comments = ""


def cover(doc, spec, modern):
    title, kind = (spec[k].strip() for k in ("title", "kind"))
    if modern:
        doc.add_paragraph(spec.get("label", "正式方案"), "Cover Role")
        doc.add_paragraph(title, "Title")
        doc.add_paragraph(kind, "Cover Type")
        if spec.get("subtitle"):
            doc.add_paragraph(spec["subtitle"], "Cover Subtitle")
        if spec.get("issuer"):
            doc.add_paragraph(spec["issuer"], "Cover Subtitle")
        doc.add_paragraph(spec["version"], "Cover Edition")
        doc.add_paragraph(spec["month"], "Cover Date")
        if spec.get("cover_note"):
            doc.add_paragraph(spec["cover_note"], "Cover Use")
    else:
        doc.add_paragraph(title, "Cover Title").paragraph_format.space_before = Pt(48)
        doc.add_paragraph(kind, "Cover Title")
        if spec.get("issuer"):
            doc.add_paragraph(spec["issuer"], "End Note").paragraph_format.space_before = Pt(24)
        doc.add_paragraph(spec["version"], "Cover Edition").paragraph_format.space_before = Pt(84)
        doc.add_paragraph(spec["month"], "Cover Edition")


def revision(doc, spec, modern):
    rows = spec.get("history")
    if not rows:
        return
    summary = "　".join(str(rows[0][i]) for i in (0, 1, 5) if rows[0][i])
    if (modern and len(rows) == 1 and not any(rows[0][2:5])
            and len(summary) <= 72 and not any(c in summary for c in "\n\r\t")):
        label = doc.add_paragraph("修订记录", "Revision")
        proposal.borders(label._p.get_or_add_pPr(), top=(proposal.HAIR, 4, 6))
        doc.add_paragraph(summary, "Small").paragraph_format.space_before = Pt(0)
        return
    label = doc.add_paragraph("修订记录" if modern else "文档修改历史",
                              "Revision" if modern else "Revision Label")
    label.paragraph_format.page_break_before = modern or len(rows) > 3
    table(doc, modern, ["版本号", "修改日期", "编写", "评审", "批准", "修改内容"],
          rows, [13, 20, 12, 12, 12, 31])


def back_cover(doc, spec, modern):
    last = doc.add_section(WD_SECTION.NEW_PAGE)
    last.different_first_page_header_footer = False
    last.header.is_linked_to_previous = last.footer.is_linked_to_previous = False
    if modern:
        doc.add_paragraph(spec.get("label", "正式方案"), "Back Mark")
        doc.add_paragraph(main_title(spec), "Back Title")
        if spec.get("issuer"):
            doc.add_paragraph(spec["issuer"], "Back Note")
        doc.add_paragraph(spec["version"], "Back Note")
        doc.add_paragraph(spec["month"], "Back Note")
    else:
        p = doc.add_paragraph(spec["title"], "End Title")
        p.paragraph_format.space_before = Pt(210)
        doc.add_paragraph(spec["kind"], "End Title")
        if spec.get("issuer"):
            doc.add_paragraph(spec["issuer"], "End Note")
        doc.add_paragraph(spec["version"] + "　" + spec["month"], "End Note")


def figure(doc, root, block, modern):
    image = (root / block["file"]).resolve(strict=True)
    if not image.is_relative_to(root) or image.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
        raise ValueError("Use a PNG or JPEG under the JSON directory")
    p = doc.add_paragraph(style="Figure Box" if modern else None)
    p.paragraph_format.keep_with_next = True
    if not modern:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    width = Mm(proposal.WIDTH) if modern else Twips(classic.TEXT_WIDTH)
    shape = p.add_run().add_picture(str(image), width=width)
    if shape.height > Mm(195):
        shape.width = round(shape.width * Mm(195) / shape.height)
        shape.height = Mm(195)
    if modern:
        for side in ("distT", "distB", "distL", "distR"):
            shape._inline.set(side, "0")
    shape._inline.docPr.set("descr", block.get("alt") or block["caption"])


def add_caption(doc, modern, label, text, counts):
    if modern:
        is_figure = label == "Figure"
        p = doc.add_paragraph(style="Caption" if is_figure else "Table Title")
        counts[label] += 1
        p.add_run("图 " if is_figure else "表 ")
        field(p, rf"SEQ {label} \* ARABIC", str(counts[label]))
        p.add_run("　" + text)
    else:
        p = doc.add_paragraph(text, "Figure Note")
        p.paragraph_format.keep_with_next = label == "Table"


def body(doc, blocks, root, modern):
    counts = {"Figure": 0, "Table": 0}
    para_style = "Proposal Body" if modern else "Body Text"
    for b in blocks:
        kind = b["type"]
        if re.fullmatch(r"h[1-4]", kind):
            kicker = b.get("kicker")
            if kicker:
                k = doc.add_paragraph(kicker, "Kicker" if modern else para_style)
                k.paragraph_format.keep_with_next = True
                k.paragraph_format.page_break_before = bool(b.get("new_page"))
            h = doc.add_heading(b["text"].strip(), level=int(kind[1]))
            if kicker:
                h.paragraph_format.space_before = Pt(0)
            elif b.get("new_page"):
                h.paragraph_format.page_break_before = True
        elif kind in ("p", "lead"):
            doc.add_paragraph(b["text"], "Lead" if modern and kind == "lead" else para_style)
        elif kind == "req":
            p = doc.add_paragraph(f"（{b['num']}）{b['text']}", para_style if modern else "Clause")
            p.paragraph_format.left_indent = Pt(36)
            p.paragraph_format.first_line_indent = Pt(-36)
        elif kind == "note":
            p = doc.add_paragraph(style="Note" if modern else para_style)
            label = p.add_run(b["label"] + "　")
            label.bold = True
            if modern:
                label.font.color.rgb = RGBColor.from_string(proposal.ACCENT)
                face = doc.styles["Running"].font.name
                label.font.name = face
                label._r.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), face)
            p.add_run(b["text"])
        elif kind == "quote":
            label = doc.add_paragraph(b["label"], "Quote Label" if modern else para_style)
            label.paragraph_format.keep_with_next = True
            for index, text in enumerate(b["lines"]):
                p = doc.add_paragraph(text, "Quote Paragraph" if modern else para_style)
                p.paragraph_format.keep_with_next = index < len(b["lines"])-1
        elif kind == "table":
            if b.get("caption"):
                add_caption(doc, modern, "Table", b["caption"], counts)
            table(doc, modern, b["headers"], b["rows"], b.get("widths"))
        elif kind == "figure":
            figure(doc, root, b, modern)
            add_caption(doc, modern, "Figure", b["caption"], counts)
        else:
            raise ValueError(f"Unknown block type {kind!r}")


def compose(spec, root, profile=None):
    profile = profile if profile is not None else spec.get("profile", "proposal")
    validate(spec, profile)
    modern = profile == "proposal"
    doc = Document()
    setup(doc, spec, modern)
    cover(doc, spec, modern)
    if not modern:
        revision(doc, spec, modern)
    toc_heading = doc.add_paragraph("目录", "TOC Heading")
    toc_heading.paragraph_format.page_break_before = True
    if modern:
        revision(doc, spec, modern)
    last_preface = doc.element.body[-2]
    body(doc, spec["blocks"], root.resolve(), modern)
    # Set the first body paragraph (which may be a kicker) to start fresh.
    Paragraph(last_preface.getnext(), doc).paragraph_format.page_break_before = True
    items = headings(doc)
    if spec.get("back", True):
        back_cover(doc, spec, modern)
    return doc, add_toc(doc, toc_heading, items, spec.get("depth", 3),
                        leader_color="7E919A" if modern else None)


def build(source, output, profile=None):
    spec = json.loads(source.read_text(encoding="utf-8"))
    doc, pages = compose(spec, source.resolve().parent, profile)
    depth = spec.get("depth", 3)
    if output.suffix != ".docx" or not output.stem.endswith("_" + spec["version"]):
        raise ValueError("Use an output name ending in _" + spec["version"] + ".docx")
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
                            "--headless", "--convert-to", EXPORT, "--outdir", str(root),
                            str(scratch)], check=True, timeout=180)
            proof = scratch.with_suffix(".pdf")
            saved = Document(scratch)
            current = inspect_pair(saved, proof, depth, measure_only=True)
            if current == [int(run.text) for run in pages]:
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
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path, help="UTF-8 JSON specification")
    cli.add_argument("output", type=Path, help="New output file, e.g. 方案_V1.0.docx")
    cli.add_argument("--profile", choices=PROFILES, help="Override JSON profile (default: proposal)")
    build(**vars(cli.parse_args()))
