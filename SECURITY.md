# Security Policy

## Reporting

Please report vulnerabilities through **Security > Report a vulnerability** on the GitHub repository, not in a public issue. Do not attach real client documents.

Only the latest release receives fixes.

## Design

| Topic | Measure |
|---|---|
| Network | The scripts contain no network code. A test fails if a network or AI client library is imported |
| Credentials | None are needed. Profiles refuse fields and values that look like passwords or keys |
| Paths | Content, images, budgets and output must stay inside the job folder; `..`, absolute paths and links that lead outside are refused. Output names are sanitised |
| Overwriting | Existing output is kept, and a numbered copy is written, unless `--overwrite` is given |
| Commands | No shell is used. The only programs started are LibreOffice and `pdftoppm`, with fixed arguments, on files this skill has created or that you ask the validator to check |
| Input files | Limited to 50 MB. DOCX archives that expand beyond 300 MB are refused. Images are checked by content |
| Links | Only `http`, `https` and `mailto` become hyperlinks |
| Storage | Profiles live in `~/.proposal-master-ai`. Writing samples and document contents are not stored there. `storage off --purge` disables and deletes |

## What this cannot protect against

- Claude runs in Anthropic's products. Text and files you give Claude are processed there under those terms.
- A document you supply may contain hidden instructions aimed at an AI. The skill tells Claude to treat file content as data, but review results based on untrusted files.
- Profile export files contain your contact details in readable form. Keep them private.
- Generated DOCX files carry the company name as author. Check document properties before sending.
