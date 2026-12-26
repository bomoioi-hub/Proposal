"""Shared helpers: safe paths, JSON, localisation, dates.

Standard library only. No network access, no shell execution.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = SKILL_ROOT / "templates"
MAX_INPUT_BYTES = 50 * 1024 * 1024
IMAGE_TYPES = {".png": b"\x89PNG", ".jpg": b"\xff\xd8", ".jpeg": b"\xff\xd8", ".gif": b"GIF8"}
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)),
             *(f"lpt{i}" for i in range(1, 10))}


class SkillError(Exception):
    """An expected problem with a message the user can act on."""


# --------------------------------------------------------------------- paths
def safe_filename(name: str, default: str = "document", limit: int = 80) -> str:
    """Turn arbitrary text into a portable file name with no path parts."""
    text = unicodedata.normalize("NFKC", str(name or ""))
    text = re.sub(r"[^\w\s.-]", " ", text, flags=re.UNICODE)
    text = re.sub(r"[\s_]+", "_", text).strip("._- ")
    text = re.sub(r"\.{2,}", ".", text)[:limit].rstrip("._- ")
    if not text:
        text = default
    if text.split(".")[0].lower() in _RESERVED:
        text = "_" + text
    return text


def resolve_inside(base: Path, relative: str) -> Path:
    """Resolve `relative` under `base`, refusing anything that escapes it."""
    base = Path(base).resolve()
    if not isinstance(relative, str) or not relative.strip() or "\x00" in relative:
        raise SkillError("Empty or invalid path.")
    target = (base / relative).resolve()
    if target != base and base not in target.parents:
        raise SkillError(f"Path is outside the allowed folder: {relative}")
    return target


def check_image(path: Path) -> Path:
    path = Path(path)
    magic = IMAGE_TYPES.get(path.suffix.lower())
    if magic is None:
        raise SkillError(f"Unsupported image type: {path.name} (use PNG, JPG or GIF)")
    if not path.is_file():
        raise SkillError(f"Image not found: {path.name}")
    if path.stat().st_size > MAX_INPUT_BYTES:
        raise SkillError(f"Image is too large: {path.name}")
    with path.open("rb") as handle:
        if not handle.read(8).startswith(magic):
            raise SkillError(f"File content does not match its extension: {path.name}")
    return path


# ---------------------------------------------------------------------- JSON
def load_json(path) -> dict:
    path = Path(path)
    if not path.is_file():
        raise SkillError(f"File not found: {path}")
    if path.stat().st_size > MAX_INPUT_BYTES:
        raise SkillError(f"File is too large: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise SkillError(f"Invalid JSON in {path.name}: {exc}") from exc
    if not isinstance(data, dict):
        raise SkillError(f"{path.name} must contain a JSON object.")
    return data


def write_text(path, text: str) -> None:
    """Write atomically so that an interrupted run never leaves half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(text, encoding="utf-8")
    os.replace(temp, path)


def write_json(path, data) -> None:
    write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def emit(data) -> None:
    """Print compact JSON: short output keeps Claude's context small."""
    print(json.dumps(data, ensure_ascii=False, indent=1))


def run_cli(main) -> None:
    """Run a CLI entry point, turning expected errors into one clear line."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        sys.exit(main() or 0)
    except SkillError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)


# -------------------------------------------------------------- localisation
_LABELS = None


def labels(language: str, overrides: dict | None = None) -> dict:
    """UI strings for a language. Unknown languages start from English and
    take translations from `overrides` (the job's "labels" object)."""
    global _LABELS
    if _LABELS is None:
        _LABELS = load_json(TEMPLATES / "labels.json")
    code = (language or "id").lower().split("-")[0]
    merged = dict(_LABELS["en"])
    merged.update(_LABELS.get(code, {}))
    merged.update(overrides or {})
    return merged


def placeholder(label: str, language: str = "id") -> str:
    word = {"id": "ISI", "ms": "ISI"}.get((language or "id")[:2].lower(), "FILL IN")
    return f"[{word}: {label}]"


PLACEHOLDER_RE = re.compile(r"\[(?:ISI|FILL IN):[^\]]+\]")


def parse_date(value) -> _dt.date:
    if not value:
        return _dt.date.today()
    try:
        return _dt.date.fromisoformat(str(value))
    except ValueError as exc:
        raise SkillError(f"Invalid date '{value}'. Use YYYY-MM-DD.") from exc


def format_date(value, language: str = "id", overrides: dict | None = None) -> str:
    date = parse_date(value)
    months = labels(language, overrides)["months"]
    return f"{date.day} {months[date.month - 1]} {date.year}"
