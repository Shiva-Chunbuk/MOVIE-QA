import json
import unittest
from unittest.mock import patch

from movieqa.catalog import DATA, load_catalog


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_catalog()

    def test_reuse_and_title_prefix(self):
        self.assertIs(load_catalog(), self.catalog)
        self.assertEqual(self.catalog.search("interst")[0]["id"], "interstellar")

    def test_dhoni_aliases(self):
        for query in ("ms dhoni", "M. S. Dhoni", "Dhoni", "MSD"):
            with self.subTest(query=query):
                self.assertEqual([m["id"] for m in self.catalog.search(query)], ["ms-dhoni"])

    def test_clues(self):
        for clue, expected in [
            ("sapne ke andar sapna", "inception"),
            ("giant wave on a water planet", "interstellar"),
            ("teen dost engineering college", "3-idiots"),
        ]:
            with self.subTest(clue=clue):
                self.assertEqual(self.catalog.search(clue)[0]["id"], expected)

    def test_exact_scene_ignores_loose_matches(self):
        for clue in ("a dream within a dream", "sapne ke andar sapna"):
            self.assertEqual([m["id"] for m in self.catalog.search(clue)], ["inception"])

    def test_filters(self):
        matches = self.catalog.search("thriller under 90 minutes")
        self.assertTrue(matches)
        self.assertTrue(all(m["minutes"] < 90 for m in matches))
        hindi = self.catalog.search(language="hindi", genre="comedy")
        self.assertTrue(hindi)
        self.assertTrue(all(m["language"] == "Hindi" and "Comedy" in m["genres"] for m in hindi))
        self.assertFalse(self.catalog.search("xyznonexistent"))

    def test_recommendations_exclude_source(self):
        similar = self.catalog.similar("arrival")
        self.assertTrue(similar)
        self.assertNotIn("arrival", [m["id"] for m in similar])

    def test_retriever_sources(self):
        retriever = self.catalog.retriever
        if retriever is None:
            self.skipTest("requires LangChain and FAISS")
        doc = retriever.invoke("growing potatoes on Mars")[0]
        self.assertEqual(doc.id, "the-martian")
        movie = self.catalog.by_id[doc.id]
        self.assertEqual(doc.page_content, movie["overview"])
        self.assertEqual(doc.metadata["source"], movie["url"])
        self.assertEqual(retriever.invoke("xyznonexistent"), [])

    def test_faiss_matches_python(self):
        if self.catalog.retriever is None:
            self.skipTest("requires LangChain and FAISS")
        query = "astronaut on Mars"
        scores = self.catalog._similarities(query)
        with patch.object(self.catalog, "retriever", None):
            expected = self.catalog._similarities(query)
        for key, score in expected.items():
            self.assertAlmostEqual(scores.get(key, 0), score, places=6)


class CatalogTests(unittest.TestCase):
    movies = json.loads(DATA.read_text(encoding="utf-8"))

    def test_ids_and_references(self):
        for field in ("id", "url"):
            self.assertEqual(len({m[field] for m in self.movies}), len(self.movies), field)
        for movie in self.movies:
            self.assertRegex(movie["id"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
            self.assertRegex(movie["url"], r"^https://en\.wikipedia\.org/wiki/[^/?#\s]+$")

    def test_metadata(self):
        moods = set("uplifting funny emotional suspenseful mind-bending thoughtful "
                    "adventurous romantic cozy intense".split())
        for movie in self.movies:
            with self.subTest(movie=movie["id"]):
                for key, minimum in (("year", 1888), ("minutes", 1)):
                    self.assertIs(type(movie[key]), int)
                    self.assertGreaterEqual(movie[key], minimum)
                for key in ("title", "director", "language", "overview"):
                    self.assertTrue(isinstance(movie[key], str) and movie[key].strip(), key)
                for key, minimum in (("cast", 1), ("genres", 1), ("moods", 2), ("clues", 3)):
                    values = movie[key]
                    self.assertIsInstance(values, list)
                    self.assertGreaterEqual(len(values), minimum)
                    self.assertTrue(all(isinstance(v, str) and v and v == v.strip() for v in values))
                    self.assertEqual(len({v.casefold() for v in values}), len(values))
                self.assertTrue(moods.issuperset(movie["moods"]))

    def test_example_coverage(self):
        self.assertTrue(any("Thriller" in m["genres"] and m["minutes"] < 90 for m in self.movies))
        for language, genre in (("Hindi", "Comedy"), ("Japanese", "Family")):
            self.assertTrue(any(m["language"] == language and genre in m["genres"] for m in self.movies))
        inception = next(m for m in self.movies if m["id"] == "inception")
        self.assertIn("sapne", " ".join(inception["clues"]))
