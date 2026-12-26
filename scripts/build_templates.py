#!/usr/bin/env python3
"""Build templates/<theme>/base.docx from templates/<theme>/theme.json.

The base files hold the Word styles. You may instead open a base.docx in Word,
change its styles and save it: the engine uses whatever the file contains.
Running this script again overwrites such manual changes.
"""
from __future__ import annotations

import argparse

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from common import TEMPLATES, SkillError, load_json, run_cli

THEMES = ("corporate", "academic", "executive")


def set_font(style, name: str, size=None, color=None, bold=None, italic=None) -> None:
    font = style.font
    font.name = name
    fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for key in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts.attrib.pop(qn(f"w:{key}"), None)
    for key in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn(f"w:{key}"), name)
    if size:
        font.size = Pt(size)
    if color:
        font.color.rgb = RGBColor.from_string(color)
    if bold is not None:
        font.bold = bold
    if italic is not None:
        font.italic = italic


def get_style(doc, name: str, base: str = "Normal"):
    try:
        return doc.styles[name]
    except KeyError:
        style = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = doc.styles[base]
        return style


def spacing(style, before=0, after=0, line=None, keep_next=None, align=None, indent=None) -> None:
    fmt = style.paragraph_format
    fmt.space_before, fmt.space_after = Pt(before), Pt(after)
    if line:
        fmt.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        fmt.line_spacing = line
    if keep_next is not None:
        fmt.keep_with_next = keep_next
    if align is not None:
        fmt.alignment = align
    if indent is not None:
        fmt.first_line_indent = Cm(indent)


def outline_level(style, level: int) -> None:
    properties = style.element.get_or_add_pPr()
    for old in properties.findall(qn("w:outlineLvl")):
        properties.remove(old)
    node = OxmlElement("w:outlineLvl")
    node.set(qn("w:val"), str(level))
    properties.append(node)


def build(theme: str) -> None:
    folder = TEMPLATES / theme
    spec = load_json(folder / "theme.json")
    colors, fonts = spec["colors"], spec["fonts"]
    left, center = WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER
    justify = WD_ALIGN_PARAGRAPH.JUSTIFY if spec["align"] == "justify" else left
    academic = theme == "academic"
    doc = Document()

    normal = doc.styles["Normal"]
    set_font(normal, fonts["body"], spec["body_size"], colors["text"])
    spacing(normal, 0, 0, 1.0)
    normal.paragraph_format.widow_control = True

    body = get_style(doc, "Body Text")
    set_font(body, fonts["body"])
    spacing(body, 0, spec["space_after"], spec["line_spacing"], align=justify, indent=spec["first_indent_cm"])

    for level in range(1, 5):
        style = doc.styles[f"Heading {level}"]
        color = colors["primary"] if level < 3 else colors["accent"]
        set_font(style, fonts["heading"], spec["heading_sizes"][level - 1], color, True, False)
        spacing(style, [22, 14, 10, 8][level - 1], [8, 5, 4, 3][level - 1], 1.0, True,
                center if academic and level == 1 else left)
        style.paragraph_format.keep_together = True
        style.paragraph_format.page_break_before = bool(spec["chapter_page_break"] and level == 1)

    for name in ("List Bullet", "List Number"):
        style = doc.styles[name]
        set_font(style, fonts["body"])
        spacing(style, 0, 3, spec["line_spacing"], align=justify)
        for node in style.element.get_or_add_pPr().findall(qn("w:numPr")):
            style.element.pPr.remove(node)  # numbering is applied per list

    simple = {
        # name: (font key, size, color, bold, italic, before, after, align)
        "Title": ("heading", 30, "primary", True, False, 0, 6, center if academic else left),
        "Subtitle": ("body", 14, "muted", False, False, 0, 6, center if academic else left),
        "Cover Label": ("body", 9.5, "accent", True, False, 0, 2, center if academic else left),
        "Cover Text": ("body", 11.5, "text", False, False, 0, 2, center if academic else left),
        "TOC Title": ("heading", spec["heading_sizes"][0], "primary", True, False, 0, 12, center if academic else left),
        "Part Tag": ("body", 8.5, "muted", False, False, 0, 4, WD_ALIGN_PARAGRAPH.RIGHT),
        "Callout": ("body", spec["body_size"], "text", False, False, 3, 3, left),
        "Table Text": ("body", 10, "text", False, False, 2.5, 2.5, left),
        "Table Note": ("body", 9, "muted", False, True, 4, 8, left),
        "Caption": ("body", 9.5, "muted", False, True, 4, 10, center),
        "Letter Text": ("body", spec["body_size"], "text", False, False, 0, 8, justify),
        "Letter Block": ("body", spec["body_size"], "text", False, False, 0, 0, left),
    }
    for name, (font, size, color, bold, italic, before, after, align) in simple.items():
        style = get_style(doc, name)
        set_font(style, fonts[font], size, colors[color], bold, italic)
        for tag in ("w:spacing", "w:kern"):  # the stock Title and Subtitle stretch their letters
            for node in style.element.rPr.findall(qn(tag)):
                style.element.rPr.remove(node)
        spacing(style, before, after, 1.15 if name in ("Letter Text", "Callout", "Cover Text") else 1.0, align=align)
        borders = style.element.get_or_add_pPr().find(qn("w:pBdr"))
        if borders is not None:
            style.element.pPr.remove(borders)
    outline_level(doc.styles["Part Tag"], 0)
    for level in range(1, 4):
        style = get_style(doc, f"TOC {level}")
        set_font(style, fonts["body"], spec["body_size"], colors["text"], level == 1, False)
        spacing(style, 6 if level == 1 else 1, 2, 1.0)
        style.paragraph_format.left_indent = Cm(0.6 * (level - 1))
    for name in ("Header", "Footer"):
        set_font(doc.styles[name], fonts["body"], 8.5, colors["muted"])

    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    margins = spec["margins_cm"]
    section.top_margin, section.bottom_margin = Cm(margins["top"]), Cm(margins["bottom"])
    section.left_margin, section.right_margin = Cm(margins["left"]), Cm(margins["right"])
    section.header_distance = section.footer_distance = Cm(1.2)
    # Without this mark Word opens the file in "Compatibility Mode" and lets
    # tables hang outside the left margin.
    settings = doc.settings.element
    zoom = settings.find(qn("w:zoom"))
    if zoom is not None:
        zoom.set(qn("w:percent"), "100")  # required by the file format, missing in the stock template
    compat = settings.find(qn("w:compat"))
    if compat is None:
        compat = OxmlElement("w:compat")
        rsids = settings.find(qn("w:rsids"))
        rsids.addprevious(compat) if rsids is not None else settings.append(compat)
    for old in compat.findall(qn("w:compatSetting")):
        if old.get(qn("w:name")) == "compatibilityMode":
            compat.remove(old)
    mark = OxmlElement("w:compatSetting")
    for key, value in (("name", "compatibilityMode"), ("uri", "http://schemas.microsoft.com/office/word"), ("val", "15")):
        mark.set(qn(f"w:{key}"), value)
    compat.append(mark)
    properties = doc.core_properties
    properties.author, properties.title, properties.comments = "", "", ""
    doc.save(folder / "base.docx")


def main() -> int:
    parser = argparse.ArgumentParser(description="Rebuild the base.docx of each theme.")
    parser.add_argument("theme", nargs="*", help=f"one or more of: {', '.join(THEMES)} (default: all)")
    args = parser.parse_args()
    for theme in args.theme or THEMES:
        if theme not in THEMES:
            raise SkillError(f"Unknown theme: {theme}")
        build(theme)
        print(f"Built templates/{theme}/base.docx")
    return 0


if __name__ == "__main__":
    run_cli(main)
