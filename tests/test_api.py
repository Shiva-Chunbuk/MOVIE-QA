import unittest

from fastapi import HTTPException
from movieqa.api import Question, answer, movie, comparison


class ApiTests(unittest.TestCase):
    def test_selection_context(self):
        result = answer(Question(question="Who directed this?", movie_id="inception"))
        self.assertIn("Christopher Nolan", result["answer"])
        self.assertEqual(len(comparison("barbie", "oppenheimer")["sources"]), 2)

    def test_unknown_id(self):
        with self.assertRaises(HTTPException) as error:
            movie("unknown-id")
        self.assertEqual(error.exception.status_code, 404)
