#!/usr/bin/env python3
"""Measure the countable side of a writing sample.

  python writing_style_analyzer.py sample.docx > metrics.json
  python writing_style_analyzer.py --text "..."

Claude judges diction, argument and rhetoric; this script supplies the
numbers, so that a profile rests on more than an impression. It prints
metrics only and never stores or repeats the sample.
"""
from __future__ import annotations

import argparse
import re
import statistics

from common import SkillError, emit, run_cli
from file_processor import extract

STOPWORDS = {
    "id": set("yang dan di ke dari untuk dengan pada adalah ini itu dalam tidak akan oleh sebagai dapat juga kami kita telah bahwa atau karena lebih agar serta".split()),
    "en": set("the and of to in is that for with as on are this by be it from an or which we our will can not have has was at".split()),
}
CONNECTORS = {
    "id": ["oleh karena itu", "dengan demikian", "namun", "selain itu", "sementara itu", "akan tetapi", "sebaliknya",
           "misalnya", "meskipun", "sehingga", "lebih lanjut", "di sisi lain", "pertama", "akhirnya"],
    "en": ["therefore", "however", "moreover", "furthermore", "for example", "although", "in addition", "thus",
           "on the other hand", "first", "finally", "as a result", "meanwhile", "consequently"],
}
FORMAL = {"id": "bahwa merupakan terhadap tersebut berdasarkan melalui guna demikian sebagaimana yakni dimaksud".split(),
          "en": "therefore furthermore pursuant regarding shall hereby thus accordingly whereas moreover".split()}
CASUAL = {"id": "nggak gak banget sih kok aja kalau bikin gimana dong yuk nih tapi".split(),
          "en": "don't can't it's we're you're gonna really pretty stuff kind kinda lots".split()}
PERSON = {"id": {"we": ["kami", "kita"], "i": ["saya", "aku"], "you": ["anda", "bapak", "ibu", "saudara", "kamu"]},
          "en": {"we": ["we", "our", "us"], "i": ["i", "my", "me"], "you": ["you", "your"]}}


def detect_language(words: list[str]) -> str:
    """'id', 'en', or '' when neither is clearly present."""
    if not words:
        return ""
    scores = {code: sum(word in stop for word in words) / len(words) for code, stop in STOPWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] >= 0.08 else ""


def sentences(text: str) -> list[str]:
    protected = re.sub(r"\b(Dr|Prof|Ir|No|PT|CV|Tbk|Mr|Mrs|Ms|dll|dsb|dst|hlm|e\.g|i\.e|S\.\w+|M\.\w+)\.", r"\1", text)
    return [s for s in re.split(r"(?<=[.!?])[\"”’)]*\s+(?=[\"“(]?[A-ZÀ-Ý0-9])", protected) if re.search(r"\w", s)]


def analyze(text: str) -> dict:
    lines = [line.strip() for line in re.split(r"\n\s*\n", text) if line.strip()]
    lists = len(re.findall(r"^\s*(?:[-*•]|\d+[.)])\s+", text, re.M))
    prose = [" ".join(p.split()) for p in lines if not re.match(r"^(#|\||\[page \d+\]$|[-*•]\s|\d+[.)]\s)", p)]
    prose = [re.sub(r"^\[page \d+\]\s*", "", p) for p in prose]
    prose = [p for p in prose if len(p.split()) >= 5]
    joined = " ".join(prose)
    words = re.findall(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", joined.lower())
    if len(words) < 100:
        raise SkillError("The sample is too short to measure. Provide at least 100 words of running text; 500 or more is better.")
    language = detect_language(words)
    code = language or "en"
    split = [sentence for paragraph in prose for sentence in sentences(paragraph)]
    lengths = [len(re.findall(r"\w+(?:[-'’]\w+)*", sentence)) for sentence in split]
    lower = " " + " ".join(words) + " "
    per_thousand = lambda count: round(count * 1000 / len(words), 1)
    connectors = {c: len(re.findall(rf"\b{re.escape(c)}\b", lower)) for c in CONNECTORS[code]}
    passive = (sum(bool(re.match(r"di[a-z]{4,}(kan|i|nya)?$", w)) for w in words) if code == "id"
               else len(re.findall(r"\b(?:is|are|was|were|been|be|being) (?:\w+ )?\w+(?:ed|en)\b", lower)))
    people = {who: sum(words.count(form) for form in forms) for who, forms in PERSON[code].items()}
    metrics = {
        "words": len(words), "sentences": len(lengths), "paragraphs": len(prose),
        "avg_sentence_words": round(statistics.mean(lengths), 1),
        "sentence_spread": round(statistics.pstdev(lengths), 1),
        "short_sentences_pct": round(100 * sum(n <= 10 for n in lengths) / len(lengths)),
        "long_sentences_pct": round(100 * sum(n >= 30 for n in lengths) / len(lengths)),
        "avg_paragraph_sentences": round(len(split) / len(prose), 1),
        "avg_word_letters": round(statistics.mean(map(len, words)), 1),
        # Measured on a fixed window, because the ratio falls as texts grow.
        "vocabulary_variety": round(len(set(words[:500])) / len(words[:500]), 2),
        "connectors_per_1000": per_thousand(sum(connectors.values())),
        "favourite_connectors": ", ".join(c for c, n in sorted(connectors.items(), key=lambda x: -x[1])[:4] if n) or "none",
        "passive_per_1000": per_thousand(passive),
        "formal_markers_per_1000": per_thousand(sum(words.count(w) for w in FORMAL[code])),
        "casual_markers_per_1000": per_thousand(sum(words.count(w) for w in CASUAL[code])),
        "point_of_view": max(people, key=people.get) if any(people.values()) else "impersonal",
        "questions_pct": round(100 * sum(s.rstrip().endswith("?") for s in split) / len(split)),
        "commas_per_sentence": round(joined.count(",") / len(split), 1),
        "numbers_per_1000": per_thousand(len(re.findall(r"\b\d[\d.,]*\b", joined))),
        "list_items": lists,
    }
    note = "" if len(words) >= 500 else "Short sample: treat the numbers as rough."
    if not language:
        note = (note + " Language not recognised as Indonesian or English; marker counts are unreliable.").strip()
    return {"language": language or "unknown", "metrics": metrics, "note": note}


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure a writing sample.")
    parser.add_argument("file", nargs="*", help="one or more DOCX, PDF, TXT or MD files")
    parser.add_argument("--text", help="text given directly")
    args = parser.parse_args()
    if not args.file and not args.text:
        parser.error("give a file or --text")
    emit(analyze("\n\n".join([args.text or ""] + [extract(path) for path in args.file])))
    return 0


if __name__ == "__main__":
    run_cli(main)
