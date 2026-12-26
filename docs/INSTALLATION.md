# Installation

You need Python 3.10 or newer and two Python packages. LibreOffice and Poppler are optional.

## Claude Code

Claude Code finds skills in `~/.claude/skills/` (all your projects) or `.claude/skills/` (one project). The folder must be named `proposal-master-ai`. See the [Claude Code documentation](https://code.claude.com/docs/en/skills).

### Linux and macOS

```bash
mkdir -p ~/.claude/skills
git clone https://github.com/bomoioi-hub/Proposal.git ~/.claude/skills/proposal-master-ai
cd ~/.claude/skills/proposal-master-ai
python3 -m pip install -r requirements.txt
python3 scripts/self_test.py
```

If pip reports an "externally managed environment", use a virtual environment and start Claude Code from the same terminal:

```bash
python3 -m venv ~/.venvs/proposal-master
source ~/.venvs/proposal-master/bin/activate
python -m pip install -r requirements.txt
```

### Windows (PowerShell)

```powershell
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
git clone https://github.com/bomoioi-hub/Proposal.git "$HOME\.claude\skills\proposal-master-ai"
cd "$HOME\.claude\skills\proposal-master-ai"
py -m pip install -r requirements.txt
py scripts\self_test.py
```

Without Git, download the ZIP from GitHub, extract it, and rename the folder to `proposal-master-ai`.

Start a new Claude Code session, then type `/proposal-master-ai` or simply ask for a proposal.

## Claude apps (web and desktop)

1. Turn on code execution and file creation in **Settings > Capabilities**. In Team and Enterprise plans an owner may have to allow it.
2. Get the packaged skill, or make it: put the `proposal-master-ai` folder itself in a ZIP file, without the `.git` folder.
3. Upload it where you manage skills. Menu names change; see [Use skills in Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude).

In the apps, scripts run in a temporary environment. Saved profiles may not survive to the next conversation, so ask Claude to export your profile and attach that file next time. If the environment cannot install packages, `python-docx` and `pypdf` must already be present.

## Optional tools

| Tool | Benefit | Install |
|---|---|---|
| LibreOffice | Fills contents page numbers, detects blank pages | `sudo apt install libreoffice-writer`, `brew install --cask libreoffice`, or [libreoffice.org](https://www.libreoffice.org/) |
| Poppler | Page images, so that Claude can look at the layout | `sudo apt install poppler-utils`, `brew install poppler` |

## Working offline

After the packages are installed, the scripts need no internet connection. To install packages on a computer without internet, run `pip download -r requirements.txt -d packages` elsewhere (same system and Python version), copy the folder, then run `pip install --no-index --find-links packages -r requirements.txt`. Claude itself needs its own connection.

## Update and removal

Update: `git pull`, then `python scripts/self_test.py`. Remove: delete the skill folder, and `~/.proposal-master-ai` if you also want your profiles gone.
