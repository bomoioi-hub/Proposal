# Design and layout

## Themes

| Theme | Look | Suits |
|---|---|---|
| `corporate` | Calibri, navy block cover, filled table headers | Companies, IT, procurement |
| `academic` | Times New Roman 12, 1.5 spacing, 4-3-3-3 cm margins, BAB chapters | Research, community service, grants |
| `executive` | Cambria headings, gold rule, generous space | Investors, directors, premium offers |

`provider.color` (or the saved `color`) replaces the theme's main colours; light colours are darkened until white text on them is readable. A PNG, JPG or GIF logo appears on the cover and letterhead.

Options for a job or a single document: `theme`, `numbering` (`decimal`, `chapter`, `none`), `toc_depth` (1 to 3), `cover` and `toc` (true or false).

## Layout problems

| Report or symptom | Remedy |
|---|---|
| Large gap before a table | Tables of up to 12 rows stay whole. Move a paragraph before the table, or shorten it |
| Table cramped | At most 6 columns in portrait. Put `{{landscape}}` before and `{{portrait}}` after, or split it |
| Section without content | A heading directly followed by a heading of the same level: add text or remove it |
| Heading level jumps | Do not go from `#` to `###` |
| Contents without page numbers | No LibreOffice here. Word fills them when the user accepts the update prompt, or with Ctrl+A, F9 |
| Leftover markup | Unsupported Markdown such as HTML or code fences: rewrite as plain text |

## Visual check

`--preview DIR` writes one image per page when LibreOffice and Poppler are present. Look at every page: cover balance, tables, page ends, last page nearly empty. Without them, tell the user that only the structure was checked.

LibreOffice and Word can break pages at slightly different places, so contents page numbers may shift by one in Word; F9 refreshes them.

## Changing a theme for good

Open `templates/THEME/base.docx` in Word, change its styles, save. For colours, fonts and margins, edit `theme.json` and run `python scripts/build_templates.py THEME`, which rebuilds `base.docx` and overwrites manual changes. A new folder with both files is a new theme.
