"""DOCX engine: turns parsed Markdown and structured data into Word documents.

Everything here is local. Style definitions come from templates/<theme>/
base.docx; design tokens (colours, cover type, numbering) from theme.json.
"""
from __future__ import annotations

import datetime as _dt
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Emu, Pt, RGBColor

import markdown_blocks as md
from common import PLACEHOLDER_RE, TEMPLATES, SkillError, check_image, labels, load_json
from financial_calculator import CATEGORIES, Budget, format_number

ALIGN = {"left": WD_ALIGN_PARAGRAPH.LEFT, "center": WD_ALIGN_PARAGRAPH.CENTER,
         "right": WD_ALIGN_PARAGRAPH.RIGHT, "justify": WD_ALIGN_PARAGRAPH.JUSTIFY}
LOCALES = {"id": "id-ID", "en": "en-US", "ms": "ms-MY"}
MANUAL_NUMBER = re.compile(r"^(?:(?:BAB|CHAPTER)\s+(?:[IVXLC]+|\d+)\s*[.:\-–]?\s+|\d+(?:\.\d+)*[.)]\s+|\d+(?:\.\d+)+\s+)", re.I)
TWIPS = 635  # EMU per twip


def element(tag: str, **attributes):
    node = OxmlElement(tag)
    for key, value in attributes.items():
        node.set(qn(f"w:{key}"), str(value))
    return node


def list_themes() -> list[str]:
    return sorted(p.parent.name for p in TEMPLATES.glob("*/theme.json"))


class Engine:
    def __init__(self, theme="corporate", language="id", label_overrides=None, brand_color="",
                 numbering="", toc_depth=2, image_root: Path | None = None):
        if theme not in list_themes():
            raise SkillError(f"Unknown theme '{theme}'. Available: {', '.join(list_themes())}")
        self.theme = load_json(TEMPLATES / theme / "theme.json")
        base = TEMPLATES / theme / "base.docx"
        if not base.is_file():
            raise SkillError(f"templates/{theme}/base.docx is missing. Run scripts/build_templates.py.")
        self.language = (language or "id").lower()
        self.t = labels(self.language, label_overrides)
        self.image_root = image_root
        self.toc_depth = max(1, min(int(toc_depth), 3))
        self.headings: list[dict] = []
        self.toc_numbers: list = []
        self._section_used = False
        self._bookmark = 100
        self._heading_shift = 0
        self._counters = [0, 0, 0, 0]
        self.c = dict(self.theme["colors"])
        self.doc = Document(base)
        self._clear_body()
        if brand_color:
            self._apply_brand(brand_color)
        self.numbering = numbering or self.theme["numbering"]
        if self.numbering not in ("decimal", "chapter", "none"):
            raise SkillError("numbering must be decimal, chapter or none.")
        self._setup_numbering()
        self._setup_language()
        for level in (1, 2, 3):
            stops = self.doc.styles[f"TOC {level}"].paragraph_format.tab_stops
            stops.add_tab_stop(self.text_width, WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)

    # -------------------------------------------------------------- set-up
    def _clear_body(self) -> None:
        body = self.doc.element.body
        for child in list(body):
            if child.tag != qn("w:sectPr"):
                body.remove(child)

    def _apply_brand(self, color: str) -> None:
        color = color.strip().lstrip("#").upper()
        if not re.fullmatch(r"[0-9A-F]{6}", color):
            raise SkillError("The company colour must be a hex value such as #1B3A5C.")
        channels = [int(color[i:i + 2], 16) for i in (0, 2, 4)]
        # Darken light brand colours so headings and white-on-colour stay readable.
        while _contrast(channels) < 4.5:
            channels = [int(channel * 0.9) for channel in channels]
        primary = "".join(f"{x:02X}" for x in channels)
        soft = "".join(f"{int(255 - (255 - x) * 0.09):02X}" for x in channels)
        old_primary, old_accent = self.c["primary"], self.c["accent"]
        self.c.update(primary=primary, accent=primary, soft=soft)
        for style in self.doc.styles:
            font = getattr(style, "font", None)
            if font is not None and font.color is not None and font.color.rgb is not None:
                if str(font.color.rgb) in (old_primary, old_accent):
                    font.color.rgb = RGBColor.from_string(primary)

    def _setup_language(self) -> None:
        locale = LOCALES.get(self.language[:2], self.language)
        defaults = self.doc.styles.element.find(qn("w:docDefaults"))
        for node in defaults.iter(qn("w:lang")):
            node.set(qn("w:val"), locale)

    def _abstract(self, number: int, levels: list[dict]) -> None:
        root = self.doc.part.numbering_part.element
        abstract = element("w:abstractNum", abstractNumId=number)
        abstract.append(element("w:multiLevelType", val="multilevel"))
        for index, spec in enumerate(levels):
            level = element("w:lvl", ilvl=index)
            level.append(element("w:start", val=1))
            level.append(element("w:numFmt", val=spec["format"]))
            if spec.get("style"):
                level.append(element("w:pStyle", val=spec["style"]))
            level.append(element("w:suff", val=spec.get("suffix", "tab")))
            level.append(element("w:lvlText", val=spec["text"]))
            level.append(element("w:lvlJc", val="left"))
            properties = element("w:pPr")
            properties.append(element("w:ind", left=spec["left"], hanging=spec["hanging"]))
            level.append(properties)
            if spec.get("color"):
                run = element("w:rPr")
                run.append(element("w:color", val=spec["color"]))
                level.append(run)
            abstract.append(level)
        first = root.find(qn("w:num"))
        if first is None:
            root.append(abstract)
        else:
            first.addprevious(abstract)

    def _num(self, abstract: int, restart: bool = False) -> int:
        root = self.doc.part.numbering_part.element
        used = [int(n.get(qn("w:numId"))) for n in root.findall(qn("w:num"))]
        number = max(used, default=0) + 1
        num = element("w:num", numId=number)
        num.append(element("w:abstractNumId", val=abstract))
        if restart:
            for level in range(3):
                override = element("w:lvlOverride", ilvl=level)
                override.append(element("w:startOverride", val=1))
                num.append(override)
        root.append(num)
        return number

    def _setup_numbering(self) -> None:
        bullets = [{"format": "bullet", "text": mark, "left": 425 * (i + 1), "hanging": 300, "color": self.c["accent"]}
                   for i, mark in enumerate("•–•")]
        numbers = [{"format": fmt, "text": f"%{i + 1}{end}", "left": 425 * (i + 1), "hanging": 400}
                   for i, (fmt, end) in enumerate((("decimal", "."), ("lowerLetter", "."), ("lowerRoman", ".")))]
        self._abstract(901, bullets)
        self._abstract(902, numbers)
        self._bullets = self._num(901)
        if self.numbering == "none":
            return
        first = "%1."
        if self.numbering == "chapter":
            first = {"id": "BAB %1.", "ms": "BAB %1."}.get(self.language[:2], "Chapter %1.")
        self._chapter_text = first
        texts = [first, "%1.%2", "%1.%2.%3", "%1.%2.%3.%4"]
        self._abstract(903, [
            {"format": "decimal", "text": text, "left": 0, "hanging": 0, "suffix": "space",
             "style": self.doc.styles[f"Heading {i + 1}"].style_id} for i, text in enumerate(texts)])
        number = self._num(903)
        for level in range(1, 5):
            properties = self.doc.styles[f"Heading {level}"].element.get_or_add_pPr()
            node = properties.get_or_add_numPr()
            node.get_or_add_ilvl().val = level - 1
            node.get_or_add_numId().val = number

    # ------------------------------------------------------------ sections
    @property
    def text_width(self) -> int:
        section = self.doc.sections[-1]
        return section.page_width - section.left_margin - section.right_margin

    def section(self, header="", footer="", number_format="", start=None, landscape=False,
                show_number=True, first_page_blank=False):
        """Start a section on a new page and give it its own header and footer."""
        if self._section_used:
            body = self.doc.element.body
            previous = [child for child in body if child.tag != qn("w:sectPr")][-1]
            section = self.doc.add_section(WD_SECTION.NEW_PAGE)
            carrier = [child for child in body if child.tag != qn("w:sectPr")][-1]
            if previous.tag == qn("w:p") and previous.find(f"{qn('w:pPr')}/{qn('w:sectPr')}") is None:
                # Put the break in the last real paragraph: an extra empty one
                # could spill over and leave a blank page.
                previous.get_or_add_pPr().append(carrier.pPr.find(qn("w:sectPr")))
                body.remove(carrier)
            else:
                spacing = element("w:spacing", before=0, after=0, line=20, lineRule="exact")
                carrier.pPr.insert(0, spacing)
        else:
            section = self.doc.sections[0]
            self._section_used = True
        margins = self.theme["margins_cm"]
        width, height = (Cm(29.7), Cm(21)) if landscape else (Cm(21), Cm(29.7))
        section.orientation = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
        section.page_width, section.page_height = width, height
        section.left_margin, section.right_margin = Cm(margins["left"]), Cm(margins["right"])
        section.top_margin, section.bottom_margin = Cm(margins["top"]), Cm(margins["bottom"])
        section.different_first_page_header_footer = first_page_blank
        for old in section._sectPr.findall(qn("w:pgNumType")):
            section._sectPr.remove(old)
        if number_format or start is not None:
            node = element("w:pgNumType")
            if number_format:
                node.set(qn("w:fmt"), number_format)
            if start is not None:
                node.set(qn("w:start"), str(start))
            section._sectPr.insert_element_before(node, "w:cols", "w:formProt", "w:vAlign", "w:noEndnote",
                                                  "w:titlePg", "w:textDirection", "w:bidi", "w:rtlGutter", "w:docGrid")
        self._running(section, header, footer, show_number)
        self._last_running = (header, footer, show_number)
        return section

    def _running(self, section, header: str, footer: str, show_number: bool) -> None:
        width = section.page_width - section.left_margin - section.right_margin
        for part, text, edge in ((section.header, header, "bottom"), (section.footer, footer, "top")):
            part.is_linked_to_previous = False
            paragraph = part.paragraphs[0]
            for run in list(paragraph.runs):
                run._r.getparent().remove(run._r)
            numbered = edge == "top" and show_number
            if not text and not numbered:
                continue
            stops = paragraph.paragraph_format.tab_stops
            stops.add_tab_stop(width, WD_TAB_ALIGNMENT.RIGHT)
            properties = paragraph._p.get_or_add_pPr()
            for position in (4320, 4680, 8640, 9360):  # default centre and right stops
                if abs(position * TWIPS - width) > 2 * TWIPS:
                    stops_node = properties.find(qn("w:tabs"))
                    stops_node.insert(0, element("w:tab", val="clear", pos=position))
            tabs = properties.find(qn("w:tabs"))
            tabs[:] = sorted(tabs, key=lambda tab: int(tab.get(qn("w:pos"))))
            self._border(paragraph, edge, self.c["line"], 4, 4)
            paragraph.add_run(text)
            if numbered:
                paragraph.add_run(f"\t{self.t['page']} ")
                self._field(paragraph, "PAGE", "1")
        if section.different_first_page_header_footer:
            section.first_page_header.is_linked_to_previous = False
            section.first_page_footer.is_linked_to_previous = False

    # ---------------------------------------------------------- primitives
    def _field(self, paragraph, instruction: str, result: str = "") -> None:
        for kind in ("begin", None, "separate", "result", "end"):
            run = paragraph.add_run()
            if kind is None:
                node = element("w:instrText")
                node.set(qn("xml:space"), "preserve")
                node.text = f" {instruction} "
                run._r.append(node)
            elif kind == "result":
                run.text = result
            else:
                run._r.append(element("w:fldChar", fldCharType=kind))

    def _border(self, paragraph, edge: str, color: str, size=6, space=4) -> None:
        properties = paragraph._p.get_or_add_pPr()
        borders = properties.find(qn("w:pBdr"))
        if borders is None:
            borders = element("w:pBdr")
            properties.insert_element_before(
                borders, "w:shd", "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap", "w:overflowPunct",
                "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN", "w:bidi", "w:adjustRightInd", "w:snapToGrid",
                "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents", "w:suppressOverlap", "w:jc",
                "w:textDirection", "w:textAlignment", "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle",
                "w:rPr", "w:sectPr", "w:pPrChange")
        borders.append(element(f"w:{edge}", val="single", sz=size, space=space, color=color))

    def runs(self, paragraph, text: str, color="", bold=None, size=None) -> None:
        """Add inline Markdown; unfilled placeholders are highlighted."""
        for spec in md.inline(text):
            pieces = re.split(f"({PLACEHOLDER_RE.pattern})", spec["text"])
            for piece in filter(None, pieces):
                for index, line in enumerate(piece.split("\n")):
                    if index:
                        paragraph.add_run().add_break()
                    if not line:
                        continue
                    if spec["url"]:
                        run = self._link(paragraph, line, spec["url"])
                    else:
                        run = paragraph.add_run(line)
                    if spec["bold"] or bold:
                        run.bold = True
                    if spec["italic"]:
                        run.italic = True
                    if spec["code"]:
                        run.font.name = "Consolas"
                    if color:
                        run.font.color.rgb = RGBColor.from_string(color)
                    if size:
                        run.font.size = Pt(size)
                    if PLACEHOLDER_RE.fullmatch(piece):
                        run.font.highlight_color = WD_COLOR_INDEX.YELLOW
                        run.font.color.rgb = RGBColor(0x26, 0x26, 0x26)

    def _link(self, paragraph, text: str, url: str):
        relation = self.doc.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
        link = OxmlElement("w:hyperlink")
        link.set(qn("r:id"), relation)
        run = paragraph.add_run(text)
        run.font.underline = True
        run.font.color.rgb = RGBColor.from_string(self.c["accent"])
        paragraph._p.remove(run._r)
        link.append(run._r)
        paragraph._p.append(link)
        return run

    def paragraph(self, text="", style="Body Text", container=None, **options):
        paragraph = (container or self.doc).add_paragraph(style=style)
        self.runs(paragraph, text, **options)
        if md.plain(text).rstrip().endswith(":"):
            paragraph.paragraph_format.keep_with_next = True
        return paragraph

    def heading(self, text: str, level: int = 1, style: str = ""):
        """Add a heading, register it for the table of contents and bookmark it."""
        level = max(1, min(level + (0 if style else self._heading_shift), 4))
        prefix = ""
        plain_heading = text.endswith("{-}")  # Pandoc's mark for "do not number"
        if plain_heading:
            text = text[:-3].rstrip()
        if not style and not plain_heading and self.numbering != "none":
            text = MANUAL_NUMBER.sub("", text) or text
            self._counters[level - 1] += 1
            self._counters[level:] = [0] * (4 - level)
            if level == 1:
                prefix = self._chapter_text.replace("%1", str(self._counters[0])) + " "
            else:
                prefix = ".".join(str(n) for n in self._counters[:level]) + " "
        paragraph = self.doc.add_paragraph(style=style or f"Heading {level}")
        if self.numbering == "chapter" and level == 1 and not style:
            text = text.upper()
        self.runs(paragraph, text)
        if plain_heading and self.numbering != "none":
            paragraph._p.get_or_add_pPr().get_or_add_numPr().get_or_add_numId().val = 0
        self._bookmark += 1
        name = f"_Toc{9000000 + self._bookmark}"
        paragraph._p.insert(1, element("w:bookmarkStart", id=self._bookmark, name=name))
        paragraph._p.append(element("w:bookmarkEnd", id=self._bookmark))
        self.headings.append({"level": level, "text": prefix + md.plain(text), "anchor": name})
        return paragraph

    def list_block(self, items: list[dict]) -> None:
        ordered = None
        for item in items:
            if item["ordered"] and ordered is None:
                ordered = self._num(902, restart=True)
            paragraph = self.doc.add_paragraph(style="List Number" if item["ordered"] else "List Bullet")
            properties = paragraph._p.get_or_add_pPr().get_or_add_numPr()
            properties.get_or_add_ilvl().val = item["level"]
            properties.get_or_add_numId().val = ordered if item["ordered"] else self._bullets
            self.runs(paragraph, item["text"])
            paragraph.paragraph_format.keep_with_next = len(items) <= 4 and item is not items[-1]
        paragraph.paragraph_format.space_after = Pt(self.theme["space_after"] + 1)

    def callout(self, text: str) -> None:
        lines = text.split("\n")
        for index, line in enumerate(lines):
            paragraph = self.paragraph(line, "Callout")
            fmt = paragraph.paragraph_format
            fmt.left_indent = Cm(0.35)
            fmt.space_before = Pt(6 if index == 0 else 0)
            fmt.keep_together = True
            fmt.keep_with_next = index < len(lines) - 1
            if index == len(lines) - 1:
                fmt.space_after = Pt(12)
            self._border(paragraph, "left", self.c["accent"], 24, 8)
            shade = element("w:shd", val="clear", color="auto", fill=self.c["soft"])
            paragraph._p.pPr.find(qn("w:pBdr")).addnext(shade)

    def image(self, path: Path, caption: str = "") -> None:
        paragraph = self.doc.add_paragraph(style="Caption")
        shape = paragraph.add_run().add_picture(str(check_image(path)))
        _fit(shape, self.text_width, Cm(15))
        if caption:
            shape._inline.docPr.set("descr", caption)
            paragraph.paragraph_format.keep_with_next = True
            self.paragraph(caption, "Caption")

    # -------------------------------------------------------------- tables
    def _shade(self, cell, color: str) -> None:
        properties = cell._tc.get_or_add_tcPr()
        for old in properties.findall(qn("w:shd")):
            properties.remove(old)
        properties.insert_element_before(element("w:shd", val="clear", color="auto", fill=color),
                                         "w:noWrap", "w:tcMar", "w:textDirection", "w:tcFitText", "w:vAlign", "w:hideMark")

    def _cell_edges(self, cell, **edges) -> None:
        properties = cell._tc.get_or_add_tcPr()
        borders = properties.find(qn("w:tcBorders"))
        if borders is None:
            borders = element("w:tcBorders")
            properties.insert_element_before(borders, "w:shd", "w:noWrap", "w:tcMar", "w:textDirection",
                                             "w:tcFitText", "w:vAlign", "w:hideMark")
        for edge in ("top", "left", "bottom", "right"):
            if edge in edges:
                size, color = edges[edge]
                borders.append(element(f"w:{edge}", val="single" if size else "nil", sz=size, space=0, color=color))

    def _grid(self, rows: int, widths: list[int], borders=True, padding=90):
        """A fixed-layout table that always equals the text width."""
        total = sum(widths)
        widths = [int(width / TWIPS) * TWIPS for width in widths]  # whole twips, so cells meet exactly
        widths[-1] += int((total - sum(widths)) / TWIPS) * TWIPS
        table = self.doc.add_table(rows=rows, cols=len(widths))
        table.alignment = WD_TABLE_ALIGNMENT.LEFT
        table.autofit = False
        properties = table._tbl.tblPr
        for tag in ("w:tblW", "w:tblInd", "w:tblBorders", "w:tblCellMar"):
            for old in properties.findall(qn(tag)):
                properties.remove(old)
        followers = ("w:tblLayout", "w:tblCellMar", "w:tblLook", "w:tblCaption", "w:tblDescription")
        properties.insert_element_before(element("w:tblW", w=int(sum(widths) / TWIPS), type="dxa"),
                                         "w:jc", "w:tblCellSpacing", "w:tblInd", "w:tblBorders", "w:shd", *followers)
        properties.insert_element_before(element("w:tblInd", w=0, type="dxa"), "w:tblBorders", "w:shd", *followers)
        if borders:
            look, line = self.theme["table"], self.c["line"]
            node = element("w:tblBorders")
            outer = 8 if look == "rules" else 4
            node.append(element("w:top", val="single", sz=outer, space=0, color=line))
            node.append(element("w:bottom", val="single", sz=outer, space=0, color=line))
            node.append(element("w:insideH", val="single", sz=4, space=0, color="BFBFBF" if look == "rules" else line))
            properties.insert_element_before(node, "w:shd", *followers)
        margins = element("w:tblCellMar")
        for edge in ("left", "right"):
            margins.append(element(f"w:{edge}", w=padding, type="dxa"))
        properties.insert_element_before(margins, "w:tblLook", "w:tblCaption", "w:tblDescription")
        for column, width in zip(table.columns, widths):
            column.width = Emu(width)
        for row in table.rows:
            row._tr.get_or_add_trPr().append(element("w:cantSplit"))
            for cell, width in zip(row.cells, widths):
                cell.width = Emu(width)
        return table

    def _put(self, cell, text: str, align="left", **options):
        paragraph = cell.paragraphs[0]
        paragraph.style = self.doc.styles["Table Text"]
        paragraph.alignment = ALIGN[align]
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        self.runs(paragraph, text, **options)
        return paragraph

    def _header_row(self, table, titles, aligns, size=None) -> None:
        row = table.rows[0]
        row._tr.get_or_add_trPr().append(element("w:tblHeader"))
        filled = self.theme["table"] == "header-fill"
        for cell, title, align in zip(row.cells, titles, aligns):
            self._put(cell, title, align, bold=True, size=size, color="FFFFFF" if filled else self.c["primary"])
            self._shade(cell, self.c["primary"] if filled else self.c["soft"])
            if not filled:
                self._cell_edges(cell, bottom=(8, self.c["accent"]))

    def _finish_table(self, table, note="", keep_limit=12) -> None:
        rows = table.rows
        for index, row in enumerate(rows):
            # Short tables stay on one page; long ones keep the header with
            # the first row and the last two rows together.
            keep = index < len(rows) - 1 and (len(rows) <= keep_limit or index == 0 or index >= len(rows) - 3)
            for paragraph in row._tr.iter(qn("w:p")):
                if keep:
                    properties = paragraph.get_or_add_pPr()
                    if properties.find(qn("w:keepNext")) is None:
                        properties._insert_keepNext(element("w:keepNext"))
        if note:
            self.paragraph(note, "Table Note")
        else:
            spacer = self.doc.add_paragraph(style="Table Note")
            spacer.paragraph_format.space_before = Pt(0)
            spacer.paragraph_format.space_after = Pt(4)
            spacer.paragraph_format.line_spacing = Pt(6)

    def table(self, header: list[str], rows: list[list[str]], aligns: list[str] | None = None, note="") -> None:
        columns = len(header)
        if columns > 10:
            raise SkillError(f"A table with {columns} columns does not fit a page. Split it.")
        aligns = list(aligns or ["left"] * columns)
        for column in range(columns):  # figures read best right-aligned
            values = [md.plain(row[column]) for row in rows if row[column].strip()]
            if aligns[column] == "left" and values and all(
                    re.fullmatch(r"(?:Rp|IDR|US\$|RM|[€£¥$])?\s?-?[\d.,]+\s?%?", v) for v in values):
                aligns[column] = "right"
        size = 9 if columns >= 6 else None
        widths = _column_widths([header] + rows, self.text_width, size or 10)
        table = self._grid(len(rows) + 1, widths)
        self._header_row(table, header, aligns, size)
        for row, values in zip(list(table.rows)[1:], rows):
            for cell, value, align in zip(row.cells, values, aligns):
                self._put(cell, value, align, size=size)
        self._finish_table(table, note)

    def facts(self, pairs: list[tuple[str, str]]) -> None:
        """A two-column table for company or client details."""
        pairs = [(label, value) for label, value in pairs if value]
        if not pairs:
            return
        first = int(self.text_width * 0.27)
        table = self._grid(len(pairs), [first, self.text_width - first])
        for row, (label, value) in zip(table.rows, pairs):
            self._put(row.cells[0], label, bold=True, color=self.c["primary"])
            self._put(row.cells[1], value)
            self._shade(row.cells[0], self.c["soft"])
        self._finish_table(table)

    def budget_table(self, budget: Budget) -> None:
        t, lang = self.t, self.language
        money = lambda value: budget.fmt(value, lang)
        total_rows = [(t["subtotal"], money(budget.subtotal))]
        if budget.discount:
            total_rows.append((t["discount"], money(-budget.discount)))
        total_rows += [(f"{f['name']} ({format_number(f['percent'], lang)}%)", money(f["amount"])) for f in budget.fees]
        if budget.taxes and (budget.discount or budget.fees):
            total_rows.append((t["net"], money(budget.net)))
        for tax in budget.taxes:
            base = f" x {tax['base']}" if tax["base"] not in ("", "1") else ""
            total_rows.append((f"{tax['name']} ({format_number(tax['percent'], lang)}%{base})", money(tax["amount"])))
        if budget.adjustment:
            total_rows.append((t["adjustment"], money(budget.adjustment)))
        grouped = len(budget.categories) > 1
        count = 1 + len(budget.items) + (len(budget.categories) if grouped else 0) + len(total_rows) + 1
        titles = [t["no"], t["item"], t["qty"], t["unit"], t["unit_price"], t["amount"]]
        aligns = ["center", "left", "right", "left", "right", "right"]
        sample = [titles] + [[str(n), i["name"], format_number(i["qty"], lang), i["unit"], money(i["unit_price"]),
                              money(i["amount"])] for n, i in enumerate(budget.items, 1)] + [["", "", "", "", "", money(budget.total)]]
        widths = _column_widths(sample, self.text_width, 9.5)
        table = self._grid(count, widths)
        self._header_row(table, titles, aligns, 9.5)
        rows = iter(list(table.rows)[1:])
        number = 0
        for letter, category in enumerate(budget.categories):
            if grouped:
                cells = next(rows).cells
                label = t[category["name"]] if category["name"] in CATEGORIES else category["name"]
                self._put(cells[0], chr(65 + letter % 26), "center", bold=True, size=9.5)
                merged = cells[1].merge(cells[4])
                self._put(merged, label, bold=True, size=9.5)
                self._put(cells[5], money(category["amount"]), "right", bold=True, size=9.5)
                for cell in (cells[0], merged, cells[5]):
                    self._shade(cell, self.c["soft"])
                for paragraph in (cells[0].paragraphs[0], merged.paragraphs[0], cells[5].paragraphs[0]):
                    paragraph.paragraph_format.keep_with_next = True
            for item in category["items"]:
                number += 1
                values = [str(number), item["name"], format_number(item["qty"], lang), item["unit"],
                          money(item["unit_price"]), money(item["amount"])]
                for cell, value, align in zip(next(rows).cells, values, aligns):
                    self._put(cell, value, align, size=9.5)
        for label, value in total_rows + [(t["total"], money(budget.total))]:
            cells = next(rows).cells
            final = label == t["total"]
            merged = cells[0].merge(cells[4])
            style = {"bold": final, "size": 10.5 if final else 9.5, "color": self.c["primary"] if final else ""}
            self._put(merged, label, "right", **style)
            self._put(cells[5], value, "right", **style)
            if final:
                for cell in (merged, cells[5]):
                    self._shade(cell, self.c["soft"])
                    self._cell_edges(cell, top=(8, self.c["accent"]))
        self._finish_table(table, self.budget_note(budget))

    def budget_note(self, budget: Budget) -> str:
        parts = []
        words = self.t.get("total_words") or budget.in_words(self.language)
        if words:
            parts.append(f"{self.t['in_words']}: {words}.")
        parts.append(self.t[f"status_{budget.price_status}"])
        if budget.price_status == "verified":
            sources = dict.fromkeys(item["source"] for item in budget.items)
            parts.append(f"{self.t['source']}: {'; '.join(sources)}.")
        if budget.tax_status == "unknown":
            word = "ISI" if self.language[:2] in ("id", "ms") else "FILL IN"
            parts.append(f"[{word}: {self.t['ph_tax']}]")
        else:
            parts.append(self.t[f"tax_{budget.tax_status}"])
        return " ".join(parts)

    def payment_table(self, budget: Budget) -> None:
        if not budget.terms:
            raise SkillError("{{payment_terms}} is used, but the budget has no payment_terms.")
        t = self.t
        rows = [[term["name"], format_number(term["percent"], self.language) + "%",
                 budget.fmt(term["amount"], self.language), term["due"]] for term in budget.terms]
        rows.append([f"**{t['total']}**", "**100%**", f"**{budget.fmt(budget.total, self.language)}**", ""])
        self.table([t["stage"], t["percent"], t["amount"], t["due"]], rows, ["left", "right", "right", "left"])

    def packages_table(self, packages: list[dict]) -> None:
        """Compare packages: {"name", "price" (formatted), "features": [...], "recommended"}."""
        if not 1 <= len(packages) <= 4:
            raise SkillError("Give between one and four packages.")
        features = list(dict.fromkeys(name for package in packages for name in package["features"]))
        first = int(self.text_width * (0.4 if len(packages) < 4 else 0.32))
        other = (self.text_width - first) // len(packages)
        table = self._grid(len(features) + 2, [first] + [other] * len(packages))
        aligns = ["left"] + ["center"] * len(packages)
        self._header_row(table, [self.t["feature"]] + [p["name"] for p in packages], aligns)
        for row, feature in zip(list(table.rows)[1:], features):
            self._put(row.cells[0], feature)
            for cell, package in zip(row.cells[1:], packages):
                value = package["features"].get(feature)
                text = self.t["yes"] if value is True else self.t["no_mark"] if value in (None, False, "") else str(value)
                self._put(cell, text, "center", color=self.c["muted"] if text == self.t["no_mark"] else "")
                if package.get("recommended"):
                    self._shade(cell, self.c["soft"])
        last = table.rows[-1].cells
        self._put(last[0], self.t["price"], bold=True, color=self.c["primary"])
        for cell, package in zip(last[1:], packages):
            self._put(cell, package["price"], "center", bold=True, color=self.c["primary"])
        for cell in last:
            self._cell_edges(cell, top=(8, self.c["accent"]))
            self._shade(cell, self.c["soft"])
        self._finish_table(table)

    def timeline_table(self, timeline: dict) -> None:
        """A Gantt chart built from table cells, so it stays editable."""
        count, items = timeline.get("count"), timeline.get("items") or []
        if not isinstance(count, int) or not 1 <= count <= 16 or not items:
            raise SkillError("The timeline needs 'count' (1 to 16 periods) and 'items'. Use a larger unit for long projects.")
        first = int(self.text_width * (0.42 if count <= 8 else 0.34))
        other = (self.text_width - first) // count
        table = self._grid(len(items) + 1, [first] + [other] * count, padding=60)
        unit = str(timeline.get("unit", ""))
        short = [f"{unit} {n}" if count <= 6 else str(n) for n in range(1, count + 1)]
        title = self.t["activity"] + (f" ({unit})" if unit and count > 6 else "")
        self._header_row(table, [title] + short, ["left"] + ["center"] * count, 9)
        for row, item in zip(list(table.rows)[1:], items):
            start, end = item.get("start"), item.get("end")
            if not (isinstance(start, int) and isinstance(end, int) and 1 <= start <= end <= count):
                raise SkillError(f"Timeline item '{item.get('name')}' must satisfy 1 <= start <= end <= {count}.")
            self._put(row.cells[0], str(item.get("name", "")), size=9.5)
            for period, cell in enumerate(row.cells[1:], 1):
                cell.paragraphs[0].style = self.doc.styles["Table Text"]
                if start <= period <= end:
                    self._shade(cell, self.c["accent"])
        self._finish_table(table)

    # ------------------------------------------------------------- content
    def content(self, markdown: str, directives: dict | None = None, shift: int = 0) -> None:
        directives = directives or {}
        self._heading_shift = shift
        blocks = md.parse(markdown)
        for index, block in enumerate(blocks):
            kind = block["type"]
            if kind == "heading":
                self.heading(block["text"], block["level"])
            elif kind == "paragraph":
                paragraph = self.paragraph(block["text"])
                following = blocks[index + 1] if index + 1 < len(blocks) else {}
                if following.get("type") == "table" or following.get("name") in directives:
                    paragraph.paragraph_format.keep_with_next = True  # an introduction stays with its table
            elif kind == "list":
                self.list_block(block["items"])
            elif kind == "table":
                self.table(block["header"], block["rows"], block["aligns"])
            elif kind == "callout":
                self.callout(block["text"])
            elif kind == "image":
                if self.image_root is None:
                    raise SkillError("Images need a job folder.")
                from common import resolve_inside
                self.image(resolve_inside(self.image_root, block["path"]), block["caption"])
            elif block["name"] == "pagebreak":
                self._page_break = True
                continue
            elif block["name"] in ("landscape", "portrait"):
                header, footer, number = self._last_running
                self.section(header, footer, landscape=block["name"] == "landscape", show_number=number)
            elif block["name"] in directives:
                directives[block["name"]]()
            else:
                raise SkillError(f"Unknown directive {{{{{block['name']}}}}}. Available: "
                                 f"{', '.join(sorted([*directives, 'pagebreak', 'landscape', 'portrait']))}")
            if getattr(self, "_page_break", False) and kind in ("heading", "paragraph"):
                self.doc.paragraphs[-1].paragraph_format.page_break_before = True
            self._page_break = False
        self._heading_shift = 0

    # --------------------------------------------------------------- cover
    def cover(self, kind: str, title: str, subtitle="", prepared_for=(), prepared_by=(), date="", logo=None,
              tagline="") -> None:
        self.section(show_number=False)
        {"band": self._cover_band, "centered": self._cover_centered, "editorial": self._cover_editorial}[
            self.theme["cover"]](kind, title, subtitle, [x for x in prepared_for if x],
                                 [x for x in prepared_by if x], date, logo, tagline)

    def _cover_logo(self, cell_or_doc, logo, fallback: str, align="left", height=2.2, width=6.0) -> int:
        paragraph = cell_or_doc.paragraphs[0] if hasattr(cell_or_doc, "vertical_alignment") else self.doc.add_paragraph()
        paragraph.style = self.doc.styles["Cover Text"]
        paragraph.alignment = ALIGN[align]
        if logo:
            shape = paragraph.add_run().add_picture(str(check_image(logo)))
            shape._inline.docPr.set("descr", f"Logo {fallback}".strip())
            _fit(shape, Cm(width), Cm(height), enlarge=True)
            return shape.width
        elif fallback:
            self.runs(paragraph, fallback, bold=True, size=15, color=self.c["primary"])
        return 0

    def _title_size(self, title: str, largest: int) -> int:
        return largest if len(title) <= 45 else largest - 5 if len(title) <= 90 else largest - 10

    def _parties(self, cells, prepared_for, prepared_by) -> None:
        for cell, label, lines in zip(cells, (self.t["prepared_for"], self.t["prepared_by"]), (prepared_for, prepared_by)):
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
            paragraph = cell.paragraphs[0]
            paragraph.style = self.doc.styles["Cover Label"]
            paragraph.paragraph_format.space_after = Pt(5)
            self.runs(paragraph, label)
            for index, line in enumerate(lines):
                self.paragraph(line, "Cover Text", cell, bold=index == 0)

    def _tiny(self) -> None:
        paragraph = self.doc.add_paragraph()
        paragraph.paragraph_format.line_spacing = Pt(1)

    def _cover_band(self, kind, title, subtitle, prepared_for, prepared_by, date, logo, tagline) -> None:
        width = self.text_width
        half = width // 2
        table = self._grid(5, [half, width - half], borders=False, padding=0)
        for row, height in zip(table.rows, (3.4, 11.2, 0.22, 1.2, 5.2)):
            row.height = Cm(height)
            row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
        table.rows[2].height_rule = table.rows[3].height_rule = WD_ROW_HEIGHT_RULE.EXACTLY
        merged = [row.cells[0].merge(row.cells[1]) for row in list(table.rows)[:4]]
        merged[0].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
        self._cover_logo(merged[0], logo, prepared_by[0] if prepared_by else "")
        band = merged[1]
        self._shade(band, self.c["primary"])
        self._shade(merged[2], self.c["accent"])
        band.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.BOTTOM
        paragraph = band.paragraphs[0]
        paragraph.style = self.doc.styles["Cover Label"]
        self.runs(paragraph, kind, color="FFFFFF", size=12)
        heading = self.paragraph(title, "Title", band, color="FFFFFF", size=self._title_size(title, 34))
        lines = [paragraph, heading]
        if subtitle:
            lines.append(self.paragraph(subtitle, "Subtitle", band, color="FFFFFF"))
        for line in lines:
            line.paragraph_format.left_indent = line.paragraph_format.right_indent = Cm(1)
        lines[-1].paragraph_format.space_after = Pt(30)
        self._parties(table.rows[4].cells, prepared_for, prepared_by)
        for cell in table.rows[4].cells:
            cell.paragraphs[-1].paragraph_format.right_indent = Cm(0.4)
        self.paragraph(date, "Cover Text", color=self.c["muted"])

    def _cover_editorial(self, kind, title, subtitle, prepared_for, prepared_by, date, logo, tagline) -> None:
        width = self.text_width
        half = width // 2
        table = self._grid(4, [half, width - half], borders=False, padding=0)
        for row, height in zip(table.rows, (6.2, 10.4, 0.9, 5)):
            row.height = Cm(height)
            row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
        top = table.rows[0].cells[0].merge(table.rows[0].cells[1])
        self._cover_logo(top, logo, prepared_by[0] if prepared_by else "")
        if tagline:
            self.paragraph(tagline, "Cover Text", top, color=self.c["muted"])
        middle = table.rows[1].cells[0].merge(table.rows[1].cells[1])
        middle.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
        self._cell_edges(middle, left=(36, self.c["accent"]))
        paragraph = middle.paragraphs[0]
        paragraph.style = self.doc.styles["Cover Label"]
        self.runs(paragraph, kind, size=12)
        paragraph.paragraph_format.space_after = Pt(10)
        lines = [paragraph, self.paragraph(title, "Title", middle, size=self._title_size(title, 38))]
        if subtitle:
            lines.append(self.paragraph(subtitle, "Subtitle", middle))
        lines.append(self.paragraph(date, "Cover Text", middle, color=self.c["muted"]))
        for line in lines:
            line.paragraph_format.left_indent = Cm(0.9)
        self._parties(table.rows[3].cells, prepared_for, prepared_by)
        self._tiny()

    def _cover_centered(self, kind, title, subtitle, prepared_for, prepared_by, date, logo, tagline) -> None:
        paragraph = self.paragraph(kind.upper(), "Subtitle", color=self.c["primary"], bold=True)
        paragraph.paragraph_format.space_before = Pt(20)
        paragraph.paragraph_format.space_after = Pt(28)
        self.paragraph(title.upper(), "Title", size=self._title_size(title, 20))
        if subtitle:
            self.paragraph(subtitle, "Subtitle")
        if logo:
            self._cover_logo(self.doc, logo, "", "center", 4.5)
            self.doc.paragraphs[-1].paragraph_format.space_before = Pt(50)
        for label, lines in ((self.t["prepared_by"], prepared_by), (self.t["prepared_for"], prepared_for)):
            if not lines:
                continue
            first = self.paragraph(label, "Cover Text")
            first.paragraph_format.space_before = Pt(64)
            for index, line in enumerate(lines):
                self.paragraph(line, "Cover Text", bold=index == 0)
        self.paragraph(date, "Cover Text", bold=True).paragraph_format.space_before = Pt(64)

    # ----------------------------------------------------------------- TOC
    def reserve_toc(self) -> None:
        """Mark where the contents go; fill_toc() writes them once all
        headings are known."""
        self.paragraph(self.t["toc"], "TOC Title")
        self._toc_anchor = self.doc.add_paragraph(style="TOC 1")

    def fill_toc(self) -> None:
        anchor = getattr(self, "_toc_anchor", None)
        if anchor is None:
            return
        entries = [h for h in self.headings if h["level"] <= self.toc_depth]
        self.toc_entries = entries
        previous = anchor
        for index, entry in enumerate(entries):
            if index:
                paragraph = self.doc.add_paragraph(style=f"TOC {entry['level']}")
                previous._p.addnext(paragraph._p)
            else:
                paragraph = anchor
                paragraph.style = self.doc.styles[f"TOC {entry['level']}"]
                for kind in ("begin", "instr", "separate"):
                    run = paragraph.add_run()
                    if kind == "instr":
                        node = element("w:instrText")
                        node.set(qn("xml:space"), "preserve")
                        node.text = f' TOC \\o "1-{self.toc_depth}" \\h \\z \\u '
                        run._r.append(node)
                    else:
                        run._r.append(element("w:fldChar", fldCharType=kind))
            link = element("w:hyperlink", anchor=entry["anchor"], history=1)
            for text in (entry["text"], "\t", ""):
                run = paragraph.add_run(text)
                paragraph._p.remove(run._r)
                link.append(run._r)
            self.toc_numbers.append(run)
            paragraph._p.append(link)
            previous = paragraph
        previous.add_run()._r.append(element("w:fldChar", fldCharType="end"))
        # Previous may hold the section break if the TOC ends its section.
        holder = anchor._p.pPr.find(qn("w:sectPr")) if anchor._p.pPr is not None else None
        if holder is not None and previous is not anchor:
            previous._p.get_or_add_pPr().append(holder)

    def number_toc(self, pages: list[str] | None) -> None:
        """Write page numbers, or ask Word to compute them when it opens."""
        if pages and len(pages) == len(self.toc_numbers):
            for run, page in zip(self.toc_numbers, pages):
                run.text = page
        elif self.toc_numbers:
            settings = self.doc.settings.element
            if settings.find(qn("w:updateFields")) is None:
                node = element("w:updateFields", val="true")
                anchor = next((settings.find(qn(tag)) for tag in ("w:hdrShapeDefaults", "w:footnotePr", "w:compat", "w:rsids")
                               if settings.find(qn(tag)) is not None), None)
                anchor.addprevious(node) if anchor is not None else settings.append(node)

    # -------------------------------------------------------------- letter
    def letterhead(self, provider: dict, logo=None) -> None:
        company = provider.get("company", "")
        contact = "  |  ".join(x for x in (provider.get("phone"), provider.get("email"), provider.get("website")) if x)
        left = Cm(5.2) if logo else 0  # narrowed to the logo below
        widths = [left, self.text_width - left] if logo else [self.text_width]
        table = self._grid(1, widths, borders=False, padding=0)
        cells = table.rows[0].cells
        if logo:
            used = self._cover_logo(cells[0], logo, company, height=1.7, width=4.7) + Cm(0.5)
            for index, value in enumerate((used, self.text_width - used)):
                table.columns[index].width = cells[index].width = Emu(value)
            cells[0].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        cell = cells[-1]
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        paragraph = cell.paragraphs[0]
        paragraph.style = self.doc.styles["Letter Block"]
        self.runs(paragraph, company or f"[{'ISI' if self.language[:2] in ('id', 'ms') else 'FILL IN'}: {self.t['ph_company']}]",
                  bold=True, size=15, color=self.c["primary"])
        for line in (provider.get("tagline"), provider.get("address"), contact):
            if line:
                self.paragraph(line, "Letter Block", cell, size=9, color=self.c["muted"])
        for cell in cells:
            self._cell_edges(cell, bottom=(12, self.c["primary"]))
            cell.paragraphs[-1].paragraph_format.space_after = Pt(6)
        spacer = self.doc.add_paragraph(style="Letter Block")
        spacer.paragraph_format.line_spacing = Pt(10)

    def letter(self, data: dict, body: str, directives: dict | None = None) -> None:
        """data: number, attachment, subject, place, date, to (lines),
        salutation, closing, company, signer, signer_position, cc."""
        t = self.t
        local = self.language[:2] == "id"
        dated = ", ".join(x for x in (data.get("place"), data["date"]) if x)
        reference = [(t["number"], data["number"]), (t["attachment"], data.get("attachment")), (t["subject"], data["subject"])]

        def tabbed(label, value, right=""):
            paragraph = self.doc.add_paragraph(style="Letter Block")
            fmt = paragraph.paragraph_format
            stop = Cm(2.4)
            fmt.left_indent, fmt.first_line_indent = stop + Cm(0.3), -(stop + Cm(0.3))
            fmt.tab_stops.add_tab_stop(stop)
            fmt.tab_stops.add_tab_stop(stop + Cm(0.3))
            if right:
                fmt.tab_stops.add_tab_stop(self.text_width, WD_TAB_ALIGNMENT.RIGHT)
            self.runs(paragraph, f"{label}\t:\t")
            self.runs(paragraph, value, bold=label == t["subject"])
            if right:
                self.runs(paragraph, "\t" + right)
            return paragraph

        if local:
            rows = [(label, value) for label, value in reference if value]
            for index, (label, value) in enumerate(rows):
                paragraph = tabbed(label, value, dated if index == 0 else "")
        else:
            self.paragraph(dated, "Letter Block").paragraph_format.space_after = Pt(4)
            paragraph = tabbed(t["number"], data["number"])
            if data.get("attachment"):
                paragraph = tabbed(t["attachment"], data["attachment"])
        paragraph.paragraph_format.space_after = Pt(16)

        lines = [x for x in data["to"] if x]
        if t["to"]:
            if local:
                lines[0] = f"{t['to']} {lines[0]}"
            else:
                lines.insert(0, t["to"])
        if t["at_place"] and not data.get("has_address"):
            lines.append(t["at_place"])
        for line in lines:
            paragraph = self.paragraph(line, "Letter Block")
        paragraph.paragraph_format.space_after = Pt(16)
        self.paragraph(data.get("salutation") or t["salutation"], "Letter Text")
        if not local:
            self.paragraph(data["subject"], "Letter Text", bold=True)

        for block in md.parse(body):
            if block["type"] == "paragraph":
                self.paragraph(block["text"], "Letter Text")
            elif block["type"] == "list":
                self.list_block(block["items"])
            elif block["type"] == "table":
                self.table(block["header"], block["rows"], block["aligns"])
            elif block["type"] == "directive" and block["name"] in (directives or {}):
                directives[block["name"]]()
            else:
                raise SkillError(f"Letters take paragraphs, lists, tables and data directives, not a {block['type']}.")
        # Keep the signature block attached to the last sentence of the letter.
        last = self.doc.paragraphs[-1]
        if last.style.name == "Letter Text":
            last.paragraph_format.keep_with_next = True

        signature = [(data.get("closing") or t["closing"], False), (data.get("company", ""), True)]
        for index, (line, bold) in enumerate(x for x in signature if x[0]):
            paragraph = self.paragraph(line, "Letter Block", bold=bold)
            paragraph.paragraph_format.keep_with_next = True
            if index == 0:
                paragraph.paragraph_format.space_before = Pt(10)
        paragraph.paragraph_format.space_after = Pt(58)  # room for a signature and stamp
        paragraph = self.paragraph(data["signer"], "Letter Block", bold=True)
        paragraph.paragraph_format.keep_with_next = True
        self.paragraph(data["signer_position"], "Letter Block").paragraph_format.keep_with_next = bool(data.get("cc"))
        if data.get("cc"):
            self.paragraph(t["cc"], "Letter Block").paragraph_format.space_before = Pt(18)
            for index, name in enumerate(data["cc"], 1):
                self.paragraph(f"{index}. {name}", "Letter Block")

    # ---------------------------------------------------------------- save
    def save(self, path: Path, title="", author="", subject="") -> Path:
        properties = self.doc.core_properties
        properties.title, properties.author, properties.subject = title, author, subject
        properties.last_modified_by = author
        properties.created = properties.modified = _dt.datetime.now(_dt.timezone.utc).replace(tzinfo=None)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.doc.save(path)
        except PermissionError as exc:
            raise SkillError(f"Cannot write {path.name}. Close it in Word and try again.") from exc
        return path


# ----------------------------------------------------------------- functions
def _contrast(channels) -> float:
    """WCAG contrast of a colour against white."""
    linear = [(x / 255 / 12.92) if x / 255 <= 0.03928 else ((x / 255 + 0.055) / 1.055) ** 2.4 for x in channels]
    return 1.05 / (0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2] + 0.05)


def _fit(shape, max_width, max_height, enlarge=False) -> None:
    scale = min(max_width / shape.width, max_height / shape.height)
    if scale < 1 or enlarge:
        shape.width, shape.height = int(shape.width * scale), int(shape.height * scale)


def _column_widths(rows: list[list[str]], total: int, size: float) -> list[int]:
    """Share the width by content, never narrower than the longest word."""
    char = Pt(size) * 0.56
    pad = Cm(0.42)
    columns = list(zip(*[[md.plain(cell) for cell in row] for row in rows]))
    minimum = [max(max((len(w) for w in re.split(r"[\s/]+", cell)), default=1) for cell in column) * char + pad
               for column in columns]
    ideal = [max(len(cell) for cell in column) * char + pad for column in columns]
    if sum(ideal) <= total:
        # Spare room goes to the widest text column.
        extra = total - sum(ideal)
        weights = [i if len(columns) < 3 or i == max(ideal) else i * 0.35 for i in ideal]
        widths = [i + extra * w / sum(weights) for i, w in zip(ideal, weights)]
    elif sum(minimum) >= total:
        widths = [m * total / sum(minimum) for m in minimum]
    else:
        spare = total - sum(minimum)
        need = [min(i - m, total * 0.6) ** 0.8 if i > m else 0 for i, m in zip(ideal, minimum)]
        widths = [m + spare * n / sum(need) for m, n in zip(minimum, need)]
    widths = [int(w) for w in widths]
    widths[-1] += total - sum(widths)
    return widths
