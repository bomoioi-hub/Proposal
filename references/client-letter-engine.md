# Writing official letters

`python scripts/generate_letter.py --outline KIND` prints what each letter must contain. Kinds: `cover`, `offer`, `cooperation`, `audience`, `presentation`, `follow-up`, `negotiation`, `confirmation`, `commitment`, `thank-you`, `notification`.

## Shape

One page. Three to four paragraphs: why you write, what matters to the recipient, what you ask, thanks. The content file contains only these. Fields in the document entry: `subject`, `number`, `attachment`, `salutation`, `closing`, `cc`, and `client` when this letter goes to someone else than the job's client.

## Addressing

- Use only the name and position the user gave. A position without a name is a complete address ("Yth. Direktur Utama PT ABC").
- "Bapak/Ibu" when gender is unknown. Never guess a title, degree or gender from a name.
- The letter number is always a placeholder unless given: it belongs to the sender's register.
- The signature space stays empty. Do not add an image or a "signed" mark.

## Tone by situation

| Situation | Approach |
|---|---|
| First contact with a senior official | Diplomatic; ask, do not sell; offer dates |
| Existing client | Warmer, shorter, refers to the last contact |
| Negotiation | State agreement first, then the limit with its reason, then the alternative |
| Follow-up | Add something useful; do not reproach the silence |
| Commitment | Exact scope, period and conditions; suggest a legal review |
| Bad news | State it in the first paragraph, then consequence and remedy |

## Consistency

When the letter accompanies other documents, use the same project title and `{{budget.total}}`. List in `attachment` exactly what is enclosed.
