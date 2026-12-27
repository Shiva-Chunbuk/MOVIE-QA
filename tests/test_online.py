import unittest
from unittest.mock import patch

from movieqa.api import Question, answer
from movieqa.online import search_titles


@patch("movieqa.online.get_json")
class OnlineTests(unittest.TestCase):
    def setUp(self):
        search_titles.cache_clear()
        self.addCleanup(search_titles.cache_clear)

    def test_local_queries_skip_wikipedia(self, fetch):
        for query in ("ms dhoni", "sapne ke andar sapna"):
            self.assertTrue(answer(Question(question=query, online=True))["sources"])
        answer(Question(question="Jawan", movie_id="inception", online=True))
        answer(Question(question="Jawan"))
        fetch.assert_not_called()

    def test_title_search_filters_and_caches(self, fetch):
        def page(index, title, description):
            return {"index": index, "pageid": index, "title": title, "description": description,
                    "pageprops": {"wikibase_item": f"Q{index}"}}

        fetch.return_value = {"query": {"pages": [
            page(1, "Jawan (soundtrack)", "2023 soundtrack album"),
            page(2, "Jawan (film)", "2023 film directed by Atlee"),
            page(3, "Pathaan (film)", "2023 action film"),
        ]}}
        matches = answer(Question(question="Jawan", online=True))["matches"]
        self.assertEqual([(m["id"], m["title"]) for m in matches], [("Q2", "Jawan")])
        self.assertEqual(search_titles("jawan"), matches)
        fetch.assert_called_once()

    def test_timeout_keeps_local_answer(self, fetch):
        fetch.side_effect = TimeoutError
        result = answer(Question(question="Jawan", online=True))
        self.assertIn("unavailable", result.pop("notice"))
        self.assertEqual(result, answer(Question(question="Jawan")))

    def test_hindi_title_keeps_vowel_marks(self, fetch):
        fetch.return_value = {"search": [{"id": "Q949228", "label": "Sholay",
                                          "description": "1975 Indian film by Ramesh Sippy"}]}
        matches = answer(Question(question="शोले", online=True))["matches"]
        self.assertEqual(matches[0]["title"], "Sholay")
        self.assertEqual(fetch.call_args.kwargs["search"], "शोले")
