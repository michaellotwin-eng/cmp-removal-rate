"""Typeset the Word manuscript's paragraphs, figures, tables and references as a PDF."""
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table as WordTable
from docx.text.hyperlink import Hyperlink
from docx.text.paragraph import Paragraph as WordParagraph
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle


def paragraph_markup(p):
    pieces = []
    for item in p.iter_inner_content():
        if isinstance(item, Hyperlink):
            pieces.append(f'<link href={quoteattr(item.url)}><u>{escape(item.text)}</u></link>')
        else:
            text = escape(item.text).replace("\n", "<br/>")
            if item.bold:
                text = f"<b>{text}</b>"
            if item.italic:
                text = f"<i>{text}</i>"
            pieces.append(text)
    return "".join(pieces)


def paragraph_style(p):
    style = p.style
    font = style.font
    fmt = style.paragraph_format
    return ParagraphStyle(
        style.name,
        fontName="Times-Bold" if font.bold else "Times-Roman",
        fontSize=font.size.pt,
        leading=font.size.pt * (fmt.line_spacing or 1.13) * 1.08,
        spaceBefore=fmt.space_before.pt if fmt.space_before else 0,
        spaceAfter=fmt.space_after.pt if fmt.space_after else 0,
        alignment={1: TA_CENTER, 2: TA_RIGHT}.get(p.alignment, TA_LEFT),
        keepWithNext=bool(p.paragraph_format.keep_with_next or style.name.startswith("Heading")),
    )


def publication_pdf(source, destination):
    doc = Document(source)
    sec = doc.sections[0]
    out = SimpleDocTemplate(
        str(destination), pagesize=(sec.page_width.pt, sec.page_height.pt),
        leftMargin=sec.left_margin.pt-6, rightMargin=sec.right_margin.pt-6,
        topMargin=sec.top_margin.pt-6, bottomMargin=sec.bottom_margin.pt-6,
        title=doc.core_properties.title, author=doc.core_properties.author,
    )
    story = []
    for block in doc.iter_inner_content():
        if isinstance(block, WordTable):
            table = Table([[Paragraph(paragraph_markup(c.paragraphs[0]), paragraph_style(c.paragraphs[0]))
                            for c in row.cells] for row in block.rows],
                          colWidths=[col.width.pt for col in block.columns], repeatRows=1, spaceAfter=5)
            table.setStyle(TableStyle([
                ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#EEEEEE")),
                ("GRID",(0,0),(-1,-1),0.45,colors.HexColor("#D9D9D9")),
                ("TOPPADDING",(0,0),(-1,-1),3), ("BOTTOMPADDING",(0,0),(-1,-1),3),
                ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
            ]))
            story.append(table)
        elif isinstance(block, WordParagraph):
            if block.paragraph_format.page_break_before:
                story.append(PageBreak())
            drawings = block._p.xpath(".//wp:inline")
            if drawings:
                for drawing in drawings:
                    extent = drawing.xpath("./wp:extent")[0]
                    blob_id = drawing.xpath(".//a:blip")[0].get(qn("r:embed"))
                    image = Image(BytesIO(doc.part.related_parts[blob_id].blob),
                                  int(extent.get("cx")) / 12700, int(extent.get("cy")) / 12700)
                    image.hAlign = "CENTER"
                    image.keepWithNext = True
                    story.append(image)
            elif block.text:
                story.append(Paragraph(paragraph_markup(block),paragraph_style(block)))

    def footer(canvas, layout):
        canvas.setFont("Times-Roman", 10)
        canvas.drawCentredString(sec.page_width.pt/2, sec.footer_distance.pt, str(layout.page))

    def canvasmaker(*args, **kwargs):
        kwargs["invariant"] = 1
        return Canvas(*args, **kwargs)

    out.build(story, onFirstPage=footer, onLaterPages=footer, canvasmaker=canvasmaker)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    publication_pdf(root / "CMP-White-Paper.docx", root / "CMP-White-Paper.pdf")
