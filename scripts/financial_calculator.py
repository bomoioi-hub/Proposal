#!/usr/bin/env python3
"""Deterministic budget calculator (RAB). Uses Decimal, never floats.

Usage:
  python financial_calculator.py budget.json          # calculate and print
  python financial_calculator.py budget.json --brief  # totals only
  python financial_calculator.py --schema             # input format

Two pricing methods, which cannot be mixed in one budget:
  * "unit_price" on every item: the total is calculated bottom-up.
  * "weight" on every item plus "target_total": the calculator allocates a
    known project value so that the final total matches it exactly.
"""
from __future__ import annotations

import argparse
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, InvalidOperation

from common import SkillError, emit, load_json, run_cli

CURRENCIES = {  # code: (minor digits, symbol for Indonesian, symbol elsewhere)
    "IDR": (0, "Rp", "IDR "), "USD": (2, "US$", "US$"), "MYR": (2, "RM", "RM"),
    "SGD": (2, "S$", "S$"), "EUR": (2, "€", "€"), "GBP": (2, "£", "£"),
    "AUD": (2, "A$", "A$"), "JPY": (0, "¥", "¥"),
}
CATEGORIES = ("labor", "operational", "material", "transport", "other")
STATUSES = ("estimate", "client_provided", "verified")
TAX_STATUSES = ("included", "excluded", "exempt", "unknown")

SCHEMA = {
    "currency": "IDR", "price_status": "estimate | client_provided | verified",
    "items": [{"category": "labor | operational | material | transport | other | any text",
               "name": "Backend developer", "qty": 4, "unit": "person-month",
               "unit_price": 9000000, "weight": "instead of unit_price, with target_total",
               "source": "required when price_status is verified"}],
    "target_total": "optional, final total to match (needs weight on every item)",
    "price_step": "optional, rounding step for allocated unit prices, default 1000 for IDR",
    "fees": [{"name": "Contingency", "percent": 5}],
    "discount": {"percent": 5, "amount": "or a fixed amount"},
    "taxes": [{"name": "PPN", "percent": 12, "base": "11/12 (optional share of the net)"}],
    "tax_status": "included | excluded | exempt | unknown (when taxes is empty)",
    "payment_terms": [{"name": "Down payment", "percent": 30, "due": "On contract signature"}],
}


def dec(value, field: str, minimum: Decimal | None = Decimal(0)) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise SkillError(f"{field} must be a number.")
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise SkillError(f"{field} must be a plain number without separators, got '{value}'.") from exc
    if not number.is_finite():
        raise SkillError(f"{field} must be finite.")
    if minimum is not None and number < minimum:
        raise SkillError(f"{field} must be at least {minimum}.")
    return number


def ratio(value, field: str) -> Decimal:
    """Accept 0.5, "1/2" or "11/12"."""
    if isinstance(value, str) and value.count("/") == 1:
        top, bottom = value.split("/")
        divisor = dec(bottom.strip(), field)
        if divisor == 0:
            raise SkillError(f"{field} has a zero denominator.")
        return dec(top.strip(), field) / divisor
    return dec(value, field)


def percent(value, field: str) -> Decimal:
    number = dec(value, field)
    if number > 100:
        raise SkillError(f"{field} cannot exceed 100 percent.")
    return number


class Budget:
    """A calculated budget. All money values are Decimals in currency units."""

    def __init__(self, spec: dict):
        self.spec = spec
        self.currency = str(spec.get("currency", "IDR")).upper()
        if self.currency not in CURRENCIES:
            raise SkillError(f"Unknown currency {self.currency}. Known: {', '.join(CURRENCIES)}")
        self.quantum = Decimal(1).scaleb(-CURRENCIES[self.currency][0])
        self.price_status = spec.get("price_status", "estimate")
        if self.price_status not in STATUSES:
            raise SkillError(f"price_status must be one of {', '.join(STATUSES)}.")
        self.tax_status = spec.get("tax_status", "unknown")
        if self.tax_status not in TAX_STATUSES:
            raise SkillError(f"tax_status must be one of {', '.join(TAX_STATUSES)}.")
        self.adjustment = Decimal(0)
        self.items = self._read_items()
        if spec.get("target_total") is not None:
            self._allocate(self.money(dec(spec["target_total"], "target_total")))
        self._calculate()
        self._terms()
        self.verify()

    # ------------------------------------------------------------- reading
    def money(self, value: Decimal) -> Decimal:
        return value.quantize(self.quantum, ROUND_HALF_UP)

    def _read_items(self) -> list[dict]:
        raw = self.spec.get("items")
        if not isinstance(raw, list) or not raw:
            raise SkillError("The budget needs at least one item.")
        weighted = self.spec.get("target_total") is not None
        items = []
        for index, item in enumerate(raw, 1):
            where = f"Item {index}"
            if not isinstance(item, dict) or not str(item.get("name", "")).strip():
                raise SkillError(f"{where} needs a name.")
            where += f" ({item['name']})"
            qty = dec(item.get("qty", 1), f"{where}: qty")
            if qty == 0:
                raise SkillError(f"{where}: qty must be above zero.")
            row = {"category": str(item.get("category") or "other"), "name": str(item["name"]),
                   "qty": qty, "unit": str(item.get("unit", "")), "source": str(item.get("source", ""))}
            if weighted:
                if "weight" not in item or "unit_price" in item:
                    raise SkillError(f"{where}: with target_total, give weight and no unit_price.")
                row["weight"] = dec(item["weight"], f"{where}: weight")
            else:
                if "unit_price" not in item:
                    raise SkillError(f"{where}: unit_price is missing.")
                row["unit_price"] = self.money(dec(item["unit_price"], f"{where}: unit_price"))
            if self.price_status == "verified" and not row["source"]:
                raise SkillError(f"{where}: price_status 'verified' needs a source for every item.")
            if "subtotal" in item and not weighted:
                claimed = dec(item["subtotal"], f"{where}: subtotal")
                if claimed != self.money(qty * row["unit_price"]):
                    raise SkillError(f"{where}: stated subtotal {claimed} does not equal qty x unit price "
                                     f"({self.money(qty * row['unit_price'])}).")
            items.append(row)
        return items

    # --------------------------------------------------------- calculation
    def _chain(self, subtotal: Decimal) -> dict:
        """Everything that follows from the subtotal, in display order."""
        discount_spec = self.spec.get("discount") or {}
        if "percent" in discount_spec and "amount" in discount_spec:
            raise SkillError("Give the discount as percent or amount, not both.")
        if "percent" in discount_spec:
            discount = self.money(subtotal * percent(discount_spec["percent"], "discount") / 100)
        else:
            discount = self.money(dec(discount_spec.get("amount", 0), "discount"))
        fees = [{"name": str(fee.get("name", "Fee")), "percent": percent(fee.get("percent"), "fee"),
                 "amount": self.money((subtotal - discount) * percent(fee.get("percent"), "fee") / 100)}
                for fee in self.spec.get("fees") or []]
        net = subtotal - discount + sum((fee["amount"] for fee in fees), Decimal(0))
        taxes = []
        for tax in self.spec.get("taxes") or []:
            rate = percent(tax.get("percent"), "tax")
            base = ratio(tax.get("base", 1), "tax base")
            taxes.append({"name": str(tax.get("name", "Tax")), "percent": rate, "base": str(tax.get("base", "")),
                          "amount": self.money(net * base * rate / 100)})
        total = net + sum((tax["amount"] for tax in taxes), Decimal(0))
        return {"subtotal": subtotal, "discount": discount, "fees": fees, "net": net,
                "taxes": taxes, "total": total}

    def _allocate(self, target: Decimal) -> None:
        """Find the subtotal whose chain gives `target`, then split it by weight."""
        weight_sum = sum((item["weight"] for item in self.items), Decimal(0))
        if weight_sum <= 0 or target <= 0:
            raise SkillError("target_total and the sum of weights must be above zero.")
        low, high = 0, int(target / self.quantum) * 200 + 100
        while low < high:  # smallest subtotal whose total reaches the target
            middle = (low + high) // 2
            if self._chain(middle * self.quantum)["total"] >= target:
                high = middle
            else:
                low = middle + 1
        subtotal = low * self.quantum
        reached = self._chain(subtotal)["total"]
        if reached > target and subtotal > 0:  # tax rounding can skip a value
            subtotal -= self.quantum
            reached = self._chain(subtotal)["total"]
        self.adjustment = target - reached
        if abs(self.adjustment) > 5 * self.quantum:
            raise SkillError("target_total cannot be reached with this discount, fee and tax setup.")

        step = dec(self.spec.get("price_step", 1000 if self.currency == "IDR" else 1), "price_step")
        if step <= 0:
            raise SkillError("price_step must be above zero.")
        used = Decimal(0)
        for item in self.items:
            share = subtotal * item["weight"] / weight_sum
            price = (share / item["qty"] / step).to_integral_value(ROUND_DOWN) * step
            if price == 0 and item["weight"] > 0:
                price = (share / item["qty"]).quantize(self.quantum, ROUND_DOWN)
            item["unit_price"] = price
            used += self.money(price * item["qty"])
        rest = subtotal - used
        # The remainder belongs on a lump-sum line, where it leaves a clean amount.
        singles = [item for item in self.items if item["qty"] == 1 and item["weight"] > 0]
        if rest and not singles:
            raise SkillError("To match target_total exactly, give at least one weighted item qty 1 "
                             "(for example a lump-sum project management line).")
        if rest:
            carrier = max(singles, key=lambda item: item["weight"])
            carrier["unit_price"] += rest

    def _calculate(self) -> None:
        for item in self.items:
            item["amount"] = self.money(item["qty"] * item["unit_price"])
        chain = self._chain(sum((item["amount"] for item in self.items), Decimal(0)))
        if chain["discount"] > chain["subtotal"]:
            raise SkillError("The discount is larger than the subtotal.")
        self.subtotal, self.discount, self.fees = chain["subtotal"], chain["discount"], chain["fees"]
        self.net, self.taxes = chain["net"], chain["taxes"]
        self.total = chain["total"] + self.adjustment
        if self.taxes:
            self.tax_status = "included"
        order = [name for name in CATEGORIES if any(i["category"] == name for i in self.items)]
        order += [i["category"] for i in self.items if i["category"] not in CATEGORIES]
        self.categories = []
        for name in dict.fromkeys(order):
            rows = [item for item in self.items if item["category"] == name]
            self.categories.append({"name": name, "items": rows,
                                    "amount": sum((row["amount"] for row in rows), Decimal(0))})

    def _terms(self) -> None:
        raw = self.spec.get("payment_terms") or []
        self.terms = [{"name": str(t.get("name", "")), "percent": percent(t.get("percent"), "payment term"),
                       "due": str(t.get("due", ""))} for t in raw]
        if not self.terms:
            return
        if sum(term["percent"] for term in self.terms) != 100:
            raise SkillError(f"Payment terms add up to {sum(t['percent'] for t in self.terms)}%, not 100%.")
        paid = Decimal(0)
        for term in self.terms[:-1]:
            term["amount"] = self.money(self.total * term["percent"] / 100)
            paid += term["amount"]
        self.terms[-1]["amount"] = self.total - paid

    def verify(self) -> None:
        """Re-add the finished figures along a second route."""
        by_category = sum((c["amount"] for c in self.categories), Decimal(0))
        rebuilt = (by_category - self.discount + sum((f["amount"] for f in self.fees), Decimal(0))
                   + sum((t["amount"] for t in self.taxes), Decimal(0)) + self.adjustment)
        target = self.spec.get("target_total")
        ok = (by_category == self.subtotal and rebuilt == self.total
              and (target is None or self.total == self.money(Decimal(str(target))))
              and (not self.terms or sum(t["amount"] for t in self.terms) == self.total))
        if not ok:
            raise SkillError("Internal arithmetic check failed. Do not use this budget.")

    # -------------------------------------------------------------- output
    def amounts(self) -> set[Decimal]:
        """Every money value a document may legitimately quote."""
        values = {self.subtotal, self.discount, self.net, self.total}
        for group in (self.items, self.categories, self.fees, self.taxes, self.terms):
            values.update(row["amount"] for row in group)
        values.update(item["unit_price"] for item in self.items)
        return values

    def fmt(self, value: Decimal, language: str = "id") -> str:
        return format_money(value, self.currency, language)

    def in_words(self, language: str = "id") -> str:
        return money_in_words(self.total, self.currency, language)

    def as_dict(self, brief: bool = False) -> dict:
        data = {"currency": self.currency, "price_status": self.price_status, "tax_status": self.tax_status,
                "subtotal": str(self.subtotal), "discount": str(self.discount),
                "fees": {f["name"]: str(f["amount"]) for f in self.fees}, "net": str(self.net),
                "taxes": {t["name"]: str(t["amount"]) for t in self.taxes},
                "adjustment": str(self.adjustment), "total": str(self.total),
                "payment_terms": {t["name"]: str(t["amount"]) for t in self.terms}, "verified": True}
        if not brief:
            data["items"] = [{"name": i["name"], "qty": str(i["qty"]), "unit_price": str(i["unit_price"]),
                              "amount": str(i["amount"])} for i in self.items]
        return data


# ---------------------------------------------------------------- formatting
def format_number(value: Decimal, language: str = "id", digits: int | None = None) -> str:
    value = Decimal(value)
    if digits is None:
        text = f"{value:,f}"
        if "." in text:
            text = text.rstrip("0").rstrip(".")
    else:
        text = f"{value:,.{digits}f}"
    if (language or "id")[:2].lower() == "id":
        text = text.translate(str.maketrans(",.", ".,"))
    return text


def format_money(value: Decimal, currency: str = "IDR", language: str = "id") -> str:
    digits, local, other = CURRENCIES[currency]
    symbol = local if (language or "id")[:2].lower() == "id" else other
    sign = "-" if value < 0 else ""
    return f"{sign}{symbol}{format_number(abs(value), language, digits)}"


_ID = ["nol", "satu", "dua", "tiga", "empat", "lima", "enam", "tujuh", "delapan", "sembilan", "sepuluh", "sebelas"]
_EN = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
       "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_EN_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def words_id(n: int) -> str:
    def rest(value):
        return " " + words_id(value) if value else ""
    if n < 12:
        return _ID[n]
    if n < 20:
        return _ID[n - 10] + " belas"
    if n < 100:
        return _ID[n // 10] + " puluh" + rest(n % 10)
    if n < 200:
        return "seratus" + rest(n - 100)
    if n < 1000:
        return _ID[n // 100] + " ratus" + rest(n % 100)
    if n < 2000:
        return "seribu" + rest(n - 1000)
    for size, name in ((10**15, "kuadriliun"), (10**12, "triliun"), (10**9, "miliar"), (10**6, "juta"), (10**3, "ribu")):
        if n >= size:
            return words_id(n // size) + " " + name + rest(n % size)
    raise ValueError(n)


def words_en(n: int) -> str:
    if n < 20:
        return _EN[n]
    if n < 100:
        return _EN_TENS[n // 10] + ("-" + _EN[n % 10] if n % 10 else "")
    if n < 1000:
        return _EN[n // 100] + " hundred" + (" and " + words_en(n % 100) if n % 100 else "")
    for size, name in ((10**15, "quadrillion"), (10**12, "trillion"), (10**9, "billion"), (10**6, "million"), (10**3, "thousand")):
        if n >= size:
            return words_en(n // size) + " " + name + (" " + words_en(n % size) if n % size else "")
    raise ValueError(n)


def money_in_words(value: Decimal, currency: str, language: str) -> str:
    """Whole amounts in Indonesian or English; empty when not supported."""
    code = (language or "id")[:2].lower()
    if value != value.to_integral_value() or value < 0 or value >= 10**18 or code not in ("id", "en"):
        return ""
    names = {"id": {"IDR": "rupiah", "USD": "dolar Amerika Serikat", "MYR": "ringgit Malaysia"},
             "en": {"IDR": "rupiah", "USD": "US dollars", "MYR": "Malaysian ringgit"}}[code]
    text = f"{(words_id if code == 'id' else words_en)(int(value))} {names.get(currency, currency)}"
    return text[0].upper() + text[1:]


def main() -> int:
    parser = argparse.ArgumentParser(description="Calculate a budget from JSON.")
    parser.add_argument("budget", nargs="?", help="budget JSON, or a job JSON with a 'budget' object")
    parser.add_argument("--brief", action="store_true", help="totals only")
    parser.add_argument("--schema", action="store_true", help="print the input format")
    args = parser.parse_args()
    if args.schema:
        emit(SCHEMA)
        return 0
    if not args.budget:
        parser.error("give a budget file or --schema")
    data = load_json(args.budget)
    data = data["budget"] if isinstance(data.get("budget"), dict) else data
    emit(Budget(data).as_dict(args.brief))
    return 0


if __name__ == "__main__":
    run_cli(main)
