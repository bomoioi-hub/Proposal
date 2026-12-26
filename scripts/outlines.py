"""Prints one outline at a time, so Claude never loads the whole catalogue."""
from __future__ import annotations

import argparse

from common import TEMPLATES, SkillError, load_json


def catalogue(group: str) -> dict:
    return load_json(TEMPLATES / "outlines.json")[group]


def kind_info(group: str, kind: str) -> list:
    kinds = catalogue(group)
    if kind not in kinds:
        raise SkillError(f"Unknown {group} kind '{kind}'. Available: {', '.join(kinds)}")
    return kinds[kind]


def kind_name(group: str, kind: str, language: str) -> str:
    info = kind_info(group, kind)
    return info[0] if language[:2] == "id" else info[1]


def outline_text(group: str, kind: str, language: str = "id") -> str:
    info = kind_info(group, kind)
    column = 0 if language[:2] == "id" else 1
    if group == "letter":
        return f"{info[column]}\nSubject: {info[2 + column]}\nContent: {info[4]}"
    sections = load_json(TEMPLATES / "outlines.json")["sections"]
    lines = [f"{info[column]} | tone: {info[2]}"]
    for name in info[3].split():
        lines.append(f"# {sections[name][column]} -- {sections[name][2]}")
    return "\n".join(lines)


def cli(group: str, description: str, build) -> int:
    """Shared command line of generate_proposal / _offering / _letter."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("job", nargs="?", help=f"job JSON; only its {group} documents are built")
    parser.add_argument("--outline", metavar="KIND", help="print the suggested structure of one kind")
    parser.add_argument("--lang", default="id", help="outline language: id or en")
    parser.add_argument("--list", action="store_true", help="list the kinds")
    parser.add_argument("--overwrite", action="store_true", help="replace existing output files")
    args = parser.parse_args()
    if args.list:
        for kind, info in catalogue(group).items():
            print(f"{kind}: {info[0]} / {info[1]}")
        return 0
    if args.outline:
        print(outline_text(group, args.outline, args.lang))
        return 0
    if not args.job:
        parser.error("give a job file, --outline KIND or --list")
    return build(args.job, only=group, overwrite=args.overwrite)
