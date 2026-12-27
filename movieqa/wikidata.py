from functools import lru_cache

from .online import get_json


def _entities(ids, props):
    data = get_json("www.wikidata.org", action="wbgetentities", ids=ids,
                    languages="en", languagefallback=1, props=props)
    return data.get("entities", {})


def _english(entity, field="labels"):
    return entity.get(field, {}).get("en", {}).get("value", "")


def _genre(label):
    name = label.casefold().removesuffix(" film")
    return {"science fiction": "Sci-Fi", "animated": "Animation", "biographical": "Biography",
            "historical": "History", "romantic": "Romance"}.get(name, name.title())


@lru_cache(maxsize=128)
def film(item_id):
    item = _entities(item_id, "labels|descriptions|claims").get(item_id, {})
    title = _english(item)

    def values(prop):
        for claim in item.get("claims", {}).get(prop, []):
            if claim.get("rank") != "deprecated":
                yield claim["mainsnak"].get("datavalue", {}).get("value", {})

    if not title or not any(v.get("id") == "Q11424" for v in values("P31")):
        return None

    limits = {"P57": 2, "P161": 6, "P364": 1, "P136": 3}
    refs = {prop: [v["id"] for v in values(prop) if "id" in v][:n] for prop, n in limits.items()}
    ids = dict.fromkeys(key for group in refs.values() for key in group)
    labels = _entities("|".join(ids), "labels") if ids else {}

    def names(prop):
        return [name for key in refs[prop] if (name := _english(labels.get(key, {})))]

    years = [int(v["time"][1:5]) for v in values("P577") if v.get("time", "").startswith("+")]
    minutes = next((round(float(v["amount"])) for v in values("P2047")
                    if v.get("unit", "").endswith("/Q7727")), None)
    return {
        "id": item_id, "title": title, "year": min(years, default=None), "minutes": minutes,
        "language": "".join(names("P364")), "director": ", ".join(names("P57")),
        "cast": names("P161"), "genres": [_genre(name) for name in names("P136")],
        "moods": [], "clues": [], "overview": _english(item, "descriptions"),
        "url": f"https://www.wikidata.org/wiki/{item_id}",
    }
