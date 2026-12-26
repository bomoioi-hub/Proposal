# Writing an offer

A proposal argues for an approach. An offer states what the client gets, for what price, on which terms, until when. Keep the argument short and the terms exact.

| Kind | Use when | Emphasis |
|---|---|---|
| `standard` | Known product or service | Specification, price, terms |
| `premium` | Quality matters more than price | Value, packages, support |
| `executive` | A director decides in minutes | Two to three pages, decision first |
| `project` | One-off work with deliverables | Scope, acceptance, payment stages |
| `partnership` | Both sides contribute | Roles, sharing, governance |
| `annual` | Recurring service | Service levels, renewal, reporting |
| `custom` | None of these | Combine sections |

## Packages

Put two to four packages in the job and `{{packages}}` in the text:

```json
"packages": [
  {"name": "Dasar", "price": 78000000, "features": {"Waktu tanggap": "8 jam", "Kunjungan": false}},
  {"name": "Utama", "price": "budget", "recommended": true, "features": {"Waktu tanggap": "4 jam", "Kunjungan": "Bulanan"}}
]
```

Use the same feature names in every package. `"price": "budget"` takes the calculated total, so the package and its breakdown cannot differ. An empty price becomes a placeholder. Explain in one or two sentences which client each package suits, and recommend one with a reason.

## Terms to state, or leave as placeholders

Validity date, tax treatment, what is excluded, payment stages, warranty period and limits, change requests, cancellation. Do not make up a warranty or validity period: these bind the provider.

## Strengths

Tie each strength to a need the client has. "Tim tersedia di Medan" matters only if the client needs site visits. Use no client names, awards or figures the user did not give.

## Call to action

One action, one contact, one date. For high-value offers, suggest that a lawyer reviews the terms.
