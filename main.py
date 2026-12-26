from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.config import BASE_DIR, Settings
from src.models import DealCandidate
from src.official_offers import collect_official_offers
from src.safety import affiliate_ready, parse_date, safe_url
from src.scraper import hunt_new_deals, load_providers
from src.seo_writer import SeoArticleWriter
from src.site_builder import SiteBuilder
from src.storage import ArticleStore, StoreError

logger = logging.getLogger("hosting_bot")
OFFICIAL_OFFER_MAX_AGE_HOURS = 48
AUTOMATIC_HOLDS = {"legacy_content", "stale_source", "unverified_source", "source_changed",
                   "verification_stale", "source_unavailable"}


def _configure_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def _setup_logging(verbose: bool = False) -> None:
    # No file handler: --dry-run and --check must be read-only.
    logging.basicConfig(level=logging.DEBUG if verbose else logging.INFO,
                        format="%(levelname)s | %(message)s", stream=sys.stdout, force=True)


@contextmanager
def _lock(path: Path, enabled: bool):
    if not enabled:
        yield
        return
    # GitHub Actions runs on Linux; flock releases even after a killed process.
    import fcntl
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Another bot process is running; no files were changed.") from exc
        try:
            yield
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def _sync_provider_links(store: ArticleStore, providers_map: dict) -> bool:
    changed = False
    for art in store.articles:
        prov = providers_map.get(art.provider_id)
        url = ""
        if prov and prov.affiliate_enabled and prov.source_type != "aggregator" and prov.id != "lowendbox":
            candidate = prov.affiliate_landing_urls.get(art.source_url, prov.affiliate_url)
            if affiliate_ready(candidate):
                url = candidate
        if art.affiliate_url != url:
            art.affiliate_url = url
            changed = True
    return changed


def _apply_lifecycle(store: ArticleStore, max_age_days: int, now: datetime) -> None:
    for art in store.articles:
        if not art.source_fingerprint and not art.reviewed_at and art.status == "published":
            art.status, art.review_reason = "needs_review", "legacy_content"
        if not safe_url(art.source_url):
            art.status, art.review_reason = "needs_review", "invalid_source"
        deadline = parse_date(art.expires_at)
        if art.expires_at and deadline is None:
            raise StoreError(f"Invalid expires_at for {art.slug}")
        if deadline and deadline <= now:
            art.status, art.review_reason = "expired", "deadline"
        if art.status == "published" and art.verification_method == "official_product_page":
            checked = parse_date(art.reviewed_at)
            if not checked or checked < now - timedelta(hours=OFFICIAL_OFFER_MAX_AGE_HOURS):
                art.status, art.review_reason = "needs_review", "verification_stale"
        reference_date = parse_date(art.reviewed_at) or parse_date(art.source_published_at)
        if art.status == "published" and reference_date and reference_date < now - timedelta(days=max_age_days):
            art.status, art.review_reason = "needs_review", "stale_source"


def _hold_unavailable_offers(store: ArticleStore, source_urls: list[str]) -> int:
    """Withdraw the live CTA after a failed check, while preserving manual holds."""
    unavailable = set(source_urls)
    held = 0
    for art in store.articles:
        if art.verification_method != "official_product_page" or art.source_url not in unavailable:
            continue
        if art.status == "published" or (art.status == "needs_review" and art.review_reason in AUTOMATIC_HOLDS):
            if art.status == "published":
                held += 1
            art.status, art.review_reason = "needs_review", "source_unavailable"
    return held


def _fingerprint(deal: DealCandidate) -> str:
    fields = [deal.provider.id, deal.raw_title, deal.summary, deal.published_at,
              deal.detected_discount, deal.detected_coupon]
    if deal.expires_at:
        fields.append(deal.expires_at)
    return hashlib.sha256(json.dumps(fields, ensure_ascii=False).encode("utf-8")).hexdigest()


def _audit(providers, store: ArticleStore) -> dict:
    merchants = [p for p in providers if p.source_type != "aggregator" and p.id != "lowendbox"]
    return {
        "sources": len(providers),
        "merchants": len(merchants),
        "affiliate_configured": [p.id for p in merchants if affiliate_ready(p.affiliate_url)],
        "affiliate_enabled": [p.id for p in merchants if p.affiliate_enabled and affiliate_ready(p.affiliate_url)],
        "affiliate_needs_confirmation": [p.id for p in merchants if not p.affiliate_enabled and affiliate_ready(p.affiliate_url)],
        "affiliate_missing": [p.id for p in merchants if not affiliate_ready(p.affiliate_url)],
        "active_feed_urls": sum(len(p.feeds) for p in providers),
        "disabled_feeds": [{"provider": p.id, **entry} for p in providers for entry in p.disabled_feeds],
        "official_offer_pages": sum(len(p.offer_pages) for p in providers),
        "articles": len(store.articles),
        "published": sum(a.status == "published" for a in store.articles),
        "needs_review": sum(a.status == "needs_review" for a in store.articles),
        "expired": sum(a.status == "expired" for a in store.articles),
        "note": "A configured affiliate URL is not confirmation of program approval or commission eligibility.",
    }


def _validate_config(providers, settings: Settings) -> None:
    if len({p.id for p in providers}) != len(providers):
        raise ValueError("Duplicate provider ID")
    if not safe_url(settings.site_base_url):
        raise ValueError("SITE_BASE_URL must be a public http(s) URL")
    for p in providers:
        if p.source_type not in {"provider", "aggregator"}:
            raise ValueError(f"Invalid source_type: {p.id}")
        if not isinstance(p.feeds, list) or any(not safe_url(url) or not url.startswith("https://") for url in p.feeds):
            raise ValueError(f"Invalid HTTPS feed: {p.id}")
        if p.affiliate_url and not safe_url(p.affiliate_url):
            raise ValueError(f"Invalid affiliate URL: {p.id}")
        if any(not safe_url(url) or not url.startswith("https://") for url in p.offer_pages):
            raise ValueError(f"Invalid HTTPS offer page: {p.id}")
        for source, target in p.affiliate_landing_urls.items():
            if source not in p.offer_pages or not affiliate_ready(target) or not target.startswith("https://"):
                raise ValueError(f"Invalid affiliate landing URL: {p.id}")
        for entry in p.disabled_feeds:
            if (not isinstance(entry, dict) or not safe_url(entry.get("url", ""))
                    or not entry.get("url", "").startswith("https://") or not entry.get("reason", "").strip()):
                raise ValueError(f"Invalid disabled feed: {p.id}")


def _review_article(store: ArticleStore, args, now: datetime) -> None:
    article = next((a for a in store.articles if a.slug == args.review), None)
    if article is None:
        raise ValueError("Unknown article slug")
    if not args.status:
        raise ValueError("--review requires --status published, needs_review, or expired")
    if args.expires_at is not None:
        date = args.expires_at.strip()
        if date and len(date) == 10:
            date += "T23:59:59Z"
        elif date:
            try:
                if datetime.fromisoformat(date.replace("Z", "+00:00")).tzinfo is None:
                    raise ValueError("Expiration timestamps must include a timezone")
            except ValueError as exc:
                raise ValueError("Expiration timestamps must be ISO 8601 with a timezone") from exc
        if date and not parse_date(date):
            raise ValueError("Invalid --expires-at; use ISO 8601 with timezone, or YYYY-MM-DD (UTC)")
        article.expires_at = date
    if args.status == "published":
        if not safe_url(article.source_url):
            raise ValueError("Cannot approve an article without a valid source URL")
        if article.expires_at and parse_date(article.expires_at) <= now:
            raise ValueError("Cannot approve an expired deadline; update --expires-at first")
    article.status = args.status
    article.review_reason = "" if args.status == "published" else "manual_review"
    article.reviewed_at = now.isoformat()
    article.updated_at = now.isoformat()


def main(argv: list[str] | None = None) -> int:
    _configure_utf8()
    parser = argparse.ArgumentParser(description="Collect source-backed hosting offers and build VPSPromos.com.")
    parser.add_argument("--build-only", action="store_true", help="Rebuild website without fetching feeds or calling AI.")
    parser.add_argument("--dry-run", action="store_true", help="Read-only preview; no database, website, or social writes.")
    parser.add_argument("--check", action="store_true", help="Read-only configuration and affiliate readiness report; no network.")
    parser.add_argument("--count", type=int, default=None, help="Maximum NEW articles per run (0..50); existing offers can refresh.")
    sharing = parser.add_mutually_exclusive_group()
    sharing.add_argument("--no-share", action="store_true", help="Do not share externally (default).")
    sharing.add_argument("--share", action="store_true", help="Explicitly share newly published articles using configured accounts.")
    parser.add_argument("--env", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=None, help="Alternative static output directory for preview builds.")
    parser.add_argument("--review", metavar="SLUG", help="Review a stored article without fetching feeds.")
    parser.add_argument("--review-list", action="store_true", help="Read-only list of stored articles (filterable with --status); no network.")
    parser.add_argument("--status", choices=["published", "needs_review", "expired"])
    parser.add_argument("--expires-at", default=None, help="Known deadline only; ISO date/time or empty string to clear.")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)
    if args.count is not None and not 0 <= args.count <= 50:
        parser.error("--count must be between 0 and 50")
    if args.expires_at is not None and not args.review:
        parser.error("--expires-at requires --review")
    if args.status and not (args.review or args.review_list):
        parser.error("--status requires --review or --review-list")
    if args.review and (args.build_only or args.check or args.review_list):
        parser.error("--review cannot be combined with --build-only, --check, or --review-list")
    _setup_logging(args.verbose)
    try:
        settings = Settings.load(args.env)
        if args.output_dir:
            settings.output_dir = args.output_dir.resolve()
        providers = load_providers(settings.providers_file)
        _validate_config(providers, settings)
        providers_map = {p.id: p for p in providers}
        with _lock(settings.articles_file.parent / ".bot.lock", not (args.dry_run or args.check or args.review_list)):
            store = ArticleStore(settings.articles_file)
            now = datetime.now(timezone.utc)
            today = now.strftime("%Y-%m-%d")
            _sync_provider_links(store, providers_map)
            _apply_lifecycle(store, settings.max_source_age_days, now)
            if args.check:
                print(json.dumps(_audit(providers, store), ensure_ascii=False, indent=2))
                return 0
            if args.review_list:
                rows = [
                    {
                        "slug": a.slug,
                        "status": a.status,
                        "review_reason": a.review_reason,
                        "provider_id": a.provider_id,
                        "category": a.category,
                        "source_published_at": a.source_published_at,
                        "reviewed_at": a.reviewed_at,
                        "expires_at": a.expires_at,
                        "source_url": a.source_url,
                        "title": a.title,
                    }
                    for a in store.articles
                    if not args.status or a.status == args.status
                ]
                print(json.dumps({"total": len(rows), "articles": rows}, ensure_ascii=False, indent=2))
                return 0
            if args.review:
                _review_article(store, args, now)
            report = {"run_at": now.isoformat(), "mode": "build_only" if args.build_only else "review" if args.review else "hunt",
                      "created": 0, "updated": 0, "unchanged": 0, "dry_run": args.dry_run}
            report["disabled_feeds"] = [{"provider": p.id, **entry} for p in providers for entry in p.disabled_feeds]
            new_articles = []
            if not args.build_only and not args.review:
                limit = settings.articles_per_run if args.count is None else args.count
                official_stats: dict = {}
                official_articles = collect_official_offers(providers, now=now, stats=official_stats)
                official_stats["checked_articles"] = [
                    {"source_id": a.source_id, "source_url": a.source_url, "title": a.title,
                     "reviewed_at": a.reviewed_at, "source_fingerprint": a.source_fingerprint}
                    for a in official_articles
                ]
                report["official_offers"] = official_stats
                report["withdrawn_after_check"] = _hold_unavailable_offers(
                    store, official_stats.get("unavailable_source_urls", []))
                for article in official_articles:
                    old = store.find(article.source_id, article.source_url)
                    if old is None and report["created"] >= limit:
                        continue
                    same_facts = old is not None and old.source_fingerprint == article.source_fingerprint
                    old_status = (old.status, old.review_reason) if old else None
                    action = store.upsert(article)
                    current = store.find(article.source_id, article.source_url)
                    unchanged = same_facts and old_status == (current.status, current.review_reason)
                    report["unchanged" if unchanged else action] += 1
                    if action == "created":
                        new_articles.append(current)
                    logger.info("%s | official check | %s | %s", "unchanged" if unchanged else action,
                                article.provider_name, article.slug)
                stats: dict = {}
                candidates = hunt_new_deals(providers, seen_ids=store.seen_source_ids, max_per_provider=8,
                                            max_age_days=settings.max_source_age_days, include_seen=True, stats=stats)
                report["feeds"] = stats
                if stats.get("feeds_total", 0) and not stats.get("feeds_ok", 0):
                    has_official_history = any(a.verification_method == "official_product_page" for a in store.articles)
                    if not official_stats.get("pages_total", 0) and not has_official_history:
                        raise RuntimeError("All feeds failed. Existing database and website preserved.")
                    # The official checks may have withdrawn stale offers. Save and
                    # deploy that safe state even when the news feeds are unavailable.
                    report["feeds_degraded"] = True
                    logger.warning("All news feeds failed; publishing the official-offer verification state and holds.")
                writer = SeoArticleWriter(settings)
                for deal in candidates:
                    old = store.find(deal.source_id, deal.source_url)
                    if old and old.verification_method == "official_product_page":
                        # Product-page facts are maintained by their dedicated verifier.
                        continue
                    signature = _fingerprint(deal)
                    if old and old.source_fingerprint == signature:
                        old.last_seen_at = today
                        report["unchanged"] += 1
                        continue
                    if old is None and report["created"] >= limit:
                        continue
                    article = writer.write(deal, existing_slugs=store.existing_slugs)
                    article.source_published_at = deal.published_at
                    article.expires_at = deal.expires_at
                    article.source_title = deal.raw_title
                    article.source_fingerprint = signature
                    article.last_seen_at = today
                    article.updated_at = now.isoformat()
                    article.published_at = today
                    action = store.upsert(article)
                    report[action] += 1
                    if action == "created":
                        new_articles.append(article)
                    logger.info("%s | %s | %s", action, article.provider_name, article.slug)
                _sync_provider_links(store, providers_map)
                _apply_lifecycle(store, settings.max_source_age_days, now)
            report["articles"] = len(store.articles)
            report["published"] = sum(a.status == "published" for a in store.articles)
            report["needs_review"] = sum(a.status == "needs_review" for a in store.articles)
            report["expired"] = sum(a.status == "expired" for a in store.articles)
            if args.dry_run:
                print(json.dumps(report, ensure_ascii=False, indent=2))
                return 0
            index = SiteBuilder(settings).build(store.articles, providers_map)
            # Build-only may normalize links/lifecycle in memory, but never rewrites the database.
            if not args.build_only:
                store.save()
            if not args.build_only:
                status_file = settings.articles_file.parent / "run_status.json"
                tmp = status_file.with_suffix(".tmp")
                tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                tmp.replace(status_file)
            logger.info("Built %s; new=%d updated=%d review=%d", index, report["created"], report["updated"], report["needs_review"])
            if args.share and not args.build_only and not args.review:
                from src.social_sharer import SocialSharer
                sharer = SocialSharer(settings)
                for article in new_articles:
                    if article.status == "published":
                        sharer.share_all(article)
            return 0
    except (StoreError, ValueError, OSError, RuntimeError) as exc:
        logger.error("%s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
