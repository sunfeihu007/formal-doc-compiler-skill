"""A4 Chinese review-proposal profile: restrained palette, shared margins and hierarchy."""
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH as A, WD_TAB_ALIGNMENT as TA, WD_TAB_LEADER as TL
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

from navigation import element as el

INK = "192534"
BLACK = "22282D"
ACCENT = "365565"
MUTED = "475866"
RULE = "A7B7BF"
HAIR = "CDD6DB"
MIST = "EEF2F4"
SERIF = "Noto Serif CJK SC"
SANS = "Noto Sans CJK SC"
WIDTH = 158


def borders(ppr, **sides):
    b=el("pBdr")
    ppr.insert_element_before(b,"w:shd","w:tabs","w:spacing","w:ind","w:jc","w:outlineLvl","w:rPr")
    for tag,args in sides.items():
        c,weight,space=args
        b.append(el(tag,val="single",sz=weight,space=space,color=c))


def apply(d, sans=SANS, serif=SERIF):
    def add(name,size,font=sans,color=BLACK,align=A.LEFT,bold=False,line=1.5,
            before=0,after=0,keep=False,group=False,left=0,right=0,first=0,track=0):
        s=d.styles[name] if name in d.styles else d.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
        if name!="Normal":
            s.base_style=d.styles["Normal"]
            s.next_paragraph_style=d.styles["Normal"]
        pp=s.element.get_or_add_pPr()
        for old in list(pp):
            if old.tag!=qn("w:outlineLvl"):
                pp.remove(old)
        pp.append(el("widowControl",val=1))
        rp=s.element.get_or_add_rPr()
        for old in list(rp):rp.remove(old)
        s.font.name,s.font.size,s.font.bold=font,Pt(size),bold
        s.font.color.rgb=RGBColor.from_string(color)
        for area in ("eastAsia","cs"):
            rp.rFonts.set(qn("w:"+area),font)
        rp.append(el("lang",val="zh-CN",eastAsia="zh-CN"))
        if track:
            rp.insert_element_before(el("spacing",val=track),"w:sz")
        f=s.paragraph_format
        f.alignment,f.line_spacing=align,line
        f.space_before,f.space_after=Pt(before),Pt(after)
        f.left_indent,f.right_indent,f.first_line_indent=Pt(left),Pt(right),Pt(first)
        f.keep_with_next=keep
        f.keep_together=group
        return s
    add("Normal",11.5,serif,BLACK,A.LEFT,after=8)
    add("Proposal Body",11.5,serif,BLACK,A.JUSTIFY,after=9)
    add("Lead",12.5,serif,INK,after=15)
    add("Cover Role",10.5,color=ACCENT,align=A.CENTER,bold=True,before=104,after=26,left=174,right=174,track=18)
    add("Title",32,sans,INK,A.CENTER,True,line=1.12,after=0,keep=True)
    add("Cover Type",36,serif,INK,A.CENTER,line=1.08,after=4,track=100)
    add("Cover Subtitle",12,color=MUTED,align=A.CENTER,before=10,after=0,track=5)
    add("Cover Edition",13,color=INK,align=A.CENTER,before=128,after=1)
    add("Cover Date",11,color=MUTED,align=A.CENTER,after=0)
    add("Cover Use",9.0,color=MUTED,align=A.CENTER,before=100)
    add("Back Mark",10.5,color=ACCENT,align=A.CENTER,bold=True,before=175,after=35,left=174,right=174,track=18)
    add("Back Title",18,color=INK,align=A.CENTER,bold=True,after=16)
    add("Back Note",10.25,color=MUTED,align=A.CENTER,after=2)
    add("Running",8.5,color=MUTED,line=1.05)
    add("Folio",9,color=MUTED,line=1.05)
    add("TOC Heading",25,color=INK,bold=False,line=1.15,before=0,after=12,keep=True,group=True)
    for lev,sz in enumerate((12.0, 10.6, 10.1, 10.1),1):
        s=add(f"TOC {lev}",sz,color=INK if lev<3 else MUTED,bold=lev==1,
            before=6 if lev==1 else 0,after=1 if lev==1 else 0,
            line=1.16,left=(lev-1)*17,keep=lev==1,group=True)
        s.paragraph_format.tab_stops.add_tab_stop(Mm(WIDTH)-Pt(.3),TA.RIGHT,TL.DOTS)
    for i, (sz,bef,aft) in enumerate(((24,0,15),(14.2,11,5),(11.6,11,4),(10.5,9,4)),1):
        add(f"Heading {i}",sz,color=INK,bold=True,before=bef,after=aft,keep=True,group=True)
    add("Revision",9.5,color=MUTED,bold=True,before=18,after=2,keep=True)
    add("Kicker",9.5,color=ACCENT,bold=False,after=4,keep=True)
    add("Caption",10,color=ACCENT,bold=True,before=3,after=5,group=True)
    add("Table Title",10,color=ACCENT,bold=True,before=4,after=6,keep=True,group=True)
    add("Table Head",10.5,color=INK,bold=True,line=1.18,before=0,after=0)
    add("Table Cell",10.5,serif,BLACK,line=1.18,before=0,after=0)
    add("Table Stub",10.5,color=INK,bold=True,line=1.18,before=0,after=0)
    add("Figure Box",9,before=1,after=1,align=A.LEFT,keep=True,group=True)
    add("Quote Label",9.5,color=ACCENT,bold=True,before=5,after=2,left=12,right=8,keep=True)
    add("Quote Paragraph",11.2,serif,INK,before=0,after=5,left=12,right=8)
    add("Note",10.6,serif,INK,before=12,after=0,left=12,right=8,group=True)
    add("Small",9.25,color=MUTED,before=7,after=0)
    for name in ("Cover Role", "Back Mark"):
        borders(d.styles[name].element.get_or_add_pPr(),bottom=(RULE,5,10))
    for name in ("Running","Folio"):
        d.styles[name].paragraph_format.tab_stops.add_tab_stop(Mm(WIDTH)-Pt(.3),TA.RIGHT)
    borders(d.styles["Running"].element.get_or_add_pPr(),bottom=(HAIR,4,6))
    borders(d.styles["Folio"].element.get_or_add_pPr(),top=(HAIR,4,6))
    borders(d.styles["TOC Heading"].element.get_or_add_pPr(),bottom=(RULE,5,6))
    borders(d.styles["Note"].element.get_or_add_pPr(),left=(RULE,12,7))
    borders(d.styles["Quote Paragraph"].element.get_or_add_pPr(),left=(RULE,10,7))


def light_table(doc, headers, data, weights):
    t=doc.add_table(rows=1+len(data),cols=len(headers))
    t.alignment,t.autofit=WD_TABLE_ALIGNMENT.LEFT,False
    pr=t._tbl.tblPr
    e=el("tblBorders")
    for edge in ("top","left","bottom","right","insideH","insideV"):
        e.append(el(edge,**({"val":"nil"} if edge in ("left","right","insideV")
                     else {"val":"single","sz":6 if edge in ("top","bottom") else 4,
                           "color":RULE if edge!="insideH" else HAIR})))
    pr.insert_element_before(e,"w:tblLayout","w:tblCellMar","w:tblLook")
    # The table's outer rule follows the left body margin; keep ordinary cell padding.
    pr.insert_element_before(el("tblInd",w=135,type="dxa"),"w:tblBorders")
    mar=el("tblCellMar")
    for name in ("top","left","bottom","right"):
        mar.append(el(name,w=77 if name in ("top","bottom") else 135,type="dxa"))
    pr.insert_element_before(mar,"w:tblLook")
    tw=pr.find(qn("w:tblW"))
    tw.set(qn("w:type"),"dxa")
    tw.set(qn("w:w"),str(Mm(WIDTH).twips))
    for c,weight in zip(t.columns,weights):
        c.width=round(Mm(WIDTH)*weight/sum(weights))
    for i,(row,values) in enumerate(zip(t.rows,[headers,*data])):
        rpr=row._tr.get_or_add_trPr()
        rpr.append(el("cantSplit"))
        if i==0:
            rpr.append(el("tblHeader"))
        for j,(cell,col,value) in enumerate(zip(row.cells,t.columns,values)):
            cell.width=col.width
            cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.TOP
            par=cell.paragraphs[0]
            par.style="Table Head" if i==0 else "Table Stub" if j==0 else "Table Cell"
            if i==0:
                cell._tc.get_or_add_tcPr().append(el("shd",fill=MIST))
                par.paragraph_format.keep_with_next=True
            par.add_run(str(value))

    return t
