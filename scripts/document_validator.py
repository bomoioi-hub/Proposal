#!/usr/bin/env python3
"""Technical checks on finished DOCX files.

  python document_validator.py output/*.docx --job job.json
  python document_validator.py file.docx --preview pages/

"problems" must be fixed. "review" needs a judgement by Claude or the user.
Layout checks run only when LibreOffice is present, and the report says
whether they ran. A person or Claude still has to look at the pages before
anyone may call the result visually checked.
"""
from __future__ import annotations

import argparse
import re
import tempfile
from decimal import Decimal, InvalidOperation
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

import render
from common import PLACEHOLDER_RE, SkillError, emit, run_cli
from file_processor import check_docx
from writing_style_analyzer import detect_language

W = qn("w:p")[:-1]
MONEY = re.compile(r"(?:Rp|IDR|US\$|RM|S\$|A\$|[€£¥])\s?(\d[\d.,]*\d|\d)(?:\s*(ribu|juta|miliar|triliun|thousand|million|billion|trillion)\b)?", re.I)
SCALE = {"ribu": 3, "juta": 6, "miliar": 9, "triliun": 12, "thousand": 3, "million": 6, "billion": 9, "trillion": 12}
RESIDUE = re.compile(r"\{\{[^}]*\}\}|\*\*\S|^\s*#{1,6}\s|^\s*\|?\s*:?-{3,}:?\s*\||```|\bTODO\b|\bLorem ipsum\b|\bundefined\b", re.M)


def _texts(doc):
    """All paragraphs of the body, tables included, in order."""
    for paragraph in doc.element.body.iter(qn("w:p")):
        yield paragraph, "".join(node.text or "" for node in paragraph.iter(qn("w:t")))


def _parse_amount(text: str, scale: str | None) -> Decimal | None:
    decimals = re.search(r"[.,](\d{1,2})$", text)
    whole = text[:decimals.start()] if decimals else text
    try:
        value = Decimal(re.sub(r"[.,]", "", whole) + ("." + decimals[1] if decimals else ""))
    except InvalidOperation:
        return None
    return value * (Decimal(10) ** SCALE[scale.lower()]) if scale else value


def _instructions(part) -> str:
    return " ".join(node.text or "" for node in part.iter(qn("w:instrText")))


def check_file(path: Path, job=None) -> tuple[dict, str]:
    problems, review, notes = [], [], []
    check_docx(path)
    try:
        doc = Document(str(path))
    except Exception as exc:
        return {"problems": [f"Cannot be opened: {exc}"], "review": [], "notes": [], "placeholders": []}, ""
    paragraphs = list(_texts(doc))
    text = "\n".join(value for _, value in paragraphs)

    # Structure
    if not text.strip():
        problems.append("The document is empty.")
    previous, headings = 0, 0
    for paragraph in doc.paragraphs:
        match = re.fullmatch(r"Heading (\d)", paragraph.style.name)
        if match:
            headings += 1
            level = int(match[1])
            if not paragraph.text.strip():
                problems.append("There is an empty heading.")
            if level > previous + 1:
                problems.append(f"Heading level jumps from {previous} to {level} at '{paragraph.text[:50]}'.")
            previous = level
    blocks = [child for child in doc.element.body if child.tag in (qn("w:p"), qn("w:tbl"))]
    empty = 0
    for index, block in enumerate(blocks):
        content = block.tag == qn("w:tbl") or any(True for _ in block.iter(qn("w:t"), qn("w:drawing")))
        empty = 0 if content else empty + 1
        if empty == 3:
            problems.append("Three empty paragraphs in a row; they can create a blank page.")
        style = block.find(f"{qn('w:pPr')}/{qn('w:pStyle')}") if block.tag == qn("w:p") else None
        if style is not None and re.fullmatch(r"Heading\d", style.get(qn("w:val"))) and index + 1 < len(blocks):
            following = blocks[index + 1].find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
            if following is not None and following.get(qn("w:val")) == style.get(qn("w:val")):
                review.append(f"Section without content: '{''.join(t.text or '' for t in block.iter(qn('w:t')))[:60]}'.")
        elif style is not None and re.fullmatch(r"Heading\d", style.get(qn("w:val"))):
            problems.append("The document ends with a heading that has no content.")
    breaks = [b for b in doc.element.body.iter(qn("w:br")) if b.get(qn("w:type")) == "page"]
    if breaks and blocks and breaks[-1] in list(blocks[-1].iter()):
        problems.append("The document ends with a page break, which leaves a blank page.")

    # Tables: fixed grid, inside the margins, rows that do not split
    sections = list(doc.sections)
    widths, position = [], 0
    for section in sections:
        widths.append((section.page_width - section.left_margin - section.right_margin) / 635)
    for block in blocks:
        if block.tag == qn("w:tbl"):
            grid = [int(col.get(qn("w:w")) or 0) for col in block.find(qn("w:tblGrid"))]
            limit = widths[min(position, len(widths) - 1)]
            if sum(grid) > limit + 30:
                problems.append(f"A table is wider than the text area ({sum(grid)} > {limit:.0f} twips).")
            rows = block.findall(qn("w:tr"))
            for number, row in enumerate(rows, 1):
                spans = 0
                for cell in row.findall(qn("w:tc")):
                    span = cell.find(f"{qn('w:tcPr')}/{qn('w:gridSpan')}")
                    spans += int(span.get(qn("w:val"))) if span is not None else 1
                if spans != len(grid):
                    problems.append(f"Table row {number} covers {spans} of {len(grid)} columns.")
            if any(row.find(f"{qn('w:trPr')}/{qn('w:cantSplit')}") is None for row in rows):
                review.append("A table has rows that may split across pages.")
            if len(rows) > 12 and rows[0].find(f"{qn('w:trPr')}/{qn('w:tblHeader')}") is None:
                review.append("A long table does not repeat its header row.")
        if block.find(f"{qn('w:pPr')}/{qn('w:sectPr')}") is not None:
            position += 1

    # Fields
    if not any("PAGE" in _instructions(section.footer._element) for section in sections):
        problems.append("No page number field in any footer.")
    has_toc = "TOC" in _instructions(doc.element.body)
    starts = len([1 for node in doc.element.body.iter(qn("w:fldChar")) if node.get(qn("w:fldCharType")) == "begin"])
    ends = len([1 for node in doc.element.body.iter(qn("w:fldChar")) if node.get(qn("w:fldCharType")) == "end"])
    if starts != ends:
        problems.append("A Word field is not closed.")

    # Text
    residue = sorted({match.group().strip()[:30] for match in RESIDUE.finditer(text)})
    if residue:
        problems.append(f"Leftover markup or unfinished text: {', '.join(residue)}")
    long_words = sorted({w[:60] for w in re.findall(r"\S{61,}", text)})
    if long_words:
        review.append(f"Very long unbroken text may pass the margin: {long_words[0]}...")
    placeholders = sorted(set(PLACEHOLDER_RE.findall(text)))
    repeated = re.findall(r"\b([^\W\d_]{3,}) \1\b", text)
    if repeated:
        review.append(f"Doubled words to check: {', '.join(sorted(set(repeated))[:8])}")

    if job is not None:
        _consistency(job, text, problems, review)
    return {"problems": problems, "review": review, "notes": notes, "placeholders": placeholders,
            "headings": headings, "contents": has_toc}, text


def _consistency(job, text: str, problems: list, review: list) -> None:
    flat = " ".join(text.split())
    for label, name in (("client", job.client.get("name")), ("provider", job.provider.get("company")),
                        ("recipient", job.client.get("recipient"))):
        if not name:
            continue
        variants = {m for m in re.findall(re.escape(name), flat, re.I) if m not in (name, name.upper())}
        if variants:
            problems.append(f"The {label} name is written differently: {', '.join(sorted(variants))} (expected {name}).")
    if job.client.get("name") and job.client["name"].lower() not in flat.lower():
        review.append(f"The client name '{job.client['name']}' does not appear.")
    known = set(job.budget.amounts()) if job.budget else set()
    prices = {Decimal(str(p)) for p in map(job.package_price, job.spec.get("packages") or []) if p not in (None, "")}
    if job.budget and prices and job.budget.total not in prices:
        review.append(f"No package price equals the budget total ({job.budget.total}). If the budget details one package, "
                      "set that package's price to 'budget'.")
    known |= prices
    if known:
        foreign = {match.group().strip() for match in MONEY.finditer(flat)
                   if (amount := _parse_amount(match[1], match[2])) is not None and amount not in known}
        if foreign:
            review.append(f"Amounts that are not in the budget: {', '.join(sorted(foreign)[:10])}")
    language = detect_language(re.findall(r"[^\W\d_]+", flat.lower()))
    expected = job.language[:2]
    if language and expected in ("id", "en") and language != expected:
        problems.append(f"The text looks like '{language}', but the job language is '{expected}'.")
    years = {int(y) for y in re.findall(r"\b(20\d\d)\b", job.date)}
    if years and not years & {int(y) for y in re.findall(r"\b(20\d\d)\b", flat)}:
        review.append("The document date does not appear.")


def check_layout(path: Path, preview: str = "") -> dict | None:
    """Render with LibreOffice and look for blank pages. None if unavailable."""
    with tempfile.TemporaryDirectory(prefix="pma-check-") as folder:
        pdf = render.to_pdf(path, Path(folder))
        if pdf is None:
            return None
        try:
            pages = render.page_texts(pdf)
        except ImportError:
            return None
        # A page that holds only its running header and footer counts as blank.
        body = [re.sub(r"\s+", "", page) for page in pages]
        blank = [n for n, page in enumerate(body, 1) if len(page) < 8]
        repeated = [n for n, page in enumerate(body, 1) if n > 1 and 8 <= len(page) < 160 and
                    sum(re.sub(r"\d+", "", page) in re.sub(r"\d+", "", other) for other in body) > 1]
        result = {"pages": len(pages), "blank_pages": sorted(set(blank + repeated))}
        if preview:
            target = Path(preview)
            target.mkdir(parents=True, exist_ok=True)
            result["images"] = [str(image) for image in render.to_png(pdf, target)]
        return result


def validate(paths, job=None, preview: str = "") -> dict:
    files, rendered = {}, 0
    for path in map(Path, paths):
        if not path.is_file():
            raise SkillError(f"File not found: {path}")
        result, _ = check_file(path, job)
        layout = check_layout(path, preview)
        if layout:
            rendered += 1
            result["pages"] = layout["pages"]
            if layout["blank_pages"]:
                result["problems"].append(f"Blank page(s): {layout['blank_pages']}")
            if "images" in layout:
                result["images"] = layout["images"]
        files[path.name] = result
    layout_state = ("rendered with LibreOffice; look at the page images before calling it visually checked" if rendered == len(files)
                    else "NOT rendered (LibreOffice not found); do not claim a visual check")
    return {"ok": not any(f["problems"] for f in files.values()), "layout": layout_state, "files": files}


def main() -> int:
    parser = argparse.ArgumentParser(description="Check finished DOCX files.")
    parser.add_argument("files", nargs="+")
    parser.add_argument("--job", help="job JSON, to check names, amounts and language across files")
    parser.add_argument("--preview", metavar="DIR", default="", help="write page images to DIR")
    args = parser.parse_args()
    job = None
    if args.job:
        from job import Job
        job = Job(args.job)
    report = validate(args.files, job, args.preview)
    emit(report)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    run_cli(main)
