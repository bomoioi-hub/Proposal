# Budgets

Full input format: `python scripts/financial_calculator.py --schema`. Quick check of a job: `python scripts/financial_calculator.py job.json --brief`.

## Two methods

**The user gives a total** ("nilai proyek Rp150 juta"): set `target_total` and a relative `weight` per item. The calculator derives unit prices so that the final total, tax and discount included, matches exactly. Give at least one item `qty` 1 (project management works well): it absorbs the rounding. Set `price_status` to `client_provided`; the note under the table then says that the breakdown is an allocation.

**The user gives prices, or none:** set `unit_price` per item. Your own estimates stay `estimate`. Say so to the user and suggest supplier quotations. `verified` requires a `source` on every item.

Write numbers without separators: `150000000`, not `150.000.000`.

## Categories

`labor`, `operational`, `material`, `transport` and `other` are translated. Any other text is used as written.

## Discount, fees, tax

```json
"discount": {"percent": 5},
"fees": [{"name": "Biaya tak terduga", "percent": 5}],
"taxes": [{"name": "PPN", "percent": 12, "base": "11/12"}]
```

Order: subtotal, minus discount, plus fees, then tax on that base.

**Indonesian VAT.** Since 1 January 2025 the rate is 12%, and for goods and services that are not luxury goods the base is generally 11/12 of the price, an effective 11% (PMK 131/2024; PMK 11/2025). Exceptions exist and rules change, so treat this as a starting point and ask the user to confirm with a tax adviser. Never assume that the provider is a registered VAT collector (PKP). When unknown, leave `taxes` empty and `tax_status` as `unknown`: the table then shows a placeholder. Otherwise use `included`, `excluded` or `exempt`.

When the user gives a value without saying whether tax is included, mention that in the assumptions.

## Payment terms

Percentages must add up to 100. The last stage takes the rounding difference. Tie each stage to an approved result rather than a date where possible.

## In the text

`{{budget.total}}`, `{{budget.total_words}}`, `{{budget.subtotal}}`, `{{budget.discount}}`, `{{budget.net}}`, `{{budget.tax}}`, `{{term.1}}`, `{{category.1}}`. If the validator lists "amounts that are not in the budget", replace them with one of these, or confirm that they are meant to differ.

Currencies: IDR (default), USD, MYR, SGD, EUR, GBP, AUD, JPY.
