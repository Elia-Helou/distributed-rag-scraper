import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse


def crawl_url(url):
    """Fetch a single URL, return raw HTML and links"""
    try:
        # Add headers to look like a real browser
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }

        response = requests.get(url, timeout=10, headers=headers)
        if response.status_code != 200:
            print(f"[Spider] ❌ Failed to fetch: {url}")
            return None

        html = response.text
        soup = BeautifulSoup(html, "html.parser")

        links = [a["href"] for a in soup.find_all("a", href=True)]
        domain = urlparse(url).netloc

        return {
            "url": url,
            "domain": domain,
            "raw_html": html,
            "links": links
        }

    except Exception as e:
        print(f"[Spider] Exception for {url}: {e}")
        return None
