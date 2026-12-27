import unittest
from unittest.mock import patch

from movieqa.wikidata import film


class WikidataTests(unittest.TestCase):
    @patch("movieqa.wikidata.get_json")
    def test_film_batches_labels(self, fetch):
        self.addCleanup(film.cache_clear)

        def claim(**value):
            return {"mainsnak": {"datavalue": {"value": value}}}

        def label(name):
            return {"labels": {"en": {"value": name}}}

        claims = {"P31": [claim(id="Q11424")], "P577": [claim(time="+2023-09-07")],
                  "P2047": [claim(unit="1", amount="+2"), claim(unit="/Q7727", amount="+169")],
                  "P57": [claim(id="Q2")], "P136": [claim(id="Q3")]}
        fetch.side_effect = [
            {"entities": {"Q1": {**label("Jawan"), "claims": claims}}},
            {"entities": {"Q2": label("Atlee"), "Q3": label("action film")}},
        ]
        movie = film("Q1")
        self.assertEqual((movie["year"], movie["minutes"], movie["director"]), (2023, 169, "Atlee"))
        self.assertEqual(movie["genres"], ["Action"])
        self.assertIs(film("Q1"), movie)
        self.assertEqual(fetch.call_count, 2)
