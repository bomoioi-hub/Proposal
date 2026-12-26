"""A job: one JSON file that describes every document to produce.

It merges the saved identity, computes the budget once, and provides the
values and directives that all documents share. Because each figure and name
has a single source, the documents cannot disagree with one another.
"""
from __future__ import annotations

import re
from pathlib import Path

import profile_manager
from common import (SkillError, check_image, format_date, labels, load_json, placeholder, resolve_inside,
                    safe_filename)
from docx_engine import Engine
from financial_calculator import Budget, dec, format_money

TYPES = ("proposal", "offering", "letter", "budget", "document")
INLINE = re.compile(r"\{\{\s*([a-z_]+(?:\.[a-z0-9_]+)+|date)\s*\}\}")
KNOWN = {"mode", "output_dir", "theme", "language", "date", "place", "provider", "use_identity", "client", "project",
         "budget", "packages", "timeline", "documents", "labels", "toc_depth", "numbering", "title", "subtitle", "cover"}

SCHEMA = {
    "mode": "separate | combined", "output_dir": "output", "theme": "corporate | academic | executive",
    "language": "id | en | ms | other code (then give labels)", "date": "YYYY-MM-DD", "place": "Medan",
    "use_identity": True,
    "provider": {"company": "", "tagline": "", "address": "", "email": "", "phone": "", "website": "",
                 "logo": "logo.png", "color": "#1B3A5C", "signer": {"name": "", "position": ""}},
    "client": {"name": "PT ABC", "recipient": "", "position": "Direktur Utama", "address": ["line 1", "line 2"]},
    "project": {"title": "", "subtitle": ""},
    "budget": "budget object or 'budget.json'; format: financial_calculator.py --schema",
    "packages": [{"name": "Standard", "price": "number, 'budget' for the calculated total, or empty", "features": {"Scope": "text, true or false"}, "recommended": False}],
    "timeline": {"unit": "Bulan", "count": 4, "items": [{"name": "Analisis", "start": 1, "end": 1}]},
    "documents": [
        {"type": "proposal", "kind": "application", "content_file": "proposal.md", "title": "", "cover": True, "toc": True},
        {"type": "letter", "kind": "cover", "content_file": "letter.md", "subject": "", "number": "", "attachment": "",
         "salutation": "", "closing": "", "cc": [], "client": "optional other recipient"},
        {"type": "offering", "kind": "standard", "content_file": "offering.md"},
        {"type": "budget", "content": "optional Markdown before and after {{budget}}"},
        {"type": "document", "kind": "executive-summary | technical-spec | implementation-plan | supporting", "content_file": "x.md"},
    ],
}


class Job:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.folder = self.path.parent
        self.spec = load_json(self.path)
        unknown = set(self.spec) - KNOWN
        if unknown:
            raise SkillError(f"Unknown job field(s): {', '.join(sorted(unknown))}. See generate_docx.py --schema.")
        self.language = str(self.spec.get("language", "id")).lower()
        self.overrides = self.spec.get("labels") or {}
        self.t = labels(self.language, self.overrides)
        self.mode = self.spec.get("mode", "separate")
        if self.mode not in ("separate", "combined"):
            raise SkillError("mode must be 'separate' or 'combined'.")
        self.date = format_date(self.spec.get("date"), self.language, self.overrides)
        self.client = dict(self.spec.get("client") or {})
        self.project = dict(self.spec.get("project") or {})
        self.provider, self.logo = self._provider()
        self.budget = self._budget()
        self.documents = self._documents()

    # ------------------------------------------------------------- reading
    def missing(self, key: str) -> str:
        return placeholder(self.t[f"ph_{key}"], self.language)

    def _provider(self):
        saved = profile_manager.load_identity() if self.spec.get("use_identity", True) else {}
        given = {k: v for k, v in (self.spec.get("provider") or {}).items() if v not in ("", None, {})}
        provider = {**saved, **given}
        provider["signer"] = {**(saved.get("signer") or {}), **(given.get("signer") or {})}
        logo = None
        if given.get("logo"):
            logo = check_image(resolve_inside(self.folder, given["logo"]))
        elif saved.get("logo"):
            logo = check_image(resolve_inside(profile_manager.home(), saved["logo"]))
        return provider, logo

    def _budget(self):
        spec = self.spec.get("budget")
        if not spec:
            return None
        if isinstance(spec, str):
            spec = load_json(resolve_inside(self.folder, spec))
        return Budget(spec)

    def _documents(self) -> list[dict]:
        documents = self.spec.get("documents")
        if not isinstance(documents, list) or not documents:
            raise SkillError("The job needs a non-empty 'documents' list.")
        for index, doc in enumerate(documents, 1):
            if doc.get("type") not in TYPES:
                raise SkillError(f"Document {index}: type must be one of {', '.join(TYPES)}.")
        return documents

    def body(self, doc: dict) -> str:
        """Markdown of a document with inline values filled in."""
        if doc.get("content_file"):
            path = resolve_inside(self.folder, doc["content_file"])
            if not path.is_file():
                raise SkillError(f"Content file not found: {doc['content_file']}")
            text = path.read_text(encoding="utf-8-sig")
        else:
            content = doc.get("content", "")
            text = "\n".join(content) if isinstance(content, list) else str(content)
        values = self.values()

        def replace(match):
            if match[1] not in values:
                raise SkillError(f"Unknown value {{{{{match[1]}}}}}. Available: {', '.join(sorted(values))}")
            return values[match[1]]
        return INLINE.sub(replace, text)

    def values(self) -> dict[str, str]:
        client, provider, signer = self.client, self.provider, self.provider["signer"]
        values = {
            "date": self.date,
            "client.name": client.get("name") or self.missing("client"),
            "client.recipient": client.get("recipient") or self.missing("recipient"),
            "client.position": client.get("position") or self.missing("position"),
            "provider.company": provider.get("company") or self.missing("company"),
            "signer.name": signer.get("name") or self.missing("signer"),
            "signer.position": signer.get("position") or self.missing("signer_position"),
            "project.title": self.title(),
        }
        if self.budget:
            money = lambda amount: self.budget.fmt(amount, self.language)
            values.update({
                "budget.total": money(self.budget.total), "budget.subtotal": money(self.budget.subtotal),
                "budget.discount": money(self.budget.discount), "budget.net": money(self.budget.net),
                "budget.tax": money(sum(t["amount"] for t in self.budget.taxes)),
                "budget.total_words": self.t.get("total_words") or self.budget.in_words(self.language)})
            for index, term in enumerate(self.budget.terms, 1):
                values[f"term.{index}"] = money(term["amount"])
            for index, category in enumerate(self.budget.categories, 1):
                values[f"category.{index}"] = money(category["amount"])
        return values

    def title(self) -> str:
        return self.project.get("title") or self.spec.get("title") or placeholder(
            {"id": "judul proyek", "ms": "tajuk projek"}.get(self.language[:2], "project title"), self.language)

    def package_price(self, package: dict):
        """A number, None, or "budget" for the calculated total."""
        price = package.get("price")
        if price != "budget":
            return price
        if not self.budget:
            raise SkillError(f"Package '{package.get('name')}' has price 'budget', but the job has no budget.")
        return self.budget.total

    def packages(self) -> list[dict]:
        currency = self.budget.currency if self.budget else "IDR"
        result = []
        for package in self.spec.get("packages") or []:
            features = package.get("features") or {}
            if isinstance(features, list):
                features = {name: True for name in features}
            price = self.package_price(package)
            shown = (self.missing("price") if price in (None, "") else
                     format_money(dec(price, f"Price of {package.get('name')}"), currency, self.language))
            result.append({"name": str(package.get("name", "")), "features": features, "price": shown,
                           "recommended": bool(package.get("recommended"))})
        return result

    def directives(self, engine: Engine) -> dict:
        provider, client, t = self.provider, self.client, self.t

        def need(value, name):
            if not value:
                raise SkillError(f"{{{{{name}}}}} is used, but the job has no '{name}' data.")
            return value

        address = client.get("address") or ""
        return {
            "budget": lambda: engine.budget_table(need(self.budget, "budget")),
            "payment_terms": lambda: engine.payment_table(need(self.budget, "budget")),
            "packages": lambda: engine.packages_table(need(self.packages(), "packages")),
            "timeline": lambda: engine.timeline_table(need(self.spec.get("timeline"), "timeline")),
            "provider": lambda: engine.facts([
                (t["company"], provider.get("company") or self.missing("company")), (t["address"], provider.get("address", "")),
                (t["phone"], provider.get("phone", "")), (t["email"], provider.get("email", "")),
                (t["website"], provider.get("website", ""))]),
            "client": lambda: engine.facts([
                (t["company"], client.get("name") or self.missing("client")), (t["recipient"], client.get("recipient", "")),
                (t["position"], client.get("position", "")),
                (t["address"], ", ".join(address) if isinstance(address, list) else address)]),
        }

    # ------------------------------------------------------------- engines
    def engine(self, doc: dict | None = None) -> Engine:
        doc = doc or {}
        theme = doc.get("theme") or self.spec.get("theme") or self.provider.get("theme") or "corporate"
        numbering = doc.get("numbering") or self.spec.get("numbering") or ""
        if not numbering and self.mode == "combined":
            numbering = "decimal"  # parts take level one, so chapters would clash
        elif not numbering and doc.get("type") == "budget":
            numbering = "none"  # a budget sheet has one or two headings
        return Engine(theme, self.language, self.overrides, self.provider.get("color", ""), numbering,
                      doc.get("toc_depth") or self.spec.get("toc_depth") or 2, self.folder)

    def cover_parties(self) -> dict:
        client, provider, signer = self.client, self.provider, self.provider["signer"]
        role = ", ".join(x for x in (client.get("recipient"), client.get("position")) if x)
        return {"prepared_for": [client.get("name") or self.missing("client"), role],
                "prepared_by": [provider.get("company") or self.missing("company"), signer.get("name", "")],
                "date": self.date, "logo": self.logo, "tagline": provider.get("tagline", "")}

    def file_name(self, index: int, label: str) -> str:
        client = self.client.get("name", "")
        return safe_filename(f"{index:02d} {label} {client}") + ".docx"
