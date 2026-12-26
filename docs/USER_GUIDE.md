# User Guide

## Ask for documents

Say what you offer, to whom, and what you want to receive. Useful extras: value, duration, language, tone, deadline. You do not need all of them. Claude works with assumptions, tells you which, and leaves highlighted placeholders for facts only you know.

Good: "Proposal for a three-day data analysis training for the finance team of PT ABC, 20 people, budget Rp45 million, Indonesian, professional and warm. Include a cover letter."

## Save your company details once

"Save my company identity: PT Contoh, Jalan ..., email ..., signed by ..., Director. Here is the logo. Our colour is #0F5B57."

Later documents use these details automatically. Ask "What have you saved about my company?", "Clear my identity" or "Turn off profile storage" at any time.

## Combine or separate

By default each document is its own Word file. Say "combine everything in one file" for a single document with one table of contents.

## Work from existing files

Attach a tender, brief, or older proposal (DOCX, PDF, TXT, MD, JSON) and say what to do with it. The files are read locally by the scripts.

## Revise

Ask for changes in plain language: "shorten the summary", "raise the discount to 10%", "use the premium theme". Claude rebuilds all affected documents, so totals and names stay the same everywhere. If you edited a file in Word yourself, say so before asking for a rebuild, because a rebuild starts from Claude's text. Without an explicit overwrite, a new numbered file is created beside the old one.

## Before you send

1. Search for yellow highlights and fill them in.
2. Read the budget note: is the price an estimate, and is tax settled?
3. In Word, press Ctrl+A then F9 to refresh the table of contents after edits.
4. Sign letters yourself. The skill never signs.
5. For contracts, commitments and investment offers, get professional advice.

## Use the scripts directly

```bash
python scripts/generate_docx.py --schema                     # job format
python scripts/generate_docx.py my-job/job.json              # build and check everything
python scripts/generate_proposal.py --outline iot --lang en  # one outline
python scripts/financial_calculator.py budget.json           # budget only
python scripts/document_validator.py file.docx               # check any DOCX
```

The jobs in `examples/` are complete and can be copied as a start.
