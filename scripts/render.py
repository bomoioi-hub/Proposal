"""Optional local rendering with LibreOffice, when it is installed.

Used to fill in table-of-contents page numbers and to check the real layout.
The skill works without it. No shell is involved: arguments are passed as a
list, and the only input is a DOCX this skill has just written.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

CANDIDATES = (
    "soffice", "libreoffice",
    "/Applications/LibreOffice.app/Contents/MacOS/soffice",
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
)


def find_soffice() -> str | None:
    if os.environ.get("PROPOSAL_MASTER_NO_RENDER"):
        return None
    for name in CANDIDATES:
        found = shutil.which(name)
        if found:
            return found
    return None


def to_pdf(docx: Path, folder: Path, timeout: int = 120) -> Path | None:
    """Convert to PDF with bookmarks. Returns None when that is not possible."""
    soffice = find_soffice()
    if soffice is None:
        return None
    with tempfile.TemporaryDirectory(prefix="pma-lo-") as profile:
        command = [soffice, f"-env:UserInstallation={Path(profile).as_uri()}", "--headless", "--norestore",
                   "--convert-to", 'pdf:writer_pdf_Export:{"ExportBookmarks":{"type":"boolean","value":"true"}}',
                   "--outdir", str(folder), str(docx)]
        try:
            subprocess.run(command, check=True, timeout=timeout, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (subprocess.SubprocessError, OSError):
            return None
    pdf = Path(folder) / (Path(docx).stem + ".pdf")
    return pdf if pdf.is_file() else None


def outline_pages(pdf: Path) -> list[str] | None:
    """Displayed page label of every PDF bookmark, in reading order."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(pdf))
        pages: list[int] = []

        def walk(nodes):
            for node in nodes:
                if isinstance(node, list):
                    walk(node)
                else:
                    pages.append(reader.get_destination_page_number(node))
        walk(reader.outline)
        return [str(page) for page in pages]
    except Exception:  # any reader problem only costs the prefilled numbers
        return None


def page_texts(pdf: Path) -> list[str]:
    from pypdf import PdfReader
    return [page.extract_text() or "" for page in PdfReader(str(pdf)).pages]


def to_png(pdf: Path, folder: Path, dpi: int = 60) -> list[Path]:
    """Page images for a visual check; needs Poppler's pdftoppm."""
    tool = shutil.which("pdftoppm")
    if tool is None:
        return []
    subprocess.run([tool, "-r", str(dpi), "-png", str(pdf), str(Path(folder) / Path(pdf).stem)], check=True,
                   timeout=120, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return sorted(Path(folder).glob(Path(pdf).stem + "-*.png"))
