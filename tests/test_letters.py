"""Scenario 12: official client letters."""
import unittest

from support import TempCase, text_of

from outlines import catalogue


class Letters(TempCase):
    BODY = "Dengan ini kami menyampaikan hal yang telah dibicarakan bersama {{client.name}}.\n\nAtas perhatian Bapak/Ibu, kami mengucapkan terima kasih."

    def test_12_all_kinds(self):
        self.assertEqual(11, len(catalogue("letter")))
        documents = [{"type": "letter", "kind": kind, "content": self.BODY} for kind in catalogue("letter")]
        paths, _ = self.build(documents)
        self.assertEqual(11, len(paths))
        self.assertIn("Permohonan Audiensi", text_of(paths[3]))

    def test_missing_facts_become_placeholders(self):
        paths, report = self.build([{"type": "letter", "content": self.BODY}], client={}, provider={})
        found = next(iter(report["files"].values()))["placeholders"]
        for label in ("nomor surat", "nama penerima", "nama klien", "nama perusahaan penyedia", "nama penandatangan", "jabatan penandatangan"):
            self.assertIn(f"[ISI: {label}]", found)

    def test_known_facts_are_used(self):
        paths, report = self.build(
            [{"type": "letter", "content": self.BODY, "number": "001/PC/XII/2026", "attachment": "2 berkas", "cc": ["Arsip"], "place": "Medan"}],
            client={"name": "PT Klien Contoh", "recipient": "Nama Contoh", "position": "Direktur", "address": ["Jalan Contoh 1", "Medan"]},
            provider={"company": "PT Penyedia Contoh", "signer": {"name": "Penanda Contoh", "position": "Manajer"}})
        text = text_of(paths[0])
        for expected in ("001/PC/XII/2026", "Yth. Nama Contoh", "Jalan Contoh 1", "Medan, 28 Desember 2026", "Penanda Contoh", "1. Arsip"):
            self.assertIn(expected, text)
        self.assertNotIn("di Tempat", text)
        self.assertEqual([], next(iter(report["files"].values()))["placeholders"])

    def test_english_letter(self):
        paths, _ = self.build([{"type": "letter", "kind": "follow-up", "content": "We refer to the proposal that we sent to {{client.name}} and would like to know if you have any questions."}], language="en")
        text = text_of(paths[0])
        self.assertIn("Yours faithfully,", text)
        self.assertNotIn("Hormat kami", text)

    def test_letter_rejects_headings(self):
        from common import SkillError
        with self.assertRaises(SkillError):
            self.build([{"type": "letter", "content": "# Judul\n\nIsi."}])


if __name__ == "__main__":
    unittest.main()
