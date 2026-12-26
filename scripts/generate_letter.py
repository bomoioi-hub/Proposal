#!/usr/bin/env python3
"""Official letters (11 kinds) with letterhead and signature block.

  python generate_letter.py --list
  python generate_letter.py --outline cover --lang id
  python generate_letter.py job.json

Missing recipient, number or signatory data becomes a highlighted
placeholder. The script never signs a letter or invents an identity.
"""
from __future__ import annotations

from common import run_cli
from outlines import cli, kind_info, kind_name


def label(job, doc: dict) -> str:
    kind = kind_name("letter", doc.get("kind", "cover"), job.language)
    return kind if job.language[:2] in ("id", "en") else job.t["letter"]


def letter_data(job, doc: dict) -> dict:
    client = {**job.client, **(doc.get("client") or {})}
    signer = job.provider["signer"]
    info = kind_info("letter", doc.get("kind", "cover"))
    address = client.get("address") or []
    address = [address] if isinstance(address, str) else list(address)
    position, name = client.get("position"), client.get("recipient")
    # "Direktur Utama PT ABC" is a complete address in Indonesian letters, so
    # a missing personal name is not a gap when the position is known.
    to = [x for x in (name, position) if x] or [job.missing("recipient")]
    to.append(client.get("name") or job.missing("client"))
    return {
        "number": doc.get("number") or job.missing("number"), "attachment": doc.get("attachment", ""),
        "subject": doc.get("subject") or (info[2] if job.language[:2] == "id" else info[3]),
        "place": doc.get("place") or job.spec.get("place", ""), "date": job.date,
        "to": to + address, "has_address": bool(address),
        "salutation": doc.get("salutation", ""), "closing": doc.get("closing", ""),
        "company": job.provider.get("company", ""), "signer": signer.get("name") or job.missing("signer"),
        "signer_position": signer.get("position") or job.missing("signer_position"), "cc": doc.get("cc") or [],
    }


def write(job, doc: dict, engine) -> None:
    engine.letterhead(job.provider, job.logo)
    engine.letter(letter_data(job, doc), job.body(doc), job.directives(engine))


def build(job, doc: dict, engine, label_text: str) -> None:
    engine.section(first_page_blank=True)
    write(job, doc, engine)


def main() -> int:
    from generate_docx import build_job
    return cli("letter", "Build official letters, or print letter guidance.", build_job)


if __name__ == "__main__":
    run_cli(main)
