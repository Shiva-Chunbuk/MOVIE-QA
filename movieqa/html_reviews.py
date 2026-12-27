"""Extract reviews from a local HTML file you have permission to use."""

from pathlib import Path


_EXTRACT = r"""
const template = document.createElement("template");
template.innerHTML = arguments[0];
const doc = template.content;
doc.querySelectorAll("script, style, noscript").forEach(el => el.remove());
doc.querySelectorAll("br, p").forEach(el => el.after(" "));
const read = el => (el?.getAttribute("content") ?? el?.textContent ?? "").replace(/\s+/g, " ").trim();
const review = '[itemprop~="review"], .review-container';
const rows = [];
for (const card of doc.querySelectorAll(review)) {
  const fields = selector => [...card.querySelectorAll(selector)].filter(el => el.closest(review) === card);
  const text = read(fields('[itemprop~="reviewBody"], .text.show-more__control')[0]);
  if (!text) continue;
  const person = fields('[itemprop~="author"], .display-name-link')[0];
  const author = read(person?.querySelector('[itemprop~="name"]') || person);
  const link = fields('[itemprop~="url"], a.title').find(el => !person?.contains(el));
  const url = (link?.getAttribute("href") || read(link)).trim();
  rows.push({text, author, url});
}
return rows;
"""


def read_html_reviews(path):
    """Read saved markup as inert template content without navigating to it."""
    file = Path(path)
    if ("://" in str(path) or str(file).startswith(("//", "\\\\"))
            or file.suffix.lower() not in {".html", ".htm"} or not file.is_file()):
        raise ValueError("Select a local .html or .htm file.")
    markup = file.read_text(encoding="utf-8-sig")
    if not markup.strip():
        raise ValueError("The HTML file is empty.")
    try:
        from selenium import webdriver
        from selenium.common.exceptions import WebDriverException
    except ImportError as error:
        raise RuntimeError("Install Selenium with python -m pip install selenium to read HTML.") from error

    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--disable-background-networking")
    try:
        with webdriver.Chrome(options=options) as browser:
            browser.execute_cdp_cmd("Network.enable", {})
            browser.execute_cdp_cmd("Network.setBlockedURLs", {"urls": ["*"]})
            rows = browser.execute_script(_EXTRACT, markup)
    except WebDriverException as error:
        raise RuntimeError("Could not read HTML. Check Chrome and ChromeDriver.") from error
    if not rows:
        raise ValueError("No supported reviews with text found in this file.")
    return rows
