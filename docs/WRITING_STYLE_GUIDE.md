# Writing Style Guide

## Three ways to set a style

1. **Name a tone** in your request: formal, professional, academic, corporate, persuasive, diplomatic, humane, elegant, firm, concise, technical, premium, executive, personal. Combine two if you like.
2. **Use a built-in profile**: `corporate`, `academic`, `persuasive`, `executive`, `personal`.
3. **Teach your own style** from samples.

## Teach your own style

Attach one or more texts you wrote and say: "Learn my writing style from these and save it as *board-letters*." 500 words or more give reliable results; choose texts of the kind you want to produce.

A script measures sentence length and variety, paragraph length, connectors, passive voice, point of view and similar features. Claude then describes ten characteristics: diction, sentence length, paragraph structure, formality, argumentation, rhetoric, terminology, opening, explaining and closing.

The result is a short Markdown file in `~/.proposal-master-ai/profiles/`, which you can open and edit:

```markdown
# board-letters

- language: id
- updated: 2026-12-28

## Traits

- diction: lugas, istilah keuangan seperlunya
- opening: langsung menyebut keputusan yang diminta

## Rules

Hindari kata "sangat". Sebut angka sebelum penjelasan.
```

## Manage profiles

| You say | Command |
|---|---|
| "Which styles do I have?" | `profile_manager.py style list` |
| "Make *board-letters* a bit warmer" | `profile_manager.py style edit board-letters formality="..."` |
| "Rename it to *direksi*" | `profile_manager.py style rename board-letters direksi` |
| "Compare *direksi* with *executive*" | `profile_manager.py style compare direksi executive` |
| "Always use *direksi*" | `profile_manager.py style apply direksi --default` |
| "Delete *direksi*" | `profile_manager.py style delete direksi` |

Editing a built-in profile creates your own copy, and the original stays.

## Fair use

Use samples you wrote, or that you may use, such as your organisation's house style. The feature is not meant to pass off text as the work of someone who has not agreed.
