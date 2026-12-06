from __future__ import annotations

import html
import logging
import time

from .config import Settings
from .http_client import http_post
from .models import PublishedArticle

logger = logging.getLogger(__name__)


class SocialSharer:
    """Optionally shares newly published Hosting/VPS articles to Facebook Page & Telegram."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def share_all(self, article: PublishedArticle) -> None:
        # Prefer Vietnamese for Vietnamese Fanpage if available, else default_lang
        fb_lang = "vi" if "vi" in self.settings.languages else self.settings.default_lang
        fb_url = f"{self.settings.site_base_url}/{fb_lang}/posts/{article.slug}.html"

        if self.settings.fb_page_id and self.settings.fb_page_access_token:
            try:
                self._share_facebook(article, fb_lang, fb_url)
            except Exception as exc:
                logger.warning("Không share được lên Facebook cho '%s': %s", article.slug, exc)

        tg_lang = self.settings.default_lang
        tg_url = f"{self.settings.site_base_url}/{tg_lang}/posts/{article.slug}.html"
        if self.settings.telegram_bot_token and self.settings.telegram_chat_id:
            try:
                self._share_telegram(article, tg_lang, tg_url)
            except Exception as exc:
                logger.warning("Không gửi được lên Telegram cho '%s': %s", article.slug, exc)

    def _share_facebook(
        self, article: PublishedArticle, lang: str, article_url: str
    ) -> None:
        loc = article.get_lang(lang, fallback=self.settings.default_lang)
        graph_base = f"https://graph.facebook.com/{self.settings.fb_graph_version}"
        coupon_line = (
            f"🎁 Mã giảm giá: {article.coupon_code}\n"
            if article.coupon_code
            else "🎁 Ưu đãi tự động áp dụng qua link khuyến mãi\n"
        )
        message = (
            f"⚡ [{article.provider_name}] {loc.title}\n\n"
            f"🔥 Mức ưu đãi: {loc.discount_label}\n"
            f"{coupon_line}\n"
            f"👉 {loc.excerpt}\n\n"
            f"👇 Xem hướng dẫn chi tiết & nhận link ưu đãi ở BÌNH LUẬN ĐẦU TIÊN nhé!\n"
            f"#Hosting #VPS #Cloud #MaGiamGia #{article.provider_name.replace(' ', '')}"
        )

        resp = http_post(
            f"{graph_base}/{self.settings.fb_page_id}/feed",
            data={
                "message": message,
                "access_token": self.settings.fb_page_access_token,
            },
            timeout=25,
        )
        data = resp.json()
        if resp.status_code >= 400 or "error" in data:
            raise RuntimeError(f"Facebook API error: {data}")

        post_id = data.get("id")
        if post_id:
            time.sleep(2)
            comment_msg = (
                f"📖 Xem chi tiết ưu đãi & hướng dẫn áp mã:\n👉 {article_url}\n\n"
                f"🚀 Link đăng ký nhanh ({article.provider_name}):\n👉 {article.affiliate_url}"
            )
            http_post(
                f"{graph_base}/{post_id}/comments",
                data={
                    "message": comment_msg,
                    "access_token": self.settings.fb_page_access_token,
                },
                timeout=20,
            )
            logger.info("Đã tự động share bài lên Fanpage Facebook: https://www.facebook.com/%s", post_id)

    def _share_telegram(
        self, article: PublishedArticle, lang: str, article_url: str
    ) -> None:
        loc = article.get_lang(lang, fallback=self.settings.default_lang)
        coupon_text = (
            f"🎟 <b>Promo Code:</b> <code>{html.escape(article.coupon_code)}</code>\n"
            if article.coupon_code
            else "🎟 <b>Discount:</b> Auto-applied via promo link\n"
        )
        text = (
            f"⚡ <b>[{html.escape(article.provider_name)}] {html.escape(loc.title)}</b>\n\n"
            f"🔥 <b>Offer:</b> {html.escape(loc.discount_label)}\n"
            f"{coupon_text}\n"
            f"{html.escape(loc.excerpt)}\n\n"
            f"📖 <a href=\"{html.escape(article_url)}\">Full Deal &amp; Guide</a>"
        )
        url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/sendMessage"
        resp = http_post(
            url,
            json_body={
                "chat_id": self.settings.telegram_chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
                "reply_markup": {
                    "inline_keyboard": [
                        [
                            {"text": f"🚀 Claim {article.provider_name} Deal", "url": article.affiliate_url},
                            {"text": "📖 Read Details", "url": article_url},
                        ]
                    ]
                },
            },
            timeout=20,
        )
        resp.raise_for_status()
        logger.info("Đã gửi thông báo deal mới lên Telegram Channel.")
