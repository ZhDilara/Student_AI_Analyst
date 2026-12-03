from __future__ import annotations

import re
import zipfile
from html.parser import HTMLParser
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor
from docx.enum.style import WD_STYLE_TYPE

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results" / "reports" / "final_report.md"
OUTPUT = ROOT / "results" / "reports" / "final_report.docx"
TITLE_MAIN = "Student Mental Health Analyst-on-Demand"
TITLE_SUB = "Final Project Report"
AUTHOR = "Dilara Zhanatbek"
HEADING_RE = re.compile(r"^(#{1,4})\s+(.*)$")
BULLET_RE = re.compile(r"^(\s*)[-*+]\s+(.*)$")
ORDERED_RE = re.compile(r"^(\s*)(\d+)[.)]\s+(.*)$")
BLOCKQUOTE_RE = re.compile(r"^>\s?(.*)$")
INLINE_RE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*|<br\s*/?>)")
SEPARATOR_RE = re.compile(r"^:?-{3,}:?$")


def split_table_row(line: str) -> list[str]:
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    cells: list[str] = []
    buffer: list[str] = []
    in_code = False
    escaped = False
    for character in text:
        if escaped:
            buffer.append(character)
            escaped = False
            continue
        if character == "\\":
            escaped = True
            continue
        if character == "`":
            in_code = not in_code
            buffer.append(character)
            continue
        if character == "|" and not in_code:
            cells.append("".join(buffer).strip())
            buffer = []
            continue
        buffer.append(character)
    cells.append("".join(buffer).strip())
    return cells


def is_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(SEPARATOR_RE.fullmatch(cell.strip()) for cell in cells)


def parse_alignment(cell: str) -> str:
    value = cell.strip()
    if value.startswith(":") and value.endswith(":"):
        return "center"
    if value.endswith(":"):
        return "right"
    return "left"


def plain_text(text: str) -> str:
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    return text


def word_heading_level(markdown_level: int) -> int:
    return max(1, markdown_level - 1)


def is_report_title_heading(text: str) -> bool:
    return text.startswith("Final Project Report:")


def extract_toc_entries(lines: list[str]) -> list[tuple[int, str, str]]:
    entries: list[tuple[int, str, str]] = []
    seen_title = False
    for line in lines:
        match = HEADING_RE.match(line.rstrip())
        if not match:
            continue
        text = match.group(2).strip()
        if not seen_title and is_report_title_heading(text):
            seen_title = True
            continue
        level = word_heading_level(len(match.group(1)))
        bookmark = f"_Toc_{len(entries) + 1}"
        entries.append((level, plain_text(text), bookmark))
    return entries


def count_source_tables(lines: list[str]) -> int:
    count = 0
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()
        if stripped.lower().startswith("<table"):
            while index < len(lines) and "</table>" not in lines[index].lower():
                index += 1
            count += 1
            index += 1
            continue
        if stripped.startswith("|") and index + 1 < len(lines):
            if is_separator_row(split_table_row(lines[index + 1])):
                while index < len(lines) and lines[index].strip().startswith("|"):
                    index += 1
                count += 1
                continue
        index += 1
    return count


class HTMLTableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_table = False
        self.in_row = False
        self.in_cell = False
        self.rows: list[list[str]] = []
        self.current_row: list[str] = []
        self.current_cell: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self.in_table = True
            self.rows = []
        elif tag == "tr" and self.in_table:
            self.in_row = True
            self.current_row = []
        elif tag in ("th", "td") and self.in_row:
            self.in_cell = True
            self.current_cell = []
        elif tag == "br" and self.in_cell:
            self.current_cell.append(" ")

    def handle_data(self, data: str) -> None:
        if self.in_cell:
            self.current_cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("th", "td") and self.in_cell:
            self.current_row.append("".join(self.current_cell).strip())
            self.in_cell = False
        elif tag == "tr" and self.in_row:
            if self.current_row:
                self.rows.append(self.current_row)
            self.in_row = False
        elif tag == "table" and self.in_table:
            self.in_table = False


def set_cell_shading(cell, fill: str) -> None:
    cell_properties = cell._tc.get_or_add_tcPr()
    shading = cell_properties.find(qn("w:shd"))
    if shading is None:
        shading = OxmlElement("w:shd")
        cell_properties.append(shading)
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:color"), "auto")
    shading.set(qn("w:fill"), fill)


def set_repeat_header(row) -> None:
    row_properties = row._tr.get_or_add_trPr()
    header = row_properties.find(qn("w:tblHeader"))
    if header is None:
        header = OxmlElement("w:tblHeader")
        row_properties.append(header)
    header.set(qn("w:val"), "true")


def set_table_width(table, content_width) -> None:
    table_properties = table._tbl.tblPr
    preferred_width = table_properties.find(qn("w:tblW"))
    if preferred_width is None:
        preferred_width = OxmlElement("w:tblW")
        table_properties.append(preferred_width)
    preferred_width.set(qn("w:type"), "pct")
    preferred_width.set(qn("w:w"), "5000")
    layout = table_properties.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        table_properties.append(layout)
    layout.set(qn("w:type"), "fixed")


def calculate_column_widths(header: list[str], rows: list[list[str]], content_width) -> list[int]:
    weights: list[int] = []
    for column_index in range(len(header)):
        longest = len(plain_text(header[column_index]))
        for row in rows:
            if column_index < len(row):
                longest = max(longest, len(plain_text(row[column_index])))
        weights.append(max(8, min(150, longest)))
    total_weight = sum(weights)
    raw_widths = [content_width * weight / total_weight for weight in weights]
    minimum = Inches(0.32)
    widths = [max(minimum, width) for width in raw_widths]
    excess = sum(widths) - content_width
    if excess > 0:
        adjustable = [index for index, width in enumerate(widths) if width > minimum]
        while excess > 0 and adjustable:
            share = excess / len(adjustable)
            for index in list(adjustable):
                reduction = min(share, widths[index] - minimum)
                widths[index] -= reduction
                excess -= reduction
                if widths[index] <= minimum:
                    adjustable.remove(index)
    elif excess < 0:
        widths[-1] += -excess
    return [int(round(width)) for width in widths]


def parse_inline(text: str, paragraph, size: float | None = None) -> None:
    position = 0
    for match in INLINE_RE.finditer(text):
        if match.start() > position:
            run = paragraph.add_run(text[position:match.start()])
            if size is not None:
                run.font.size = Pt(size)
        token = match.group(0)
        if token.startswith("**") and token.endswith("**"):
            run = paragraph.add_run(token[2:-2])
            run.bold = True
        elif token.startswith("`") and token.endswith("`"):
            run = paragraph.add_run(token[1:-1])
            run.font.name = "Consolas"
            if size is not None:
                run.font.size = Pt(max(8, size - 0.5))
            run.font.color.rgb = RGBColor(0x1F, 0x3B, 0x57)
        elif token.startswith("*") and token.endswith("*"):
            run = paragraph.add_run(token[1:-1])
            run.italic = True
        else:
            run = paragraph.add_run()
            run.add_break()
        if size is not None and not token.startswith("<br"):
            run.font.size = Pt(size)
        position = match.end()
    if position < len(text):
        run = paragraph.add_run(text[position:])
        if size is not None:
            run.font.size = Pt(size)


def add_field(paragraph, instruction: str, placeholder: str = "") -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction_text = OxmlElement("w:instrText")
    instruction_text.set(qn("xml:space"), "preserve")
    instruction_text.text = f" {instruction} "
    separator = OxmlElement("w:fldChar")
    separator.set(qn("w:fldCharType"), "separate")
    result = OxmlElement("w:t")
    result.text = placeholder
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instruction_text)
    run._r.append(separator)
    run._r.append(result)
    run._r.append(end)


def add_bookmark(paragraph, name: str, bookmark_id: int) -> None:
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), str(bookmark_id))
    start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), str(bookmark_id))
    paragraph._p.insert(0, start)
    paragraph._p.append(end)


def configure_styles(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15

    heading_specs = {
        "Heading 1": (16, RGBColor(0x1F, 0x4E, 0x79), 14, 7),
        "Heading 2": (13, RGBColor(0x2E, 0x75, 0xB6), 10, 5),
        "Heading 3": (11.5, RGBColor(0x40, 0x40, 0x40), 8, 3),
    }
    for name, (size, color, before, after) in heading_specs.items():
        style = doc.styles[name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = color
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True

    for name in ("List Bullet", "List Number"):
        style = doc.styles[name]
        style.font.name = "Calibri"
        style.font.size = Pt(10.5)
        style.paragraph_format.space_after = Pt(3)

    quote_style = doc.styles.add_style("Report Quote", WD_STYLE_TYPE.PARAGRAPH)
    quote_style.base_style = doc.styles["Normal"]
    quote_style.font.italic = True
    quote_style.font.color.rgb = RGBColor(0x40, 0x40, 0x40)
    quote_style.paragraph_format.left_indent = Inches(0.35)
    quote_style.paragraph_format.right_indent = Inches(0.2)
    quote_style.paragraph_format.space_before = Pt(4)
    quote_style.paragraph_format.space_after = Pt(8)


def configure_page(section) -> None:
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = Inches(0.75)
    section.bottom_margin = Inches(0.75)
    section.left_margin = Inches(0.75)
    section.right_margin = Inches(0.75)
    section.header_distance = Inches(0.35)
    section.footer_distance = Inches(0.35)
    section.different_first_page_header_footer = True


def add_title_page(doc: Document) -> None:
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(120)
    title.paragraph_format.space_after = Pt(18)
    run = title.add_run(TITLE_MAIN)
    run.bold = True
    run.font.size = Pt(26)
    run.font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_after = Pt(12)
    run = subtitle.add_run(TITLE_SUB)
    run.font.size = Pt(18)
    run.font.color.rgb = RGBColor(0x40, 0x40, 0x40)

    author_label = doc.add_paragraph()
    author_label.alignment = WD_ALIGN_PARAGRAPH.CENTER
    author_label.paragraph_format.space_before = Pt(70)
    author_label.paragraph_format.space_after = Pt(4)
    run = author_label.add_run("Author:")
    run.bold = True
    run.font.size = Pt(12)

    author_name = doc.add_paragraph()
    author_name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = author_name.add_run(AUTHOR)
    run.font.size = Pt(14)
    doc.add_page_break()


def add_table_of_contents(doc: Document, entries: list[tuple[int, str, str]], content_width) -> None:
    heading = doc.add_paragraph()
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    heading.paragraph_format.space_after = Pt(14)
    run = heading.add_run("Table of Contents")
    run.bold = True
    run.font.size = Pt(18)
    run.font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)

    for level, text, bookmark in entries:
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.left_indent = Inches(0.2 * (level - 1))
        paragraph.paragraph_format.space_after = Pt(2)
        paragraph.paragraph_format.tab_stops.add_tab_stop(
            content_width,
            WD_TAB_ALIGNMENT.RIGHT,
            WD_TAB_LEADER.DOTS,
        )
        run = paragraph.add_run(text)
        run.font.size = Pt(10)
        paragraph.add_run("\t")
        add_field(paragraph, f"PAGEREF {bookmark} \\h", "1")
    doc.add_page_break()


def add_footer_page_numbers(section) -> None:
    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    label = paragraph.add_run("Page ")
    label.font.size = Pt(9)
    label.font.color.rgb = RGBColor(0x60, 0x60, 0x60)
    add_field(paragraph, "PAGE", "1")
    for run in paragraph.runs:
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(0x60, 0x60, 0x60)


def enable_field_updates(doc: Document) -> None:
    settings = doc.settings.element
    update_fields = settings.find(qn("w:updateFields"))
    if update_fields is None:
        update_fields = OxmlElement("w:updateFields")
        settings.append(update_fields)
    update_fields.set(qn("w:val"), "true")


def add_word_table(doc: Document, header: list[str], rows: list[list[str]], alignments: list[str], content_width) -> None:
    columns = len(header)
    table = doc.add_table(rows=1 + len(rows), cols=columns)
    table.style = "Table Grid"
    table.autofit = False
    set_table_width(table, content_width)
    widths = calculate_column_widths(header, rows, content_width)
    for index, width in enumerate(widths):
        table.columns[index].width = width

    alignment_map = {
        "left": WD_ALIGN_PARAGRAPH.LEFT,
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "right": WD_ALIGN_PARAGRAPH.RIGHT,
    }

    header_cells = table.rows[0].cells
    for index, label in enumerate(header):
        cell = header_cells[index]
        cell.width = widths[index]
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_shading(cell, "D9EAF7")
        paragraph = cell.paragraphs[0]
        paragraph.alignment = alignment_map.get(alignments[index], WD_ALIGN_PARAGRAPH.LEFT)
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.line_spacing = 1.0
        parse_inline(label, paragraph, size=8.5)
        for run in paragraph.runs:
            run.bold = True
    set_repeat_header(table.rows[0])

    for row_index, source_row in enumerate(rows, start=1):
        cells = table.rows[row_index].cells
        for column_index in range(columns):
            cell = cells[column_index]
            cell.width = widths[column_index]
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
            paragraph = cell.paragraphs[0]
            paragraph.alignment = alignment_map.get(alignments[column_index], WD_ALIGN_PARAGRAPH.LEFT)
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.0
            value = source_row[column_index] if column_index < len(source_row) else ""
            parse_inline(value, paragraph, size=8.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def add_markdown_table(doc: Document, block: list[str], content_width) -> None:
    parsed_rows = [split_table_row(line) for line in block]
    alignments = [parse_alignment(cell) for cell in parsed_rows[1]]
    add_word_table(doc, parsed_rows[0], parsed_rows[2:], alignments, content_width)


def add_html_table(doc: Document, block: list[str], content_width) -> None:
    parser = HTMLTableParser()
    parser.feed("\n".join(block))
    if not parser.rows:
        return
    header = parser.rows[0]
    alignments = ["left"] * len(header)
    add_word_table(doc, header, parser.rows[1:], alignments, content_width)


def add_list_items(doc: Document, items: list[tuple[int, str]], ordered: bool) -> None:
    style_name = "List Number" if ordered else "List Bullet"
    for indent, text in items:
        paragraph = doc.add_paragraph(style=style_name)
        if indent:
            paragraph.paragraph_format.left_indent = Inches(0.25 + 0.25 * (indent // 2))
        parse_inline(text, paragraph)


def build_document() -> None:
    source_lines = SOURCE.read_text(encoding="utf-8").splitlines()
    toc_entries = extract_toc_entries(source_lines)
    doc = Document()
    configure_styles(doc)
    section = doc.sections[0]
    configure_page(section)
    content_width = section.page_width - section.left_margin - section.right_margin
    doc.core_properties.title = f"{TITLE_MAIN} — {TITLE_SUB}"
    doc.core_properties.author = AUTHOR
    doc.core_properties.subject = "Student mental health analysis final project report"

    add_title_page(doc)
    add_table_of_contents(doc, toc_entries, content_width)
    add_footer_page_numbers(section)
    enable_field_updates(doc)

    heading_cursor = 0
    title_seen = False
    index = 0
    while index < len(source_lines):
        line = source_lines[index].rstrip()
        stripped = line.strip()
        if not stripped:
            index += 1
            continue

        if stripped.lower().startswith("<table"):
            block = []
            while index < len(source_lines):
                block.append(source_lines[index])
                if "</table>" in source_lines[index].lower():
                    index += 1
                    break
                index += 1
            add_html_table(doc, block, content_width)
            continue

        if stripped.startswith("|") and index + 1 < len(source_lines):
            if is_separator_row(split_table_row(source_lines[index + 1])):
                block = []
                while index < len(source_lines) and source_lines[index].strip().startswith("|"):
                    block.append(source_lines[index])
                    index += 1
                add_markdown_table(doc, block, content_width)
                continue

        heading_match = HEADING_RE.match(line)
        if heading_match:
            text = heading_match.group(2).strip()
            if not title_seen and is_report_title_heading(text):
                title_seen = True
                index += 1
                continue
            level = word_heading_level(len(heading_match.group(1)))
            paragraph = doc.add_paragraph(style=f"Heading {level}")
            parse_inline(text, paragraph)
            if heading_cursor < len(toc_entries):
                add_bookmark(paragraph, toc_entries[heading_cursor][2], heading_cursor + 1)
                heading_cursor += 1
            index += 1
            continue

        blockquote_match = BLOCKQUOTE_RE.match(line)
        if blockquote_match:
            quoted_lines = []
            while index < len(source_lines):
                match = BLOCKQUOTE_RE.match(source_lines[index].rstrip())
                if not match:
                    break
                quoted_lines.append(match.group(1))
                index += 1
            paragraph = doc.add_paragraph(style="Report Quote")
            parse_inline(" ".join(quoted_lines), paragraph)
            continue

        ordered_match = ORDERED_RE.match(line)
        if ordered_match:
            items = []
            while index < len(source_lines):
                match = ORDERED_RE.match(source_lines[index].rstrip())
                if not match:
                    break
                items.append((len(match.group(1)), match.group(3)))
                index += 1
            add_list_items(doc, items, ordered=True)
            continue

        bullet_match = BULLET_RE.match(line)
        if bullet_match:
            items = []
            while index < len(source_lines):
                match = BULLET_RE.match(source_lines[index].rstrip())
                if not match:
                    break
                items.append((len(match.group(1)), match.group(2)))
                index += 1
            add_list_items(doc, items, ordered=False)
            continue

        paragraph = doc.add_paragraph(style="Normal")
        parse_inline(stripped, paragraph)
        index += 1

    doc.save(OUTPUT)
    verify_document(source_lines, toc_entries, content_width)


def verify_document(source_lines: list[str], toc_entries: list[tuple[int, str, str]], content_width) -> None:
    with zipfile.ZipFile(OUTPUT) as archive:
        assert archive.testzip() is None

    saved = Document(OUTPUT)
    style_names = {style.name for style in saved.styles}
    for required_style in ("Heading 1", "Heading 2", "Heading 3", "Normal", "Table Grid"):
        assert required_style in style_names, required_style

    heading_texts = [
        paragraph.text
        for paragraph in saved.paragraphs
        if paragraph.style.name in ("Heading 1", "Heading 2", "Heading 3")
    ]
    expected_headings = [entry[1] for entry in toc_entries]
    assert heading_texts == expected_headings, (len(heading_texts), len(expected_headings))

    assert count_source_tables(source_lines) == len(saved.tables)
    assert all(table.style.name == "Table Grid" for table in saved.tables)
    for table in saved.tables:
        total_width = sum(column.width or 0 for column in table.columns)
        assert total_width <= content_width + Inches(0.01)

    document_xml = saved.element.xml
    assert "PAGEREF" in document_xml
    assert "bookmarkStart" in document_xml
    assert "updateFields" in saved.settings.element.xml
    assert "PAGE" in saved.sections[0].footer._element.xml

    all_text = "\n".join(paragraph.text for paragraph in saved.paragraphs)
    for required_text in (TITLE_MAIN, TITLE_SUB, "Author:", AUTHOR, "Table of Contents"):
        assert required_text in all_text, required_text

    print(f"DOCX_OK tables={len(saved.tables)} headings={len(heading_texts)} toc_entries={len(toc_entries)}")


if __name__ == "__main__":
    build_document()
