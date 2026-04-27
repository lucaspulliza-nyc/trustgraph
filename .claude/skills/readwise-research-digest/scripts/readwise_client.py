"""
Readwise API client — fetches documents from Reader (v3) and highlights
from the classic Readwise API (v2).

Handles pagination, rate-limit back-off, and incremental sync via
`updatedAfter`.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import requests

from config import READWISE_TOKEN

_READER_LIST = "https://readwise.io/api/v3/list/"
_HIGHLIGHT_EXPORT = "https://readwise.io/api/v2/export/"
_HEADERS = {"Authorization": f"Token {READWISE_TOKEN}"}

RATE_LIMIT_WAIT = 5  # seconds to wait on 429


@dataclass
class ReadwiseDocument:
    id: str
    title: str
    author: str
    category: str  # article | rss | email | pdf | epub | tweet | video | highlight | note
    source_url: str
    summary: str
    location: str  # new | later | shortlist | archive | feed
    reading_progress: float
    word_count: int
    tags: dict[str, Any]
    notes: str
    published_date: str
    first_opened_at: str | None
    last_opened_at: str | None
    saved_at: str
    updated_at: str
    parent_id: str | None
    site_name: str
    highlights: list[dict[str, Any]] = field(default_factory=list)

    @property
    def is_podcast(self) -> bool:
        return self.category == "podcast" or (
            self.source_url and "snipd" in self.source_url.lower()
        )

    @property
    def engaged(self) -> bool:
        """True if the user has actively interacted with this content."""
        if self.location == "archive":
            return True
        if self.reading_progress and self.reading_progress > 0.15:
            return True
        if self.first_opened_at is not None:
            return True
        if self.highlights:
            return True
        if self.notes:
            return True
        return False


def _get_paginated(url: str, params: dict[str, Any]) -> list[dict]:
    """Fetch all pages from a paginated Readwise endpoint."""
    results: list[dict] = []
    cursor: str | None = None

    while True:
        p = {**params}
        if cursor:
            p["pageCursor"] = cursor

        resp = requests.get(url, headers=_HEADERS, params=p, timeout=30)

        if resp.status_code == 429:
            wait = int(resp.headers.get("Retry-After", RATE_LIMIT_WAIT))
            print(f"  ⏳ Rate-limited, waiting {wait}s …")
            time.sleep(wait)
            continue

        resp.raise_for_status()
        data = resp.json()
        results.extend(data.get("results", []))

        cursor = data.get("nextPageCursor")
        if not cursor:
            break

    return results


def fetch_reader_documents(
    updated_after: str | None = None,
    locations: list[str] | None = None,
) -> list[ReadwiseDocument]:
    """
    Pull documents from Readwise Reader (v3).

    If *locations* is None, fetches from all locations so we can classify
    engaged vs. unengaged downstream.
    """
    raw_docs: list[dict] = []

    target_locations = locations or ["new", "later", "shortlist", "archive", "feed"]
    for loc in target_locations:
        params: dict[str, Any] = {"location": loc}
        if updated_after:
            params["updatedAfter"] = updated_after
        raw_docs.extend(_get_paginated(_READER_LIST, params))

    docs: list[ReadwiseDocument] = []
    for d in raw_docs:
        if d.get("parent_id"):
            continue
        docs.append(
            ReadwiseDocument(
                id=d["id"],
                title=d.get("title", "Untitled"),
                author=d.get("author", ""),
                category=d.get("category", "article"),
                source_url=d.get("source_url", ""),
                summary=d.get("summary", ""),
                location=d.get("location", "new"),
                reading_progress=d.get("reading_progress", 0),
                word_count=d.get("word_count", 0),
                tags=d.get("tags", {}),
                notes=d.get("notes", ""),
                published_date=d.get("published_date", ""),
                first_opened_at=d.get("first_opened_at"),
                last_opened_at=d.get("last_opened_at"),
                saved_at=d.get("saved_at", ""),
                updated_at=d.get("updated_at", ""),
                parent_id=d.get("parent_id"),
                site_name=d.get("site_name", ""),
            )
        )
    return docs


def fetch_highlights_for_books(
    updated_after: str | None = None,
) -> dict[int, dict]:
    """
    Pull highlight-export data from the classic Readwise API (v2).
    Returns a dict keyed by user_book_id.
    """
    params: dict[str, Any] = {}
    if updated_after:
        params["updatedAfter"] = updated_after

    raw = _get_paginated(_HIGHLIGHT_EXPORT, params)
    return {item["user_book_id"]: item for item in raw}


def merge_highlights_into_documents(
    docs: list[ReadwiseDocument],
    highlight_books: dict[int, dict],
) -> None:
    """
    Best-effort merge: match Reader docs to v2 highlight books by title/URL
    and attach highlights.
    """
    url_index: dict[str, dict] = {}
    title_index: dict[str, dict] = {}
    for book in highlight_books.values():
        if book.get("source_url"):
            url_index[book["source_url"]] = book
        if book.get("title"):
            title_index[book["title"].lower().strip()] = book

    for doc in docs:
        matched = url_index.get(doc.source_url) or title_index.get(
            doc.title.lower().strip()
        )
        if matched:
            doc.highlights = matched.get("highlights", [])
