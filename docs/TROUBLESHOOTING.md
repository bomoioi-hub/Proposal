# Troubleshooting

| Symptom | Cause and remedy |
|---|---|
| `No module named 'docx'` | Run `python -m pip install -r requirements.txt` with the same Python that runs the scripts. The package is `python-docx`, not `docx` |
| Skill does not appear in Claude Code | The folder must be `~/.claude/skills/proposal-master-ai` with `SKILL.md` directly inside. Start a new session |
| Upload is rejected in the Claude app | The ZIP must contain the folder `proposal-master-ai`, and only one `SKILL.md` |
| Word asks to update fields | Normal without LibreOffice: choose **Yes** to fill the contents page numbers |
| Contents numbers are off by one | Word breaks pages differently, or you edited the text. Ctrl+A, then F9 |
| `Cannot write ...` | The file is open in Word. Close it and run again |
| `Path is outside the allowed folder` | Put images and content files in the job folder and use relative paths |
| `File content does not match its extension` | The logo is, for example, a WebP file named `.png`. Export it again as PNG or JPG |
| `target_total` cannot be matched | Give at least one weighted item `qty` 1 |
| `Payment terms add up to ...` | Percentages must total exactly 100 |
| `must be a plain number` | Write `150000000`, not `150.000.000` or `Rp150 juta` |
| `probably a scan` | The PDF has no text layer. Let Claude view the pages, or run OCR first |
| "looks like 'en'" on an Indonesian job | The `language` field does not match the text |
| Fonts look different | Calibri, Cambria or Times New Roman are missing on that computer. Word substitutes them; the layout stays usable |
| Identity is gone in the Claude app | The environment is temporary. Use `profile_manager.py export FILE` and `import FILE` |

Still stuck? Run `python scripts/self_test.py` and open an issue with its output. Do not attach client documents.
