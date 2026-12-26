#!/usr/bin/env python3
"""Commercial offers (7 kinds), with package comparison and pricing.

  python generate_offering.py --list
  python generate_offering.py --outline premium --lang id
  python generate_offering.py job.json
"""
from __future__ import annotations

import generate_proposal
from common import run_cli
from outlines import cli, kind_name


def label(job, doc: dict) -> str:
    kind = kind_name("offering", doc.get("kind", "standard"), job.language)
    return kind if job.language[:2] in ("id", "en") else job.t["offering"]


def build(job, doc: dict, engine, label_text: str) -> None:
    # Offers share the document flow of proposals; structure and data differ.
    generate_proposal.build(job, doc, engine, label_text)


def main() -> int:
    from generate_docx import build_job
    return cli("offering", "Build commercial offers, or print an offer outline.", build_job)


if __name__ == "__main__":
    run_cli(main)
