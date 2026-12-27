import os
from pathlib import Path
import tempfile
import unittest

from movieqa.html_reviews import read_html_reviews
from movieqa.reviews import read_reviews


class HtmlReviewTests(unittest.TestCase):
    def test_local_files_only(self):
        with tempfile.TemporaryDirectory() as directory:
            empty = Path(directory) / "empty.html"
            empty.write_text(" ", encoding="utf-8")
            for path in (empty, "reviews.csv", "https://example.org/reviews.html"):
                with self.assertRaises(ValueError):
                    read_html_reviews(path)

    @unittest.skipUnless(os.getenv("MOVIEQA_BROWSER_TESTS") == "1", "requires Chrome and Selenium")
    def test_saved_reviews(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "reviews.htm"
            path.write_text("""
                <article itemprop="review">
                  <span itemprop="author"><a itemprop="url" href="/profile">
                    <span itemprop="name">Ana</span></a></span>
                  <link itemprop="url" href="/one">
                  <p itemprop="reviewBody">Loved<br>it!</p>
                </article>
                <div class="review-container">
                  <a class="title" href="/two">Review</a>
                  <span class="display-name-link">Sam</span>
                  <div class="text show-more__control">Too slow.</div>
                </div>
                <div itemprop="review"><p itemprop="reviewBody"> </p></div>
                <script>document.body.remove()</script>
            """, encoding="utf-8")
            self.assertEqual(read_reviews(path), [
                {"text": "Loved it!", "author": "Ana", "url": "/one"},
                {"text": "Too slow.", "author": "Sam", "url": "/two"},
            ])
