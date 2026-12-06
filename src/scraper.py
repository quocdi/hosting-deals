from __future__ import annotations

import html
import json
import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import List, Set

from .http_client import http_get
from .models import DealCandidate, Provider

logger = logging.getLogger(__name__)

# Multi-language promo keywords (EN, VI, ES, DE, FR, JA)
PROMO_KEYWORDS = (
    # English
    "coupon",
    "promo",
    "discount",
    "flash sale",
    "black friday",
    "cyber monday",
    "new year sale",
    "holiday sale",
    "special offer",
    "limited offer",
    "sale",
    "% off",
    "off ",
    "deal",
    "deals",
    "offer",
    "voucher",
    "free credit",
    "credit",
    "save up to",
    "starting at $",
    "/year",
    "/yr",
    # Vietnamese
    "khuyến mãi",
    "khuyen mai",
    "giảm giá",
    "giam gia",
    "mã giảm",
    "ma giam",
    "ưu đãi",
    "uu dai",
    "tặng",
    "sinh nhật",
    "tri ân",
    # Spanish
    "descuento",
    "cupón",
    "cupon",
    "oferta",
    "promoción",
    "promocion",
    # German
    "rabatt",
    "gutschein",
    "angebot",
    "aktion",
    "sparen",
    # Japanese
    "割引",
    "クーポン",
    "キャンペーン",
    "セール",
)

DISCOUNT_PATTERNS = [
    re.compile(r"(?:giảm|sale|off|save|up to|tới|descuento|rabatt)\s*(?:tới|đến|up to|bis zu|hasta)?\s*(\d{1,2}\s*%)", re.IGNORECASE),
    re.compile(r"(\d{1,2}\s*%)\s*(?:off|giảm|discount|rabatt|descuento|割引)", re.IGNORECASE),
    re.compile(r"([€$]\d+(?:\.\d{1,2})?\s*(?:off|credit|free|/yr|/year))", re.IGNORECASE),
]

COUPON_PATTERNS = [
    re.compile(
        r"(?:mã\s*giảm\s*giá|mã\s*khuyến\s*mãi|mã\s*ưu\s*đãi|nhập\s*mã|coupon\s*code|promo\s*code|gutscheincode|código|code)\s*[:\-]?\s*['\"`]?([A-Z0-9_-]{4,20})['\"`]?",
        re.IGNORECASE,
    ),
]


def load_providers(providers_file: Path) -> List[Provider]:
    raw = json.loads(providers_file.read_text(encoding="utf-8"))
    return [Provider.from_dict(item) for item in raw]


def strip_html(raw_html: str) -> str:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw_html, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return " ".join(text.split())


def is_promo_post(title: str, summary: str, feed_url: str) -> bool:
    lower_feed = feed_url.lower()
    if any(
        tok in lower_feed
        for tok in ("khuyen-mai", "promo", "deal", "lowendbox", "lowendtalk.com/categories/offers")
    ):
        return True

    combined = f"{title} {summary[:450]}".lower()
    return any(kw in combined for kw in PROMO_KEYWORDS)


def extract_discount(text: str) -> str:
    for pattern in DISCOUNT_PATTERNS:
        m = pattern.search(text)
        if m:
            val = m.group(1).replace(" ", "")
            return f"{val} OFF" if "%" in val else val
    return ""


def extract_coupon(text: str) -> str:
    stop_words = {
        "HTTPS", "HTTP", "HOSTING", "CLOUD", "PROMO", "COUPON", "SALE", "DEAL",
        "CODE", "OFFER", "FREE", "VPS", "YEAR", "MONTH", "HTML",
    }
    for pattern in COUPON_PATTERNS:
        m = pattern.search(text)
        if m:
            code = m.group(1).strip().upper()
            if code not in stop_words and any(ch.isalpha() for ch in code):
                return code
    return ""


def normalize_date(raw_date: str) -> str:
    if not raw_date:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        dt = parsedate_to_datetime(raw_date)
        return dt.strftime("%Y-%m-%d")
    except Exception:
        pass
    m = re.search(r"(\d{4}-\d{2}-\d{2})", raw_date)
    if m:
        return m.group(1)
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower() if "}" in tag else tag.lower()


def parse_feed_xml(xml_text: str, provider: Provider, feed_url: str) -> List[DealCandidate]:
    deals: List[DealCandidate] = []
    root = ET.fromstring(xml_text.strip())

    entries = [
        elem for elem in root.iter() if _local_tag(elem.tag) in ("item", "entry")
    ]

    for entry in entries:
        title = ""
        link = ""
        summary = ""
        pub_date = ""

        for child in entry:
            tag = _local_tag(child.tag)
            text = (child.text or "").strip()
            if tag == "title" and not title:
                title = strip_html(text)
            elif tag == "link" and not link:
                href = child.attrib.get("href", "").strip()
                link = href or text
            elif tag in ("description", "summary", "content", "encoded") and len(text) > len(summary):
                summary = text
            elif tag in ("pubdate", "published", "updated", "date") and not pub_date:
                pub_date = text

        if not title or not link:
            continue

        clean_summary = strip_html(summary)[:900]
        if not is_promo_post(title, clean_summary, feed_url):
            continue

        full_text = f"{title} {clean_summary}"
        deals.append(
            DealCandidate(
                source_id="",
                provider=provider,
                raw_title=title,
                source_url=link,
                summary=clean_summary,
                published_at=normalize_date(pub_date),
                detected_discount=extract_discount(full_text),
                detected_coupon=extract_coupon(full_text),
            )
        )

    return deals


def hunt_new_deals(
    providers: List[Provider],
    seen_ids: Set[str],
    max_per_provider: int = 2,
) -> List[DealCandidate]:
    """Scan official RSS feeds across global & regional Hosting/VPS providers."""
    found: List[DealCandidate] = []
    local_seen: Set[str] = set(seen_ids)

    for provider in providers:
        provider_count = 0
        for feed_url in provider.feeds:
            if provider_count >= max_per_provider:
                break
            try:
                resp = http_get(feed_url, timeout=18)
                resp.raise_for_status()
                parsed = parse_feed_xml(resp.text, provider, feed_url)
            except Exception as exc:
                logger.warning("Bỏ qua feed %s (%s): %s", provider.name, feed_url, exc)
                continue

            for deal in parsed:
                if deal.source_id in local_seen:
                    continue
                local_seen.add(deal.source_id)
                found.append(deal)
                provider_count += 1
                if provider_count >= max_per_provider:
                    break

    found.sort(key=lambda d: d.published_at, reverse=True)
    return found
