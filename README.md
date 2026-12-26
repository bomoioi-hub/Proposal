# Proposal Master AI

**Standalone Claude Skill for professional proposal generation, business offerings, client letters, financial budgets, and editable DOCX documents.**

Give Claude one clear request. Get a proposal, an offer, official letters and a budget as Word files that agree with one another and that you can edit.

> *"Buat proposal pengembangan aplikasi untuk PT ABC, ditujukan kepada Direktur Utama. Gunakan bahasa Indonesia formal, gaya korporasi profesional. Nilai proyek Rp150 juta, waktu pengerjaan empat bulan. Sertakan surat pengantar, surat penawaran, dan RAB."*

The four files for this request are in [`examples/technology/output`](examples/technology/output).

🇮🇩 **Panduan Bahasa Indonesia: [docs/PANDUAN.md](docs/PANDUAN.md)**

## Features

- **18 kinds of proposal**: business, investment, partnership, IT, application, AI, IoT, research, community service, grant, government, procurement, training, consulting, marketing, construction, professional services and custom. Each has its own structure.
- **7 kinds of offer**, with package comparison, pricing and payment stages.
- **11 kinds of official letter**, with letterhead, reference block and signature space.
- **Budget calculator** with exact decimal arithmetic: discount, fees, tax, payment stages, amounts in words. It can also split a fixed project value into line items that add up to the last rupiah.
- **Three themes**: Corporate Modern, Academic Formal, Premium Executive. Your logo and brand colour apply to all.
- **Real Word documents**: styles, numbered headings, table of contents, headers, page numbers, repeating table headers, editable Gantt charts.
- **Separate or combined output** from a single run.
- **Writing style profiles** learned from your own samples.
- **Local identity profile**, so you type your company details once. You can turn it off.
- **Automatic checks** for structure, tables, leftover markup, names, amounts, language and placeholders, across all files.

## Architecture

```
your request
   │
Claude (already running the skill): analysis, structure, writing, review
   │   Markdown text + one job.json
Local Python: budget, layout, DOCX, validation
   │
Word files on your computer
```

There is no second AI, no server, no database, no subscription and no API key. The scripts never open a network connection. Claude itself still runs in Anthropic's products, so you need access to Claude, and what you type or attach there is handled under the terms of that product.

To save tokens, `SKILL.md` is short, reference files load only when a task needs them, outlines print one at a time, and one command builds and checks every document.

| Folder | Content |
|---|---|
| `SKILL.md` | Core instructions for Claude |
| `references/` | Eight topic guides, loaded on demand |
| `scripts/` | Document engine, calculator, profiles, validator |
| `templates/` | Themes (`theme.json`, `base.docx`), outlines, interface text |
| `profiles/` | Five built-in writing styles |
| `examples/` | Four complete jobs with their DOCX output |
| `tests/` | Test suite, standard library `unittest` |

## Installation

Needs Python 3.10 or newer.

```bash
git clone https://github.com/bomoioi-hub/Proposal.git ~/.claude/skills/proposal-master-ai
cd ~/.claude/skills/proposal-master-ai
python -m pip install -r requirements.txt
python scripts/self_test.py
```

Windows, macOS, Linux and the Claude apps: see [docs/INSTALLATION.md](docs/INSTALLATION.md). [LibreOffice](https://www.libreoffice.org/) is optional; when present, it is used to fill contents page numbers and check the layout.

## Usage

Ask in your own words, or type `/proposal-master-ai` in Claude Code. More in the [User Guide](docs/USER_GUIDE.md).

### Example prompts

- "Write an investment proposal for my coffee roasting start-up, addressed to an angel investor. English, executive tone. We need USD 80,000."
- "Buat proposal penelitian tentang deteksi hoaks berbahasa Indonesia, gaya akademis, anggaran Rp75 juta, 10 bulan."
- "Buat penawaran jasa pemeliharaan jaringan dengan tiga paket untuk PT XYZ, lengkap dengan PPN."
- "Pelajari gaya penulisan dari file laporan.docx ini, simpan sebagai 'gaya-direksi', lalu pakai untuk surat audiensi."
- "Turn the attached tender document into a compliance matrix and a procurement proposal. Combine everything in one file."

### Document outputs

| Example | Theme | Files |
|---|---|---|
| [Application project](examples/technology) | Corporate Modern | Cover letter, offer letter, proposal, budget |
| [Seed investment](examples/business) | Premium Executive | One combined English document |
| [Research proposal](examples/academic) | Academic Formal | Proposal with chapters |
| [Annual service offer](examples/offering) | Premium Executive, brand colour | Offer with packages and tax, follow-up letter |

All organisations in the examples are fictional.

### Custom writing style

Give Claude samples of your writing (DOCX, PDF, TXT, Markdown or pasted text). It measures them locally, describes ten characteristics and saves them as a small Markdown profile. The sample itself is not stored. See the [Writing Style Guide](docs/WRITING_STYLE_GUIDE.md).

## Local processing and privacy

- Documents are created, read and checked on the machine where the scripts run.
- No telemetry and no network code. A test in the suite enforces this.
- Profiles are plain files in `~/.proposal-master-ai`. The skill refuses to store passwords or keys.
- A job can only read and write inside its own folder.

See [SECURITY.md](SECURITY.md).

## Limitations

- The skill does not invent missing facts. Letter numbers, signatories, references and similar gaps appear as highlighted placeholders that you must fill.
- Estimated prices are estimates. The calculator guarantees arithmetic, not market prices.
- Tax rules change. Have tax, legal and investment content checked by a professional.
- Layout is checked with LibreOffice when it is installed. Microsoft Word can break pages slightly differently; press F9 on the table of contents after editing.
- Amounts in words are available in Indonesian and English. Right-to-left scripts are not supported.
- Scanned PDFs contain no text; Claude has to view them as images.

## Contribution

Bug reports, themes, languages and outlines are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
