"""Run with python -m uvicorn movieqa.api:app."""

from pathlib import Path
import re

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .answers import ask, compare
from .catalog import load_catalog
from .gemini import api_key
from .online import search_titles, title_query
from .reviews import analyze_reviews
from .wikidata import film

app = FastAPI(title="Movie QA", docs_url=None, redoc_url=None)
web = Path(__file__).resolve().parents[1] / "web"


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    movie_id: str | None = None
    online: bool = False
    gemini: bool = False
    review_text: str = Field(default="", max_length=4200)


class Review(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    url: str = ""
    author: str = ""


@app.get("/catalog")
def catalog():
    art = [file.stem for file in (web / "art").glob("*.jpg")]
    return {"movies": load_catalog().movies, "art": art, "gemini": bool(api_key())}


@app.get("/search")
def search(q: str = "", language: str = "", genre: str = "", mood: str = "",
           max_minutes: int | None = Query(None, ge=1), limit: int = Query(5, ge=1, le=100)):
    return load_catalog().search(q, language=language, genre=genre, mood=mood,
                                 max_minutes=max_minutes, limit=limit)


def _by_id(movie_id):
    try:
        item = film(movie_id) if re.fullmatch(r"Q[0-9]{1,12}", movie_id) else load_catalog().by_id.get(movie_id)
    except (OSError, ValueError) as error:
        raise HTTPException(503, "Online film details are temporarily unavailable.") from error
    if item is None:
        raise HTTPException(status_code=404, detail="Unknown movie ID")
    return item


@app.get("/movies/{movie_id}")
def movie(movie_id: str):
    item = _by_id(movie_id)
    return {"movie": item, "similar": load_catalog().similar(item)}


@app.get("/compare")
def comparison(first: str, second: str, family: bool = False):
    return compare(_by_id(first), _by_id(second), family=family)


@app.post("/ask")
def answer(request: Question):
    focus = _by_id(request.movie_id) if request.movie_id else None
    catalog = load_catalog()
    if request.gemini:
        return ask(request.question, catalog, focus=focus, gemini=True,
                   reviews=request.review_text.splitlines())
    local = ask(request.question, catalog, focus=focus)
    if request.online and not focus:
        query = title_query(request.question, catalog)
        if query:
            try:
                matches = search_titles(query)
            except (OSError, ValueError):
                local["notice"] = "Online search is unavailable. Showing local results only."
            else:
                if matches:
                    return {"answer": "Select a film for details.", "sources": [], "matches": matches}
                local["notice"] = "No matching title on Wikipedia."
    return local


@app.post("/reviews")
def reviews(entries: list[Review]):
    return analyze_reviews(dict(entry) for entry in entries)


if web.is_dir():
    app.mount("/", StaticFiles(directory=web, html=True), name="web")
