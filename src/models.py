from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List


def slugify(text: str, max_len: int = 75) -> str:
    """Convert text into clean ASCII SEO URL slug."""
    normalized = text.replace("đ", "d").replace("Đ", "d")
    normalized = unicodedata.normalize("NFKD", normalized)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    if len(slug) > max_len:
        slug = slug[:max_len].rsplit("-", 1)[0]
    return slug or "hosting-deal"


@dataclass
class Provider:
    id: str
    name: str
    category: str
    badge_color: str
    feeds: List[str]
    affiliate_url: str
    region: str = "Global"
    commission_note: str = ""
    signup_url: str = ""
    source_type: str = "provider"
    affiliate_enabled: bool = True
    affiliate_note: str = ""
    affiliate_landing_urls: Dict[str, str] = field(default_factory=dict)
    offer_pages: List[str] = field(default_factory=list)
    disabled_feeds: List[Dict[str, str]] = field(default_factory=list)
    aliases: List[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Provider":
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            category=str(data.get("category", "Hosting")),
            badge_color=str(data.get("badge_color", "#2563eb")),
            feeds=list(data.get("feeds") or []),
            affiliate_url=str(data.get("affiliate_url", "")).strip(),
            region=str(data.get("region", "Global")),
            commission_note=str(data.get("commission_note", "")),
            signup_url=str(data.get("signup_url", "")),
            source_type=str(data.get("source_type", "provider")),
            affiliate_enabled=data.get("affiliate_enabled", True) is True,
            affiliate_note=str(data.get("affiliate_note", "")),
            affiliate_landing_urls=dict(data.get("affiliate_landing_urls") or {}),
            offer_pages=list(data.get("offer_pages") or []),
            disabled_feeds=list(data.get("disabled_feeds") or []),
            aliases=[str(a).strip() for a in (data.get("aliases") or []) if str(a).strip()],
        )


@dataclass
class DealCandidate:
    source_id: str
    provider: Provider
    raw_title: str
    source_url: str
    summary: str
    published_at: str
    detected_discount: str = ""
    detected_coupon: str = ""
    expires_at: str = ""

    def __post_init__(self) -> None:
        if not self.source_id:
            key = f"{self.provider.id}:{self.source_url or self.raw_title}"
            self.source_id = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


@dataclass
class LocalizedContent:
    title: str
    meta_description: str
    discount_label: str
    excerpt: str
    body_html: str
    highlights: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LocalizedContent":
        return cls(
            title=str(data.get("title", "")),
            meta_description=str(data.get("meta_description", "")),
            discount_label=str(data.get("discount_label", "Hot Deal")),
            excerpt=str(data.get("excerpt", "")),
            body_html=str(data.get("body_html", "")),
            highlights=list(data.get("highlights") or []),
        )


@dataclass
class PublishedArticle:
    source_id: str
    slug: str
    provider_id: str
    provider_name: str
    region: str
    badge_color: str
    category: str
    coupon_code: str
    affiliate_url: str
    source_url: str
    published_at: str
    # Canonical fallback fields (English or primary language)
    title: str = ""
    meta_description: str = ""
    discount_label: str = "Hot Deal"
    excerpt: str = ""
    body_html: str = ""
    highlights: List[str] = field(default_factory=list)
    translations: Dict[str, LocalizedContent] = field(default_factory=dict)
    source_published_at: str = ""
    source_title: str = ""
    source_fingerprint: str = ""
    last_seen_at: str = ""
    updated_at: str = ""
    expires_at: str = ""
    status: str = "published"
    review_reason: str = ""
    reviewed_at: str = ""
    verification_method: str = ""
    alias_source_ids: List[str] = field(default_factory=list)

    def get_lang(self, lang: str, fallback: str = "en") -> LocalizedContent:
        if lang in self.translations:
            return self.translations[lang]
        if fallback in self.translations:
            return self.translations[fallback]
        if self.translations:
            return next(iter(self.translations.values()))
        return LocalizedContent(
            title=self.title,
            meta_description=self.meta_description,
            discount_label=self.discount_label,
            excerpt=self.excerpt,
            body_html=self.body_html,
            highlights=self.highlights,
        )

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["translations"] = {k: v.to_dict() for k, v in self.translations.items()}
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PublishedArticle":
        raw_trans = data.get("translations") or {}
        translations = {
            lang: LocalizedContent.from_dict(val)
            for lang, val in raw_trans.items()
            if isinstance(val, dict)
        }
        return cls(
            source_id=str(data["source_id"]),
            slug=str(data["slug"]),
            provider_id=str(data.get("provider_id", "")),
            provider_name=str(data.get("provider_name", "")),
            region=str(data.get("region", "Global")),
            badge_color=str(data.get("badge_color", "#2563eb")),
            category=str(data.get("category", "Hosting")),
            coupon_code=str(data.get("coupon_code", "")),
            affiliate_url=str(data.get("affiliate_url", "")),
            source_url=str(data.get("source_url", "")),
            published_at=str(data.get("published_at", "")),
            title=str(data.get("title", "")),
            meta_description=str(data.get("meta_description", "")),
            discount_label=str(data.get("discount_label", "Hot Deal")),
            excerpt=str(data.get("excerpt", "")),
            body_html=str(data.get("body_html", "")),
            highlights=list(data.get("highlights") or []),
            translations=translations,
            source_published_at=str(data.get("source_published_at", "")),
            source_title=str(data.get("source_title", "")),
            source_fingerprint=str(data.get("source_fingerprint", "")),
            last_seen_at=str(data.get("last_seen_at", "")),
            updated_at=str(data.get("updated_at", "")),
            expires_at=str(data.get("expires_at", "")),
            status=str(data.get("status", "published")),
            review_reason=str(data.get("review_reason", "")),
            reviewed_at=str(data.get("reviewed_at", "")),
            verification_method=str(data.get("verification_method", "")),
            alias_source_ids=list(data.get("alias_source_ids") or []),
        )
