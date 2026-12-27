"""Title search through Wikimedia's public read APIs."""

from difflib import SequenceMatcher
from functools import lru_cache
from http.client import HTTPException
import json
import re
from threading import BoundedSemaphore
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .catalog import normalize

USER_AGENT = "MovieQA/1.0 (https://github.com/Shiva-Chunbuk/MOVIE-QA) Python-urllib"
DEVANAGARI = re.compile(r"[\u0900-\u097f]")
FILM = re.compile(r"\b(?:film|movie)(?: \(\d{4}\))?($| by | directed by )", re.I)
slots = BoundedSemaphore(2)
retry_at = 0


def get_json(site, **params):
    global retry_at
    query = urlencode({"format": "json", **params})
    request = Request(f"https://{site}/w/api.php?{query}", headers={"User-Agent": USER_AGENT})
    with slots:
        if monotonic() < retry_at:
            raise OSError("Wikimedia is busy")
        try:
            with urlopen(request, timeout=5) as response:
                result = json.load(response)
        except HTTPError as error:
            if error.code in (429, 503):
                delay = error.headers.get("Retry-After", "")
                retry_at = monotonic() + (int(delay) if delay.isdigit() else 60)
            raise
        except HTTPException as error:
            raise OSError("Incomplete Wikimedia response") from error
    if not isinstance(result, dict) or "error" in result:
        raise OSError("Wikimedia lookup failed")
    return result


def title_query(question, catalog):
    if len(question) > 120 or "@" in question or "://" in question:
        return ""
    if DEVANAGARI.search(question):
        return question.strip()
    query = re.sub(r"\s+(movie|film)$", "", normalize(question))
    if not query:
        return ""
    if any(query in names for names in catalog.titles.values()):
        return ""
    if any(query.removeprefix("a ") in clues for clues in catalog.clues.values()):
        return ""
    if re.search(r"\b(jaisi|jaisa|jaise|recommend|similar|director|directed|runtime|batao)\b|^cast of | cast$|\bunder \d+", query):
        return ""
    return query


def hindi_titles(query):
    data = get_json("www.wikidata.org", action="wbsearchentities", language="hi",
                    uselang="en", search=query, limit=15)
    return [{"id": hit["id"], "title": hit["label"], "description": hit["description"],
             "url": "https://www.wikidata.org/wiki/" + hit["id"]}
            for hit in data.get("search", []) if hit.get("label") and re.fullmatch(r"Q\d+", hit["id"])
            and FILM.search(hit.get("description", ""))][:5]


@lru_cache(maxsize=128)
def search_titles(query):
    if DEVANAGARI.search(query):
        return hindi_titles(query)
    data = get_json("en.wikipedia.org", action="query", formatversion=2, generator="search",
                    gsrsearch=f"{query} film", gsrlimit=12, prop="description|pageprops",
                    ppprop="wikibase_item")
    pages = data.get("query", {}).get("pages", [])
    name = re.sub(r"\s+(19|20)\d\d$", "", query)
    needle = name.replace(" ", "")
    base = needle.rstrip("0123456789") or needle
    matches = []
    for page in sorted(pages, key=lambda p: p["index"]):
        item = page.get("pageprops", {}).get("wikibase_item", "")
        desc = page.get("description", "")
        title = re.sub(r" \([^()]*film\)$", "", page["title"])
        if not re.fullmatch(r"Q\d+", item):
            continue
        if title.startswith(("List of ", "Production of ", "Music of ")):
            continue
        if title == page["title"] and not FILM.search(desc):
            continue
        key = normalize(title).replace(" ", "")
        if name != query and query[-4:] not in desc + page["title"]:
            continue
        initials = "".join(word[0] for word in normalize(title).split())
        exact = key == needle or (len(needle) >= 3 and initials == needle)
        if not (exact or needle in key or key.startswith(base)
                or SequenceMatcher(None, needle, key[:len(needle) + 1]).ratio() >= 0.8):
            continue
        matches.append((not exact, {"id": item, "title": title, "description": desc,
                                    "url": f"https://en.wikipedia.org/?curid={page['pageid']}"}))
    matches.sort(key=lambda pair: pair[0])
    return [movie for _, movie in matches[:5]]
