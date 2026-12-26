#!/usr/bin/env python3
"""Proposal documents (18 kinds) and general supporting documents.

  python generate_proposal.py --list
  python generate_proposal.py --outline application --lang id
  python generate_proposal.py job.json
"""
from __future__ import annotations

from docx.shared import Pt

from common import run_cli
from outlines import cli, kind_name


def label(job, doc: dict) -> str:
    """Kind name shown on the cover and in the file name."""
    if doc["type"] == "budget":
        return job.t["budget"]
    if doc["type"] == "document":
        return job.t.get(doc.get("kind", "supporting"), job.t["supporting"])
    if job.language[:2] in ("id", "en"):
        return kind_name("proposal", doc.get("kind", "custom"), job.language)
    kind_name("proposal", doc.get("kind", "custom"), "en")  # still reject unknown kinds
    return job.t["proposal"]


def build(job, doc: dict, engine, label_text: str) -> None:
    """A standalone document: cover, contents, body."""
    title = doc.get("title") or job.title()
    body = job.body(doc)
    if doc["type"] == "budget" and "{{budget}}" not in body.replace(" ", ""):
        body += "\n\n{{budget}}\n"
        if job.budget and job.budget.terms:
            heading = {"id": "Termin Pembayaran", "ms": "Terma Bayaran"}.get(job.language[:2], "Payment Terms")
            body += f"\n# {job.t.get('payment_heading', heading)}\n\n{{{{payment_terms}}}}\n"
    formal = doc["type"] in ("proposal", "offering")
    company = job.provider.get("company", "")
    running = company if doc.get("header", True) else ""
    if doc.get("cover", job.spec.get("cover", formal)):
        engine.cover(label_text, title, doc.get("subtitle") or job.project.get("subtitle", ""), **job.cover_parties())
        opening = ""
    else:
        opening = title
    if doc.get("toc", formal):
        engine.section(running, title, number_format="lowerRoman", start=1)
        engine.reserve_toc()
    engine.section(running, title, number_format="decimal", start=1)
    if opening:
        paragraph = engine.paragraph(label_text, "Cover Label")
        paragraph.paragraph_format.keep_with_next = True
        engine.paragraph(opening, "Title", size=22).paragraph_format.keep_with_next = True
        parties = job.cover_parties()
        meta = [f"{job.t['prepared_for']}: {parties['prepared_for'][0]}", f"{job.t['prepared_by']}: {parties['prepared_by'][0]}",
                job.date]
        engine.paragraph("  |  ".join(meta), "Cover Text", color=engine.c["muted"], size=10).paragraph_format.space_after = Pt(14)
    engine.content(body, job.directives(engine))


def main() -> int:
    from generate_docx import build_job
    return cli("proposal", "Build proposals, or print a proposal outline.", build_job)


if __name__ == "__main__":
    run_cli(main)
