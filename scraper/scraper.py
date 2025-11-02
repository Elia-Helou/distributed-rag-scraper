import requests
from bs4 import BeautifulSoup

def scrape_website(url):
    try:
        print(f"Scraping: {url}")
        response = requests.get(url, timeout=10)
        response.raise_for_status()  # Raise error if request fails
        soup = BeautifulSoup(response.text, "lxml")

        # Example: extract all titles and links
        titles = [tag.get_text() for tag in soup.find_all("h1")]
        links = [a["href"] for a in soup.find_all("a", href=True)]

        print("Titles found:", titles)
        print("Links found:", len(links))
    except Exception as e:
        print("Error:", e)

if __name__ == "__main__":
    scrape_website("https://example.com")