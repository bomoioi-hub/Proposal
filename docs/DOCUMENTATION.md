# Technical Documentation

## Modules

| Script | Role |
|---|---|
| `generate_docx.py` | Main entry: builds all documents of a job, then validates |
| `generate_proposal.py`, `generate_offering.py`, `generate_letter.py` | Outlines and builders per document type |
| `job.py` | Reads the job, merges the identity, provides shared values and directives |
| `docx_engine.py` | Cover, contents, headings, lists, tables, budget, letters, sections |
| `markdown_blocks.py` | Reader for the supported Markdown subset |
| `financial_calculator.py` | Decimal arithmetic, allocation, number formats, amounts in words |
| `document_validator.py` | Checks on finished files |
| `render.py` | Optional LibreOffice and Poppler calls |
| `file_processor.py` | Text from DOCX, PDF, TXT, MD, JSON |
| `writing_style_analyzer.py` | Style metrics |
| `profile_manager.py` | Identity and styles on disk |
| `build_templates.py` | Rebuilds `base.docx` from `theme.json` |
| `outlines.py`, `common.py`, `self_test.py` | Shared helpers, installation check |

## Data flow

A job has one source for each fact. Names, dates and amounts are inserted as `{{values}}` at build time, so documents of one job cannot disagree. `generate_docx.py --schema` and `financial_calculator.py --schema` print the input formats.

## Budget arithmetic

All values are `Decimal`, rounded half up to the smallest unit of the currency at each printed line, so that a reader who adds the printed figures gets the printed total.

```
subtotal = sum(round(qty x unit price))
net      = subtotal - discount + fees      (fees are a percentage of subtotal - discount)
total    = net + sum(round(net x base x rate)) + rounding
```

With `target_total`, a binary search finds the subtotal whose total equals the target. Unit prices are allocated by weight and rounded down to `price_step`; the remainder goes to the heaviest item with quantity 1. If tax rounding skips the exact value, a "Rounding" line of at most a few units appears. The result is then recalculated along a second route, and any difference stops the build.

## Table of contents

The contents field is written with its entries. With LibreOffice, the document is laid out once to read real page numbers from the PDF bookmarks. Without it, the file is marked so that Word fills in the numbers when it opens.

## Validator

`problems` make the exit code 1: file cannot be opened, empty headings, level jumps, stray blank paragraphs, trailing page break, tables wider than the text area, broken table grid, missing page number, unclosed field, leftover markup, name variants, wrong language, blank pages. `review` items need judgement: amounts that are not in the budget, package price unlike the budget, doubled words, very long words, sections without content.

It does not check facts, spelling, or visual quality. Claude or a person does that.

## Exit codes

`0` success, `1` validation found problems, `2` the input is wrong (one line on stderr explains it).

## Environment variables

| Name | Effect |
|---|---|
| `PROPOSAL_MASTER_HOME` | Profile folder instead of `~/.proposal-master-ai` |
| `PROPOSAL_MASTER_NO_RENDER` | Any value: do not use LibreOffice |
| `PMA_TEST_RENDER` | Any value: tests also render with LibreOffice (slower) |

## Differences from a flat script layout

The engine, job reader, renderer and Markdown reader are separate modules so that each generator stays small. `profiles/` holds the built-in styles; user profiles are never written into the skill folder, because updating the skill would delete them.
