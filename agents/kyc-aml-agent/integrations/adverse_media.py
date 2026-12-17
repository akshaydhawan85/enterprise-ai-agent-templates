"""
KYC/AML Agent — Adverse Media Screening
Mock adverse media/news screening with realistic articles and relevance scoring.
"""

from __future__ import annotations

import re
import uuid
from datetime import date
from difflib import SequenceMatcher
from typing import Any, Optional

from models.schemas import AdverseMediaHit


# ── Mock Adverse Media Database ─────────────────────────────────────────────

ADVERSE_MEDIA_ARTICLES: list[dict[str, Any]] = [
    {
        "article_id": "AM-2024-00142",
        "title": "Former Malaysian PM Najib Razak Sentenced in 1MDB Scandal",
        "source": "Reuters",
        "published_date": "2022-08-23",
        "url": "https://reuters.example.com/article/najib-1mdb",
        "snippet": "Najib Razak was sentenced to 12 years in prison after being found guilty of abuse of power, criminal breach of trust, and money laundering in the 1MDB corruption scandal involving billions of dollars.",
        "categories": ["corruption", "money_laundering", "fraud"],
        "sentiment_score": -0.92,
        "entities": ["Najib Razak", "1MDB", "Goldman Sachs", "Jho Low"],
    },
    {
        "article_id": "AM-2024-00287",
        "title": "Viktor Bout Returns to Arms Dealing After Prison Swap",
        "source": "BBC News",
        "published_date": "2023-06-15",
        "url": "https://bbc.example.com/news/bout-arms",
        "snippet": "Viktor Bout, the notorious arms dealer known as the 'Merchant of Death,' has reportedly resumed weapons trafficking activities following his release in a prisoner exchange deal.",
        "categories": ["arms_trafficking", "sanctions_evasion"],
        "sentiment_score": -0.88,
        "entities": ["Viktor Bout", "Russia"],
    },
    {
        "article_id": "AM-2024-00391",
        "title": "HSBC Fined $1.9 Billion for Money Laundering Failures",
        "source": "Financial Times",
        "published_date": "2023-01-10",
        "url": "https://ft.example.com/article/hsbc-fine",
        "snippet": "HSBC agreed to pay $1.9 billion in fines after admitting to allowing Mexican drug cartels to launder hundreds of millions of dollars through its accounts, in one of the largest banking penalties ever.",
        "categories": ["money_laundering", "regulatory_failure", "drug_trafficking"],
        "sentiment_score": -0.85,
        "entities": ["HSBC", "Sinaloa Cartel", "Los Zetas"],
    },
    {
        "article_id": "AM-2024-00455",
        "title": "Dawood Ibrahim Network Linked to New Hawala Operations",
        "source": "India Today",
        "published_date": "2024-03-12",
        "url": "https://indiatoday.example.com/dawood-hawala",
        "snippet": "Intelligence agencies have uncovered new hawala operations linked to Dawood Ibrahim's criminal network, with money flows between Dubai, Karachi, and Mumbai totaling an estimated $200 million.",
        "categories": ["organized_crime", "money_laundering", "terrorism_financing"],
        "sentiment_score": -0.95,
        "entities": ["Dawood Ibrahim", "D-Company"],
    },
    {
        "article_id": "AM-2024-00512",
        "title": "Russian Oligarch Usmanov's Assets Frozen Across Europe",
        "source": "The Guardian",
        "published_date": "2024-01-20",
        "url": "https://guardian.example.com/usmanov-assets",
        "snippet": "European authorities have frozen an additional $2 billion in assets belonging to Russian oligarch Alisher Usmanov, including luxury yachts, villas, and art collections across multiple countries.",
        "categories": ["sanctions", "asset_freeze", "oligarch"],
        "sentiment_score": -0.75,
        "entities": ["Alisher Usmanov", "Russia", "EU"],
    },
    {
        "article_id": "AM-2024-00623",
        "title": "Cryptocurrency Exchange BTC-e Founder Vinnik Convicted of Money Laundering",
        "source": "Bloomberg",
        "published_date": "2024-02-05",
        "url": "https://bloomberg.example.com/vinnik-conviction",
        "snippet": "Alexander Vinnik, the alleged operator of cryptocurrency exchange BTC-e, was convicted of money laundering charges involving more than $4 billion in bitcoin transactions used to launder proceeds from ransomware attacks.",
        "categories": ["money_laundering", "cryptocurrency", "cybercrime"],
        "sentiment_score": -0.90,
        "entities": ["Alexander Vinnik", "BTC-e", "bitcoin"],
    },
    {
        "article_id": "AM-2024-00789",
        "title": "Hezbollah's Financial Network Under Increased Scrutiny",
        "source": "Wall Street Journal",
        "published_date": "2024-04-18",
        "url": "https://wsj.example.com/hezbollah-finance",
        "snippet": "US Treasury has identified new financial channels used by Hezbollah to move funds through Lebanese banks, shell companies in West Africa, and cryptocurrency wallets, totaling over $500 million annually.",
        "categories": ["terrorism_financing", "sanctions_evasion", "money_laundering"],
        "sentiment_score": -0.93,
        "entities": ["Hezbollah", "Lebanon", "Treasury Department"],
    },
    {
        "article_id": "AM-2024-00834",
        "title": "Sinaloa Cartel Expands into Fentanyl Manufacturing",
        "source": "Associated Press",
        "published_date": "2024-05-22",
        "url": "https://ap.example.com/sinaloa-fentanyl",
        "snippet": "The Sinaloa Cartel has significantly expanded its fentanyl manufacturing operations, with DEA estimating the organization now controls 60% of fentanyl distribution in the United States.",
        "categories": ["drug_trafficking", "organized_crime"],
        "sentiment_score": -0.91,
        "entities": ["Sinaloa Cartel", "DEA", "fentanyl"],
    },
    {
        "article_id": "AM-2024-00901",
        "title": "Genaro Garcia Luna Found Guilty of Taking Cartel Bribes",
        "source": "New York Times",
        "published_date": "2024-02-21",
        "url": "https://nytimes.example.com/garcia-luna",
        "snippet": "Mexico's former security chief Genaro Garcia Luna was found guilty by a US federal jury of accepting millions in bribes from the Sinaloa drug cartel while serving as the country's top law enforcement official.",
        "categories": ["corruption", "drug_trafficking", "bribery"],
        "sentiment_score": -0.94,
        "entities": ["Genaro Garcia Luna", "Sinaloa Cartel", "Mexico"],
    },
    {
        "article_id": "AM-2024-00978",
        "title": "PDVSA Officials Charged in Billion-Dollar Embezzlement Scheme",
        "source": "Miami Herald",
        "published_date": "2024-06-01",
        "url": "https://miamiherald.example.com/pdvsa-fraud",
        "snippet": "Federal prosecutors have charged multiple former PDVSA officials with embezzling over $1.2 billion from Venezuela's state oil company through fraudulent procurement contracts and currency exchange schemes.",
        "categories": ["embezzlement", "corruption", "fraud"],
        "sentiment_score": -0.87,
        "entities": ["PDVSA", "Venezuela", "Petroleo de Venezuela"],
    },
    {
        "article_id": "AM-2024-01023",
        "title": "Wagner Group's Illicit Gold Mining Operations in Africa",
        "source": "Le Monde",
        "published_date": "2024-03-30",
        "url": "https://lemonde.example.com/wagner-gold",
        "snippet": "Investigations reveal the Wagner Group has established extensive illicit gold mining operations across Sudan, Central African Republic, and Mali, using the proceeds to fund military operations and evade sanctions.",
        "categories": ["sanctions_evasion", "resource_exploitation", "conflict"],
        "sentiment_score": -0.86,
        "entities": ["Wagner Group", "Russia", "Sudan", "CAR", "Mali"],
    },
]


def _normalize_name(name: str) -> str:
    """Normalize a name for comparison."""
    name = name.lower().strip()
    name = re.sub(r"[^\w\s]", "", name)
    name = re.sub(r"\s+", " ", name)
    return name


def _calculate_relevance(query: str, article: dict[str, Any]) -> float:
    """Calculate relevance score of an article to a query name."""
    query_norm = _normalize_name(query)
    best_score = 0.0

    # Check entities mentioned in the article
    for entity in article.get("entities", []):
        entity_norm = _normalize_name(entity)

        # Exact match
        if query_norm == entity_norm:
            return 1.0

        # Sequence match
        ratio = SequenceMatcher(None, query_norm, entity_norm).ratio()
        best_score = max(best_score, ratio)

        # Substring
        if query_norm in entity_norm or entity_norm in query_norm:
            best_score = max(best_score, 0.85)

        # Token overlap
        query_tokens = set(query_norm.split())
        entity_tokens = set(entity_norm.split())
        if query_tokens and entity_tokens:
            overlap = len(query_tokens & entity_tokens)
            token_ratio = overlap / max(len(query_tokens), len(entity_tokens))
            best_score = max(best_score, token_ratio * 0.9)

    # Also check title and snippet
    title_norm = _normalize_name(article["title"])
    snippet_norm = _normalize_name(article["snippet"])

    if query_norm in title_norm:
        best_score = max(best_score, 0.80)
    if query_norm in snippet_norm:
        best_score = max(best_score, 0.70)

    return round(best_score, 4)


class AdverseMediaClient:
    """Client for adverse media/news screening."""

    def __init__(self, relevance_threshold: float = 0.70):
        self.relevance_threshold = relevance_threshold

    async def search(
        self,
        name: str,
        categories: Optional[list[str]] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        max_results: int = 20,
    ) -> list[AdverseMediaHit]:
        """Search adverse media for a given name."""
        hits: list[AdverseMediaHit] = []

        for article in ADVERSE_MEDIA_ARTICLES:
            # Category filter
            if categories:
                article_cats = set(article.get("categories", []))
                if not article_cats.intersection(set(categories)):
                    continue

            # Date filter
            if date_from and article.get("published_date"):
                pub_date = date.fromisoformat(article["published_date"])
                if pub_date < date_from:
                    continue
            if date_to and article.get("published_date"):
                pub_date = date.fromisoformat(article["published_date"])
                if pub_date > date_to:
                    continue

            relevance = _calculate_relevance(name, article)

            if relevance >= self.relevance_threshold:
                published_date = None
                if article.get("published_date"):
                    published_date = date.fromisoformat(article["published_date"])

                hits.append(
                    AdverseMediaHit(
                        article_id=article["article_id"],
                        title=article["title"],
                        source=article["source"],
                        published_date=published_date,
                        url=article.get("url"),
                        snippet=article["snippet"],
                        relevance_score=relevance,
                        categories=article.get("categories", []),
                        sentiment_score=article.get("sentiment_score", 0.0),
                        entities_mentioned=article.get("entities", []),
                    )
                )

        hits.sort(key=lambda h: h.relevance_score, reverse=True)
        return hits[:max_results]

    async def get_article(self, article_id: str) -> Optional[dict[str, Any]]:
        """Get full article details by ID."""
        for article in ADVERSE_MEDIA_ARTICLES:
            if article["article_id"] == article_id:
                return article
        return None

    async def search_by_category(
        self, category: str, max_results: int = 20
    ) -> list[AdverseMediaHit]:
        """Search adverse media by category."""
        hits: list[AdverseMediaHit] = []

        for article in ADVERSE_MEDIA_ARTICLES:
            if category in article.get("categories", []):
                published_date = None
                if article.get("published_date"):
                    published_date = date.fromisoformat(article["published_date"])

                hits.append(
                    AdverseMediaHit(
                        article_id=article["article_id"],
                        title=article["title"],
                        source=article["source"],
                        published_date=published_date,
                        url=article.get("url"),
                        snippet=article["snippet"],
                        relevance_score=1.0,
                        categories=article.get("categories", []),
                        sentiment_score=article.get("sentiment_score", 0.0),
                        entities_mentioned=article.get("entities", []),
                    )
                )

        return hits[:max_results]
