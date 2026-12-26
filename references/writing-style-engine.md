# Writing style

## Tone on request

Tones can be combined; let the first one lead. They change how things are said, never the facts.

| Tone | In practice |
|---|---|
| Formal | Full sentences, standard vocabulary, no contractions |
| Profesional / Professional | Plain, exact, courteous |
| Akademis / Academic | Defined terms, hedged claims, sourced |
| Korporasi / Corporate | Business terms, result before method |
| Persuasif / Persuasive | Cost of inaction, benefit, easy first step |
| Diplomatis / Diplomatic | Shared interest first, soft requests, no pressure |
| Humanis / Humane | People and effects before systems |
| Elegan / Elegant | Longer rhythm, few adjectives, no jargon |
| Tegas / Firm | Short main clauses, clear limits and dates |
| Ringkas / Concise | One idea per sentence, half the usual length |
| Teknis / Technical | Specifications, units, precise terms |
| Premium | Restraint, value rather than price |
| Executive | Decision and number first, 1 to 3 sentence paragraphs |
| Personal | Direct address, a true link to the reader |

Built-in profiles: `corporate`, `academic`, `persuasive`, `executive`, `personal`. `python scripts/profile_manager.py style apply NAME` prints one; add `--default` to keep using it.

## Learn a style from samples

1. Measure: `python scripts/writing_style_analyzer.py sample.docx > metrics.json` (DOCX, PDF, TXT, MD, or `--text`). At least 500 words gives stable numbers.
2. Read the sample yourself and judge the ten traits: `diction`, `sentence_length`, `paragraph_structure`, `formality`, `argumentation`, `rhetoric`, `terminology`, `opening`, `explaining`, `closing`.
3. Write `traits.json`: `{"language": "id", "traits": {"diction": "...", ...}, "rules": "optional notes"}`. Describe habits precisely enough to follow ("membuka dengan fakta lapangan, lalu pertanyaan"). Do not copy sentences: the profile holds characteristics, not the document.
4. Save: `python scripts/profile_manager.py style create NAME --from traits.json --metrics metrics.json`. Delete the temporary files.
5. Write one paragraph in the style and let the user confirm it when the profile matters for more than this job.

Other actions: `style list`, `show`, `edit NAME field="..."`, `rename OLD NEW`, `delete NAME`, `compare A B`.

## Limits

A style profile is for the user's own voice, their organisation's voice, or a general register. If someone asks to write so that readers believe a particular other person is the author, without that person's consent, decline that part and offer a general style with similar qualities.

## Identity

`profile_manager.py identity set company="..." email="..." signer.name="..." signer.position="..." logo=path color="#1B3A5C"`. Save only what the user asks to save, or agrees to. `storage off` disables saving, and `storage off --purge` also deletes. In a temporary environment such as a cloud sandbox, the folder does not survive: offer `export FILE`, and `import FILE` next time.
