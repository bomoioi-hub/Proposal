"""Shared test helpers. Tests use fictional data and temporary folders only."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from docx import Document  # noqa: E402

import document_validator  # noqa: E402
import generate_docx  # noqa: E402
from outlines import kind_info  # noqa: E402

BUDGET = {
    "target_total": 150000000, "price_status": "client_provided", "tax_status": "excluded",
    "items": [
        {"category": "labor", "name": "Tenaga ahli", "qty": 4, "unit": "orang-bulan", "weight": 60},
        {"category": "operational", "name": "Operasional", "qty": 4, "unit": "bulan", "weight": 15},
        {"category": "other", "name": "Manajemen", "qty": 1, "unit": "paket", "weight": 25}],
    "payment_terms": [{"name": "Termin 1", "percent": 40, "due": "Kontrak"}, {"name": "Termin 2", "percent": 60, "due": "Serah terima"}],
}
TIMELINE = {"unit": "Bulan", "count": 4, "items": [{"name": "Persiapan", "start": 1, "end": 1}, {"name": "Pelaksanaan", "start": 2, "end": 4}]}
FILLER = {
    "id": "Bagian ini menjelaskan pekerjaan yang akan dilakukan untuk {{client.name}} dan hasil yang dapat diperiksa oleh kedua pihak pada setiap tahap.",
    "en": "This section explains the work that we will do for {{client.name}} and the results that both parties can check at the end of each stage.",
}


class TempCase(unittest.TestCase):
    """Gives each test its own folder and its own empty profile store.

    LibreOffice rendering is off unless PMA_TEST_RENDER=1, so that the suite
    is fast and gives the same result on every computer.
    """

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="pma-test-"))
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        for name, value in (("PROPOSAL_MASTER_HOME", str(self.folder / "home")),
                            ("PROPOSAL_MASTER_NO_RENDER", "" if os.environ.get("PMA_TEST_RENDER") else "1")):
            before = os.environ.get(name)
            os.environ[name] = value
            self.addCleanup(self._restore, name, before)

    @staticmethod
    def _restore(name, value):
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value

    def job(self, documents, **extra):
        data = {"language": "id", "date": "2026-12-28", "use_identity": False,
                "provider": {"company": "PT Penyedia Contoh"}, "client": {"name": "PT Klien Contoh", "position": "Direktur Utama"},
                "project": {"title": "Pekerjaan Contoh"}, "budget": BUDGET, "timeline": TIMELINE, "documents": documents, **extra}
        path = self.folder / "job.json"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return path

    def build(self, documents, **extra):
        """Build a job and assert that the validator finds no problem."""
        job, results = generate_docx.build_documents(self.job(documents, **extra), overwrite=True)
        report = document_validator.validate([r["path"] for r in results], job=job)
        self.assertTrue(report["ok"], json.dumps(report, ensure_ascii=False, indent=1))
        return [r["path"] for r in results], report


def outline_markdown(kind: str, language: str = "id", group: str = "proposal") -> str:
    """Fill a kind's own outline, so each kind is tested with its structure."""
    from common import TEMPLATES, load_json
    sections = load_json(TEMPLATES / "outlines.json")["sections"]
    parts = []
    for name in kind_info(group, kind)[3].split():
        parts.append(f"# {sections[name][0 if language == 'id' else 1]}\n\n{FILLER[language]}\n")
        if name in ("budget", "research-budget", "funding", "o-price"):
            parts.append("{{budget}}\n\n{{payment_terms}}\n")
        if name in ("timeline", "research-budget"):
            parts.append("{{timeline}}\n")
        if name == "o-client":
            parts.append("{{client}}\n")
    return "\n".join(parts)


def text_of(path) -> str:
    doc = Document(str(path))
    from docx.oxml.ns import qn
    return "\n".join("".join(t.text or "" for t in p.iter(qn("w:t"))) for p in doc.element.body.iter(qn("w:p")))


def headings_of(path) -> list:
    return [p.text for p in Document(str(path)).paragraphs if p.style.name.startswith("Heading")]
