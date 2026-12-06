from __future__ import annotations

import html
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List

from .config import Settings
from .http_client import http_post
from .i18n import get_ui
from .models import DealCandidate, LocalizedContent, PublishedArticle, slugify

logger = logging.getLogger(__name__)

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def _extract_json_block(text: str) -> Dict[str, Any]:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.S)
    if fence:
        cleaned = fence.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


class SeoArticleWriter:
    """Writes original multilingual SEO Hosting/VPS deal articles via Gemini AI + fallbacks."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def write(self, deal: DealCandidate, existing_slugs: set[str]) -> PublishedArticle:
        translations: Dict[str, LocalizedContent] = {}
        resolved_category = deal.provider.category
        resolved_coupon = deal.detected_coupon

        for lang in self.settings.languages:
            ai_data: Dict[str, Any] | None = None
            if self.settings.gemini_api_key:
                try:
                    ai_data = self._generate_with_gemini(deal, lang)
                except Exception as exc:
                    logger.warning(
                        "Không gọi được Gemini AI (%s) cho '%s' (%s) -> dùng mẫu SEO dự phòng.",
                        lang,
                        deal.raw_title,
                        exc,
                    )

            if ai_data:
                if ai_data.get("category") in {"Hosting", "VPS", "Tên miền", "Cloud"}:
                    resolved_category = str(ai_data["category"])
                if ai_data.get("coupon_code") and not resolved_coupon:
                    resolved_coupon = str(ai_data["coupon_code"]).strip().upper()

                title = str(ai_data.get("title") or deal.raw_title).strip()
                meta_desc = str(ai_data.get("meta_description") or "").strip()
                discount_label = str(
                    ai_data.get("discount_label")
                    or deal.detected_discount
                    or get_ui(lang)["default_discount"]
                ).strip()
                excerpt = str(ai_data.get("excerpt") or meta_desc).strip()
                highlights = [
                    str(x).strip()
                    for x in (ai_data.get("highlights") or [])
                    if str(x).strip()
                ][:4]
                body_html = str(ai_data.get("body_html") or "").strip()
                translations[lang] = LocalizedContent(
                    title=title,
                    meta_description=meta_desc[:160],
                    discount_label=discount_label,
                    excerpt=excerpt,
                    body_html=body_html,
                    highlights=highlights,
                )
            else:
                translations[lang] = self._build_fallback_localized(deal, lang)

        # Build clean ASCII slug from English title (best for global SEO) or default lang
        slug_source = (
            translations["en"].title
            if "en" in translations
            else translations[self.settings.default_lang].title
        )
        base_slug = slugify(slug_source)
        slug = base_slug
        counter = 2
        while slug in existing_slugs:
            slug = f"{base_slug}-{counter}"
            counter += 1

        primary = translations.get(self.settings.default_lang) or next(iter(translations.values()))
        return PublishedArticle(
            source_id=deal.source_id,
            slug=slug,
            provider_id=deal.provider.id,
            provider_name=deal.provider.name,
            region=deal.provider.region,
            badge_color=deal.provider.badge_color,
            category=resolved_category,
            coupon_code=resolved_coupon,
            affiliate_url=deal.provider.affiliate_url or deal.source_url,
            source_url=deal.source_url,
            published_at=deal.published_at or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            title=primary.title,
            meta_description=primary.meta_description,
            discount_label=primary.discount_label,
            excerpt=primary.excerpt,
            body_html=primary.body_html,
            highlights=primary.highlights,
            translations=translations,
        )

    def _generate_with_gemini(self, deal: DealCandidate, lang: str) -> Dict[str, Any]:
        lang_name = get_ui(lang)["prompt_name"]
        prompt = f"""You are an expert SEO tech blogger writing in natural, native {lang_name} for a global Hosting, VPS, Cloud & Domain deals portal.

Write a 100% original {lang_name} SEO blog article (do NOT copy the source verbatim and do NOT invent prices not present in the source) based on:
- Provider: {deal.provider.name} ({deal.provider.region})
- Service Category: {deal.provider.category}
- Source Title: {deal.raw_title}
- Source Summary: {deal.summary}
- Detected Discount: {deal.detected_discount or 'Special Offer'}
- Detected Coupon Code: {deal.detected_coupon or 'Auto-applied via promo link'}
- Published Date: {deal.published_at}

Return ONLY 1 valid JSON object (no markdown fences) with these exact keys:
{{
  "title": "Compelling SEO title in {lang_name} with provider name and promo/discount keyword (max 72 chars)",
  "meta_description": "Click-worthy SEO meta description in {lang_name} (135-155 chars)",
  "category": "Exact one of: Hosting | VPS | Tên miền | Cloud",
  "discount_label": "Short badge in {lang_name} (2-4 words, e.g. Up to 70% OFF / Giảm 70%)",
  "coupon_code": "Uppercase coupon code if present, else empty string",
  "excerpt": "2 concise sentences in {lang_name} for the homepage deal card",
  "highlights": ["Key benefit 1 in {lang_name}", "Key benefit 2 in {lang_name}", "Key benefit 3 in {lang_name}"],
  "body_html": "Clean HTML blog post in {lang_name} (450-700 words) using ONLY <h2>, <h3>, <p>, <ul>, <ol>, <li>, <strong>. Cover: (1) Deal Overview, (2) Why It's Worth Buying, (3) Step-by-Step How to Claim the Discount, (4) Quick FAQ. No <html>, <body>, or <h1> tags."
}}"""

        url = GEMINI_URL.format(model=self.settings.gemini_model)
        resp = http_post(
            url,
            params={"key": self.settings.gemini_api_key},
            json_body={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.7,
                    "maxOutputTokens": 2000,
                    "responseMimeType": "application/json",
                },
            },
            timeout=35,
        )
        resp.raise_for_status()
        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise RuntimeError("Gemini returned no candidates.")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        raw_text = "".join(p.get("text", "") for p in parts)
        parsed = _extract_json_block(raw_text)
        if not parsed.get("body_html"):
            raise RuntimeError("Gemini response missing body_html.")
        return parsed

    def _build_fallback_localized(self, deal: DealCandidate, lang: str) -> LocalizedContent:
        ui = get_ui(lang)
        provider = deal.provider.name
        discount = deal.detected_discount or ui["default_discount"]
        coupon = deal.detected_coupon
        safe_provider = html.escape(provider)
        safe_summary = html.escape(deal.summary[:500] or deal.raw_title)

        templates = {
            "en": (
                f"[{provider}] {deal.raw_title}"[:82],
                f"Verified {provider} promo ({discount}). Claim the latest {deal.provider.category} deal and save on your server today."[:156],
                [
                    f"Trusted provider: {provider} ({deal.provider.region})",
                    f"Promotion: {discount}",
                    f"Coupon code: {coupon}" if coupon else "Automatic discount applied via promo link",
                ],
                f"<h2>1. {safe_provider} Deal Overview</h2><p>{safe_summary}</p>"
                f"<h2>2. Why Choose {safe_provider}?</h2><ul><li><strong>High performance:</strong> Reliable infrastructure tailored for websites, apps, and online businesses.</li>"
                f"<li><strong>Significant savings:</strong> Take advantage of {html.escape(discount)} on qualifying billing terms.</li></ul>"
                f"<h2>3. How to Claim This Deal</h2><ol><li>Click the promotional button above to visit {safe_provider}.</li>"
                f"<li>Select your preferred {html.escape(deal.provider.category)} plan and billing cycle.</li>"
                f"<li>{'Enter coupon code <strong>' + html.escape(coupon) + '</strong> at checkout.' if coupon else 'Discount is applied automatically in cart.'}</li></ol>",
            ),
            "vi": (
                f"[{provider}] Khuyến mãi {deal.raw_title}"[:82],
                f"Cập nhật khuyến mãi {provider} ({discount}) mới nhất. Xem hướng dẫn nhận ưu đãi {deal.provider.category} giá tốt nhất hôm nay."[:156],
                [
                    f"Nhà cung cấp uy tín: {provider} ({deal.provider.region})",
                    f"Mức ưu đãi: {discount}",
                    f"Mã giảm giá: {coupon}" if coupon else "Tự động áp dụng ưu đãi qua link khuyến mãi",
                ],
                f"<h2>1. Tổng quan ưu đãi {safe_provider}</h2><p>{safe_summary}</p>"
                f"<h2>2. Lý do nên đăng ký {safe_provider} dịp này</h2><ul><li><strong>Tiết kiệm chi phí:</strong> Mức ưu đãi {html.escape(discount)} giúp tối ưu ngân sách vận hành website/server.</li>"
                f"<li><strong>Hạ tầng ổn định:</strong> Phù hợp cho WordPress, website bán hàng và ứng dụng chạy 24/7.</li></ul>"
                f"<h2>3. Hướng dẫn nhận ưu đãi</h2><ol><li>Bấm nút <strong>Đi tới trang ưu đãi</strong> ở khung phía trên.</li>"
                f"<li>Chọn gói {html.escape(deal.provider.category)} và chu kỳ thanh toán phù hợp.</li>"
                f"<li>{'Nhập mã <strong>' + html.escape(coupon) + '</strong> ở bước thanh toán.' if coupon else 'Ưu đãi được tự động áp dụng trong giỏ hàng.'}</li></ol>",
            ),
            "es": (
                f"[{provider}] Oferta: {deal.raw_title}"[:82],
                f"Consigue el último descuento de {provider} ({discount}). Ahorra hoy en tu plan de {deal.provider.category}."[:156],
                [
                    f"Proveedor confiable: {provider} ({deal.provider.region})",
                    f"Descuento: {discount}",
                    f"Cupón: {coupon}" if coupon else "Descuento aplicado automáticamente",
                ],
                f"<h2>1. Resumen de la oferta de {safe_provider}</h2><p>{safe_summary}</p>"
                f"<h2>2. Cómo activar el descuento</h2><ol><li>Haz clic en el botón oficial de oferta arriba.</li>"
                f"<li>Elige tu plan de {html.escape(deal.provider.category)} y ciclo de facturación.</li>"
                f"<li>{'Aplica el cupón <strong>' + html.escape(coupon) + '</strong> al pagar.' if coupon else 'El descuento se aplica automáticamente.'}</li></ol>",
            ),
            "de": (
                f"[{provider}] Angebot: {deal.raw_title}"[:82],
                f"Aktuelle {provider} Aktion ({discount}). Spare jetzt bei deinem {deal.provider.category}-Tarif."[:156],
                [
                    f"Bewährter Anbieter: {provider} ({deal.provider.region})",
                    f"Rabatt: {discount}",
                    f"Gutscheincode: {coupon}" if coupon else "Rabatt wird automatisch über den Link aktiviert",
                ],
                f"<h2>1. Überblick zur {safe_provider} Aktion</h2><p>{safe_summary}</p>"
                f"<h2>2. So sicherst du dir den Rabatt</h2><ol><li>Klicke oben auf den offiziellen Aktions-Button.</li>"
                f"<li>Wähle deinen gewünschten {html.escape(deal.provider.category)}-Tarif.</li>"
                f"<li>{'Gib den Code <strong>' + html.escape(coupon) + '</strong> im Warenkorb ein.' if coupon else 'Der Rabatt wird automatisch abgezogen.'}</li></ol>",
            ),
            "ja": (
                f"【{provider}】セール情報: {deal.raw_title}"[:72],
                f"{provider}の最新割引キャンペーン（{discount}）。お得に{deal.provider.category}を申し込む手順を解説。"[:155],
                [
                    f"人気プロバイダー: {provider} ({deal.provider.region})",
                    f"割引内容: {discount}",
                    f"クーポンコード: {coupon}" if coupon else "公式リンク経由で自動割引適用",
                ],
                f"<h2>1. {safe_provider} キャンペーン概要</h2><p>{safe_summary}</p>"
                f"<h2>2. お得に申し込む手順</h2><ol><li>上部の公式キャンペーンボタンをクリックします。</li>"
                f"<li>ご希望のプランと契約期間を選択します。</li>"
                f"<li>{'決済画面でコード <strong>' + html.escape(coupon) + '</strong> を入力します。' if coupon else 'カート内で自動的に割引が適用されます。'}</li></ol>",
            ),
        }

        title, meta_desc, highlights, body_html = templates.get(lang, templates["en"])
        excerpt = deal.summary[:175].rstrip() + ("..." if len(deal.summary) > 175 else "")
        return LocalizedContent(
            title=title,
            meta_description=meta_desc,
            discount_label=discount,
            excerpt=excerpt or meta_desc,
            body_html=body_html,
            highlights=highlights,
        )
