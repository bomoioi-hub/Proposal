"""Scenarios 1-10 and 13-15 of the test plan: proposals, offers, languages, batches."""
import unittest

from support import TempCase, headings_of, outline_markdown, text_of

from outlines import catalogue


class ProposalKinds(TempCase):
    def check(self, kind, language="id", theme="corporate", **extra):
        paths, report = self.build([{"type": "proposal", "kind": kind, "content": outline_markdown(kind, language)}],
                                   language=language, theme=theme, **extra)
        text = text_of(paths[0])
        self.assertIn("150.000.000" if language == "id" else "150,000,000", text)
        info = next(iter(report["files"].values()))
        self.assertTrue(info["contents"])
        self.assertGreaterEqual(info["headings"], 5)
        return paths[0]

    def test_01_business(self):
        self.check("business")

    def test_02_startup_investment(self):
        path = self.check("investment", theme="executive")
        self.assertIn("Kebutuhan dan Penggunaan Dana", headings_of(path))

    def test_03_technology(self):
        self.check("technology")
        self.check("application")

    def test_04_ai(self):
        self.assertIn("Tata Kelola dan Etika AI", headings_of(self.check("ai")))

    def test_05_iot(self):
        self.assertIn("Perangkat dan Topologi", headings_of(self.check("iot")))

    def test_06_research(self):
        path = self.check("research", theme="academic")
        text = text_of(path)
        self.assertIn("BAB 1. PENDAHULUAN", text)  # contents entry carries the chapter number
        self.assertIn("DAFTAR PUSTAKA", text)
        self.assertNotIn("BAB 6.", text)  # references are not a numbered chapter

    def test_07_community_service(self):
        self.check("community-service", theme="academic")

    def test_08_government(self):
        self.assertIn("Dasar Hukum", headings_of(self.check("government")))

    def test_09_procurement(self):
        self.assertIn("Pemenuhan Persyaratan", headings_of(self.check("procurement")))

    def test_13_english(self):
        path = self.check("business", language="en")
        text = text_of(path)
        for expected in ("Table of Contents", "Prepared for", "28 December 2026", "One hundred and fifty million rupiah"):
            self.assertIn(expected, text)
        self.assertNotIn("Daftar Isi", text)

    def test_remaining_kinds(self):
        done = {"business", "investment", "technology", "application", "ai", "iot", "research", "community-service", "government", "procurement"}
        self.assertEqual(len(catalogue("proposal")), 18)
        for kind in set(catalogue("proposal")) - done:
            with self.subTest(kind=kind):
                paths, _ = self.build([{"type": "proposal", "kind": kind, "content": outline_markdown(kind)}])
                self.assertTrue(paths[0].is_file())

    def test_commercial_outlines_are_not_academic(self):
        for kind in ("business", "application", "construction", "marketing"):
            self.assertNotIn("literature", catalogue("proposal")[kind][3])
        self.assertNotIn("closing", catalogue("proposal")["research"][3])


class Offers(TempCase):
    PACKAGES = [{"name": "Standar", "price": 90000000, "features": {"Cakupan inti": True, "Dukungan": "1 bulan"}},
                {"name": "Utama", "price": "budget", "features": {"Cakupan inti": True, "Dukungan": "3 bulan"}, "recommended": True}]

    def test_10_business_offer(self):
        body = outline_markdown("premium", group="offering") + "\n# Paket\n\n{{packages}}\n\n# Penyedia\n\n{{provider}}\n"
        paths, report = self.build([{"type": "offering", "kind": "premium", "content": body}], packages=self.PACKAGES)
        text = text_of(paths[0])
        self.assertIn("Rp90.000.000", text)
        self.assertEqual([], next(iter(report["files"].values()))["review"])

    def test_11_service_offer(self):
        for kind in ("annual", "executive", "standard", "project", "partnership", "custom"):
            with self.subTest(kind=kind):
                self.build([{"type": "offering", "kind": kind, "content": outline_markdown(kind, group="offering")}])

    def test_package_price_that_disagrees_with_budget_is_reported(self):
        packages = [{"name": "Utama", "price": 149000000, "features": ["Cakupan inti"]}]
        _, report = self.build([{"type": "offering", "content": "# Paket\n\nPilihan yang dapat diambil oleh klien.\n\n{{packages}}"}], packages=packages)
        self.assertIn("No package price equals", " ".join(next(iter(report["files"].values()))["review"]))


class Batch(TempCase):
    DOCUMENTS = [
        {"type": "letter", "kind": "cover", "content": "Bersama surat ini kami menyampaikan proposal untuk {{client.name}} dengan nilai {{budget.total}}."},
        {"type": "proposal", "kind": "application", "content": outline_markdown("application")},
        {"type": "budget"},
        {"type": "document", "kind": "implementation-plan", "content": "# Tahapan\n\nPekerjaan dibagi dalam tahap yang dapat diperiksa.\n\n{{timeline}}"},
    ]

    def test_15_separate(self):
        paths, _ = self.build(self.DOCUMENTS)
        self.assertEqual(4, len({p.name for p in paths}))
        for path in paths[:3]:  # one source of truth for the total
            self.assertIn("Rp150.000.000", text_of(path))

    def test_15_combined(self):
        paths, _ = self.build(self.DOCUMENTS, mode="combined")
        self.assertEqual(1, len(paths))
        text = text_of(paths[0])
        for expected in ("Surat Pengantar", "Rencana Anggaran Biaya", "Rencana Implementasi", "Daftar Isi"):
            self.assertIn(expected, text)

    def test_existing_output_is_not_replaced(self):
        import generate_docx
        path = self.job([{"type": "budget"}])
        first = generate_docx.build_documents(path)[1][0]["path"]
        second = generate_docx.build_documents(path)[1][0]["path"]
        self.assertNotEqual(first, second)
        self.assertTrue(first.is_file() and second.is_file())

    def test_other_language_with_labels(self):
        paths, _ = self.build([{"type": "proposal", "kind": "business", "content": "# Contexte\n\nNous proposons un service pour {{client.name}}."}],
                              language="fr", labels={"toc": "Table des matières", "proposal": "Proposition commerciale", "months": ["janvier"] * 11 + ["décembre"]})
        text = text_of(paths[0])
        self.assertIn("Table des matières", text)
        self.assertIn("28 décembre 2026", text)

    def test_malay(self):
        paths, _ = self.build([{"type": "letter", "kind": "cover", "content": "Bersama-sama ini disertakan kertas cadangan kami."}], language="ms")
        self.assertIn("Disember", text_of(paths[0]))


if __name__ == "__main__":
    unittest.main()
