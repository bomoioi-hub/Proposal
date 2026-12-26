# Languages

Set `language` in the job. Interface text (contents, dates, table headings, letter parts) follows it.

| Code | Support |
|---|---|
| `id` | Full. Amounts in words, `Rp150.000.000`, letter layout with Nomor, Lampiran, Perihal |
| `en` | Full. Amounts in words, `IDR 150,000,000`, international letter layout |
| `ms` | Interface text. Amounts in words: give `total_words` in `labels` |
| other | Give translations in `labels`; anything missing appears in English |

For another language, translate at least these keys: `months` (12 names), `toc`, `page`, `prepared_for`, `prepared_by`, `proposal`, `budget`, `no`, `item`, `qty`, `unit`, `unit_price`, `amount`, `subtotal`, `total`, `in_words`, `total_words`, `status_estimate`, `tax_included`, `tax_excluded`, `salutation`, `closing`, `subject`, `number`, `to`, `payment_heading`. All keys are in `templates/labels.json`. Right-to-left scripts are not supported by the layout.

## Writing well in each language

- **Indonesian:** follow EYD and KBBI. "di" and "ke" are separate words before places, joined as prefixes. Write "praktik", "analisis", "risiko", "jadwal". "Kami" excludes the reader, "kita" includes them; offers use "kami". Italicise foreign terms that have no accepted equivalent, and prefer the equivalent when readers know it ("surel", "daring" depend on the audience).
- **English:** choose British or American spelling and keep it. Do not translate Indonesian politeness word for word ("Atas perhatian Bapak/Ibu" becomes "Thank you for your time").
- **Malay:** not Indonesian with small changes: "syarikat" (perusahaan), "pejabat" (kantor), "tarikh" (tanggal), "tawaran" (penawaran), "kakitangan" (staf).

## Two languages

Make two jobs that share the budget file (`"budget": "budget.json"`), so that figures match. Do not mix languages in one document unless the user asks.
