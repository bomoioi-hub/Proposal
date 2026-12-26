"""Engine details: Markdown, themes, sections, tables, paths."""
import os
import struct
import unittest
import zlib
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn
from support import TempCase, text_of

import markdown_blocks as md
import render
from common import SkillError, resolve_inside, safe_filename


def png(path: Path, width=40, height=10) -> Path:
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\0" + b"\x20\x40\x80" * width for _ in range(height))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
    return path


class Markdown(unittest.TestCase):
    def test_blocks(self):
        kinds = [b["type"] for b in md.parse("# A\n\ntext\nmore\n\n- x\n  - y\n- z\n\n1. a\n\n2. b\n\n| a | b |\n|---|--:|\n| 1 | 2 |\n\n> note\n\n{{budget}}")]
        self.assertEqual(["heading", "paragraph", "list", "list", "table", "callout", "directive"], kinds)

    def test_nested_levels(self):
        items = md.parse("- x\n  - y\n    - w\n- z")[0]["items"]
        self.assertEqual([0, 1, 2, 0], [i["level"] for i in items])

    def test_inline(self):
        runs = md.inline("a **b *c*** `d` snake_case_name 2 * 3 * 4 [e](https://example.com)")
        self.assertEqual("a b c d snake_case_name 2 * 3 * 4 e", "".join(r["text"] for r in runs))
        self.assertFalse(any(r["italic"] and "case" in r["text"] for r in runs))
        self.assertEqual("https://example.com", runs[-1]["url"])

    def test_script_links_are_not_links(self):
        self.assertFalse(any(r["url"] for r in md.inline("[x](javascript:alert) [y](file:///etc/passwd)")))

    def test_year_at_line_start_is_not_a_list(self):
        self.assertEqual(["paragraph"], [b["type"] for b in md.parse("Dimulai pada\n2026. Setelah itu selesai.")])


class Layout(TempCase):
    BODY = "# Satu\n\nPekerjaan yang dilakukan untuk {{client.name}}.\n\n- a\n- b\n\n1. c\n2. d\n\n## Dua\n\n| A | B |\n|---|---|\n| x | 10 |\n"

    def test_all_themes(self):
        for theme in ("corporate", "academic", "executive"):
            with self.subTest(theme):
                paths, _ = self.build([{"type": "proposal", "kind": "custom", "content": self.BODY}], theme=theme)
                doc = Document(str(paths[0]))
                self.assertEqual(3, len(doc.sections))  # cover, contents, body
                formats = [s._sectPr.find(qn("w:pgNumType")) for s in doc.sections]
                self.assertIsNone(formats[0])
                self.assertEqual("lowerRoman", formats[1].get(qn("w:fmt")))
                self.assertEqual("1", formats[2].get(qn("w:start")))
                self.assertEqual("", doc.sections[0].footer.paragraphs[0].text)

    def test_landscape_and_page_break(self):
        body = self.BODY + "\n{{pagebreak}}\n\n# Tiga\n\nIsi.\n\n{{landscape}}\n\n# Empat\n\nIsi.\n\n{{portrait}}\n\n# Lima\n\nIsi."
        paths, _ = self.build([{"type": "proposal", "content": body}])
        self.assertEqual([WD_ORIENT.PORTRAIT] * 3 + [WD_ORIENT.LANDSCAPE, WD_ORIENT.PORTRAIT], [s.orientation for s in Document(str(paths[0])).sections])

    def test_manual_heading_numbers_are_removed(self):
        paths, _ = self.build([{"type": "proposal", "content": "# 1. Latar\n\nIsi.\n\n# BAB II Metode\n\nIsi.\n\n# 3 Alasan Memilih\n\nIsi."}])
        heads = [p.text for p in Document(str(paths[0])).paragraphs if p.style.name == "Heading 1"]
        self.assertEqual(["Latar", "Metode", "3 Alasan Memilih"], heads)

    def test_logo_image_and_brand_colour(self):
        png(self.folder / "logo.png")
        paths, _ = self.build([{"type": "letter", "content": "Isi surat untuk klien."}, {"type": "proposal", "content": self.BODY + "\n![Gambar contoh](logo.png)\n"}],
                              provider={"company": "PT Penyedia Contoh", "logo": "logo.png", "color": "#FFD700"})
        self.assertEqual(2, len(Document(str(paths[1])).element.body.findall(".//" + qn("w:drawing"))))

    def test_xml_order_of_paragraph_properties(self):
        """Word refuses some files whose properties are out of schema order."""
        order = ["pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl", "numPr", "suppressLineNumbers", "pBdr", "shd", "tabs",
                 "suppressAutoHyphens", "spacing", "ind", "contextualSpacing", "jc", "outlineLvl", "rPr", "sectPr"]
        paths, _ = self.build([{"type": "letter", "content": "Isi."}, {"type": "proposal", "content": self.BODY + "\n> Catatan penting.\n\n{{budget}}\n"}])
        for path in paths:
            doc = Document(str(path))
            roots = [doc.element.body, doc.styles.element] + [part._element for s in doc.sections for part in (s.header, s.footer)]
            for root in roots:
                for properties in root.iter(qn("w:pPr")):
                    names = [child.tag.split("}")[1] for child in properties]
                    self.assertEqual(sorted(names, key=order.index), names)
                cell_order = ["cnfStyle", "tcW", "gridSpan", "hMerge", "vMerge", "tcBorders", "shd", "noWrap", "tcMar", "textDirection", "tcFitText", "vAlign"]
                for properties in root.iter(qn("w:tcPr")):
                    names = [child.tag.split("}")[1] for child in properties]
                    self.assertEqual(sorted(names, key=cell_order.index), names)

    def test_unknown_directive_and_value(self):
        for content in ("{{salah}}", "Nilai {{budget.salah}}"):
            with self.subTest(content), self.assertRaises(SkillError):
                self.build([{"type": "proposal", "content": content}])

    def test_contents_without_libreoffice(self):
        os.environ["PROPOSAL_MASTER_NO_RENDER"] = "1"
        paths, _ = self.build([{"type": "proposal", "content": self.BODY}])
        self.assertIsNotNone(Document(str(paths[0])).settings.element.find(qn("w:updateFields")))

    def test_contents_with_libreoffice(self):
        os.environ.pop("PROPOSAL_MASTER_NO_RENDER", None)
        if not render.find_soffice():
            self.skipTest("LibreOffice is not installed")
        paths, _ = self.build([{"type": "proposal", "content": self.BODY + "\n{{pagebreak}}\n\n# Tiga\n\nIsi."}])
        self.assertRegex(text_of(paths[0]), r"2\. Tiga2")  # number, title, page
        self.assertIsNone(Document(str(paths[0])).settings.element.find(qn("w:updateFields")))


class Paths(TempCase):
    def test_traversal(self):
        for bad in ("../x", "/etc/passwd", "a/../../x", "", "a\0b"):
            with self.subTest(bad), self.assertRaises(SkillError):
                resolve_inside(self.folder, bad)

    def test_job_cannot_leave_its_folder(self):
        secret = self.folder.parent / "pma-secret.md"
        for documents, extra in (([{"type": "proposal", "content_file": f"../{secret.name}"}], {}), ([{"type": "budget"}], {"output_dir": "../escape"}),
                                 ([{"type": "proposal", "content": "![x](../x.png)"}], {})):
            with self.subTest(extra or documents), self.assertRaisesRegex(SkillError, "outside"):
                self.build(documents, **extra)

    def test_file_names(self):
        self.assertEqual("etc_passwd", safe_filename("../../etc/passwd"))
        self.assertEqual("_con", safe_filename("con"))
        self.assertEqual("document", safe_filename("///"))
        self.assertNotIn("/", safe_filename("PT A/B: \"C\" | D?"))

    def test_fake_image(self):
        (self.folder / "logo.png").write_text("not an image")
        with self.assertRaises(SkillError):
            self.build([{"type": "budget"}], provider={"company": "X", "logo": "logo.png"})


if __name__ == "__main__":
    unittest.main()
