# MovieQA

Find a movie from a scene you remember, ask about the cast or compare two films. Try `sapne ke andar sapna`. MovieQA finds *Inception*, shows a short summary and links to the source.

The local catalog covers **53 films in six languages**. You can search it in English or Hinglish without an API key. For other titles, the browser can search Wikipedia and Wikidata. For questions that need more context, you can turn on Gemini.

[Quick start](#quick-start) · [Search](#how-search-works) · [Gemini setup](#optional-gemini-setup) · [Reviews](#review-analysis) · [API](#api-examples) · [What changed](#what-changed)

![Searching for sapne ke andar sapna returns Inception and a link to its source](docs/scene-result.png)

## Quick start

Use Python 3.10 or newer. MovieQA has been tested with Python 3.11. Clone the repository and run the commands from its root directory.

```sh
git clone https://github.com/Shiva-Chunbuk/MOVIE-QA.git
cd MOVIE-QA
```

Create an isolated environment. Choose the commands for your shell.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS or Linux**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

Install the dependencies and start the app.

```sh
python -m pip install -r requirements-extra.txt
python -m uvicorn movieqa.api:app --host 127.0.0.1 --port 8000
```

Open [MovieQA](http://127.0.0.1:8000/) and press `/` to search. The [FastAPI server](movieqa/api.py) serves both the [web interface](web/) and the API. Stop it with `Ctrl+C`.

For a smaller install, use [`requirements.txt`](requirements.txt) in the install command. It supports the browser, online title lookup, local questions, comparisons and CSV reviews. [`requirements-extra.txt`](requirements-extra.txt) includes those dependencies and adds LangChain, FAISS, Selenium and the Gemini integration.

### Try it

For a local search, uncheck **Search Wikipedia and Wikidata on submit** and leave **Ask Gemini** off. Suggestions appear as you type. Press **Enter** to ask a question.

| Try this | Expected result |
| --- | --- |
| `MSD` or `ms dhoni` | *M.S. Dhoni: The Untold Story* |
| `an astronaut growing potatoes` | *The Martian* ranks first |
| `thrillers under 90 minutes` | *Phone Booth* and *Run Lola Run* |
| `Interstellar jaisi movies` | *The Martian*, *Dune* and *Arrival* |
| `Interstellar vs Inception` | *Inception* is 21 minutes shorter |
| `Jawan` or `जवान` with online search enabled | Select the 2023 film and choose **Show the cast** |

Open a film to ask `Who directed it?`, see related titles or add it to **Watchlist**. The watchlist lives in that browser's `localStorage`. **Compare** shows two records and calculates the runtime difference when both durations are available.

## How search works

The browser requests local suggestions from `GET /search`. On submission, `POST /ask` prepares a local answer first. The next step depends on the selected options and whether a film is already open.

```mermaid
flowchart TD
    accTitle: From a movie query to an answer
    accDescr: Typing shows local suggestions. Submitting prepares a local answer. Optional title lookup returns matches for selection, while Gemini can answer from retrieved passages.
    Q([Movie title, scene or question]) -->|Typing| S["GET /search<br/>Local suggestions"]
    Q -->|Submit| A["POST /ask<br/>Prepare a local answer"]
    A --> Mode{Which path?}
    Mode -->|Local| L["Answer and source links"]
    Mode -->|Online title| W["Wikipedia or Wikidata"]
    Mode -->|Ask Gemini| G["Retrieve passages<br/>and generate an answer"]
    W -->|Matches| P["Choose a title"]
    W -->|No match or timeout| L
    G -->|API error| L
    G -->|Success| R["Gemini answer and film links"]
    S -->|Select| D["Film details and related titles"]
    P --> D
    L -->|Open film| D
    R -->|Open film| D

    classDef local fill:#e5f1ff,stroke:#5080ad,color:#132f4c
    classDef online fill:#def5ec,stroke:#40846c,color:#123c30
    classDef optional fill:#f1eaff,stroke:#8266ae,color:#36234c
    classDef action fill:#fff0c8,stroke:#b3842b,color:#4b3307
    class S,A,L local
    class W,P online
    class G,R optional
    class Q,D,Mode action
```

### Local answers

For `Who directed Inception?`, [`ask()`](movieqa/answers.py) identifies the title and maps `directed` to the `director` field. Python fills in the sentence “Inception was directed by Christopher Nolan.” The response includes a link to the film record's source. The same rules handle cast, release year, runtime, language, mood and a short plot summary.

The catalog has no streaming availability, audience ratings or box office figures. A family comparison checks the genre tags. It cannot establish an age rating.

### Online titles

The browser enables **Search Wikipedia and Wikidata on submit** by default. The API defaults to local search. The [lookup rules](movieqa/online.py) skip known titles, aliases, exact clues and common question patterns.

For eligible searches, Devanagari text goes to Wikidata. Other titles go to English Wikipedia. A year helps distinguish remakes, as in `Animal 2023`. The server returns up to five matches. Selecting one loads available credits, language, runtime and genres through its [Wikidata ID](movieqa/wikidata.py). The server caches lookups in memory.

An online search can send the submitted text to Wikimedia. Opening a previously saved online film also requires a connection to load its details.

## Local ranking

The [catalog](movieqa/catalog.py) builds an index from the titles, years, credits, languages, genres, moods, summaries and scene clues in [`data/movies.json`](data/movies.json). Each film gets one vector. The bundled catalog has **1,435 distinct terms**, so each vector has 1,435 dimensions. That number changes as the vocabulary changes.

```mermaid
flowchart TD
    accTitle: Exact matches and local ranking
    accDescr: Filters narrow the films. Exact title, alias or scene matches take priority. Other matches combine a term score, vector similarity and a title bonus.
    Q["Normalize the query<br/>and apply filters"] --> E{"Exact title, alias<br/>or scene clue?"}
    E -->|Yes| X["Return exact matches"]
    E -->|No| T["Remove common words<br/>and map known variants"]
    T --> B["BM25<br/>Weight distinctive terms"]
    T --> V["TF-IDF<br/>Build a unit query vector"]
    V --> C["Cosine similarity<br/>FAISS or Python"]
    B --> Rank["Add both scores<br/>and the partial title bonus"]
    C --> Rank
    Rank --> Results["Sort by score, then title"]

    classDef index fill:#e5f1ff,stroke:#5080ad,color:#132f4c
    classDef answer fill:#def5ec,stroke:#40846c,color:#123c30
    classDef choice fill:#fff0c8,stroke:#b3842b,color:#4b3307
    class Q,T,B,V,C,Rank index
    class X,Results answer
    class E choice
```

**Exact clues.** The catalog lists `sapne ke andar sapna` as a clue for *Inception*. Only exact matches are returned, even if other films contain the word `dream`.

**Broader matches.** Try `an astronaut growing potatoes`. After removing `an`, the query contains three terms. Three films mention `astronaut`. Only *The Martian* also contains `growing` and `potatoes`. Here are the scores for the bundled catalog, rounded to three decimals.

| Film | BM25 after scaling | Cosine similarity | Final score |
| --- | ---: | ---: | ---: |
| The Martian | 0.908 | 0.287 | 1.195 |
| Gravity | 0.747 | 0.070 | 0.817 |
| Moon | 0.734 | 0.061 | 0.795 |

BM25 accounts for repeated words and document length. MovieQA scales its raw score with `score / (1 + score)`. TF-IDF gives more weight to terms that appear in fewer films. The [LangChain retriever](movieqa/retrieval.py) uses FAISS `IndexFlatIP` on normalized vectors, so the inner product equals cosine similarity. The smaller install computes the same similarity in Python.

A partial title match adds two points. None of the three films above received that bonus. The local vocabulary maps words such as `sapne` to `dream`. A paraphrase with no shared terms or known aliases can go unmatched.

**Recommendations.** For **More like this**, MovieQA compares the selected film's description, genres, moods and clues against the local films. It adds weights of 0.60 for genre overlap and 0.35 for mood overlap. Each overlap is the fraction of shared tags among all distinct tags in that category. The selected film is excluded.

## Optional Gemini setup

You can run MovieQA without a key. To ask a question using retrieval-augmented generation (RAG), install the extended dependencies and follow these steps.

1. Create a key in [Google AI Studio](https://aistudio.google.com/apikey). To stay on the free tier, use a project with **no linked billing account**. MovieQA cannot verify the tier of a key. Check Google's [billing settings](https://aistudio.google.com/docs/billing) and [current model pricing](https://aistudio.google.com/docs/pricing).
2. If `.env` is missing, copy [`.env.example`](.env.example) to `.env` beside `README.md`. In `.env`, paste the key after `MOVIEQA_GEMINI_KEY=` and save. Git ignores the file. An environment variable of the same name takes precedence.
3. Refresh the browser. Open *Inside Out* and look **directly below the question box**. Check **Ask Gemini**, enter `How was the film received?` and submit. The checkbox appears when the server detects a key. It starts unchecked.

![Inside Out with Ask Gemini selected below the question box and two optional reviews](docs/gemini-option.png)

You can include reviews for **one film**. Enter one per line. The app uses up to six lines and the first 700 characters of each. For a comparison, leave out the reviews and name both films in the question.

### How Gemini uses the sources

[MovieQA](movieqa/gemini.py) identifies up to two films before making a model request. For a film outside the catalog, first use online title lookup, open the right result and then select **Ask Gemini**. This option skips online title search for the question itself.

```mermaid
flowchart TD
    accTitle: Retrieval and answer generation with Gemini
    accDescr: MovieQA sends a question and short passages for embedding, ranks the passages in a temporary local FAISS index and passes selected evidence to Gemini. Unavailable services leave the local answer in place.
    F["One or two matched films"] --> Facts["Film records"]
    F --> Wiki["Wikipedia introductions<br/>when available"]
    Facts --> P["Candidate passages"]
    Wiki --> P
    Notes["Optional reviews<br/>for one film"] --> P
    P --> V["Gemini Embedding 2<br/>Embed question and passages"]
    V --> I["Local FAISS index<br/>Rank by cosine similarity"]
    I --> K["Up to four passages<br/>Two per film for comparisons"]
    K --> G["Gemini 3.5 Flash-Lite<br/>Write an answer"]
    G -->|Complete| A["Answer and film links"]
    V -->|Request fails| L["Local answer with notice"]
    G -->|Error or incomplete| L

    classDef local fill:#e5f1ff,stroke:#5080ad,color:#132f4c
    classDef remote fill:#f1eaff,stroke:#8266ae,color:#36234c
    classDef result fill:#def5ec,stroke:#40846c,color:#123c30
    classDef fallback fill:#fff0c8,stroke:#b3842b,color:#4b3307
    class F,Facts,Wiki,Notes,P,I,K local
    class V,G remote
    class A result
    class L fallback
```

The first Google request uses [`gemini-embedding-2`](https://aistudio.google.com/docs/embeddings). It receives the question and all candidate passages, including any reviews you choose to submit. The second sends the question and retrieved passages to [`gemini-3.5-flash-lite`](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite). The FAISS index for these passages lasts for one request. The local TF-IDF index stays separate.

The prompt asks Gemini to distinguish Wikipedia coverage from the reviews you supplied. The source links point to films. They do not verify individual claims in a generated answer. If the API times out, reaches its quota or returns an incomplete result, check the notice above the local answer.

**Privacy.** Google may use free-tier inputs to improve its products. Exclude private text. Keep the key out of notebooks, browser code and commits. Run the server on `127.0.0.1` for personal use. Anyone with access to this server can submit questions against its configured key.

## Review analysis

Choose **Analyze your reviews** at the bottom of the page or **Reviews** on a film. Paste one review per line. This [local scorer](movieqa/reviews.py) runs independently of Gemini and the movie index.

```mermaid
flowchart TD
    accTitle: How review text becomes a sentiment report
    accDescr: The web form, a UTF-8 CSV or a saved HTML page supply review text. MovieQA scores each nonempty review, then reports totals and retains available source links.
    Web["Pasted reviews"] --> API["POST /reviews"]
    CSV["UTF-8 CSV"] --> Rows["Read review rows"]
    HTML["Saved HTML"] --> Chrome["Selenium and Chrome"]
    API --> Text["Skip empty reviews"]
    Rows --> Text
    Chrome --> Text
    Text --> Score["Count positive and negative words<br/>and handle nearby negations"]
    Score --> Counts["Positive, neutral and negative totals"]
    Score --> Items["Labeled reviews with available links"]

    classDef input fill:#fff0c8,stroke:#b3842b,color:#4b3307
    classDef local fill:#e5f1ff,stroke:#5080ad,color:#132f4c
    classDef result fill:#def5ec,stroke:#40846c,color:#123c30
    class Web,CSV,HTML input
    class API,Rows,Chrome,Text,Score local
    class Counts,Items result
```

To reproduce the result in a terminal, save this as `data/reviews.csv` in UTF-8.

```csv
text
Great acting
Not good
Good but boring
```

```sh
python -m movieqa --reviews data/reviews.csv
```

The result has **one positive, one negative and one neutral** review. `Not` reverses the score of `good`. In the last review, `good` and `boring` cancel out. The English and Hinglish word lists can miss sarcasm and context.

CSV files need a `text` column. Optional `author` and `url` columns stay attached to their review. Older files with `Review`, `Author` and `Review_Url` also work.

### Import saved HTML

The [Selenium importer](movieqa/html_reviews.py) accepts a local UTF-8 `.html` or `.htm` file. It opens headless Chrome and parses the saved markup in an inert template. It supports Schema.org `review` and `reviewBody` fields and older `.review-container` blocks. ChromeDriver may download on first use.

```sh
python -m movieqa --reviews data/reviews.html
```

Use a page you have permission to process. The importer does not visit IMDb or accept a remote URL. The browser displays totals. The CLI and API also return individual labels and available source links.

## Python and notebook

The command line works from the repository root without starting the server. Only the last command below asks Google to process a question.

```sh
python -m movieqa "Who directed Inception?"
python -m movieqa "Interstellar jaisi movies"
python -m movieqa --gemini "How was Inside Out received?"
```

Open [Movie QA.ipynb](Movie%20QA.ipynb) in Jupyter or VS Code and select the same Python environment. Install a notebook runner separately if needed. Run the cells in order to inspect vector scores, filter movies, compare titles and analyze a file. The final cell skips Google calls until you fill in `gemini_question`. Set `include_reviews` only when you want to share text from `review_file`.

## API examples

With the server running, send requests to `http://127.0.0.1:8000`. Use JSON for POST bodies. A local ID such as `inception` identifies a bundled film. Online matches use Wikidata IDs beginning with `Q`.

| Request | Example or response |
| --- | --- |
| `GET /catalog` | Film records, available artwork IDs and a `gemini` flag indicating whether the server found a key |
| `GET /search` | `?language=Hindi&genre=Comedy&max_minutes=180` |
| `POST /ask` | `{"question":"Jawan","online":true}` |
| `GET /movies/inception` | The film and up to five related titles |
| `POST /ask` | `{"movie_id":"inception","question":"Who directed it?"}` |
| `GET /compare` | `?first=interstellar&second=inception` |
| `POST /reviews` | `[{"text":"Great acting"},{"text":"Not good"}]` |

### Ask a follow-up question

Use `movie_id` to keep the film in context. This example uses the Python standard library.

```python
import json
from urllib.request import Request, urlopen

question = {"movie_id": "inception", "question": "Who directed it?"}
request = Request(
    "http://127.0.0.1:8000/ask",
    data=json.dumps(question).encode(),
    headers={"Content-Type": "application/json"},
)
with urlopen(request, timeout=10) as response:
    print(json.load(response))
```

For the bundled *Inception* record, the server returns the following JSON.

```json
{
  "answer": "Inception was directed by Christopher Nolan.",
  "sources": [
    {
      "id": "inception",
      "title": "Inception",
      "year": 2010,
      "url": "https://en.wikipedia.org/wiki/Inception"
    }
  ]
}
```

- `GET /search` accepts `q`, `language`, `genre`, `mood`, `max_minutes` and `limit`. The default limit is five. The maximum is 100. `max_minutes=90` includes 90 minutes, while `under 90 minutes` excludes it.
- `POST /ask` accepts a required `question` and optional `movie_id`, `online`, `gemini` and `review_text`. Both flags default to `false`. Set `gemini` to `true` for the optional model workflow. It takes priority over `online`.
- If the response contains `matches`, select one and pass its `id` as `movie_id`. When a lookup fails, check `notice`. An unknown film ID returns HTTP 404. An unavailable Wikidata detail request returns HTTP 503.

## What changed

The [original notebook](https://github.com/Shiva-Chunbuk/MOVIE-QA/blob/4f18f57fef766d2cb12833d749285de07881536b/Movie%20QA.ipynb) built a LangChain agent for each film. The app now shares one catalog between the web interface, API, CLI and notebook.

| Step | Original notebook | Current app |
| --- | --- | --- |
| Sources | Wikipedia articles and IMDb reviews collected with Selenium | Local film records, optional Wikimedia lookups and reviews you supply |
| Vectors | Google `models/embedding-001` on document chunks | Local TF-IDF for film search and optional Gemini Embedding 2 for passages |
| Retrieval | FAISS for reviews and a BM25/FAISS ensemble for Wikipedia | BM25 and cosine similarity for film search, plus a separate FAISS index for Gemini requests |
| Answers | LangChain agents using `gemini-1.0-pro` | Python rules by default and Gemini 3.5 Flash-Lite on request |
| Review import | A browser collected reviews from live pages | Pasted text, CSV or saved HTML with Selenium |

## Extending the catalog

1. Copy a film in [`data/movies.json`](data/movies.json). Choose a unique lowercase `id` with hyphens and a unique English Wikipedia `url`.
2. Fill in `title`, `year`, `minutes`, `language`, `director`, `cast`, `genres` and `overview`. Include at least two `moods` and three `clues`. Use `aliases` for alternate titles or abbreviations.
3. Run the tests and refresh the page. The server rebuilds the in-memory index on the next lookup after the file changes.

The repository ships with title cards. To use your own artwork, place `<id>.jpg` and `wide-<id>.jpg` in `web/art/`. The folder stays local.

## Tests

```sh
python -m unittest discover -s tests -v
```

The [test suite](tests/) checks catalog consistency, ranking, questions, comparisons, review labels and fallback behavior. It simulates Wikimedia and Google responses. The extended installation also checks FAISS against the Python scores. To include the saved HTML test, install Chrome and set `MOVIEQA_BROWSER_TESTS=1` before running the suite.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| **Ask Gemini** is missing | Install the extended dependencies in the server's environment. Check that `.env` is beside `README.md`, contains a nonempty `MOVIEQA_GEMINI_KEY` and has no `.txt` suffix. Refresh the page. |
| Gemini falls back to a local answer | Read the notice. Check key access and quota in AI Studio. The checkbox only confirms that the server found a value. |
| A title is missing | Search the full title and year with online lookup enabled. For a scene description, try distinctive words from the film. |
| HTML import returns no reviews | Check that the saved file contains the review text and supported markup. A page that loads reviews later may save only an empty container. |

