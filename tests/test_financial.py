import random
import unittest
from decimal import Decimal

from support import BUDGET

from common import SkillError
from financial_calculator import Budget, format_money, money_in_words

ITEMS = [{"name": "A", "qty": 3, "unit_price": 1000000}, {"name": "B", "qty": 1.5, "unit_price": 200000, "category": "material"}]


class Calculation(unittest.TestCase):
    def test_bottom_up(self):
        budget = Budget({"items": ITEMS, "discount": {"percent": 10}, "fees": [{"name": "Cadangan", "percent": 5}],
                         "taxes": [{"name": "PPN", "percent": 11}]})
        self.assertEqual(Decimal(3300000), budget.subtotal)
        self.assertEqual(Decimal(330000), budget.discount)
        self.assertEqual(Decimal(3118500), budget.net)
        self.assertEqual(Decimal(343035), budget.taxes[0]["amount"])
        self.assertEqual(Decimal(3461535), budget.total)

    def test_vat_other_tax_base_equals_eleven_percent(self):
        spec = {"items": [{"name": "A", "unit_price": 100000000}]}
        twelve = Budget({**spec, "taxes": [{"name": "PPN", "percent": 12, "base": "11/12"}]})
        self.assertEqual(Decimal(11000000), twelve.taxes[0]["amount"])

    def test_target_total_is_exact(self):
        self.assertEqual(Decimal(150000000), Budget(BUDGET).total)
        chooser = random.Random(7)
        for _ in range(300):
            target = chooser.randint(10**6, 10**10)
            budget = Budget({"target_total": target, "items": [{"name": "A", "qty": chooser.choice([1.5, 3, 7]), "weight": 3}, {"name": "B", "weight": 2}],
                             "taxes": [{"percent": chooser.choice([11, 12])}], "discount": {"percent": chooser.choice([0, 7])}})
            self.assertEqual(Decimal(target), budget.total)
            self.assertLessEqual(abs(budget.adjustment), 5)

    def test_payment_terms_sum_to_total(self):
        budget = Budget({"items": [{"name": "A", "unit_price": 100}], "payment_terms": [{"name": str(i), "percent": p} for i, p in enumerate(("33.33", "33.33", "33.34"))]})
        self.assertEqual(budget.total, sum(term["amount"] for term in budget.terms))

    def test_cents(self):
        budget = Budget({"currency": "USD", "items": [{"name": "A", "qty": 3, "unit_price": "0.1"}]})
        self.assertEqual(Decimal("0.30"), budget.total)


class Rejections(unittest.TestCase):
    def test_bad_input(self):
        cases = {
            "wrong subtotal": {"items": [{"name": "A", "qty": 2, "unit_price": 100, "subtotal": 300}]},
            "terms not 100": {"items": ITEMS, "payment_terms": [{"name": "x", "percent": 90}]},
            "negative": {"items": [{"name": "A", "unit_price": -1}]},
            "text number": {"items": [{"name": "A", "unit_price": "1.000.000"}]},
            "zero qty": {"items": [{"name": "A", "qty": 0, "unit_price": 1}]},
            "no items": {"items": []},
            "verified without source": {"price_status": "verified", "items": ITEMS},
            "mixed methods": {"target_total": 100, "items": ITEMS},
            "big discount": {"items": ITEMS, "discount": {"amount": 99999999}},
            "currency": {"currency": "XXX", "items": ITEMS},
            "not finite": {"items": [{"name": "A", "unit_price": "NaN"}]},
        }
        for name, spec in cases.items():
            with self.subTest(name), self.assertRaises(SkillError):
                Budget(spec)


class Formatting(unittest.TestCase):
    def test_money(self):
        self.assertEqual("Rp1.250.000", format_money(Decimal(1250000)))
        self.assertEqual("IDR 1,250,000", format_money(Decimal(1250000), "IDR", "en"))
        self.assertEqual("US$1.234,50", format_money(Decimal("1234.5"), "USD", "id"))

    def test_words(self):
        for value, words in ((11, "Sebelas rupiah"), (1000, "Seribu rupiah"), (150000000, "Seratus lima puluh juta rupiah"),
                             (1112151101, "Satu miliar seratus dua belas juta seratus lima puluh satu ribu seratus satu rupiah")):
            self.assertEqual(words, money_in_words(Decimal(value), "IDR", "id"))
        self.assertEqual("One hundred and fifty million rupiah", money_in_words(Decimal(150000000), "IDR", "en"))


if __name__ == "__main__":
    unittest.main()
