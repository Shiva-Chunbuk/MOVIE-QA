"""Grounded answers from the catalog. Every match retains its source link."""

import re

from .catalog import load_catalog, normalize

FAMILY = re.compile(r"\b(daughter|son|family|kids?|child|children|beti|bach\w+)\b")


def _result(answer, movies=()):
    return {"answer": answer, "sources": [
        {"id": movie["id"], "title": movie["title"], "year": movie["year"], "url": movie["url"]}
        for movie in movies
    ]}


def _named(query, catalog):
    text = f" {query} "
    hits = {}
    names = ((key, name) for key, titles in catalog.titles.items() for name in titles)
    for key, title in sorted(names, key=lambda pair: -len(pair[1])):
        start = text.find(f" {title} ")
        if start == -1:
            continue
        if title == "up" and re.search(r"\b(look up|up to|pick up|wakes? up|grown up)\b", text):
            continue
        hits[key] = min(start, hits.get(key, start))
        text = text.replace(f" {title} ", " " * (len(title) + 2))
    return [catalog.by_id[key] for key in sorted(hits, key=hits.get)]


def _facts(movie):
    name = movie["title"] + (f" ({movie['year']})" if movie["year"] else "")
    runtime = f"{movie['minutes']} min" if movie["minutes"] else ""
    return " · ".join(filter(None, (name, runtime, ", ".join(movie["genres"]))))


def compare(first, second, *, family=False):
    if first["id"] == second["id"]:
        return _result("Choose two different titles to compare.")
    lines = [_facts(first), _facts(second)]
    if family:
        options = [m["title"] for m in (first, second) if "Family" in m["genres"]]
        if len(options) == 1:
            lines.append(f"{options[0]} is the one tagged Family. Check the age rating before watching.")
        else:
            lines.append("These entries do not establish age suitability. Check the age ratings first.")
    elif not first["minutes"] or not second["minutes"]:
        lines.append("Runtime data is missing for at least one film.")
    else:
        difference = abs(first["minutes"] - second["minutes"])
        shorter = min((first, second), key=lambda m: m["minutes"])
        lines.append(f"{shorter['title']} is {difference} minutes shorter." if difference else
                     "Both films have the same runtime.")
    return _result("\n".join(lines), (first, second))


def ask(question, catalog=None, *, focus=None, gemini=False, reviews=()):
    """Match common English and Hinglish questions, returning an answer and sources."""
    catalog = catalog or load_catalog()
    q = normalize(question)
    titles = _named(q, catalog)
    if not titles and focus:
        titles = [focus]
    local = _local_answer(q, catalog, titles)
    if not gemini or not q or len(titles) > 2:
        return local
    from .gemini import generate, GeminiUnavailable

    movies = titles or catalog.search(q, limit=2)
    if not movies:
        return local
    if reviews and (len(titles) != 1 or (focus and titles[0]["id"] != focus["id"])):
        return _result("Choose one film for these reviews.")
    try:
        text = generate(question, movies, reviews)
    except ImportError:
        local["notice"] = "Install requirements-extra.txt to use Gemini. Showing the local answer."
    except GeminiUnavailable as error:
        local["notice"] = f"{error} Showing the local answer."
    else:
        return {**_result(text, movies), "notice": "Answered by Gemini"}
    return local


def _local_answer(q, catalog, titles):
    if not q:
        return _result("Enter a title, a question or a scene description.")
    if len(titles) > 2:
        return _result("Choose just two films for a comparison.")
    if len(titles) == 2:
        return compare(*titles, family=bool(FAMILY.search(q)))
    if re.search(r"\b(vs|versus|compare|comparison)\b", q):
        return _result("I need two known titles to compare. Check both movie names.")
    q = q.replace("spoiler free", "").replace("without spoilers", "").strip()
    if re.search(r"\b(spoilers?|ending|twist|dies|climax)\b", q):
        return _result("This catalog only includes spoiler-safe summaries.")
    if re.search(r"\b(available|streaming|netflix|ratings?|reviews?|people think|awards?|box office)\b", q):
        return _result("The catalog has no availability, ratings, audience reviews or box office data.")
    if titles:
        movie = titles[0]
        if re.search(r"\b(similar|like|jaisi|jaisa|jaise|recommendations?)\b", q):
            choices = catalog.similar(movie, 3)
            if not choices:
                return _result("There are no related titles in this catalog yet.")
            names = ", ".join(m["title"] for m in choices)
            return _result(f"Similar to {movie['title']} by genre, mood and story: {names}.", choices)
        if re.search(r"\b(direct\w*|made|banayi|banai|nirdeshak)\b", q):
            text = f"{movie['title']} was directed by {movie['director']}." if movie["director"] else "No director listed."
        elif re.search(r"\b(cast|stars?|starring|actors?|actress|acted)\b", q):
            text = f"{movie['title']} features {', '.join(movie['cast'])}." if movie["cast"] else "No cast listed."
        elif re.search(r"\b(when|year|release\w*|kab|runtime|time|minutes?|long|duration|kitni|lambi|genre)\b", q):
            text = _facts(movie)
        elif "language" in q:
            text = f"The primary language of {movie['title']} is {movie['language']}." if movie["language"] else "No language listed."
        elif FAMILY.search(q):
            text = _facts(movie) + "\nCheck the film's age rating before watching with children."
        elif re.search(r"\b(mood|vibe|feel|tone)\b", q):
            text = f"{movie['title']} is tagged {', '.join(movie['moods'])}." if movie["moods"] else "No mood tags listed."
        elif q.removesuffix(" movie") in catalog.titles.get(movie["id"], ()) or re.search(r"\b(plot|story|about|summary|kahani|premise|describe|tell|synopsis)\b", q):
            text = _facts(movie) + "\n" + movie["overview"]
        else:
            return _result("I can answer questions about the director, cast, year, runtime, language or plot.")
        return _result(text, [movie])
    if re.search(r"\b(director|directed|cast|runtime|release|actor|actress)\b", q):
        return _result("I couldn't identify the title. Try its full name.")
    choices = catalog.search(q, limit=3)
    if not choices:
        return _result("I couldn't find a match. Try another title, setting or scene detail.")
    best = choices[0]
    return _result(f"{best['title']} ({best['year']}) — {best['overview']}", choices)
