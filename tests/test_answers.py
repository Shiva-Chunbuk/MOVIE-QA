import unittest

from movieqa.answers import ask


class AnswerTests(unittest.TestCase):
    def test_dhoni_title_and_director(self):
        self.assertEqual([s["id"] for s in ask("ms dhoni")["sources"]], ["ms-dhoni"])
        self.assertIn("Neeraj Pandey", ask("ms dhoni ka director kaun hai?")["answer"])

    def test_named_facts(self):
        result = ask("Interstellar ka director kaun hai?")
        self.assertIn("Christopher Nolan", result["answer"])
        self.assertIn("Interstellar", result["sources"][0]["url"])

    def test_family_comparison(self):
        result = ask("Inside Out or Oppenheimer with my daughter?")
        self.assertIn("Inside Out is the one tagged Family", result["answer"])
        self.assertEqual(len(result["sources"]), 2)

    def test_unknown_facts(self):
        for query in ("Who directed ImaginaryFilmX?", "Barbie ending?", "Is Up on Netflix?"):
            with self.subTest(query=query):
                self.assertEqual(ask(query)["sources"], [])

    def test_hinglish_recommendations(self):
        ids = [s["id"] for s in ask("Interstellar jaisi movies batao")["sources"]]
        self.assertTrue(ids)
        self.assertNotIn("interstellar", ids)
