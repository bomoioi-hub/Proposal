#!/usr/bin/env python3
"""Build every document of a job in one run, then validate the results.

  python generate_docx.py job.json                # build and validate
  python generate_docx.py job.json --overwrite    # replace earlier output
  python generate_docx.py job.json --preview DIR  # also write page images
  python generate_docx.py --schema                # job format
"""
from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import generate_letter
import generate_offering
import generate_proposal
import render
from common import SkillError, emit, resolve_inside, run_cli, safe_filename
from job import SCHEMA, Job

GENERATORS = {"proposal": generate_proposal, "document": generate_proposal, "budget": generate_proposal,
              "offering": generate_offering, "letter": generate_letter}


def _free_path(path: Path, overwrite: bool) -> Path:
    """Never silently replace a file the user may have edited."""
    if overwrite or not path.exists():
        return path
    for number in range(2, 1000):
        candidate = path.with_name(f"{path.stem}-{number}{path.suffix}")
        if not candidate.exists():
            return candidate
    raise SkillError("Too many existing versions of the output file.")


def _save(engine, path: Path, title: str, author: str, label: str) -> bool:
    """Save, filling contents page numbers from a real layout when possible."""
    engine.fill_toc()
    if not engine.toc_numbers:
        engine.save(path, title, author, label)
        return True
    engine.save(path, title, author, label)
    pages = None
    with tempfile.TemporaryDirectory(prefix="pma-") as folder:
        pdf = render.to_pdf(path, Path(folder))
        found = render.outline_pages(pdf) if pdf else None
    if found and len(found) == len(engine.headings):
        first = int(found[0])
        by_anchor = {h["anchor"]: str(int(page) - first + 1) for h, page in zip(engine.headings, found)}
        pages = [by_anchor[h["anchor"]] for h in engine.toc_entries]
    engine.number_toc(pages)
    engine.save(path, title, author, label)
    return pages is not None


def _combined(job: Job, documents: list[dict], folder: Path, overwrite: bool) -> list[dict]:
    engine = job.engine()
    title, company = job.title(), job.provider.get("company", "")
    lead = next((d for d in documents if d["type"] == "proposal"), documents[0])
    label = GENERATORS[lead["type"]].label(job, lead)
    if job.spec.get("cover", True):
        engine.cover(label, title, job.project.get("subtitle", ""), **job.cover_parties())
    engine.section(company, title, number_format="lowerRoman", start=1)
    engine.reserve_toc()
    for index, doc in enumerate(documents):
        start = {"number_format": "decimal", "start": 1} if index == 0 else {"number_format": "decimal"}
        name = doc.get("title") or GENERATORS[doc["type"]].label(job, doc)
        if doc["type"] == "letter":
            engine.section("", title, **start)
            engine.heading(name, 1, style="Part Tag")
            generate_letter.write(job, doc, engine)
            continue
        engine.section(company, title, **start)
        engine.heading(name, 1)
        body = job.body(doc)
        if doc["type"] == "budget" and "{{budget}}" not in body.replace(" ", ""):
            body += "\n\n{{budget}}\n" + ("\n{{payment_terms}}\n" if job.budget and job.budget.terms else "")
        engine.content(body, job.directives(engine), shift=1)
    path = _free_path(folder / (safe_filename(f"{label} {job.client.get('name', '')}") + ".docx"), overwrite)
    numbered = _save(engine, path, title, company, label)
    return [{"path": path, "type": "combined", "toc_numbers": numbered}]


def build_documents(job_path, only: str = "", overwrite: bool = False) -> tuple[Job, list[dict]]:
    job = Job(job_path)
    folder = resolve_inside(job.folder, job.spec.get("output_dir", "output"))
    documents = [d for d in job.documents if not only or d["type"] == only]
    if not documents:
        raise SkillError(f"The job has no document of type '{only}'.")
    if job.mode == "combined" and not only:
        return job, _combined(job, documents, folder, overwrite)
    results = []
    for index, doc in enumerate(job.documents, 1):
        if doc not in documents:
            continue
        generator = GENERATORS[doc["type"]]
        label = generator.label(job, doc)
        engine = job.engine(doc)
        generator.build(job, doc, engine, label)
        name = safe_filename(Path(doc["file_name"]).stem) + ".docx" if doc.get("file_name") else job.file_name(index, label)
        path = _free_path(folder / name, overwrite)
        numbered = _save(engine, path, doc.get("title") or job.title(), job.provider.get("company", ""), label)
        results.append({"path": path, "type": doc["type"], "toc_numbers": numbered})
    return job, results


def build_job(job_path, only: str = "", overwrite: bool = False, preview: str = "") -> int:
    import document_validator
    job, results = build_documents(job_path, only, overwrite)
    report = document_validator.validate([r["path"] for r in results], job=job, preview=preview)
    for result in results:
        if not result["toc_numbers"]:
            report["files"][result["path"].name]["notes"].append(
                "Contents page numbers will fill in when Word opens the file (choose Yes, or press F9).")
    report["output_dir"] = str(results[0]["path"].parent)
    emit(report)
    return 0 if report["ok"] else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Build and validate all documents of a job.")
    parser.add_argument("job", nargs="?", help="job JSON file")
    parser.add_argument("--overwrite", action="store_true", help="replace existing output files")
    parser.add_argument("--preview", metavar="DIR", default="", help="write page images to DIR (needs LibreOffice and Poppler)")
    parser.add_argument("--schema", action="store_true", help="print the job format")
    args = parser.parse_args()
    if args.schema:
        emit(SCHEMA)
        return 0
    if not args.job:
        parser.error("give a job file or --schema")
    return build_job(args.job, overwrite=args.overwrite, preview=args.preview)


if __name__ == "__main__":
    run_cli(main)
