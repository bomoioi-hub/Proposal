"""Scenario 14: writing style profiles, plus identity storage and file reading."""
import json
import unittest

from support import TempCase

import file_processor
import profile_manager as pm
from common import SkillError
from writing_style_analyzer import analyze, detect_language

SAMPLE = ("Kami memahami bahwa keputusan ini tidak sederhana. Oleh karena itu, kami menyusun rencana yang dapat diperiksa pada setiap tahap, "
          "sehingga pimpinan dapat menilai hasil sebelum biaya berikutnya timbul. Apakah cara ini lebih lambat? Tidak selalu.\n\n"
          "Selain itu, pekerjaan dibagi menurut hasil, bukan menurut jam kerja. Dengan demikian, tanggung jawab setiap pihak menjadi jelas. "
          "Kami berharap Bapak dan Ibu dapat memberi masukan atas rancangan tersebut.\n\n") * 3


class Styles(TempCase):
    def test_14_life_cycle(self):
        metrics = analyze(SAMPLE)
        self.assertEqual("id", metrics["language"])
        self.assertEqual("we", metrics["metrics"]["point_of_view"])
        self.assertGreater(metrics["metrics"]["questions_pct"], 0)
        path = pm.save_style("Gaya Direksi", {"diction": "lugas", "closing": "satu langkah nyata"}, metrics=metrics["metrics"], language="id")
        stored = path.read_text(encoding="utf-8")
        self.assertNotIn("keputusan ini tidak sederhana", stored)  # the sample itself is never kept
        pm.edit_style("gaya-direksi", {"diction": "sangat lugas"})
        self.assertEqual("sangat lugas", pm.load_style("Gaya Direksi")["traits"]["diction"])
        self.assertIn("diction", pm.compare_styles("gaya-direksi", "corporate")["different"])
        pm.rename_style("gaya-direksi", "Gaya Baru")
        self.assertEqual("yours", pm.list_styles()["gaya-baru"])
        pm.delete_style("gaya-baru")
        self.assertNotIn("gaya-baru", pm.list_styles())

    def test_built_in_profiles_are_complete(self):
        self.assertEqual({"corporate", "academic", "persuasive", "executive", "personal"}, set(pm.list_styles()))
        for name in pm.list_styles():
            self.assertEqual(set(pm.TRAITS), set(pm.load_style(name)["traits"]), name)
        with self.assertRaises(SkillError):
            pm.delete_style("corporate")

    def test_editing_a_built_in_makes_a_copy(self):
        original = (pm.BUILTIN / "corporate.md").read_text(encoding="utf-8")
        pm.edit_style("corporate", {"diction": "lain"})
        self.assertEqual(original, (pm.BUILTIN / "corporate.md").read_text(encoding="utf-8"))
        self.assertEqual("lain", pm.load_style("corporate")["traits"]["diction"])

    def test_rejects_pasted_samples_and_bad_names(self):
        with self.assertRaises(SkillError):
            pm.save_style("x", {"diction": "a" * 601})
        with self.assertRaises(SkillError):
            pm.save_style("../..", {"diction": "a"})
        self.assertEqual(pm.home() / "profiles", pm.save_style("../../evil", {"diction": "a"}).parent)

    def test_short_sample(self):
        with self.assertRaises(SkillError):
            analyze("Terlalu pendek.")

    def test_language(self):
        self.assertEqual("en", detect_language("this is the way that we work with our clients".split()))


class Identity(TempCase):
    def test_store_and_clear(self):
        pm.set_identity({"company": "PT Contoh", "signer.name": "Nama Contoh", "color": "#123456"})
        self.assertEqual("Nama Contoh", pm.load_identity()["signer"]["name"])
        pm.clear_identity()
        self.assertEqual({}, pm.load_identity())

    def test_no_secrets(self):
        for key, value in (("password", "x"), ("api_key", "x"), ("company", "sk-abcdefghijklmnopqrstuv")):
            with self.subTest(key), self.assertRaises(SkillError):
                pm.set_identity({key: value})

    def test_storage_can_be_turned_off(self):
        pm.set_identity({"company": "PT Contoh"})
        pm.write_json(pm.home() / "config.json", {"storage": False})
        self.assertEqual({}, pm.load_identity())
        with self.assertRaises(SkillError):
            pm.set_identity({"company": "PT Lain"})

    def test_export_import(self):
        pm.set_identity({"company": "PT Contoh", "signer.name": "Nama Contoh"})
        pm.save_style("milik", {"diction": "lugas"})
        pm.export_all(self.folder / "x.json")
        pm.clear_identity()
        pm.delete_style("milik")
        pm.import_all(self.folder / "x.json")
        self.assertEqual("PT Contoh", pm.load_identity()["company"])
        self.assertEqual("lugas", pm.load_style("milik")["traits"]["diction"])


class Files(TempCase):
    def test_text_formats(self):
        for name, content in (("a.txt", "Halo klien"), ("a.md", "# Halo klien"), ("a.json", json.dumps({"k": "Halo klien"}))):
            path = self.folder / name
            path.write_text(content, encoding="utf-8")
            self.assertIn("Halo klien", file_processor.extract(path))

    def test_docx_round_trip(self):
        paths, _ = self.build([{"type": "budget"}])
        text = file_processor.extract(paths[0])
        self.assertIn("| No. | Uraian |", text)
        self.assertIn("Rp150.000.000", text)
        self.assertTrue(file_processor.find(text, "tenaga ahli"))

    def test_pdf(self):
        from pypdf import PdfWriter
        path = self.folder / "blank.pdf"
        writer = PdfWriter()
        writer.add_blank_page(200, 200)
        writer.write(str(path))
        with self.assertRaisesRegex(SkillError, "scan"):
            file_processor.extract(path)
        path = self.folder / "text.pdf"
        path.write_bytes(minimal_pdf("Permintaan penawaran jaringan kantor"))
        self.assertIn("penawaran jaringan", file_processor.extract(path))

    def test_bad_files(self):
        fake = self.folder / "fake.docx"
        fake.write_bytes(b"not a zip")
        for path in (fake, self.folder / "missing.txt", self.folder / "x.exe"):
            if path.suffix == ".exe":
                path.write_bytes(b"MZ")
            with self.subTest(path.name), self.assertRaises(SkillError):
                file_processor.extract(path)


def minimal_pdf(text: str) -> bytes:
    stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET".encode()
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 200] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
               b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream), b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    data, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(data))
        data += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    start = len(data)
    data += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    return data + b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % start


if __name__ == "__main__":
    unittest.main()
