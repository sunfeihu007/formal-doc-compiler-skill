"""Word field cache + validation for the bundled decimal-heading document profile."""
from collections import Counter
from dataclasses import dataclass
import re

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import RGBColor
from docx.text.paragraph import Paragraph


def element(tag, **attrs):
    e = OxmlElement("w:" + tag)
    for k, v in attrs.items():
        e.set(qn("w:" + k), str(v))
    return e


def begin(p, instruction):
    p.add_run()._r.append(element("fldChar", fldCharType="begin"))
    code = element("instrText")
    code.set(qn("xml:space"), "preserve")
    code.text = f" {instruction} "
    p.add_run()._r.append(code)
    p.add_run()._r.append(element("fldChar", fldCharType="separate"))


def end(p):
    p.add_run()._r.append(element("fldChar", fldCharType="end"))


def field(p, instruction, text):
    begin(p, instruction)
    result = p.add_run(text)
    end(p)
    return result


@dataclass
class Heading:
    paragraph: Paragraph
    level: int
    label: str
    anchor: str


def headings(doc):
    """The only source is actual main-story heading paragraphs, in document order."""
    counters = [0] * 4
    result = []
    previous = 0
    for p in doc.paragraphs:
        match = re.fullmatch(r"Heading ([1-4])", p.style.name)
        if not match:
            continue
        level = int(match[1])
        if level > previous + 1 or not p.text.strip():
            raise ValueError("Missing heading text or skipped outline level")
        if re.match(r"^(?:\d{1,3}(?:\.\d+)*[.、\s]|第[一二三四五六七八九十\d]+章)", p.text):
            raise ValueError("Enter heading text without manual chapter numbers")
        counters[level-1] += 1
        counters[level:] = [0] * (4-level)
        number = ".".join(map(str, counters[:level]))
        result.append(Heading(p, level, f"{number} {p.text}", f"_Toc{len(result)+1:07}"))
        previous = level
    if not result:
        raise ValueError("No body headings; cannot create an automatic TOC")
    return result


def toc_instruction(depth):
    return rf'TOC \o "1-{depth}" \h \z \u'


def add_toc(doc, title, items, depth, *, leader_color=None):
    """One live TOC field. Its visible cache links labels *and* PAGEREFs to the headings."""
    previous = title._p
    page_runs = []
    for i, h in enumerate(items, 1):
        if h.level > depth:
            continue
        target = h.paragraph._p
        target.insert(1, element("bookmarkStart", id=i, name=h.anchor))
        target.append(element("bookmarkEnd", id=i))
        row = doc.add_paragraph(style=f"TOC {h.level}")
        previous.addnext(row._p)
        previous = row._p
        if not page_runs:
            begin(row, toc_instruction(depth))
        link = element("hyperlink", anchor=h.anchor, history="1")
        row._p.append(link)
        # Build real runs through python-docx, then nest them inside the hyperlink.
        start = len(row._p)
        row.add_run(h.label)
        leader = row.add_run()
        if leader_color:
            leader.bold = False
            leader.font.color.rgb = RGBColor.from_string(leader_color)
        leader.add_tab()
        page_runs.append(field(row, rf"PAGEREF {h.anchor} \h", "1"))
        for run in list(row._p)[start:]:
            link.append(run)
    end(row)
    return page_runs


def compact(s):
    return "".join(s.split())


def read_outline(reader, items):
    """Measure page and vertical target using Writer's rendered outline, not a text search."""
    def flatten(nodes, level=1):
        for node in nodes:
            if isinstance(node, list):
                yield from flatten(node, level + 1)
            else:
                yield level, node

    outline = list(flatten(reader.outline))
    if len(items) != len(outline):
        raise ValueError(f"Heading count differs: DOCX {len(items)}, PDF {len(outline)}")
    targets = []
    for item, (level, dest) in zip(items, outline):
        if item.level != level or compact(item.label) != compact(dest.title):
            raise ValueError(f"PDF outline mismatch: {item.label!r} vs {dest.title!r}")
        page = reader.get_destination_page_number(dest)
        if page is None or page < 0 or dest.top is None:
            raise ValueError("PDF does not expose a precise outline destination")
        targets.append((page + 1, float(dest.top)))
    return targets


def audit_docx(doc):
    """Inspect a native Word TOC without editing it. Includes Word's SDT wrapper.

    Accept built-in Heading N and TOC N style names (style IDs may be numeric).
    This checks structure only; page numbers still need a rendered comparison.
    """
    body = doc.element.body
    names = {s.style_id: compact(s.name).lower() for s in doc.styles if s.name}
    targets = Counter(body.xpath(".//w:bookmarkStart/@w:name"))
    ends = Counter(body.xpath(".//w:bookmarkEnd/@w:id"))
    codes, active, depth, done = [], False, None, False
    rows, titles = [], []
    for p in body.xpath("./w:p | ./w:sdt/w:sdtContent/w:p"):
        style = names.get(next(iter(p.xpath("./w:pPr/w:pStyle/@w:val")), ""), "")
        heading = re.fullmatch(r"heading([1-9])", style)
        if heading:
            titles.append((int(heading[1]), p))
        for e in p.iter():
            if e.tag == qn("w:instrText") and codes:
                codes[-1] += e.text or ""
            elif e.tag == qn("w:fldChar"):
                mark = e.get(qn("w:fldCharType"))
                if mark == "begin":
                    codes.append("")
                elif mark == "separate" and codes:
                    code = codes[-1].strip()
                    if re.match(r"TOC\b", code, re.I):
                        span = re.search(r'\\o\s+"1-([1-9])"', code, re.I)
                        if depth or not span or not re.search(r"\\h\b", code, re.I):
                            raise ValueError("Expected one native hyperlinked heading TOC")
                        depth, active = int(span[1]), True
                elif mark == "end" and codes:
                    if re.match(r"TOC\b", codes.pop().strip(), re.I):
                        active, done = False, True
            elif e.tag == qn("w:hyperlink") and active:
                rows.append((style, e))
    if not done or not rows or codes:
        raise ValueError("No populated native Word TOC field found")
    selected = [(level, p) for level, p in titles if level <= depth]
    if len(rows) != len(selected):
        raise ValueError("TOC does not contain exactly the in-scope headings")
    cache = []
    for i, ((style, link), (level, title)) in enumerate(zip(rows, selected), 1):
        anchor = link.get(qn("w:anchor"))
        bookmarks = {b.get(qn("w:name")): b.get(qn("w:id"))
                     for b in title.xpath("./w:bookmarkStart")}
        if (not anchor or targets[anchor] != 1 or anchor not in bookmarks
                or ends[bookmarks[anchor]] != 1):
            raise ValueError(f"Incorrect DOCX link or bookmark in row {i}")
        instr = "".join(link.xpath(".//w:instrText/text()"))
        if (not re.search(r"\bPAGEREF\s+" + re.escape(anchor) + r"(?=\s|$)", instr, re.I)
                or link.xpath(".//w:fldChar/@w:fldCharType") != ["begin", "separate", "end"]):
            raise ValueError(f"Incorrect PAGEREF target in row {i}")
        parts = link.xpath(".//w:t/text()")
        name = compact("".join(title.xpath(".//w:t/text()")))
        if (not name or len(parts) < 2 or not parts[-1].strip().isdecimal() or int(parts[-1]) < 1
                or not compact("".join(parts[:-1])).endswith(name) or style != f"toc{level}"):
            raise ValueError(f"Stale or unsupported TOC result in row {i}")
        cache.append(("".join(parts[:-1]), int(parts[-1])))
    return depth, cache


def check_cache(doc, entries, depth):
    """The bundled renderer has one decimal list; verify exact numbering and pages too."""
    actual_depth, cache = audit_docx(doc)
    expected = [(h.label, dest[0]) for h, dest in entries]
    if depth != actual_depth or cache != expected:
        raise ValueError("Stale title, level or page in TOC")


def check_pdf(reader, entries):
    """Validate visible TOC text and actual link destinations, including same-page siblings."""
    first_body = entries[0][1][0]
    by_id = {p.indirect_reference.idnum: i for i, p in enumerate(reader.pages, 1)}
    links, text = [], []
    for p in reader.pages[1:first_body-1]:
        text.extend(compact(line) for line in p.extract_text().splitlines())
        fragments = []
        for ref in p.get("/Annots", []):
            a = ref.get_object()
            if a.get("/Subtype") != "/Link":
                continue
            dest = a.get("/Dest") or a.get("/A", {}).get("/D")
            if not dest or dest[1] != "/XYZ":
                raise ValueError("Missing precise PDF link destination")
            rect = a["/Rect"]
            fragments.append((-float(rect[3]), float(rect[0]), by_id[dest[0].idnum], float(dest[3])))
        # A long, wrapped heading may produce multiple clickable rectangles.
        for _, _, page, y in sorted(fragments):
            if not links or links[-1] != (page, y):
                links.append((page, y))
    if len(links) != len(entries):
        raise ValueError(f"PDF TOC links: {len(links)}, expected {len(entries)}")
    visible = "\n".join(text)
    for ((h, target), (page, y)) in zip(entries, links):
        if page != target[0] or abs(y - target[1]) > 1:
            raise ValueError(f"PDF link does not land at heading: {h.label}")
        label = r"\n*".join(map(re.escape, compact(h.label)))
        m = re.search(label + r"[.·…\n]*" + str(page) + r"(?=\n|$)", visible)
        if not m:
            raise ValueError(f"Missing or incorrect PDF TOC label/page: {h.label}")
        visible = visible[m.end():]


def inspect_pair(doc, pdf, depth, *, measure_only=False):
    from pypdf import PdfReader
    reader = PdfReader(pdf)
    items = headings(doc)
    targets = read_outline(reader, items)
    entries = [(item, dest) for item, dest in zip(items, targets) if item.level <= depth]
    if not measure_only:
        check_cache(doc, entries, depth)
        check_pdf(reader, entries)
    return [dest[0] for _, dest in entries]

if __name__ == "__main__":
    import argparse
    from docx import Document

    parser = argparse.ArgumentParser(description=audit_docx.__doc__)
    parser.add_argument("docx", help="DOCX with native TOC and decimal page results")
    depth, cache = audit_docx(Document(parser.parse_args().docx))
    print(f"Verified {len(cache)} DOCX links through level {depth}. "
          "Structure only; verify pagination and PDF separately.")
