from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import List, Set

from .models import PublishedArticle
from .safety import canonical_url, parse_date


class StoreError(ValueError):
    """An invalid database must never silently become an empty website."""


class ArticleStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.articles: List[PublishedArticle] = []
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            items = raw.get("articles") if isinstance(raw, dict) else raw
            if not isinstance(items, list):
                raise ValueError("articles must be a list")
            articles = [PublishedArticle.from_dict(x) for x in items]
            if len({a.slug for a in articles}) != len(articles):
                raise ValueError("duplicate article slug")
            for art in articles:
                if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", art.slug):
                    raise ValueError("invalid article slug")
                if art.status not in {"published", "needs_review", "expired"}:
                    raise ValueError("invalid article status")
            self.articles = sorted(articles, key=lambda a: a.published_at, reverse=True)
        except (json.JSONDecodeError, OSError, KeyError, TypeError, AttributeError, ValueError) as exc:
            raise StoreError(f"Cannot read article database ({type(exc).__name__}); original file preserved.") from exc

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.articles.sort(key=lambda a: a.published_at, reverse=True)
        payload = {"total": len(self.articles), "articles": [a.to_dict() for a in self.articles]}
        descriptor, name = tempfile.mkstemp(prefix=self.path.name + ".", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as out:
                json.dump(payload, out, ensure_ascii=False, indent=2)
                out.write("\n")
                out.flush()
                os.fsync(out.fileno())
            os.replace(name, self.path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    @property
    def seen_source_ids(self) -> Set[str]:
        return {sid for a in self.articles for sid in [a.source_id, *a.alias_source_ids]}

    @property
    def existing_slugs(self) -> Set[str]:
        return {a.slug for a in self.articles}

    def find(self, source_id: str, source_url: str = "") -> PublishedArticle | None:
        url = canonical_url(source_url)
        for art in self.articles:
            if source_id in {art.source_id, *art.alias_source_ids}:
                return art
            # Seed entries may share a homepage; do not merge those as one product.
            if url and not art.source_id.startswith("starter_") and canonical_url(art.source_url) == url:
                return art
        return None

    def upsert(self, article: PublishedArticle) -> str:
        old = self.find(article.source_id, article.source_url)
        if old is None:
            if article.slug in self.existing_slugs:
                raise StoreError("Article slug already exists")
            self.articles.insert(0, article)
            return "created"
        article.slug = old.slug
        article.published_at = old.published_at
        article.alias_source_ids = sorted(set(old.alias_source_ids + [old.source_id, article.source_id]) - {old.source_id})
        article.source_id = old.source_id
        # Never extend a known deadline automatically. A new earlier source
        # deadline can shorten it; a missing deadline cannot erase it.
        old_deadline = parse_date(old.expires_at)
        new_deadline = parse_date(article.expires_at)
        if old.expires_at and (not new_deadline or (old_deadline and old_deadline <= new_deadline)):
            article.expires_at = old.expires_at
        article.reviewed_at = old.reviewed_at
        if old.status in {"needs_review", "expired"} and old.review_reason not in {"legacy_content", "stale_source"}:
            article.status, article.review_reason = old.status, old.review_reason
        self.articles[self.articles.index(old)] = article
        return "updated"

    def add(self, article: PublishedArticle) -> None:
        self.upsert(article)
        self.save()
