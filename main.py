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
from src.safety import affiliate_ready, parse_date, safe_url
from src.scraper import hunt_new_deals, load_providers
from src.seo_writer import SeoArticleWriter
from src.site_builder import SiteBuilder
from src.storage import ArticleStore, StoreError

logger = logging.getLogger("hosting_bot")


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
        if prov and prov.source_type != "aggregator" and prov.id != "lowendbox" and affiliate_ready(prov.affiliate_url):
            url = prov.affiliate_url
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
        reference_date = parse_date(art.reviewed_at) or parse_date(art.source_published_at)
        if art.status == "published" and reference_date and reference_date < now - timedelta(days=max_age_days):
            art.status, art.review_reason = "needs_review", "stale_source"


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
        "affiliate_missing": [p.id for p in merchants if not affiliate_ready(p.affiliate_url)],
        "articles": len(store.articles),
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
    parser.add_argument("--status", choices=["published", "needs_review", "expired"])
    parser.add_argument("--expires-at", default=None, help="Known deadline only; ISO date/time or empty string to clear.")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)
    if args.count is not None and not 0 <= args.count <= 50:
        parser.error("--count must be between 0 and 50")
    if (args.status or args.expires_at is not None) and not args.review:
        parser.error("--status and --expires-at require --review")
    if args.review and (args.build_only or args.check):
        parser.error("--review cannot be combined with --build-only or --check")
    _setup_logging(args.verbose)
    try:
        settings = Settings.load(args.env)
        if args.output_dir:
            settings.output_dir = args.output_dir.resolve()
        providers = load_providers(settings.providers_file)
        _validate_config(providers, settings)
        providers_map = {p.id: p for p in providers}
        with _lock(settings.articles_file.parent / ".bot.lock", not (args.dry_run or args.check)):
            store = ArticleStore(settings.articles_file)
            now = datetime.now(timezone.utc)
            today = now.strftime("%Y-%m-%d")
            _sync_provider_links(store, providers_map)
            _apply_lifecycle(store, settings.max_source_age_days, now)
            if args.check:
                print(json.dumps(_audit(providers, store), ensure_ascii=False, indent=2))
                return 0
            if args.review:
                _review_article(store, args, now)
            report = {"run_at": now.isoformat(), "mode": "build_only" if args.build_only else "review" if args.review else "hunt",
                      "created": 0, "updated": 0, "unchanged": 0, "dry_run": args.dry_run}
            new_articles = []
            if not args.build_only and not args.review:
                stats: dict = {}
                candidates = hunt_new_deals(providers, seen_ids=store.seen_source_ids, max_per_provider=8,
                                            max_age_days=settings.max_source_age_days, include_seen=True, stats=stats)
                report["feeds"] = stats
                if stats.get("feeds_total", 0) and not stats.get("feeds_ok", 0):
                    raise RuntimeError("All feeds failed. Existing database and website preserved.")
                writer = SeoArticleWriter(settings)
                limit = settings.articles_per_run if args.count is None else args.count
                for deal in candidates:
                    old = store.find(deal.source_id, deal.source_url)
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
