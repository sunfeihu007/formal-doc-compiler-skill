# Existing docx-js projects: body helpers

Use only when maintaining an existing JS renderer. The complete client-document example is [here](full-script-example.md). These snippets do not provide sections or a populated TOC. Retain native heading styles, script-specific numbering and the original section structure; refresh and test the TOC as specified in [SKILL.md](../SKILL.md) before release. Override fonts, sizes and margins with the approved template. Never replace an existing DOCX with a reconstruction from plain text.

## Parameter constants

Starting values; apply the same fonts to the underlying styles and to runs.

```javascript
// Fonts
const FONT_HEI  = "黑体";       // headings
const FONT_SONG = "宋体";       // body
const FONT_FANG = "仿宋";       // optional, for cover / quotes

// Sizes (docx-js uses half-points: 24 = 12pt)
const SIZE_H1     = 44;   // 22pt — chapter title
const SIZE_H2     = 32;   // 16pt — section
const SIZE_H3     = 28;   // 14pt — subsection
const SIZE_H4     = 24;   // 12pt — sub-subsection
const SIZE_BODY   = 24;   // 12pt — body text
const SIZE_TABLE  = 22;   // 11pt — table cells
const SIZE_FOOTER = 18;   //  9pt — header / footer

// Page (A4, 1-inch vertical / 1.25-inch horizontal margins)
const PAGE_WIDTH  = 11906;  // A4 width in DXA
const PAGE_HEIGHT = 16838;
const MARGIN_Y    = 1440;
const MARGIN_X    = 1800;

// Paragraph
const FIRST_LINE_INDENT = 480;  // 2 Chinese characters
const LINE_SPACING_BODY = 360;  // 1.5x
const LINE_SPACING_H1   = 360;
```

## Helper functions

```javascript
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  Header, Footer, AlignmentType, LevelFormat, BorderStyle, WidthType,
  ShadingType, HeadingLevel, PageNumber, PageBreak
} = require('docx');

// Body paragraph with 2-char first-line indent
function p(text) {
  return new Paragraph({
    spacing: { before: 60, after: 60, line: LINE_SPACING_BODY },
    indent: { firstLine: FIRST_LINE_INDENT },
    alignment: AlignmentType.JUSTIFIED,
    children: [new TextRun({ text, font: FONT_SONG, size: SIZE_BODY })],
  });
}

// Body paragraph without indent (use sparingly)
function pNoIndent(text) {
  return new Paragraph({
    spacing: { before: 60, after: 60, line: LINE_SPACING_BODY },
    alignment: AlignmentType.JUSTIFIED,
    children: [new TextRun({ text, font: FONT_SONG, size: SIZE_BODY })],
  });
}

// Heading 1 — chapter title, flush left
function h1(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_1,
    spacing: { before: 360, after: 240, line: LINE_SPACING_H1 },
    alignment: AlignmentType.LEFT,
    keepNext: true,
    children: [new TextRun({ text, font: FONT_HEI, size: SIZE_H1, bold: true })],
  });
}

// Heading 2 — section
function h2(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_2,
    alignment: AlignmentType.LEFT,
    keepNext: true,
    spacing: { before: 280, after: 160, line: 360 },
    children: [new TextRun({ text, font: FONT_HEI, size: SIZE_H2, bold: true })],
  });
}

// Heading 3 — subsection
function h3(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_3,
    alignment: AlignmentType.LEFT,
    keepNext: true,
    spacing: { before: 200, after: 120, line: 360 },
    children: [new TextRun({ text, font: FONT_HEI, size: SIZE_H3, bold: true })],
  });
}

// Numbered requirement clause: （一）...  （二）...
function req(num, text) {
  return new Paragraph({
    spacing: { before: 60, after: 60, line: LINE_SPACING_BODY },
    indent: { left: 480, hanging: 480 },
    alignment: AlignmentType.JUSTIFIED,
    children: [
      new TextRun({ text: `（${num}）`, font: FONT_SONG, size: SIZE_BODY }),
      new TextRun({ text, font: FONT_SONG, size: SIZE_BODY }),
    ],
  });
}

// Cover-page big title
function coverTitle(text, size = 52) {
  return new Paragraph({
    spacing: { before: 240, after: 240, line: 360 },
    alignment: AlignmentType.CENTER,
    children: [new TextRun({ text, font: FONT_HEI, size, bold: true })],
  });
}
```

## Tables

```javascript
const tBorder  = { style: BorderStyle.SINGLE, size: 4, color: "808080" };
const tBorders = {
  top: tBorder, bottom: tBorder, left: tBorder, right: tBorder,
  insideHorizontal: tBorder, insideVertical: tBorder
};

function tableCell(text, opts = {}) {
  const { width = 4153, header = false } = opts;
  return new TableCell({
    width: { size: width, type: WidthType.DXA },
    margins: { top: 80, bottom: 80, left: 120, right: 120 },
    shading: header ? { fill: "D9E2F3", type: ShadingType.CLEAR } : undefined,
    children: [new Paragraph({
      alignment: AlignmentType.LEFT,
      spacing: { line: 360 },
      children: [new TextRun({
        text, font: FONT_SONG, size: SIZE_TABLE, bold: header
      })],
    })],
  });
}

function table(headers, rows, widths) {
  const totalWidth = widths.reduce((a, b) => a + b, 0);
  if (totalWidth > PAGE_WIDTH - 2 * MARGIN_X) throw Error("Table exceeds body width");
  return new Table({
    width: { size: totalWidth, type: WidthType.DXA },
    columnWidths: widths,
    borders: tBorders,
    rows: [
      new TableRow({
        tableHeader: true,
        children: headers.map((h, i) => tableCell(h, { width: widths[i], header: true })),
      }),
      ...rows.map(row => new TableRow({
        children: row.map((c, i) => tableCell(c, { width: widths[i] })),
      })),
    ],
  });
}
```
