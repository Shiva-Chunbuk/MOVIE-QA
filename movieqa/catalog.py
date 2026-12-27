"""In-memory BM25 and TF-IDF index over the bundled movie records."""

from collections import Counter
from functools import lru_cache
from importlib.util import find_spec
import json
from math import log, sqrt
from pathlib import Path
import re
import unicodedata


DATA = Path(__file__).resolve().parents[1] / "data" / "movies.json"

ALIASES = {
    "sapna": "dream", "sapne": "dream", "sapno": "dream", "dreams": "dream",
    "antariksh": "space", "samay": "time", "yaad": "memory", "memories": "memory",
    "dosti": "friendship", "dost": "friend", "friends": "friend",
    "dil": "heart", "pyaar": "love", "pyar": "love", "romcom": "romance",
    "majedar": "funny", "mazedar": "funny", "hasna": "funny", "hasane": "funny",
    "bacho": "family", "bachon": "family", "bachchon": "family", "kids": "family",
    "children": "family", "parivar": "family", "darawani": "horror",
    "bhoot": "ghost", "bacha": "child", "beta": "son", "beti": "daughter",
    "papa": "father", "dad": "father", "maa": "mother", "waqt": "time",
    "gaadi": "car", "khana": "food", "bollywood": "hindi", "rona": "emotional",
    "scary": "horror", "comedy": "funny", "comedic": "funny",
    "romantic": "romance", "hilarious": "funny", "wholesome": "uplifting",
    "waves": "wave", "zombie": "zombies", "three": "3", "thrillers": "thriller",
    "animated": "animation", "doston": "friend",
}
STOPWORDS = set("""
a an as and at be by do for from had has have he her him his how i in inside into is
it its me my of on or she that the this to was what which who where with within we you
film films movie movies scene watch find name search give show recommend suggest looking
about like something someone there does want some need man person thing see please
ek mai main hai hain hu ho mein ka ki ke kya ko koi thi tha jisme jismen wali wala
wale aur mujhe naam batao bata kaunsi konsa kaun si se liye andar chahiye karo
dekhna dekhni dekhne log kuch kar bhi h nahi
""".split())


def normalize(text):
    folded = unicodedata.normalize("NFKD", text.casefold())
    folded = "".join(c for c in folded if not 0x300 <= ord(c) <= 0x36F)
    return " ".join(re.findall(r"\w+", folded.replace("_", " ")))


def tokens(text):
    text = normalize(text)
    text = re.sub(r"\bsci\s*fi\b|\bscience fiction\b", "scifi", text)
    text = re.sub(r"\bfeel good\b", "uplifting", text)
    return Counter(ALIASES.get(word, word) for word in text.split() if word not in STOPWORDS)


TIME_RANGE = re.compile(
    r"\b(?:(under|less than|within|up to|below)\s+(\d{1,3})(?:\s*(?:minutes?|mins?))?"
    r"|(\d{1,3})\s*(?:minutes?|mins?)\s+se kam)\b"
)


def feature_text(movie):
    return " ".join([*movie["genres"], *movie["moods"], movie["overview"], *movie["clues"]])


class Catalog:
    def __init__(self, movies):
        self.movies = list(movies)
        self.by_id = {movie["id"]: movie for movie in self.movies}
        if not self.movies or len(self.by_id) != len(self.movies):
            raise ValueError("The catalog needs films with distinct IDs.")
        self.titles = {
            m["id"]: {normalize(name) for name in [m["title"], *m.get("aliases", [])]}
            for m in self.movies
        }
        self.clues = {m["id"]: {normalize(c) for c in m["clues"]} for m in self.movies}
        self.languages = {normalize(m["language"]) for m in self.movies}
        self.documents = {}
        df = Counter()
        for movie in self.movies:
            text = " ".join([movie["title"], str(movie["year"]), movie["director"],
                             *movie["cast"], movie["language"], feature_text(movie)])
            term_counts = tokens(text)
            self.documents[movie["id"]] = term_counts
            df.update(term_counts.keys())
        self.mean_length = sum(doc.total() for doc in self.documents.values()) / len(self.movies)
        self.idf = {term: log((len(self.movies) + 1) / (freq + 0.5)) for term, freq in df.items()}
        self.vectors = {key: self._vector(doc) for key, doc in self.documents.items()}
        self.retriever = None
        if find_spec("langchain_core") and find_spec("faiss"):
            from .retrieval import MovieRetriever
            self.retriever = MovieRetriever.from_catalog(self)

    def _vector(self, counts):
        weights = {word: (1 + log(freq)) * self.idf[word]
                   for word, freq in counts.items() if word in self.idf}
        norm = sqrt(sum(weight ** 2 for weight in weights.values())) or 1
        return {word: value / norm for word, value in weights.items()}

    def _similarities(self, text):
        if self.retriever:
            return {doc.id: doc.metadata["score"] for doc in self.retriever.invoke(text)}
        query = self._vector(tokens(text))
        return {key: sum(weight * vector.get(term, 0) for term, weight in query.items())
                for key, vector in self.vectors.items()}

    def _bm25(self, movie_id, query):
        doc = self.documents[movie_id]
        length_penalty = 1.2 * (0.25 + 0.75 * doc.total() / self.mean_length)
        bm25 = sum(self.idf[word] * doc[word] * 2.2 / (doc[word] + length_penalty)
                   for word in query if word in doc)
        return bm25 / (1 + bm25)

    def search(self, query="", *, language="", genre="", mood="", max_minutes=None, limit=5):
        """Rank exact titles before text matches. Empty queries browse filtered titles."""
        needle = normalize(query)
        duration = TIME_RANGE.search(needle)
        if duration:
            minutes = int(duration[2] or duration[3]) - int(duration[1] not in {"within", "up to"})
            max_minutes = min(minutes, max_minutes) if max_minutes is not None else minutes
            needle = TIME_RANGE.sub("", needle).strip()
        lang = next((word for word in needle.split() if word in self.languages), "")
        if lang:
            language = language or lang
            needle = " ".join(word for word in needle.split() if word != lang)
        words = tokens(needle)
        scores = self._similarities(needle) if words else {}
        browse = not query.strip() or (not words and (duration or lang))
        language, genre, mood = map(normalize, (language, genre, mood))
        exact, ranked = [], []
        scene = needle.removeprefix("a ")
        for movie in self.movies:
            if max_minutes is not None and movie["minutes"] > max_minutes:
                continue
            if language and language != normalize(movie["language"]):
                continue
            if genre and genre not in map(normalize, movie["genres"]):
                continue
            if mood and mood not in map(normalize, movie["moods"]):
                continue
            key = movie["id"]
            if needle in self.titles[key] or scene in self.clues[key]:
                exact.append(movie)
                continue
            score = self._bm25(key, words) + scores.get(key, 0)
            if needle and any(needle in title for title in self.titles[key]):
                score += 2
            if score or browse:
                ranked.append((score, movie))
        if exact:
            return exact[:max(limit, 0)]
        ranked.sort(key=lambda pair: (-pair[0], pair[1]["title"]))
        return [movie for _, movie in ranked[:max(limit, 0)]]

    def similar(self, source, limit=5):
        """Prioritize related genres, moods and clues, excluding the input movie."""
        if isinstance(source, str):
            source = self.by_id[source]
        scores = self._similarities(feature_text(source))

        def similarity(other):
            overlap = scores.get(other["id"], 0)
            for field, weight in (("genres", 0.6), ("moods", 0.35)):
                a, b = set(source[field]), set(other[field])
                overlap += weight * len(a & b) / (len(a | b) or 1)
            return overlap

        candidates = [(similarity(movie), movie) for movie in self.movies if movie["id"] != source["id"]]
        candidates.sort(key=lambda pair: (-pair[0], pair[1]["title"]))
        return [movie for score, movie in candidates if score > 0][:max(limit, 0)]


@lru_cache(maxsize=2)
def _read(path, modified, size):
    return Catalog(json.loads(path.read_text(encoding="utf-8-sig")))


def load_catalog(path=DATA):
    """Reuse unchanged data in this process. Nothing is written to disk."""
    path = Path(path).resolve()
    stat = path.stat()
    return _read(path, stat.st_mtime_ns, stat.st_size)
