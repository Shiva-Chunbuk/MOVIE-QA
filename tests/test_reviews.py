from pathlib import Path
import tempfile
import unittest

from movieqa.reviews import analyze_reviews, read_reviews


class ReviewTests(unittest.TestCase):
    def test_row_links_and_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            csv = Path(directory) / "reviews.csv"
            csv.write_text("Review,Review_Url\nLoved it,a\nNot good,b\n  ,c\nMast,d\n", encoding="utf8")
            report = analyze_reviews(read_reviews(csv))
        self.assertEqual(report["counts"], {"positive": 2, "negative": 1, "neutral": 0})
        self.assertEqual([r["url"] for r in report["reviews"]], ["a", "b", "d"])

    def test_empty_input(self):
        self.assertEqual(analyze_reviews([])["total"], 0)
