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
        # A feed refresh is not a fresh verification. Only an incoming record
        # that was explicitly checked may carry approval for changed terms.
        incoming_review = parse_date(article.reviewed_at)
        old_review = parse_date(old.reviewed_at)
        automatic_holds = {
            "legacy_content", "stale_source", "unverified_source", "source_changed",
            "verification_stale", "source_unavailable",
        }
        manual_hold = old.status in {"needs_review", "expired"} and old.review_reason not in automatic_holds
        source_changed = any((
            old.provider_id != article.provider_id,
            canonical_url(old.source_url) != canonical_url(article.source_url),
            old.source_fingerprint != article.source_fingerprint,
            old.source_published_at != article.source_published_at,
            old.source_title != article.source_title,
            old.coupon_code != article.coupon_code,
            old.expires_at != article.expires_at,
        ))
        # Without fingerprints there is no evidence that a rewritten draft has
        # the same commercial content as the previously reviewed article.
        if not old.source_fingerprint and not article.source_fingerprint:
            source_changed = source_changed or any((
                old.title != article.title, old.excerpt != article.excerpt,
                old.body_html != article.body_html, old.highlights != article.highlights,
                old.translations != article.translations,
            ))
        fresh_review = (
            article.status == "published" and incoming_review is not None
            and (old_review is None or incoming_review > old_review
                 or (incoming_review == old_review and not source_changed))
        )
        if manual_hold:
            article.status, article.review_reason = old.status, old.review_reason
            article.reviewed_at = "" if source_changed else old.reviewed_at
        elif fresh_review:
            article.review_reason = ""
        elif source_changed:
            article.status, article.review_reason = "needs_review", "source_changed"
            article.reviewed_at = ""
        elif old.status == "published" and parse_date(old.reviewed_at):
            # Keep the checked billing details rather than replacing them with
            # a generic source-announcement template for an unchanged source.
            old.alias_source_ids = article.alias_source_ids
            old.last_seen_at = article.last_seen_at or old.last_seen_at
            return "updated"
        else:
            article.reviewed_at = ""
        self.articles[self.articles.index(old)] = article
        return "updated"

    def add(self, article: PublishedArticle) -> None:
        self.upsert(article)
        self.save()
