# Contributing

1. Fork the repository and create a branch.
2. Install: `python -m pip install -r requirements.txt`.
3. Make the change, with a test that fails without it.
4. Run `python scripts/self_test.py`. With LibreOffice installed, also run the suite with `PMA_TEST_RENDER=1` set.
5. Open a pull request that explains the reason for the change.

## Principles

- **Standalone.** No AI API, server, telemetry or network access. Only `python-docx` and `pypdf` as dependencies, unless there is a strong case.
- **Light on tokens.** Keep `SKILL.md` under 200 lines. Put detail in the one reference file that needs it. Scripts print short output.
- **No invented facts.** New features must leave a placeholder where data is missing.
- **Fictional examples only.** Never commit real client data, signatures or logos.

## Common additions

- **Language:** add an object to `templates/labels.json` with the keys of `en`. For amounts in words, extend `money_in_words` in `scripts/financial_calculator.py`.
- **Outline:** edit `templates/outlines.json`; sections are shared between kinds.
- **Theme:** add `templates/NAME/theme.json`, add the name to `THEMES` in `scripts/build_templates.py`, run it, and check all example jobs visually.
