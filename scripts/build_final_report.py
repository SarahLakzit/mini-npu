#!/usr/bin/env python3
"""Build the final Mini-NPU PDF from docs/final_report.md using ReportLab.

This documentation utility performs no simulations, physical-design runs,
network access, dependency installation, or modification of accepted results.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.lib.utils import ImageReader

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "final_report.md"
OUTPUT = ROOT / "docs" / "final_report.pdf"
PAGE_WIDTH, PAGE_HEIGHT = letter
LEFT_MARGIN = 0.68 * inch
RIGHT_MARGIN = 0.68 * inch
TOP_MARGIN = 0.72 * inch
BOTTOM_MARGIN = 0.66 * inch
CONTENT_WIDTH = PAGE_WIDTH - LEFT_MARGIN - RIGHT_MARGIN
NAVY = colors.HexColor("#17365D")
BLUE = colors.HexColor("#1E5AA8")
PALE_BLUE = colors.HexColor("#EAF1F8")
PALE_GRAY = colors.HexColor("#F4F6F8")
MID_GRAY = colors.HexColor("#C8D0D8")
TEXT = colors.HexColor("#202830")
MUTED = colors.HexColor("#556270")


def register_font() -> str:
    candidates = [
        Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
        Path("/Library/Fonts/Arial Unicode.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/dejavu/DejaVuSans.ttf"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            name = "MiniNPUUnicode"
            pdfmetrics.registerFont(TTFont(name, str(candidate)))
            pdfmetrics.registerFontFamily(
                name, normal=name, bold=name, italic=name, boldItalic=name
            )
            return name
    return "Helvetica"


FONT = register_font()


def make_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    styles: dict[str, ParagraphStyle] = {}
    styles["Body"] = ParagraphStyle(
        "Body",
        parent=base["BodyText"],
        fontName=FONT,
        fontSize=9.35,
        leading=13.25,
        textColor=TEXT,
        spaceAfter=6.2,
        alignment=TA_LEFT,
        splitLongWords=True,
    )
    styles["Title"] = ParagraphStyle(
        "Title",
        parent=styles["Body"],
        fontName=FONT,
        fontSize=29,
        leading=35,
        textColor=NAVY,
        alignment=TA_CENTER,
        spaceBefore=1.25 * inch,
        spaceAfter=14,
    )
    styles["Subtitle"] = ParagraphStyle(
        "Subtitle",
        parent=styles["Body"],
        fontSize=16,
        leading=22,
        textColor=BLUE,
        alignment=TA_CENTER,
        spaceAfter=24,
    )
    styles["Heading1"] = ParagraphStyle(
        "Heading1",
        parent=styles["Body"],
        fontSize=16,
        leading=20,
        textColor=NAVY,
        spaceBefore=14,
        spaceAfter=8,
        keepWithNext=True,
    )
    styles["Heading2"] = ParagraphStyle(
        "Heading2",
        parent=styles["Body"],
        fontSize=11.8,
        leading=15,
        textColor=BLUE,
        spaceBefore=10,
        spaceAfter=5,
        keepWithNext=True,
    )
    styles["Heading3"] = ParagraphStyle(
        "Heading3",
        parent=styles["Body"],
        fontSize=10.2,
        leading=13,
        textColor=NAVY,
        spaceBefore=8,
        spaceAfter=4,
        keepWithNext=True,
    )
    styles["Bullet"] = ParagraphStyle(
        "Bullet",
        parent=styles["Body"],
        leftIndent=16,
        firstLineIndent=0,
        bulletIndent=5,
        spaceAfter=3.5,
    )
    styles["Numbered"] = ParagraphStyle(
        "Numbered",
        parent=styles["Bullet"],
        leftIndent=21,
        bulletIndent=4,
    )
    styles["Quote"] = ParagraphStyle(
        "Quote",
        parent=styles["Body"],
        fontSize=10.2,
        leading=15,
        textColor=NAVY,
        leftIndent=4,
        rightIndent=4,
        spaceAfter=0,
    )
    styles["Code"] = ParagraphStyle(
        "Code",
        parent=styles["Body"],
        fontName="Courier",
        fontSize=7.1,
        leading=9.2,
        textColor=colors.HexColor("#17202A"),
        backColor=PALE_GRAY,
        borderColor=MID_GRAY,
        borderWidth=0.4,
        borderPadding=7,
        spaceBefore=4,
        spaceAfter=8,
    )
    styles["Caption"] = ParagraphStyle(
        "Caption",
        parent=styles["Body"],
        fontSize=8.1,
        leading=11,
        textColor=MUTED,
        alignment=TA_CENTER,
        spaceBefore=5,
        spaceAfter=10,
    )
    styles["TOC1"] = ParagraphStyle(
        "TOC1",
        parent=styles["Body"],
        fontSize=9.6,
        leading=14,
        leftIndent=0,
        firstLineIndent=0,
        textColor=NAVY,
        spaceBefore=3,
    )
    styles["TOC2"] = ParagraphStyle(
        "TOC2",
        parent=styles["Body"],
        fontSize=8.8,
        leading=12,
        leftIndent=16,
        firstLineIndent=0,
        textColor=MUTED,
    )
    return styles


STYLES = make_styles()
STYLES["Cover"] = ParagraphStyle(
    "Cover",
    parent=STYLES["Body"],
    fontSize=10.2,
    leading=15,
    alignment=TA_CENTER,
    spaceAfter=8,
)
STYLES["ContentsTitle"] = ParagraphStyle(
    "ContentsTitle",
    parent=STYLES["Heading1"],
)


def inline_markup(text: str) -> str:
    """Convert the small inline-Markdown subset used by the report."""
    escaped = html.escape(text, quote=False)

    # Links: external links are clickable; relative links remain readable text.
    def link_repl(match: re.Match[str]) -> str:
        label, target = match.group(1), match.group(2)
        if target.startswith("https://") or target.startswith("http://"):
            return f'<link href="{html.escape(target, quote=True)}" color="#1E5AA8">{label}</link>'
        return f'<font color="#1E5AA8">{label}</font>'

    escaped = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link_repl, escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", escaped)
    escaped = re.sub(
        r"`([^`]+)`",
        lambda m: f'<font name="Courier" size="8">{m.group(1)}</font>',
        escaped,
    )
    return escaped


def paragraph(text: str, style: str = "Body", **kwargs) -> Paragraph:
    return Paragraph(inline_markup(text), STYLES[style], **kwargs)


def parse_table(lines: list[str]) -> Table:
    rows: list[list[str]] = []
    for line in lines:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", cell or "") for cell in cells):
            continue
        rows.append(cells)
    if not rows:
        raise ValueError("Empty Markdown table")
    columns = len(rows[0])
    if any(len(row) != columns for row in rows):
        raise ValueError(f"Ragged Markdown table: {[len(row) for row in rows]}")

    font_size = 7.25 if columns <= 4 else 6.65 if columns <= 6 else 6.25
    leading = font_size + 2.25
    cell_style = ParagraphStyle(
        "TableCell",
        parent=STYLES["Body"],
        fontSize=font_size,
        leading=leading,
        spaceAfter=0,
        splitLongWords=True,
    )
    header_style = ParagraphStyle(
        "TableHeader",
        parent=cell_style,
        textColor=colors.white,
        fontSize=font_size,
        leading=leading,
    )
    data = []
    for row_index, row in enumerate(rows):
        style = header_style if row_index == 0 else cell_style
        data.append([Paragraph(inline_markup(cell), style) for cell in row])

    weights = []
    for col in range(columns):
        longest = max(len(re.sub(r"[*`\[\\]()]", "", row[col])) for row in rows)
        if all(re.fullmatch(r"[\d,./%≈ +−–—-]+", row[col].strip()) for row in rows[1:]):
            weight = min(max(longest, 7), 14)
        else:
            weight = min(max(longest, 6), 31)
        weights.append(weight)
    total = sum(weights)
    widths = [CONTENT_WIDTH * weight / total for weight in weights]

    table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT", splitByRow=1)
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, MID_GRAY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for row_index in range(1, len(data)):
        if row_index % 2 == 0:
            commands.append(("BACKGROUND", (0, row_index), (-1, row_index), PALE_GRAY))
    table.setStyle(TableStyle(commands))
    table.spaceBefore = 4
    table.spaceAfter = 9
    return table


def layout_image(alt: str, target: str) -> KeepTogether:
    path = (SOURCE.parent / target).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Report image not found: {path}")
    source_width, source_height = ImageReader(str(path)).getSize()
    scale = min(CONTENT_WIDTH * 0.82 / source_width, 3.95 * inch / source_height)
    image = Image(str(path), width=source_width * scale, height=source_height * scale)
    image.hAlign = "CENTER"
    caption = paragraph(alt, "Caption")
    return KeepTogether([Spacer(1, 5), image, caption])


class ReportDocTemplate(BaseDocTemplate):
    def afterFlowable(self, flowable) -> None:
        if isinstance(flowable, Paragraph):
            style_name = flowable.style.name
            if style_name in ("Heading1", "Heading2"):
                level = 0 if style_name == "Heading1" else 1
                text = flowable.getPlainText()
                self.notify("TOCEntry", (level, text, self.page))


def draw_page(canvas, doc) -> None:
    canvas.saveState()
    if doc.page > 1:
        canvas.setStrokeColor(MID_GRAY)
        canvas.setLineWidth(0.45)
        canvas.line(LEFT_MARGIN, PAGE_HEIGHT - 0.46 * inch, PAGE_WIDTH - RIGHT_MARGIN, PAGE_HEIGHT - 0.46 * inch)
        canvas.setFont(FONT, 7.6)
        canvas.setFillColor(MUTED)
        canvas.drawString(LEFT_MARGIN, PAGE_HEIGHT - 0.36 * inch, "Mini-NPU — Project 1 Final Report")
    canvas.setFont(FONT, 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(LEFT_MARGIN, 0.34 * inch, "Selected calculations only • No manufactured-chip measurements")
    canvas.drawRightString(PAGE_WIDTH - RIGHT_MARGIN, 0.34 * inch, f"Page {doc.page}")
    canvas.restoreState()


def build_story(markdown: str) -> list:
    lines = markdown.splitlines()
    story: list = []
    i = 0
    cover = True
    contents_inserted = False
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue

        if stripped.startswith("```"):
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i == len(lines):
                raise ValueError("Unclosed code fence")
            story.append(Preformatted("\n".join(code_lines), STYLES["Code"]))
            i += 1
            continue

        image_match = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", stripped)
        if image_match:
            story.append(layout_image(image_match.group(1), image_match.group(2)))
            i += 1
            continue

        if stripped.startswith("|"):
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_lines.append(lines[i].strip())
                i += 1
            story.append(parse_table(table_lines))
            continue

        if stripped.startswith(">"):
            quote_lines = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip()[1:].strip())
                i += 1
            quote = paragraph(" ".join(quote_lines), "Quote")
            box = Table([[quote]], colWidths=[CONTENT_WIDTH])
            box.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), PALE_BLUE),
                ("BOX", (0, 0), (-1, -1), 0.6, BLUE),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]))
            story.append(box)
            continue

        heading = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if heading:
            hashes, text = heading.groups()
            if cover and len(hashes) == 1:
                story.append(paragraph(text, "Title"))
            elif cover and text == "Project 1 Final Report":
                story.append(paragraph(text, "Subtitle"))
            else:
                if cover:
                    story.append(PageBreak())
                    if not contents_inserted:
                        story.append(paragraph("Contents", "ContentsTitle"))
                        toc = TableOfContents()
                        toc.levelStyles = [STYLES["TOC1"], STYLES["TOC2"]]
                        toc.dotsMinLevel = 0
                        story.append(toc)
                        story.append(PageBreak())
                        contents_inserted = True
                    cover = False
                if text == "9.2 Layout rendering":
                    story.append(PageBreak())
                style = "Heading1" if len(hashes) == 2 else "Heading2" if len(hashes) == 3 else "Heading3"
                story.append(paragraph(text, style))
            i += 1
            continue

        bullet = re.match(r"^-\s+(.+)$", stripped)
        if bullet:
            story.append(paragraph(bullet.group(1), "Bullet", bulletText="•"))
            i += 1
            continue

        numbered = re.match(r"^(\d+)\.\s+(.+)$", stripped)
        if numbered:
            story.append(paragraph(numbered.group(2), "Numbered", bulletText=numbered.group(1) + "."))
            i += 1
            continue

        paragraph_lines = [stripped]
        i += 1
        while not cover and i < len(lines):
            next_line = lines[i].strip()
            if not next_line:
                i += 1
                break
            if (
                next_line.startswith(("#", ">", "|", "```", "- "))
                or re.match(r"^\d+\.\s+", next_line)
                or re.fullmatch(r"!\[[^\]]*\]\([^)]+\)", next_line)
            ):
                break
            paragraph_lines.append(next_line)
            i += 1
        text = " ".join(paragraph_lines).replace("  ", " ")
        style = "Cover" if cover else "Body"
        story.append(paragraph(text, style))
    return story


def build() -> None:
    markdown = SOURCE.read_text(encoding="utf-8")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc = ReportDocTemplate(
        str(OUTPUT),
        pagesize=letter,
        leftMargin=LEFT_MARGIN,
        rightMargin=RIGHT_MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN,
        title="Mini-NPU — Project 1 Final Report",
        author="Mini-NPU Project",
        subject="Selected-calculation accelerator: RTL, verification, analysis, and physical-tool reports",
    )
    frame = Frame(
        LEFT_MARGIN,
        BOTTOM_MARGIN,
        CONTENT_WIDTH,
        PAGE_HEIGHT - TOP_MARGIN - BOTTOM_MARGIN,
        id="main",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    doc.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=draw_page)])
    doc.multiBuild(build_story(markdown))
    print(f"Built {OUTPUT}")
    print(f"Unicode font: {FONT}")
    print(f"Bytes: {OUTPUT.stat().st_size}")


if __name__ == "__main__":
    build()
