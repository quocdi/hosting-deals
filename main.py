from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from src.config import BASE_DIR, Settings
from src.scraper import hunt_new_deals, load_providers
from src.seo_writer import SeoArticleWriter
from src.site_builder import SiteBuilder
from src.social_sharer import SocialSharer
from src.storage import ArticleStore


def _configure_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _setup_logging(verbose: bool = False) -> None:
    log_dir = BASE_DIR / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_dir / "bot.log", encoding="utf-8"),
        ],
        force=True,
    )


def _sync_provider_links(store: ArticleStore, providers_map: dict) -> bool:
    """Refresh affiliate_url on stored articles whenever config/providers.json changes."""
    changed = False
    for art in store.articles:
        prov = providers_map.get(art.provider_id)
        if prov and prov.affiliate_url and art.affiliate_url != prov.affiliate_url:
            art.affiliate_url = prov.affiliate_url
            changed = True
    if changed:
        store.save()
    return changed


def main() -> int:
    _configure_utf8()
    parser = argparse.ArgumentParser(
        description="Bot tự động săn khuyến mãi Hosting/VPS, viết bài SEO bằng AI và xuất bản Website tĩnh."
    )
    parser.add_argument(
        "--build-only",
        action="store_true",
        help="Chỉ tạo lại toàn bộ Website tĩnh (docs/) từ data/articles.json, không quét RSS mới.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Chạy thử săn deal và viết bài, không lưu file và không chia sẻ mạng xã hội.",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=None,
        help="Số bài khuyến mãi mới tối đa tạo trong lần chạy này.",
    )
    parser.add_argument(
        "--no-share",
        action="store_true",
        help="Không tự động chia sẻ lên Facebook / Telegram.",
    )
    parser.add_argument(
        "--env",
        type=Path,
        default=None,
        help="Đường dẫn tới file .env tùy chọn.",
    )
    parser.add_argument("--verbose", action="store_true", help="Hiện log chi tiết.")
    args = parser.parse_args()

    _setup_logging(verbose=args.verbose)
    logger = logging.getLogger("hosting_bot")

    settings = Settings.load(env_file=args.env)
    providers = load_providers(settings.providers_file)
    providers_map = {p.id: p for p in providers}
    store = ArticleStore(settings.articles_file)
    builder = SiteBuilder(settings)

    if _sync_provider_links(store, providers_map):
        logger.info("Đã tự động đồng bộ link Affiliate mới từ config/providers.json cho các bài hiện có.")

    if args.build_only:
        index_path = builder.build(store.articles, providers_map=providers_map)
        logger.info("Đã xuất bản xong Website tĩnh (%d bài viết): %s", len(store.articles), index_path)
        return 0

    target_count = args.count if args.count is not None else settings.articles_per_run
    logger.info(
        "Bắt đầu quét khuyến mãi từ %d nhà cung cấp Hosting/VPS (tối đa %d bài mới)...",
        len(providers),
        target_count,
    )

    candidates = hunt_new_deals(providers, seen_ids=store.seen_source_ids, max_per_provider=2)
    logger.info("Tìm thấy %d deal khuyến mãi mới chưa đăng.", len(candidates))

    writer = SeoArticleWriter(settings)
    sharer = SocialSharer(settings)
    new_articles = []

    for deal in candidates[:target_count]:
        logger.info("Đang viết bài SEO cho [%s]: %s", deal.provider.name, deal.raw_title)
        article = writer.write(deal, existing_slugs=store.existing_slugs)
        new_articles.append(article)

        if args.dry_run:
            print("\n" + "=" * 65)
            print(f"🧪 XEM TRƯỚC BÀI SEO: {article.title}")
            print(f"🏷️  Nhà cung cấp: {article.provider_name} | {article.category} | {article.discount_label}")
            print(f"🎟  Coupon      : {article.coupon_code or '(Tự động qua link)'}")
            print(f"🔗 Slug        : /posts/{article.slug}.html")
            print(f"📝 Meta SEO    : {article.meta_description}")
            print("=" * 65)
        else:
            store.add(article)

    if not args.dry_run:
        index_path = builder.build(store.articles, providers_map=providers_map)
        logger.info(
            "Đã cập nhật Website tĩnh (%d bài tổng cộng, +%d bài mới): %s",
            len(store.articles),
            len(new_articles),
            index_path,
        )
        if not args.no_share:
            for art in new_articles:
                sharer.share_all(art)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
