from __future__ import annotations

import json
from pathlib import Path
from typing import List, Set

from .models import PublishedArticle


class ArticleStore:
    """JSON database for all published SEO deal articles."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.articles: List[PublishedArticle] = []
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            self.articles = []
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            items = raw.get("articles", []) if isinstance(raw, dict) else raw
            self.articles = [PublishedArticle.from_dict(x) for x in items]
            self.articles.sort(key=lambda a: a.published_at, reverse=True)
        except (json.JSONDecodeError, OSError, KeyError):
            self.articles = []

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.articles.sort(key=lambda a: a.published_at, reverse=True)
        payload = {
            "total": len(self.articles),
            "articles": [a.to_dict() for a in self.articles],
        }
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    @property
    def seen_source_ids(self) -> Set[str]:
        return {a.source_id for a in self.articles}

    @property
    def existing_slugs(self) -> Set[str]:
        return {a.slug for a in self.articles}

    def add(self, article: PublishedArticle) -> None:
        self.articles.insert(0, article)
        self.save()
