from __future__ import annotations

import html
import hashlib
import json
import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import List, Set
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

from .http_client import MAX_FEED_BYTES, _public_target, http_get
from .models import DealCandidate, Provider

logger = logging.getLogger(__name__)
AGGREGATOR_HOSTS = {"lowendbox.com", "lowendtalk.com"}
TRACKING_PARAMETERS = {"fbclid", "gclid", "msclkid", "mc_cid", "mc_eid"}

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
    re.compile(r"(?:giảm|sale|off|save|up to|tới|descuento|rabatt)\s*(?:tới|đến|up to|bis zu|hasta)?\s*((?:100|[1-9]?\d)\s*%)", re.IGNORECASE),
    re.compile(r"(?<![\d.])((?:100|[1-9]?\d)\s*%)\s*(?:off|giảm|discount|rabatt|descuento|割引)", re.IGNORECASE),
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
    # Feed labels are discovery hints, not proof every entry is a sale. In
    # particular, "offering", "credit cards" and "deal with" are not deals.
    if re.search(
        r"^(?:why|how|what|when|where)\b|\b(?:tutorial|guide|explained|comparison|campaign|"
        r"troubleshoot(?:ing)?|crash(?:es)?|checklist|mistakes?)\b|hướng dẫn|là gì",
        title, re.I,
    ):
        return False
    combined = f"{title} {summary[:450]}".lower()
    signals = (
        r"(?<!\w)(?:coupon|promo(?:tion)?s?|discounts?|flash sale|new year sale|"
        r"holiday sale|special offer|limited(?: time)? offer|sale|deals?|voucher|save up to)(?!\w)",
        r"\b\d{1,2}\s*%\s*(?:off|discount)\b|\b(?:save|discount)\s+\d{1,2}\s*%",
        r"[$€£]\s*\d+(?:[.,]\d+)?\s*(?:/\s*(?:yr|year|mo|month)\b|(?:free\s+)?credit\b)",
        r"khuyến mãi|khuyen mai|giảm giá|giam gia|mã giảm|ưu đãi|uu dai",
        r"(?<!\w)(?:descuento|cupón|cupon|oferta|promoción|promocion|rabatt|gutschein|angebot|aktion)(?!\w)",
        r"割引|クーポン|キャンペーン|セール",
    )
    if re.search(r"\bdeals? with\b", combined) and not re.search(r"[$€£%]|sale|coupon|discount", combined):
        return False
    return any(re.search(pattern, combined, re.I) for pattern in signals)


def extract_discount(text: str) -> str:
    for pattern in DISCOUNT_PATTERNS:
        m = pattern.search(text)
        if m:
            val = m.group(1).replace(" ", "")
            if "%" in val:
                qualifier = text[max(0, m.start() - 12):m.end()]
                up_to = bool(re.search(r"up to|tới|đến|bis zu|hasta", qualifier, re.I))
                return f"{'UP TO ' if up_to else ''}{val} OFF"
            return val
    return ""


def extract_coupon(text: str) -> str:
    stop_words = {
        "HTTPS", "HTTP", "HOSTING", "CLOUD", "PROMO", "COUPON", "SALE", "DEAL",
        "CODE", "OFFER", "FREE", "VPS", "YEAR", "MONTH", "HTML", "NONE", "REQUIRED", "NEEDED",
    }
    # A plain "code" in a programming article is not a coupon. Keep the exact
    # source spelling: some providers use case-sensitive promotion codes.
    pattern = re.compile(
        r"(?:mã\s*giảm\s*giá|mã\s*khuyến\s*mãi|mã\s*ưu\s*đãi|nhập\s*mã|use\s+(?:promo\s+|coupon\s+)?code|coupon\s*code|promo\s*code|gutscheincode|código)"
        r"\s*(?::|=|\-|is\b)?\s*(?P<quote>['\"`]?)(?P<code>[A-Za-z0-9_-]{4,32})(?![A-Za-z0-9_-])",
        re.I,
    )
    for match in pattern.finditer(text):
        code = match.group("code").strip()
        if code.upper() in stop_words or not any(ch.isalpha() for ch in code):
            continue
        # Bare lowercase prose following "coupon code" is ambiguous.
        if not code.isupper() and not any(ch.isdigit() for ch in code) and not match.group("quote"):
            continue
        return code
    return ""


def normalize_date(raw_date: str) -> str:
    """Return an actual publication date, never invent today's date."""
    if not raw_date:
        return ""
    try:
        dt = parsedate_to_datetime(raw_date)
    except (ValueError, TypeError, OverflowError):
        try:
            dt = datetime.fromisoformat(raw_date.strip().replace("Z", "+00:00"))
        except (ValueError, TypeError):
            return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d")


def _host(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower().removeprefix("www.")
    except ValueError:
        return ""


def _is_aggregator(provider: Provider) -> bool:
    return provider.id in {"lowendbox", "lowendtalk"} or any(_host(url) in AGGREGATOR_HOSTS for url in provider.feeds)


def canonical_source_url(url: str) -> str:
    """Ignore campaign fragments while preserving the publisher's page identity."""
    parsed = urlsplit(url)
    query = [(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
             if not key.lower().startswith("utm_") and key.lower() not in TRACKING_PARAMETERS]
    return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path or "/", urlencode(query), ""))


def _merchant_for_entry(title: str, summary_html: str, providers: List[Provider]) -> Provider | None:
    """Aggregator names are publishers, never the seller or affiliate account."""
    names = []
    linked = []
    links = re.findall(r"href\s*=\s*['\"]([^'\"]+)['\"]", summary_html, re.I)
    link_hosts = {_host(html.unescape(link)) for link in links}
    for candidate in providers:
        if _is_aggregator(candidate):
            continue
        aliases = {candidate.name, candidate.id, *getattr(candidate, "aliases", ())}
        if any(re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", title, re.I) for alias in aliases if alias):
            names.append(candidate)
        # Only URLs configured for this merchant count; an aggregator tracking
        # redirect is deliberately not followed or guessed into a merchant.
        # Affiliate network hosts can be shared by many sellers and therefore
        # are not evidence of a merchant. Use configured official hosts only.
        known_hosts = {_host(url) for url in candidate.feeds + [candidate.signup_url] if url}
        known_hosts.discard("")
        if link_hosts & known_hosts:
            linked.append(candidate)
    matched = {candidate.id: candidate for candidate in names + linked}
    if len(matched) != 1:
        return None
    return next(iter(matched.values()))


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower() if "}" in tag else tag.lower()


def _wordpress_entries(payload: str, feed_url: str) -> ET.Element:
    """Adapt public WordPress post arrays to the existing feed validation path."""
    posts = json.loads(payload)
    if not isinstance(posts, list) or any(not isinstance(post, dict) for post in posts):
        raise ValueError("WordPress source must return an array of post objects")
    root = ET.Element("feed")
    for post in posts[:500]:
        def rendered(key: str) -> str:
            field = post.get(key)
            value = field.get("rendered", "") if isinstance(field, dict) else ""
            return value if isinstance(value, str) else ""

        title, link, published = rendered("title"), post.get("link"), post.get("date_gmt")
        if not title or not isinstance(link, str) or not isinstance(published, str) or not published:
            continue
        # A provider's JSON endpoint cannot label a different site's page as
        # its own offer. Also never fall back to modified_gmt for freshness.
        if _host(link) != _host(feed_url):
            continue
        entry = ET.SubElement(root, "entry")
        for tag, value in (("title", title), ("link", link),
                           ("published", published),
                           ("content", rendered("content") or rendered("excerpt"))):
            ET.SubElement(entry, tag).text = value
    return root


def _tino_deadline(summary: str) -> str | None:
    """Read explicit full-year Vietnamese end dates; None means conflicting data.

    Tino's Vietnamese campaign dates use UTC+7. Missing years and dates that
    are not explicitly an end date are deliberately not inferred. A specified
    clock overrides the end-of-day interpretation of the same date elsewhere.
    """
    pattern = re.compile(
        r"(?<!\w)(?:đến(?:\s+hết)?|kết\s+thúc)\s+(?:(?:lúc|vào)\s+)?"
        r"(?:(\d{1,2})[:h](\d{2})\s*)?(?:ngày\s+)?"
        r"(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)", re.I,
    )
    deadlines = []
    explicit_times = []
    for match in pattern.finditer(summary):
        hour, minute, day, month, year = match.groups()
        try:
            deadline = datetime(int(year), int(month), int(day),
                                int(hour) if hour else 23, int(minute) if minute else 59,
                                0 if hour else 59, tzinfo=timezone(timedelta(hours=7)))
        except ValueError:
            return None
        deadlines.append(deadline)
        if hour is not None:
            explicit_times.append(deadline)
    if not deadlines:
        return ""
    if len({d.date() for d in deadlines}) != 1 or len(set(explicit_times)) > 1:
        return None
    return (explicit_times[0] if explicit_times else deadlines[0]).astimezone(timezone.utc).isoformat()


def _decode_astro_prop(value, depth: int = 0):
    """Unwrap Astro island serialized prop tuples ([0, value] / [1, items])."""
    if depth > 12:
        raise ValueError("Astro props nesting limit exceeded")
    if isinstance(value, list) and len(value) == 2 and isinstance(value[0], int):
        tag, inner = value
        if tag == 1 and isinstance(inner, list):
            return [_decode_astro_prop(item, depth + 1) for item in inner]
        return _decode_astro_prop(inner, depth + 1)
    if isinstance(value, dict):
        return {key: _decode_astro_prop(val, depth + 1) for key, val in value.items()}
    return value


class _AzdigiPromoParser(HTMLParser):
    """Extract Astro PromotionPostCard islands from AZDIGI's promotion HTML page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.islands: List[dict] = []
        self._current: dict | None = None
        self._island_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "astro-island":
            return
        if self._current is not None:
            self._island_depth += 1
            return
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        self._current = {
            "component_url": attr_map.get("component-url", ""),
            "props_raw": attr_map.get("props", ""),
            "text_parts": [],
        }
        self._island_depth = 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() != "astro-island" or self._current is None:
            return
        self._island_depth -= 1
        if self._island_depth <= 0:
            self.islands.append(self._current)
            self._current = None
            self._island_depth = 0

    def handle_data(self, data: str) -> None:
        if self._current is not None:
            self._current["text_parts"].append(data)


def _normalize_iso_timestamp(raw_value: str) -> str | None:
    """Normalize an explicit ISO timestamp to UTC; return None if invalid."""
    text = raw_value.strip()
    if not text:
        return ""
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def _azdigi_html_entries(payload: str, feed_url: str) -> ET.Element:
    """Adapt AZDIGI's Astro SSR promotion listing page to the feed validation path."""
    parser = _AzdigiPromoParser()
    parser.feed(payload)
    parser.close()
    root = ET.Element("feed")
    cards_found = 0
    for island in parser.islands[:100]:
        props_raw = island["props_raw"]
        if not props_raw:
            continue
        try:
            decoded = _decode_astro_prop(json.loads(props_raw))
        except (json.JSONDecodeError, ValueError):
            continue
        if not isinstance(decoded, dict):
            continue
        post = decoded.get("post")
        post_url = decoded.get("postUrl")
        if not isinstance(post, dict) or not isinstance(post_url, str) or not post_url.strip():
            continue
        cards_found += 1
        title = post.get("title")
        published = post.get("date")
        excerpt = post.get("excerpt") or ""
        end_raw = decoded.get("promoteEndDate")
        if not isinstance(title, str) or not title.strip() or not isinstance(published, str) or not published.strip():
            continue
        if not isinstance(excerpt, str):
            excerpt = ""
        link = urljoin(feed_url, post_url.strip())
        if _host(link) != _host(feed_url):
            continue
        expires_at = ""
        if isinstance(end_raw, str) and end_raw.strip():
            normalized_end = _normalize_iso_timestamp(end_raw)
            if normalized_end is None:
                continue
            expires_at = normalized_end
        else:
            card_text = " ".join(island["text_parts"]).lower()
            if "đã hết hạn" in card_text or "đã kết thúc" in card_text:
                continue
        entry = ET.SubElement(root, "entry")
        for tag, value in (
            ("title", title),
            ("link", link),
            ("published", published),
            ("content", excerpt),
            ("expires", expires_at),
        ):
            ET.SubElement(entry, tag).text = value
    if cards_found == 0:
        raise ValueError("AZDIGI promotion page contains no promotion cards")
    return root


def parse_feed_xml(
    xml_text: str,
    provider: Provider,
    feed_url: str,
    *,
    known_providers: List[Provider] | None = None,
    max_age_days: int = 30,
    now: datetime | None = None,
) -> List[DealCandidate]:
    deals: List[DealCandidate] = []
    if len(xml_text.encode("utf-8")) > MAX_FEED_BYTES or re.search(r"<!\s*ENTITY\b", xml_text, re.I):
        raise ValueError("Feed is oversized or contains XML entities")
    if max_age_days < 0:
        raise ValueError("max_age_days must be nonnegative")
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    today = now.astimezone(timezone.utc).date()
    payload = xml_text.lstrip("\ufeff \t\r\n")
    is_wordpress = payload.startswith(("[", "{"))
    is_azdigi_html = (
        provider.id == "azdigi"
        and _host(feed_url) == "azdigi.com"
        and bool(re.match(r"^(?:<!doctype\s+html\b|<html\b)", payload, re.I))
    )
    if not is_wordpress and not is_azdigi_html and re.search(r"<!\s*DOCTYPE\b", xml_text, re.I):
        raise ValueError("Feed is oversized or contains XML entities")
    if is_wordpress:
        root = _wordpress_entries(payload, feed_url)
    elif is_azdigi_html:
        root = _azdigi_html_entries(payload, feed_url)
    else:
        root = ET.fromstring(payload)

    entries = [
        elem for elem in root.iter() if _local_tag(elem.tag) in ("item", "entry")
    ]

    for entry in entries[:500]:
        title = ""
        link = ""
        summary = ""
        explicit_expires = ""
        dates = {}

        for child in entry:
            tag = _local_tag(child.tag)
            text = "".join(child.itertext()).strip()
            if tag == "title" and not title:
                title = strip_html(text)
            elif tag == "link" and not link and child.attrib.get("rel", "alternate") == "alternate":
                href = child.attrib.get("href", "").strip()
                link = href or text
            elif tag in ("description", "summary", "content", "encoded") and len(text) > len(summary):
                summary = text
            elif tag == "expires" and not explicit_expires:
                explicit_expires = text
            elif tag in ("pubdate", "published", "updated", "date"):
                dates[tag] = text

        if not title or not link:
            continue

        link = urljoin(feed_url, html.unescape(link))
        try:
            # Page links are displayed to visitors later; never preserve JS,
            # credentials or private literals from untrusted feed entries.
            _public_target(link)
        except ValueError:
            continue
        published_at = normalize_date(dates.get("pubdate") or dates.get("published") or dates.get("date") or dates.get("updated", ""))
        if not published_at:
            continue
        published_date = datetime.fromisoformat(published_at).date()
        if published_date > today or published_date < today - timedelta(days=max_age_days):
            continue

        # Preserve the complete normalized JSON/HTML body in the candidate so the
        # source fingerprint detects revised terms beyond an RSS-sized excerpt.
        clean_summary = strip_html(summary)
        if not is_wordpress and not is_azdigi_html:
            clean_summary = clean_summary[:900]
        if is_wordpress and provider.id == "tinohost":
            expires_at = _tino_deadline(clean_summary)
        elif is_azdigi_html:
            expires_at = explicit_expires or _tino_deadline(clean_summary)
        else:
            expires_at = ""
        if expires_at is None or (expires_at and datetime.fromisoformat(expires_at) <= now):
            continue
        if not is_promo_post(title, clean_summary, feed_url):
            continue

        merchant = provider
        if _is_aggregator(provider):
            merchant = _merchant_for_entry(title, summary, known_providers or [])
            if merchant is None:
                logger.info("Bỏ qua nguồn tổng hợp chưa xác định rõ nhà cung cấp: %s", title[:120])
                continue

        full_text = f"{title} {clean_summary}"
        source_url = canonical_source_url(link)
        source_id = hashlib.sha256(f"{provider.id}:{source_url}".encode("utf-8")).hexdigest()[:16]
        deals.append(
            DealCandidate(
                source_id=source_id,
                provider=merchant,
                raw_title=title,
                source_url=source_url,
                summary=clean_summary,
                published_at=published_at,
                detected_discount=extract_discount(full_text),
                detected_coupon=extract_coupon(full_text),
                expires_at=expires_at,
            )
        )

    return deals


def _feed_report_url(url: str) -> str:
    """Keep a bounded source label without query values or credentials."""
    try:
        host, _ = _public_target(url)
        parsed = urlsplit(url)
        return urlunsplit(("https", host, parsed.path or "/", "", ""))[:500]
    except (TypeError, ValueError):
        return "[invalid feed URL]"


def hunt_new_deals(
    providers: List[Provider],
    seen_ids: Set[str],
    max_per_provider: int = 2,
    max_age_days: int = 30,
    include_seen: bool = False,
    stats: dict | None = None,
) -> List[DealCandidate]:
    """Scan configured RSS/Atom feeds and public WordPress post arrays."""
    found: List[DealCandidate] = []
    local_seen: Set[str] = set() if include_seen else set(seen_ids)
    if stats is not None:
        stats.update(feeds_total=0, feeds_ok=0, feeds_failed=0, results=[])
    if max_per_provider < 1:
        return found

    for provider in providers:
        provider_count = 0
        for feed_index, feed_url in enumerate(provider.feeds, start=1):
            if provider_count >= max_per_provider:
                break
            if stats is not None:
                stats["feeds_total"] += 1
            result = {"provider": provider.id, "feed_index": feed_index,
                      "url": _feed_report_url(feed_url), "status": "failed", "http_status": None}
            stage = "fetch"
            try:
                resp = http_get(feed_url, timeout=18, public_only=True)
                result["http_status"] = resp.status_code
                stage = "http"
                resp.raise_for_status()
                stage = "parse"
                parsed = parse_feed_xml(resp.text, provider, feed_url, known_providers=providers, max_age_days=max_age_days)
                parsed.sort(key=lambda deal: deal.published_at, reverse=True)
                result.update(status="ok", candidates=len(parsed))
                if stats is not None:
                    stats["feeds_ok"] += 1
            except Exception as exc:
                # Remote error bodies and exception messages can contain HTML,
                # request URLs or tokens. Persist only the response status and
                # failure category; the source remains eligible next run.
                result.update(error_stage=stage, error_type=type(exc).__name__[:80])
                if stats is not None:
                    stats["feeds_failed"] += 1
                logger.warning("Bỏ qua feed %s (%s, #%s): stage=%s HTTP=%s type=%s",
                               provider.name, result["url"], feed_index, stage,
                               result["http_status"], result["error_type"])
                continue
            finally:
                if stats is not None:
                    stats["results"].append(result)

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
