import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
import json
import time
from typing import List, Dict
import feedparser
from tqdm import tqdm
from dateutil import parser as date_parser


class BloombergScraper:
    def __init__(self):
        self.base_url = "https://www.bloomberg.com"
        self.rss_feeds = [
            "https://feeds.bloomberg.com/markets/news.rss",
            "https://feeds.bloomberg.com/politics/news.rss",
            "https://feeds.bloomberg.com/technology/news.rss",
        ]
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }

    def scrape_rss_feeds(self, days_back: int = 4) -> List[Dict]:
        cutoff_date = datetime.now() - timedelta(days=days_back)
        articles = []
        seen_urls = set()

        print(f"Scraping Bloomberg articles from the last {days_back} days...")

        for feed_url in tqdm(self.rss_feeds, desc="Processing RSS feeds"):
            try:
                feed = feedparser.parse(feed_url)
                for entry in feed.entries:
                    try:
                        if hasattr(entry, 'published_parsed') and entry.published_parsed:
                            published = datetime(*entry.published_parsed[:6])
                        elif hasattr(entry, 'updated_parsed') and entry.updated_parsed:
                            published = datetime(*entry.updated_parsed[:6])
                        elif hasattr(entry, 'published'):
                            published = date_parser.parse(entry.published)
                        else:
                            continue
                    except (TypeError, ValueError, AttributeError):
                        continue

                    if published >= cutoff_date and entry.link not in seen_urls:
                        article = {
                            "url": entry.link,
                            "title": entry.title,
                            "published_date": published.isoformat(),
                            "summary": entry.get("summary", ""),
                            "source": "Bloomberg",
                        }
                        articles.append(article)
                        seen_urls.add(entry.link)

                time.sleep(1)

            except Exception as e:
                print(f"Error processing feed {feed_url}: {e}")
                continue

        return articles

    def scrape_article_content(self, url: str) -> Dict:
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")

            paragraphs = []
            article_body = soup.find_all("p")
            if article_body:
                paragraphs = [p.get_text().strip() for p in article_body if p.get_text().strip()]

            content = " ".join(paragraphs)

            return {"content": content, "success": True}

        except Exception as e:
            return {"content": "", "success": False, "error": str(e)}

    def scrape_full_articles(self, articles: List[Dict]) -> List[Dict]:
        print(f"\nFetching full content for {len(articles)} articles...")
        full_articles = []

        for article in tqdm(articles, desc="Scraping articles"):
            content_data = self.scrape_article_content(article["url"])

            if content_data["success"] and content_data["content"]:
                article["content"] = content_data["content"]
            else:
                article["content"] = article.get("summary", "")

            full_articles.append(article)
            time.sleep(2)

        return full_articles

    def save_to_json(self, articles: List[Dict], filename: str):
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(articles, f, indent=2, ensure_ascii=False)
        print(f"\nSaved {len(articles)} articles to {filename}")

    def run(self, days_back: int = 4, output_file: str = ""):
        if not output_file:
            output_file = f"data/raw/bloomberg_articles_{datetime.now().strftime('%Y%m%d')}.json"

        articles = self.scrape_rss_feeds(days_back)
        print(f"Found {len(articles)} articles from RSS feeds")

        if len(articles) > 0:
            full_articles = self.scrape_full_articles(articles)
        else:
            full_articles = []

        self.save_to_json(full_articles, output_file)

        return full_articles


if __name__ == "__main__":
    scraper = BloombergScraper()
    articles = scraper.run(days_back=4)
    print(f"\n✓ Scraped {len(articles)} Bloomberg articles successfully!")
