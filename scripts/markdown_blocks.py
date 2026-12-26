"""A small Markdown reader for the subset the document engine supports.

Claude writes ordinary Markdown, which costs far fewer tokens than nested
JSON. Supported: # to #### headings, paragraphs, **bold**, *italic*, `code`,
[text](url), bulleted and numbered lists (nested by indentation), pipe
tables, > callouts, ![caption](image.png), and {{directives}} on their own
line. A line ending in two spaces or a backslash forces a line break.
"""
from __future__ import annotations

import re

HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")
LIST = re.compile(r"^(\s*)([-*+•]|\d{1,3}[.)])\s+(.*)$")
DIRECTIVE = re.compile(r"^\{\{\s*([a-z_]+)\s*\}\}$")
IMAGE = re.compile(r"^!\[([^\]]*)\]\(([^)\s]+)\)$")
TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
INLINE = re.compile(
    r"(?P<esc>\\[\\`*_\[\]{}#|>])"
    r"|(?P<code>`[^`\n]+`)"
    r"|(?P<bi>\*\*\*(?=\S)(?:.+?)(?<=\S)\*\*\*)"
    r"|(?P<bold>\*\*(?=\S)(?:.+?)(?<=\S)\*\*(?!\*))"
    r"|(?P<ital>(?<![\w*])\*(?=[^\s*])(?:[^*\n]+?)(?<=\S)\*(?![\w*])|(?<!\w)_(?=[^\s_])(?:[^_\n]+?)(?<=\S)_(?!\w))"
    r"|(?P<link>\[[^\]\n]+\]\((?:https?://|mailto:)[^)\s]+\))")


def split_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", line)]


def parse(text: str) -> list[dict]:
    """Return a flat list of blocks, each a dict with a "type"."""
    lines = str(text).replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ").split("\n")
    blocks: list[dict] = []
    paragraph: list[str] = []

    def flush():
        if paragraph:
            joined = ""
            for part in paragraph:
                hard = part.endswith("  ") or part.endswith("\\")
                joined += part.rstrip(" \\") + ("\n" if hard else " ")
            blocks.append({"type": "paragraph", "text": joined.strip()})
            paragraph.clear()

    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            flush()
            index += 1
            continue
        heading, directive = HEADING.match(stripped), DIRECTIVE.match(stripped)
        image, item = IMAGE.match(stripped), LIST.match(line)
        if heading:
            flush()
            blocks.append({"type": "heading", "level": min(len(heading[1]), 4),
                           "text": heading[2].strip().replace("**", "")})
        elif directive:
            flush()
            blocks.append({"type": "directive", "name": directive[1]})
        elif image:
            flush()
            blocks.append({"type": "image", "caption": image[1], "path": image[2]})
        elif re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", stripped):
            flush()  # horizontal rules carry no meaning in a designed document
        elif stripped.startswith(">"):
            flush()
            quote = []
            while index < len(lines) and lines[index].strip().startswith(">"):
                quote.append(lines[index].strip()[1:].strip())
                index += 1
            blocks.append({"type": "callout", "text": "\n".join(q for q in quote if q)})
            continue
        elif "|" in stripped and index + 1 < len(lines) and "|" in lines[index + 1] and TABLE_RULE.match(lines[index + 1]):
            flush()
            header = split_row(stripped)
            aligns = ["center" if c.startswith(":") and c.endswith(":") else "right" if c.endswith(":") else "left"
                      for c in split_row(lines[index + 1])]
            index += 2
            rows = []
            while index < len(lines) and "|" in lines[index] and lines[index].strip():
                row = split_row(lines[index])[:len(header)]
                rows.append(row + [""] * (len(header) - len(row)))
                index += 1
            aligns = (aligns + ["left"] * len(header))[:len(header)]
            blocks.append({"type": "table", "header": header, "rows": rows, "aligns": aligns})
            continue
        elif item and (not paragraph or not item[2][0].isdigit() or item[2][:-1] == "1"):
            flush()
            index = _parse_list(lines, index, blocks)
            continue
        else:
            paragraph.append(line.lstrip())
        index += 1
    flush()
    return blocks


def _parse_list(lines: list[str], index: int, blocks: list[dict]) -> int:
    items: list[dict] = []
    indents: list[int] = []
    while index < len(lines):
        line = lines[index]
        if not line.strip():
            # A blank line continues the list only when another item follows.
            following = next((x for x in lines[index + 1:] if x.strip()), "")
            match = LIST.match(following)
            if not match or (len(match[1]) <= indents[0] and match[2][0].isdigit() != items[0]["ordered"]):
                break
            index += 1
            continue
        match = LIST.match(line)
        if match:
            indent = len(match[1])
            ordered = match[2][0].isdigit()
            while len(indents) > 1 and indent < indents[-1]:
                indents.pop()
            if not indents:
                indents.append(indent)
            elif indent > indents[-1] + 1:
                indents.append(indent)
            elif len(indents) == 1 and ordered != items[0]["ordered"]:
                break
            items.append({"text": match[3].strip(), "level": min(len(indents) - 1, 2), "ordered": ordered})
        elif line.startswith(" ") and items:
            items[-1]["text"] += " " + line.strip()
        else:
            break
        index += 1
    blocks.append({"type": "list", "items": items})
    return index


def inline(text: str) -> list[dict]:
    """Split text into runs: {"text", "bold", "italic", "code", "url"}."""
    runs: list[dict] = []

    def add(value, **style):
        if value:
            runs.append({"text": value, "bold": False, "italic": False, "code": False, "url": "", **style})

    position = 0
    for match in INLINE.finditer(text):
        add(text[position:match.start()])
        kind, value = match.lastgroup, match.group()
        if kind == "esc":
            add(value[1:])
        elif kind == "code":
            add(value[1:-1], code=True)
        elif kind == "bi":
            add(value[3:-3], bold=True, italic=True)
        elif kind == "bold":
            for run in inline(value[2:-2]):
                add(run["text"], **{**{k: run[k] for k in ("italic", "code", "url")}, "bold": True})
        elif kind == "ital":
            for run in inline(value[1:-1]):
                add(run["text"], **{**{k: run[k] for k in ("bold", "code", "url")}, "italic": True})
        else:
            label, url = re.match(r"\[(.+?)\]\((.+)\)$", value).groups()
            add(label, url=url)
        position = match.end()
    add(text[position:])
    return runs


def plain(text: str) -> str:
    return "".join(run["text"] for run in inline(text))
