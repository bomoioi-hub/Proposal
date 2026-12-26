#!/usr/bin/env python3
"""Local profiles: company identity and reusable writing styles.

Everything is plain JSON or Markdown in ~/.proposal-master-ai (or in the
folder named by PROPOSAL_MASTER_HOME). Nothing leaves the computer.

  python profile_manager.py status
  python profile_manager.py identity set company="PT Contoh" email=a@b.id signer.name="..." logo=logo.png
  python profile_manager.py identity show | clear
  python profile_manager.py style list | show NAME | compare A B
  python profile_manager.py style create NAME --from traits.json [--metrics metrics.json]
  python profile_manager.py style edit NAME diction="..." rules="..."
  python profile_manager.py style rename OLD NEW | delete NAME | apply NAME [--default]
  python profile_manager.py storage off | on [--purge]
  python profile_manager.py export FILE | import FILE
"""
from __future__ import annotations

import argparse
import base64
import datetime as _dt
import os
import re
import shutil
from pathlib import Path

from common import SKILL_ROOT, SkillError, check_image, emit, load_json, run_cli, write_json, write_text

BUILTIN = SKILL_ROOT / "profiles"
IDENTITY_FIELDS = ("user_name", "company", "tagline", "address", "email", "phone", "website", "color", "logo",
                   "signer.name", "signer.position", "theme", "language", "style")
TRAITS = ("diction", "sentence_length", "paragraph_structure", "formality", "argumentation", "rhetoric",
          "terminology", "opening", "explaining", "closing")
SECRET = re.compile(r"(pass(word|wd|phrase)?|secret|token|api[_-]?key|credential|private[_-]?key)", re.I)
SECRET_VALUE = re.compile(r"(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN)")


def home() -> Path:
    custom = os.environ.get("PROPOSAL_MASTER_HOME")
    return Path(custom).expanduser().resolve() if custom else Path.home() / ".proposal-master-ai"


def storage_enabled() -> bool:
    path = home() / "config.json"
    return not path.is_file() or load_json(path).get("storage", True) is not False


def _need_storage() -> None:
    if not storage_enabled():
        raise SkillError("Profile storage is off. Pass the data in the job file, or run: profile_manager.py storage on")


def _check_secret(key: str, value) -> None:
    if SECRET.search(key) or SECRET_VALUE.search(str(value)):
        raise SkillError(f"'{key}' looks like a password or key. Profiles never store secrets.")


# ----------------------------------------------------------------- identity
def load_identity() -> dict:
    path = home() / "identity.json"
    return load_json(path) if storage_enabled() and path.is_file() else {}


def set_identity(pairs: dict) -> dict:
    _need_storage()
    data = load_identity()
    for key, value in pairs.items():
        _check_secret(key, value)
        if key not in IDENTITY_FIELDS:
            raise SkillError(f"Unknown identity field '{key}'. Fields: {', '.join(IDENTITY_FIELDS)}")
        if key == "color" and value and not re.fullmatch(r"#?[0-9A-Fa-f]{6}", value):
            raise SkillError("color must be a hex value such as #1B3A5C.")
        if key == "logo" and value:
            source = check_image(Path(value).expanduser())
            home().mkdir(parents=True, exist_ok=True)
            target = home() / ("logo" + source.suffix.lower())
            if source.resolve() != target.resolve():
                shutil.copyfile(source, target)
            value = target.name
        if key.startswith("signer."):
            data.setdefault("signer", {})[key.split(".")[1]] = value
        elif value == "":
            data.pop(key, None)
        else:
            data[key] = value
    write_json(home() / "identity.json", data)
    return data


def clear_identity() -> None:
    folder = home()
    for path in [folder / "identity.json", *folder.glob("logo.*")]:
        path.unlink(missing_ok=True)


# ------------------------------------------------------------------- styles
def _slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug or len(slug) > 60:
        raise SkillError("A profile name needs letters or digits, at most 60 characters.")
    return slug


def _style_path(name: str) -> Path:
    return home() / "profiles" / f"{_slug(name)}.md"


def _find(name: str) -> Path:
    for path in (_style_path(name), BUILTIN / f"{_slug(name)}.md"):
        if path.is_file():
            return path
    raise SkillError(f"No style profile '{name}'. Available: {', '.join(list_styles())}")


def list_styles() -> dict[str, str]:
    found = {path.stem: "built-in" for path in sorted(BUILTIN.glob("*.md"))}
    found.update({path.stem: "yours" for path in sorted((home() / "profiles").glob("*.md"))})
    return found


def dump_style(data: dict) -> str:
    lines = [f"# {data['name']}", ""]
    for key in ("language", "updated"):
        if data.get(key):
            lines.append(f"- {key}: {data[key]}")
    lines += ["", "## Traits", ""]
    lines += [f"- {key}: {data['traits'][key]}" for key in TRAITS if data["traits"].get(key)]
    if data.get("rules"):
        lines += ["", "## Rules", "", str(data["rules"]).strip()]
    if data.get("metrics"):
        lines += ["", "## Metrics", ""] + [f"- {key}: {value}" for key, value in data["metrics"].items()]
    return "\n".join(lines) + "\n"


def parse_style(text: str, name: str = "") -> dict:
    data = {"name": name, "language": "", "updated": "", "traits": {}, "rules": "", "metrics": {}}
    section, rules = "", []
    for line in text.splitlines():
        if line.startswith("# "):
            data["name"] = line[2:].strip()
        elif line.startswith("## "):
            section = line[3:].strip().lower()
        elif section == "rules":
            rules.append(line)
        elif match := re.match(r"-\s*([a-z_]+)\s*:\s*(.+)", line):
            key, value = match[1], match[2].strip()
            if section == "traits":
                data["traits"][key] = value
            elif section == "metrics":
                data["metrics"][key] = value
            elif key in ("language", "updated"):
                data[key] = value
    data["rules"] = "\n".join(rules).strip()
    return data


def load_style(name: str) -> dict:
    path = _find(name)
    return parse_style(path.read_text(encoding="utf-8"), path.stem)


def _clean(value) -> str:
    return re.sub(r"\s+", " ", str(value)).strip()


def save_style(name: str, traits: dict, rules="", metrics=None, language="", replace=False) -> Path:
    _need_storage()
    path = _style_path(name)
    if path.exists() and not replace:
        raise SkillError(f"Profile '{path.stem}' already exists. Use 'style edit', or delete it first.")
    unknown = set(traits) - set(TRAITS)
    if unknown:
        raise SkillError(f"Unknown trait(s): {', '.join(sorted(unknown))}. Traits: {', '.join(TRAITS)}")
    if not any(traits.values()):
        raise SkillError("A style profile needs at least one trait.")
    for key, value in traits.items():
        if len(str(value)) > 600:  # a trait is a description, not a copy of the sample
            raise SkillError(f"Trait '{key}' is longer than 600 characters. Describe the style; do not paste the sample.")
    write_text(path, dump_style({"name": name, "language": language, "updated": _dt.date.today().isoformat(),
                                 "traits": {k: _clean(v) for k, v in traits.items()}, "rules": rules,
                                 "metrics": {k: _clean(v) for k, v in (metrics or {}).items()
                                             if isinstance(v, (int, float, str))}}))
    return path


def edit_style(name: str, changes: dict) -> Path:
    data = load_style(name)  # editing a built-in one creates the user's own copy
    for key, value in changes.items():
        if key in TRAITS:
            data["traits"][key] = value
        elif key in ("rules", "language"):
            data[key] = value
        else:
            raise SkillError(f"Unknown field '{key}'. Fields: {', '.join((*TRAITS, 'rules', 'language'))}")
    return save_style(name, data["traits"], data["rules"], data["metrics"], data["language"], replace=True)


def rename_style(old: str, new: str) -> Path:
    _need_storage()
    source, target = _style_path(old), _style_path(new)
    if not source.is_file():
        raise SkillError(f"'{old}' is not one of your own profiles, so it cannot be renamed.")
    if target.exists():
        raise SkillError(f"Profile '{target.stem}' already exists.")
    data = parse_style(source.read_text(encoding="utf-8"))
    data["name"] = new
    write_text(target, dump_style(data))
    source.unlink()
    return target


def delete_style(name: str) -> None:
    path = _style_path(name)
    if not path.is_file():
        raise SkillError(f"'{name}' is not one of your own profiles. Built-in profiles stay available.")
    path.unlink()


def compare_styles(first: str, second: str) -> dict:
    a, b = load_style(first), load_style(second)
    result = {"same": [], "different": {}}
    for group in ("traits", "metrics"):
        for key in dict.fromkeys([*a[group], *b[group]]):
            left, right = a[group].get(key, "-"), b[group].get(key, "-")
            if left == right:
                result["same"].append(key)
            else:
                result["different"][key] = {first: left, second: right}
    return result


# ----------------------------------------------------------------- transfer
def export_all(path: Path) -> None:
    identity = load_identity()
    bundle = {"format": "proposal-master-ai/1", "identity": identity,
              "profiles": {p.stem: p.read_text(encoding="utf-8") for p in sorted((home() / "profiles").glob("*.md"))}}
    if identity.get("logo"):
        logo = home() / identity["logo"]
        if logo.is_file():
            bundle["logo"] = {"name": logo.name, "data": base64.b64encode(logo.read_bytes()).decode("ascii")}
    write_json(path, bundle)


def import_all(path: Path) -> dict:
    _need_storage()
    bundle = load_json(path)
    if bundle.get("format") != "proposal-master-ai/1":
        raise SkillError("This is not a Proposal Master AI export file.")
    identity = bundle.get("identity") or {}
    flat = {k: v for k, v in identity.items() if k not in ("signer", "logo")}
    flat.update({f"signer.{k}": v for k, v in (identity.get("signer") or {}).items()})
    if flat:
        set_identity(flat)
    logo = bundle.get("logo")
    if logo:
        suffix = Path(str(logo.get("name", ""))).suffix.lower()
        home().mkdir(parents=True, exist_ok=True)
        temp = home() / f"import{suffix}"
        try:
            temp.write_bytes(base64.b64decode(logo.get("data", "")))
            set_identity({"logo": str(temp)})
        finally:
            temp.unlink(missing_ok=True)
    for name, text in (bundle.get("profiles") or {}).items():
        data = parse_style(str(text), name)
        save_style(name, data["traits"], data["rules"], data["metrics"], data["language"], replace=True)
    return {"identity": sorted(flat), "profiles": sorted(bundle.get("profiles") or {})}


# ---------------------------------------------------------------------- CLI
def _pairs(values: list[str]) -> dict:
    pairs = {}
    for value in values:
        if "=" not in value:
            raise SkillError(f"Expected field=value, got '{value}'.")
        key, _, content = value.partition("=")
        pairs[key.strip()] = content.strip()
    return pairs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("area", choices=("status", "identity", "style", "storage", "export", "import"))
    parser.add_argument("action", nargs="?", default="")
    parser.add_argument("values", nargs="*")
    parser.add_argument("--from", dest="source", help="JSON file with the traits (and optional rules, language)")
    parser.add_argument("--metrics", help="JSON output of writing_style_analyzer.py")
    parser.add_argument("--default", action="store_true", help="use this style from now on")
    parser.add_argument("--purge", action="store_true", help="with 'storage off': delete what is stored")
    args = parser.parse_args()
    area, action, values = args.area, args.action, args.values

    def names(count):
        if len(values) != count:
            raise SkillError(f"'{area} {action}' needs {count} name(s).")
        return values

    if area == "status":
        identity = load_identity()
        emit({"storage": storage_enabled(), "folder": str(home()), "identity": identity or None,
              "styles": list_styles()})
    elif area == "storage" and action in ("on", "off"):
        write_json(home() / "config.json", {"storage": action == "on"})
        if action == "off" and args.purge:
            clear_identity()
            for path in (home() / "profiles").glob("*.md"):
                path.unlink()
        print(f"Profile storage is {action}.")
    elif area == "identity" and action == "show":
        emit(load_identity())
    elif area == "identity" and action == "set":
        emit(set_identity(_pairs(values)))
    elif area == "identity" and action == "clear":
        clear_identity()
        print("Identity cleared.")
    elif area == "style" and action == "list":
        emit(list_styles())
    elif area == "style" and action == "show":
        print(dump_style(load_style(names(1)[0])))
    elif area == "style" and action == "create":
        if not args.source:
            raise SkillError("style create needs --from traits.json")
        data = load_json(args.source)
        metrics = load_json(args.metrics).get("metrics", {}) if args.metrics else data.get("metrics")
        traits = data.get("traits") or {k: v for k, v in data.items() if k in TRAITS}
        print(f"Saved {save_style(names(1)[0], traits, data.get('rules', ''), metrics, data.get('language', ''))}")
    elif area == "style" and action == "edit":
        if len(values) < 2:
            raise SkillError("style edit needs a name and field=value pairs.")
        print(f"Saved {edit_style(values[0], _pairs(values[1:]))}")
    elif area == "style" and action == "rename":
        print(f"Renamed to {rename_style(*names(2)).stem}")
    elif area == "style" and action == "delete":
        delete_style(names(1)[0])
        print("Deleted.")
    elif area == "style" and action == "apply":
        data = load_style(names(1)[0])
        if args.default:
            set_identity({"style": _slug(values[0])})
        print("Write in this style:")
        for key, value in data["traits"].items():
            print(f"- {key}: {value}")
        if data["rules"]:
            print(data["rules"])
    elif area == "style" and action == "compare":
        emit(compare_styles(*names(2)))
    elif area == "export" and action:
        export_all(Path(action))
        print(f"Exported to {action}. The file holds your contact details; keep it private.")
    elif area == "import" and action:
        emit(import_all(Path(action)))
    else:
        parser.error(f"unknown command: {area} {action}".strip())
    return 0


if __name__ == "__main__":
    run_cli(main)
