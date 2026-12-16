"""Original 0.6.0 Chinese document profile; available for existing projects."""
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Twips

from navigation import element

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


def table(doc, headers, rows, widths):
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
