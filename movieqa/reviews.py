"""Transparent, word-based sentiment estimates for reviews the user supplies."""

from collections import Counter
import csv
from pathlib import Path
import re


POSITIVE = set("""
amazing beautiful best brilliant clever enjoyed excellent fantastic favorite favourite
fun funny good gorgeous great gripping impressive incredible liked love loved moving
perfect powerful recommend recommended satisfying superb wonderful worth acha achha accha
achhi acchi badhiya mast zabardast mazedaar shandar shaandaar
""".split())
NEGATIVE = set("""
awful bad boring confusing disappointed disappointing dull hate hated messy poor
predictable terrible unwatchable waste wasted weak worst bekaar bekar bakwas
bakwaas buri bura kharab
""".split())
NEGATIONS = {"never", "no", "not", "wasn't", "didn't", "isn't", "don't", "nahi", "nahin"}


def sentiment(text):
    score = 0
    for phrase in re.split(r"[.!?,\n]|\b(?:but|lekin)\b", text.casefold()):
        words = re.findall(r"[\w']+", phrase)
        for index, word in enumerate(words):
            polarity = int(word in POSITIVE) - int(word in NEGATIVE)
            if set(words[max(0, index - 2):index]) & NEGATIONS:
                polarity *= -1
            elif words[index + 1:index + 2] in (["nahi"], ["nahin"]):
                polarity *= -1
            score += polarity
    return "positive" if score > 0 else "negative" if score < 0 else "neutral"


def analyze_reviews(reviews):
    """Keep rows and their source URLs together, independent of the film index."""
    rows = []
    for item in reviews:
        if not item.get("text", "").strip():
            continue
        rows.append({**item, "sentiment": sentiment(item["text"])})
    counts = Counter(item["sentiment"] for item in rows)
    return {"total": len(rows), "counts": {key: counts[key] for key in
            ("positive", "neutral", "negative")}, "reviews": rows}


def read_reviews(path):
    """Read a saved review page or UTF-8 CSV, including older Review and Review_Url columns."""
    if Path(path).suffix.lower() in {".html", ".htm"}:
        from .html_reviews import read_html_reviews
        return read_html_reviews(path)
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"text", "Review"}.intersection(reader.fieldnames or []):
            raise ValueError("The CSV needs a text or Review column.")
        return [{"text": row.get("text") or row.get("Review") or "",
                 "url": row.get("url") or row.get("Review_Url") or "",
                 "author": row.get("author") or row.get("Author") or ""} for row in reader]
