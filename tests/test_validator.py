"""The validator must catch real defects, not only pass good files."""
import re
import unittest
from pathlib import Path

from docx import Document
from docx.shared import Cm
from support import ROOT, TempCase

import document_validator as dv
from job import Job


class Defects(TempCase):
    def report(self, change):
        paths, _ = self.build([{"type": "proposal", "content": "# Satu\n\nPekerjaan untuk {{client.name}} pada tahun ini.\n\n| A | B |\n|---|---|\n| x | y |\n\nPenutup yang jelas."}])
        doc = Document(str(paths[0]))
        change(doc)
        doc.save(paths[0])
        return dv.validate(paths, job=Job(self.folder / "job.json"))

    def problems(self, change):
        return " ".join(next(iter(self.report(change)["files"].values()))["problems"])

    def test_problems(self):
        def wide(doc):
            table = doc.tables[-1]
            table.columns[0].width = Cm(30)

        def no_footer(doc):
            for section in doc.sections:
                for paragraph in section.footer.paragraphs:
                    for run in paragraph.runs:
                        run._r.getparent().remove(run._r)

        cases = {
            "empty heading": (lambda d: d.add_paragraph("", "Heading 1"), "empty heading"),
            "level jump": (lambda d: (d.add_paragraph("X", "Heading 4"), d.add_paragraph("isi")), "jumps"),
            "ends with heading": (lambda d: d.add_paragraph("X", "Heading 1"), "ends with a heading"),
            "blank paragraphs": (lambda d: [d.add_paragraph() for _ in range(3)], "empty paragraphs"),
            "trailing page break": (lambda d: d.add_page_break(), "page break"),
            "leftover markup": (lambda d: d.add_paragraph("Nilai {{budget.total}} dan **tebal"), "Leftover"),
            "wide table": (wide, "wider than"),
            "no page number": (no_footer, "page number"),
            "name variant": (lambda d: d.add_paragraph("Kepada PT klien contoh"), "written differently"),
        }
        for name, (change, expected) in cases.items():
            with self.subTest(name):
                self.assertIn(expected, self.problems(change))

    def test_foreign_amount(self):
        report = self.report(lambda d: d.add_paragraph("Biaya tambahan Rp99.000.000 dan total Rp150 juta."))
        review = " ".join(next(iter(report["files"].values()))["review"])
        self.assertIn("Rp99.000.000", review)
        self.assertNotIn("Rp150 juta", review)

    def test_wrong_language(self):
        def english(doc):
            for _ in range(30):
                doc.add_paragraph("This is the text of the offer that we have for you and it is not in the language of the job.")
        self.assertIn("looks like 'en'", self.problems(english))

    def test_layout_claim_is_honest(self):
        import os
        os.environ["PROPOSAL_MASTER_NO_RENDER"] = "1"
        self.assertIn("NOT rendered", self.report(lambda d: None)["layout"])


class Repository(unittest.TestCase):
    """The skill itself: metadata, size, privacy and independence."""

    def files(self, *suffixes):
        for path in ROOT.rglob("*"):
            relative = path.relative_to(ROOT)
            if path.is_file() and ".git" not in relative.parts and "__pycache__" not in relative.parts and path.suffix in suffixes:
                yield path

    def test_skill_metadata(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        head, body = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S).groups()
        keys = re.findall(r"^([a-z-]+):", head, re.M)
        self.assertLessEqual(set(keys), {"name", "description", "license", "compatibility", "metadata", "allowed-tools"})
        self.assertIn("name: proposal-master-ai\n", head + "\n")
        description = re.search(r"^description: (.+)$", head, re.M)[1]
        self.assertLessEqual(len(description), 1024)
        self.assertNotRegex(description, "[<>]")
        self.assertLess(len(body.splitlines()), 200)
        for reference in re.findall(r"(?:references|scripts|docs|templates|examples)/[\w./-]+\.\w+", body):
            self.assertTrue((ROOT / reference).is_file(), reference)

    def test_no_network_or_shell(self):
        banned = re.compile(r"^\s*(?:import|from)\s+(requests|urllib|http|socket|ftplib|smtplib|aiohttp|httpx|openai|anthropic|google|groq|huggingface_hub|telnetlib)\b"
                            r"|shell\s*=\s*True|os\.system|\beval\(|\bexec\(|pickle", re.M)
        for path in (ROOT / "scripts").glob("*.py"):
            with self.subTest(path.name):
                self.assertIsNone(banned.search(path.read_text(encoding="utf-8")))

    def test_no_secrets_or_local_paths(self):
        pattern = re.compile(r"sk-[a]nt-|ghp_[A-Za-z0-9]{20}|AKIA[0-9A-Z]{16}|/home/\w+/|C:\\Users\\\w+\\|/Users/\w+/")
        for path in self.files(".py", ".md", ".json", ".txt"):
            with self.subTest(path.name):
                self.assertIsNone(pattern.search(path.read_text(encoding="utf-8")))

    def test_examples_build(self):
        import shutil
        import tempfile
        import os
        import generate_docx
        os.environ["PROPOSAL_MASTER_NO_RENDER"] = "1"
        self.addCleanup(os.environ.pop, "PROPOSAL_MASTER_NO_RENDER", None)
        with tempfile.TemporaryDirectory() as folder:
            for source in (ROOT / "examples").glob("*/job.json"):
                with self.subTest(source.parent.name):
                    copy = Path(folder) / source.parent.name
                    shutil.copytree(source.parent, copy)
                    job, results = generate_docx.build_documents(copy / "job.json", overwrite=True)
                    report = dv.validate([r["path"] for r in results], job=job)
                    self.assertTrue(report["ok"], report)
                    self.assertFalse([f["review"] for f in report["files"].values() if f["review"]])


if __name__ == "__main__":
    unittest.main()
