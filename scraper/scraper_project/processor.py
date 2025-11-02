# scraper/scraper_project/processor.py
from bs4 import BeautifulSoup
import re

def process_raw_html(raw_html: str) -> dict:
    """
    Clean raw HTML content and return structured data.
    """
    if not raw_html:
        return {"content": ""}

    soup = BeautifulSoup(raw_html, "html.parser")

    # Remove scripts, styles, comments
    for tag in soup(["script", "style"]):
        tag.decompose()

    text = " ".join(s.strip() for s in soup.stripped_strings)
    text = re.sub(r"\s+", " ", text)  # normalize whitespace

    return {"content": text}
