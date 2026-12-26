import hashlib
import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from src.http_client import HttpResponse
from src.models import Provider
from src.scraper import (
    canonical_source_url,
    extract_coupon,
    extract_discount,
    hunt_new_deals,
    is_promo_post,
    normalize_date,
    parse_feed_xml,
)


NOW = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)


def provider(identifier, name, feed, signup=""):
    return Provider(identifier, name, "VPS", "#123456", [feed], "", signup_url=signup)


RACKNERD = provider("racknerd", "RackNerd", "https://blog.racknerd.com/feed/", "https://my.racknerd.com/affiliates.php")
VULTR = provider("vultr", "Vultr", "https://blogs.vultr.com/feed", "https://www.vultr.com/affiliate/")
AGGREGATOR = provider("lowendbox", "LowEndBox & LET", "https://lowendbox.com/feed/")
TINO = provider("tinohost", "Tino", "https://tino.vn/blog/wp-json/wp/v2/posts?categories=5384")


def rss(title="RackNerd VPS sale: $12/year", link="https://lowendbox.com/blog/new-sale/", date="2026-12-05", summary=""):
    return f"""<rss><channel><item><title>{title}</title><link>{link}</link>
    <description><![CDATA[{summary}]]></description><pubDate>{date}</pubDate>
    </item></channel></rss>"""


def wordpress(**updates):
    post = {
        "id": 121075, "date_gmt": "2026-11-25T10:47:47",
        "modified_gmt": "2026-12-06T02:48:09",
        "link": "https://tino.vn/blog/black-friday/",
        "title": {"rendered": "<b>Ưu đãi Hosting &amp; VPS</b>"},
        "content": {"rendered": "<p>Giảm giá tới 60%. Mã ưu đãi: TINO60BF26</p>"},
        "excerpt": {"rendered": "<p>Bản tóm tắt.</p>"},
    }
    post.update(updates)
    return json.dumps([post], ensure_ascii=False)


class ScraperTests(unittest.TestCase):
    def parse(self, xml, source=AGGREGATOR):
        return parse_feed_xml(xml, source, source.feeds[0], known_providers=[AGGREGATOR, RACKNERD, VULTR], now=NOW)

    def test_aggregator_resolves_actual_seller_and_keeps_source_identity(self):
        deal = self.parse(rss())[0]
        self.assertEqual(deal.provider.id, "racknerd")
        self.assertEqual(deal.source_url, "https://lowendbox.com/blog/new-sale/")
        expected = hashlib.sha256(f"lowendbox:{deal.source_url}".encode()).hexdigest()[:16]
        self.assertEqual(deal.source_id, expected)

    def test_unknown_or_multiple_merchants_are_not_mapped_to_racknerd(self):
        self.assertEqual(self.parse(rss(title="UnknownHost VPS sale: $12/year")), [])
        self.assertEqual(self.parse(rss(title="RackNerd and Vultr VPS sale: $12/year")), [])
        self.assertEqual(self.parse(rss(title="RackNerdy VPS sale: $12/year")), [])

    def test_configured_merchant_host_is_evidence(self):
        deals = self.parse(rss(title="VPS sale: $12/year", summary='<a href="https://my.racknerd.com/cart.php?pid=123">Order</a>'))
        self.assertEqual(deals[0].provider.id, "racknerd")
        self.assertEqual(self.parse(rss(title="VPS sale: $12/year", summary='<a href="https://my.racknerd.com.attacker.example/cart">Order</a>')), [])

    def test_affiliate_network_host_is_not_merchant_evidence(self):
        merchant = provider("other", "OtherHost", "https://other.example/feed", "https://other.example/affiliate")
        merchant.affiliate_url = "https://tracking.example/click/123"
        xml = rss(title="VPS sale: $12/year", summary='<a href="https://tracking.example/click/123">Order</a>')
        self.assertEqual(parse_feed_xml(xml, AGGREGATOR, AGGREGATOR.feeds[0], known_providers=[merchant], now=NOW), [])

    def test_atom_uses_alternate_not_self_and_original_publication_date(self):
        xml = """<feed xmlns="http://www.w3.org/2005/Atom"><entry>
        <title>RackNerd VPS sale: $12/year</title>
        <link rel="self" href="https://lowendbox.com/api/entry/1" />
        <link rel="alternate" href="https://lowendbox.com/blog/deal/" />
        <updated>2026-12-06T00:00:00Z</updated><published>2026-12-05T00:00:00Z</published>
        </entry></feed>"""
        deal = self.parse(xml)[0]
        self.assertEqual(deal.source_url, "https://lowendbox.com/blog/deal/")
        self.assertEqual(deal.published_at, "2026-12-05")
        self.assertEqual(self.parse(xml.replace("2026-12-05", "2025-12-05")), [])

    def test_missing_invalid_old_and_future_dates_never_become_today(self):
        for date in ("", "not a date", "2026-11-01", "2026-12-07", "2026-02-31"):
            with self.subTest(date=date):
                self.assertEqual(self.parse(rss(date=date)), [])
        self.assertEqual(normalize_date("not a date"), "")
        self.assertEqual(normalize_date("Sun, 06 Dec 2026 02:00:00 +0700"), "2026-12-05")

    def test_freshness_window_is_configurable(self):
        self.assertEqual(self.parse(rss(date="2026-11-01")), [])
        self.assertEqual(len(parse_feed_xml(rss(date="2026-11-01"), AGGREGATOR, AGGREGATOR.feeds[0], known_providers=[RACKNERD], now=NOW, max_age_days=60)), 1)

    def test_feed_name_does_not_promote_every_post(self):
        for title in ("How to use coupon codes", "Our offering is ideal for developers", "Credit cards explained", "How to deal with server downtime", "Guide to Black Friday shopping"):
            with self.subTest(title=title):
                self.assertFalse(is_promo_post(title, "", "https://lowendbox.com/feed/"))
        self.assertTrue(is_promo_post("Save 50% on VPS hosting", "", "https://provider.example/feed"))

    def test_black_friday_editorial_posts_are_not_hosting_offers(self):
        for title in (
            "Your Black Friday campaign worked. Why aren’t customers buying?",
            "Why Websites Crash on Black Friday, and What Actually Stops It",
            "Black Friday readiness checklist",
        ):
            with self.subTest(title=title):
                self.assertFalse(is_promo_post(title, "Optimize your campaigns, discounts and coupon codes. Get 50% off hosting in our footer.", "https://provider.example/blog/feed/"))
        self.assertFalse(is_promo_post("Black Friday traffic report", "Online shops had more visitors", "https://provider.example/feed"))
        self.assertTrue(is_promo_post("Black Friday: 50% off cloud VPS", "", "https://provider.example/feed"))

    def test_coupon_is_explicit_and_preserves_case(self):
        self.assertEqual(extract_coupon("Code examples for Python hosting"), "")
        self.assertEqual(extract_coupon("Read our coupon code guide"), "")
        self.assertEqual(extract_coupon("Promo code: Summer50"), "Summer50")
        self.assertEqual(extract_coupon("Use Code: FLY300VULTR for new accounts"), "FLY300VULTR")
        self.assertEqual(extract_coupon("Coupon code 'BLACKFRIDAY'"), "BLACKFRIDAY")
        self.assertEqual(extract_coupon("Coupon code Details"), "")
        self.assertEqual(extract_coupon("Coupon code 'Summer'"), "Summer")

    def test_configured_provider_aliases_match_aggregator_entries(self):
        hawk = provider("hawkhost", "HawkHost", "https://www.hawkhost.com/blog/index.xml")
        hawk.aliases = ["Hawk Host"]
        deals = parse_feed_xml(
            rss(title="Hawk Host Holiday Sale: 80% off web hosting"),
            AGGREGATOR, AGGREGATOR.feeds[0], known_providers=[AGGREGATOR, hawk], now=NOW,
        )
        self.assertEqual(len(deals), 1)
        self.assertEqual(deals[0].provider.id, "hawkhost")

    def test_discount_keeps_up_to_qualifier_and_does_not_truncate_100(self):
        self.assertEqual(extract_discount("Save up to 50% on VPS"), "UP TO 50% OFF")
        self.assertEqual(extract_discount("Up to 50% off hosting"), "UP TO 50% OFF")
        self.assertEqual(extract_discount("100% off first month"), "100% OFF")
        self.assertEqual(extract_discount("150% off"), "")

    def test_unsafe_source_urls_and_xml_entities_rejected(self):
        for url in ("javascript:alert(1)", "https://127.0.0.1/sale", "https://user:password@lowendbox.com/sale"):
            self.assertEqual(self.parse(rss(link=url)), [])
        with self.assertRaises(ValueError):
            self.parse('<!DOCTYPE rss [<!ENTITY e "value">]>' + rss())

    def test_tracking_queries_do_not_create_new_source_identity(self):
        original = self.parse(rss())[0]
        with_tracking = self.parse(rss(link="https://lowendbox.com/blog/new-sale/?utm_source=feed#campaign"))[0]
        self.assertEqual(original.source_id, with_tracking.source_id)
        self.assertEqual(canonical_source_url("https://EXAMPLE.com/order?pid=25&amp=1&utm_source=rss#x"), "https://example.com/order?pid=25&amp=1")

    def test_hunt_reports_fetch_errors_and_can_refresh_seen_items(self):
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        xml = rss(date=date, link="https://blog.racknerd.com/sale/")
        deal = parse_feed_xml(xml, RACKNERD, RACKNERD.feeds[0])[0]
        stats = {}
        with patch("src.scraper.http_get", return_value=HttpResponse(200, xml, {})) as fetch:
            self.assertEqual(hunt_new_deals([RACKNERD], {deal.source_id}, stats=stats), [])
            self.assertEqual(len(hunt_new_deals([RACKNERD], {deal.source_id}, include_seen=True, stats=stats)), 1)
            self.assertTrue(fetch.call_args.kwargs["public_only"])
        self.assertEqual(stats, {
            "feeds_total": 1, "feeds_ok": 1, "feeds_failed": 0,
            "results": [{"provider": "racknerd", "feed_index": 1,
                         "url": RACKNERD.feeds[0], "status": "ok", "http_status": 200,
                         "candidates": 1}],
        })
        with patch("src.scraper.http_get", side_effect=RuntimeError("offline fixture")):
            self.assertEqual(hunt_new_deals([RACKNERD], set(), stats=stats), [])
        self.assertEqual(stats, {
            "feeds_total": 1, "feeds_ok": 0, "feeds_failed": 1,
            "results": [{"provider": "racknerd", "feed_index": 1,
                         "url": RACKNERD.feeds[0], "status": "failed", "http_status": None,
                         "error_stage": "fetch", "error_type": "RuntimeError"}],
        })

    def test_hunt_records_http_rejection_without_hiding_healthy_sources(self):
        secret = "do-not-persist-this-token"
        rejected = provider("chemicloud", "ChemiCloud", f"https://chemicloud.com/blog/feed/?token={secret}#private")
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        responses = [HttpResponse(415, f"<html>Unsupported media type {secret}</html>", {}),
                     HttpResponse(200, rss(date=date, link="https://blog.racknerd.com/sale/"), {})]
        stats = {}
        with patch("src.scraper.http_get", side_effect=responses), self.assertLogs("src.scraper", level="WARNING") as logs:
            deals = hunt_new_deals([rejected, RACKNERD], set(), stats=stats)
        self.assertEqual([deal.provider.id for deal in deals], ["racknerd"])
        self.assertEqual((stats["feeds_total"], stats["feeds_ok"], stats["feeds_failed"]), (2, 1, 1))
        self.assertEqual(stats["results"][0], {
            "provider": "chemicloud", "feed_index": 1, "url": "https://chemicloud.com/blog/feed/",
            "status": "failed", "http_status": 415, "error_stage": "http", "error_type": "RuntimeError",
        })
        self.assertEqual(stats["results"][1]["status"], "ok")
        self.assertNotIn(secret, json.dumps(stats) + " ".join(logs.output))
        self.assertNotIn("<html>", " ".join(logs.output))

    def test_hunt_distinguishes_bad_feed_content_from_transport_failure(self):
        stats = {}
        with patch("src.scraper.http_get", return_value=HttpResponse(200, "<rss>not closed", {})):
            self.assertEqual(hunt_new_deals([RACKNERD], set(), stats=stats), [])
        result = stats["results"][0]
        self.assertEqual(result["http_status"], 200)
        self.assertEqual((result["status"], result["error_stage"], result["error_type"]),
                         ("failed", "parse", "ParseError"))
        self.assertEqual(stats["feeds_failed"], 1)

    def test_hunt_diagnostics_do_not_echo_credentials_or_exception_messages(self):
        source = provider("invalid", "Invalid source", "https://user:private-password@feed.example/feed?token=private-token")
        stats = {}
        with patch("src.scraper.http_get", side_effect=ValueError(source.feeds[0])), self.assertLogs("src.scraper", level="WARNING") as logs:
            self.assertEqual(hunt_new_deals([source], set(), stats=stats), [])
        self.assertEqual(stats["results"][0]["url"], "[invalid feed URL]")
        self.assertEqual(stats["results"][0]["error_stage"], "fetch")
        diagnostic = json.dumps(stats) + " ".join(logs.output)
        for secret in ("private-password", "private-token", "user:"):
            self.assertNotIn(secret, diagnostic)

    def test_wordpress_reuses_source_validation_and_decodes_rendered_fields(self):
        deal = self.parse(wordpress(), source=TINO)[0]
        self.assertEqual(deal.provider.id, "tinohost")
        self.assertEqual(deal.raw_title, "Ưu đãi Hosting & VPS")
        self.assertEqual(deal.published_at, "2026-11-25")
        self.assertEqual(deal.source_url, "https://tino.vn/blog/black-friday/")
        self.assertEqual(deal.detected_coupon, "TINO60BF26")
        self.assertEqual(deal.expires_at, "")
        self.assertNotIn("<p>", deal.summary)
        expected = hashlib.sha256(f"tinohost:{deal.source_url}".encode()).hexdigest()[:16]
        self.assertEqual(deal.source_id, expected)

    def test_wordpress_does_not_refresh_publication_from_modified_date(self):
        for date in ("2026-08-15T10:00:00", "", None, "invalid", "2026-12-07T00:00:00"):
            with self.subTest(date=date):
                self.assertEqual(self.parse(wordpress(date_gmt=date), source=TINO), [])

    def test_wordpress_complete_body_exposes_changed_terms_after_excerpt(self):
        body = "<p>Giảm giá 50% Hosting.</p>" + "<p>Thông tin tham khảo.</p>" * 80
        a = self.parse(wordpress(content={"rendered": body + "<p>Giá gia hạn 100000đ.</p>"}), source=TINO)[0]
        b = self.parse(wordpress(content={"rendered": body + "<p>Giá gia hạn 200000đ.</p>"}), source=TINO)[0]
        self.assertEqual(a.summary[:900], b.summary[:900])
        self.assertNotEqual(a.summary, b.summary)

    def test_wordpress_expired_tino_campaign_is_not_republished_after_update(self):
        body = ("<p>Giảm giá Hosting, từ ngày 27/11 đến hết ngày 05/12/2026.</p>"
                "<p>Thời gian: Từ ngày 27/11 đến 23:59 ngày 05/12/2026.</p>")
        payload = wordpress(content={"rendered": body})
        self.assertEqual(self.parse(payload, source=TINO), [])
        before = datetime(2026, 12, 5, 16, 58, 59, tzinfo=timezone.utc)
        deal = parse_feed_xml(payload, TINO, TINO.feeds[0], now=before)[0]
        self.assertEqual(deal.expires_at, "2026-12-05T16:59:00+00:00")
        deadline = datetime(2026, 12, 5, 16, 59, tzinfo=timezone.utc)
        self.assertEqual(parse_feed_xml(payload, TINO, TINO.feeds[0], now=deadline), [])

    def test_wordpress_tino_ambiguous_or_invalid_deadline_is_held_back(self):
        for deadline in ("đến ngày 31/12/2026; đến ngày 01/01/2027", "đến ngày 32/12/2026",
                         "đến 23:00 ngày 31/12/2026; kết thúc lúc 22:00 ngày 31/12/2026"):
            with self.subTest(deadline=deadline):
                self.assertEqual(self.parse(wordpress(content={"rendered": "Giảm giá Hosting " + deadline}), source=TINO), [])
        # Do not invent the year or treat a bonus-delivery date as an expiry.
        for text in ("Giảm giá Hosting đến ngày 31/12", "Giảm giá Hosting; quà tặng sau ngày 12/12/2026"):
            self.assertEqual(self.parse(wordpress(content={"rendered": text}), source=TINO)[0].expires_at, "")

    def test_wordpress_requires_array_and_rejects_unsafe_or_other_site_links(self):
        for invalid in ('{"code":"rest_forbidden"}', '[null]', '[1]', '[{"title":'):
            with self.subTest(payload=invalid), self.assertRaises(ValueError):
                self.parse(invalid, source=TINO)
        self.assertEqual(self.parse("[]", source=TINO), [])
        for url in ("https://other.example/sale", "javascript:alert(1)", "https://user:secret@tino.vn/sale"):
            with self.subTest(url=url):
                self.assertEqual(self.parse(wordpress(link=url), source=TINO), [])

    def test_hunt_accepts_wordpress_endpoint_through_existing_pipeline(self):
        payload = wordpress(date_gmt=datetime.now(timezone.utc).isoformat())
        stats = {}
        with patch("src.scraper.http_get", return_value=HttpResponse(200, payload, {"Content-Type": "application/json"})):
            self.assertEqual(len(hunt_new_deals([TINO], set(), stats=stats)), 1)
        self.assertEqual(stats, {
            "feeds_total": 1, "feeds_ok": 1, "feeds_failed": 0,
            "results": [{"provider": "tinohost", "feed_index": 1,
                         "url": "https://tino.vn/blog/wp-json/wp/v2/posts", "status": "ok",
                         "http_status": 200, "candidates": 1}],
        })

    def test_azdigi_html_adapter_parses_active_astro_cards_and_filters_expired(self):
        import html as html_lib

        azdigi = provider("azdigi", "AZDIGI", "https://azdigi.com/blog/category/khuyen-mai")
        active_props = json.dumps({
            "post": [0, {
                "slug": [0, "khuyen-mai-chao-2027"],
                "title": [0, "Chốt ngay ưu đãi – Đón lãi cả năm"],
                "excerpt": [0, "AZDIGI giảm đến 45% Hosting, 35% Business Hosting và 35% VPS từ 22/12/2026 đến hết 09/01/2027.\n"],
                "date": [0, "2026-12-22T01:23:36"],
            }],
            "postUrl": [0, "/blog/tin-tuc-azdigi/khuyen-mai/khuyen-mai-chao-2027"],
            "promoteEndDate": [0, "2027-01-09T00:00:00+00:00"],
        }, ensure_ascii=False)
        expired_props = json.dumps({
            "post": [0, {
                "slug": [0, "uu-dai-cu"],
                "title": [0, "Khuyến mãi cũ giảm 40%"],
                "excerpt": [0, "Chương trình giảm 40% đã kết thúc."],
                "date": [0, "2026-12-10T01:00:00"],
            }],
            "postUrl": [0, "/blog/tin-tuc-azdigi/khuyen-mai/uu-dai-cu"],
            "promoteEndDate": [0, "2026-12-20T00:00:00+00:00"],
        }, ensure_ascii=False)
        undated_expired_props = json.dumps({
            "post": [0, {
                "slug": [0, "khong-han"],
                "title": [0, "Ưu đãi Hosting giảm 50%"],
                "excerpt": [0, "Ưu đãi không ghi hạn."],
                "date": [0, "2026-12-18T01:00:00"],
            }],
            "postUrl": [0, "/blog/tin-tuc-azdigi/khuyen-mai/khong-han"],
            "promoteEndDate": [0, None],
        }, ensure_ascii=False)
        cross_host_props = json.dumps({
            "post": [0, {
                "slug": [0, "evil"],
                "title": [0, "Ưu đãi giả mạo giảm 90%"],
                "excerpt": [0, "Link ngoài tên miền."],
                "date": [0, "2026-12-22T01:00:00"],
            }],
            "postUrl": [0, "https://other.example/blog/promo"],
            "promoteEndDate": [0, "2027-01-09T00:00:00+00:00"],
        }, ensure_ascii=False)
        page = (
            "<!DOCTYPE html><html><body>"
            f'<astro-island component-url="/_astro/Header.js" props="{{&quot;menu&quot;:[0,1]}}"><nav>Menu</nav></astro-island>'
            f'<astro-island component-url="/_astro/PromotionPostCard.B11DWJht.js" props="{html_lib.escape(active_props, quote=True)}"><article>Kết thúc sau</article></astro-island>'
            f'<astro-island component-url="/_astro/PromotionPostCard.B11DWJht.js" props="{html_lib.escape(expired_props, quote=True)}"><article>Đã hết hạn</article></astro-island>'
            f'<astro-island component-url="/_astro/PromotionPostCard.B11DWJht.js" props="{html_lib.escape(undated_expired_props, quote=True)}"><article>Đã hết hạn</article></astro-island>'
            f'<astro-island component-url="/_astro/PromotionPostCard.B11DWJht.js" props="{html_lib.escape(cross_host_props, quote=True)}"><article>Active</article></astro-island>'
            "</body></html>"
        )
        now = datetime(2026, 12, 26, 15, tzinfo=timezone.utc)
        deals = parse_feed_xml(page, azdigi, azdigi.feeds[0], now=now)
        self.assertEqual(len(deals), 1)
        deal = deals[0]
        self.assertEqual(deal.provider.id, "azdigi")
        self.assertEqual(deal.raw_title, "Chốt ngay ưu đãi – Đón lãi cả năm")
        self.assertEqual(deal.source_url, "https://azdigi.com/blog/tin-tuc-azdigi/khuyen-mai/khuyen-mai-chao-2027")
        self.assertEqual(deal.published_at, "2026-12-22")
        self.assertEqual(deal.expires_at, "2027-01-09T00:00:00+00:00")
        self.assertEqual(deal.detected_discount, "UP TO 45% OFF")
        expected_id = hashlib.sha256(f"azdigi:{deal.source_url}".encode()).hexdigest()[:16]
        self.assertEqual(deal.source_id, expected_id)
        # Once past promoteEndDate, the active card is no longer returned.
        after_end = datetime(2027, 1, 9, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(parse_feed_xml(page, azdigi, azdigi.feeds[0], now=after_end), [])

    def test_azdigi_html_adapter_rejects_empty_or_non_azdigi_html_and_entities(self):
        azdigi = provider("azdigi", "AZDIGI", "https://azdigi.com/blog/category/khuyen-mai")
        with self.assertRaises(ValueError):
            parse_feed_xml("<!DOCTYPE html><html><body>No cards here</body></html>", azdigi, azdigi.feeds[0], now=NOW)
        with self.assertRaises(ValueError):
            parse_feed_xml('<!DOCTYPE html [<!ENTITY x "y">]><html></html>', azdigi, azdigi.feeds[0], now=NOW)
        # Non-AZDIGI providers still reject HTML DOCTYPE payloads.
        with self.assertRaises(ValueError):
            parse_feed_xml("<!DOCTYPE html><html><body>Not XML</body></html>", RACKNERD, RACKNERD.feeds[0], now=NOW)

    def test_hunt_accepts_azdigi_html_listing_through_existing_pipeline(self):
        import html as html_lib

        azdigi = provider("azdigi", "AZDIGI", "https://azdigi.com/blog/category/khuyen-mai")
        today_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT01:00:00")
        future_iso = (datetime.now(timezone.utc).replace(year=datetime.now(timezone.utc).year + 1)).strftime("%Y-%m-%dT00:00:00+00:00")
        props = json.dumps({
            "post": [0, {
                "slug": [0, "promo-live"],
                "title": [0, "Ưu đãi Hosting giảm đến 45%"],
                "excerpt": [0, "AZDIGI giảm đến 45% Hosting."],
                "date": [0, today_iso],
            }],
            "postUrl": [0, "/blog/tin-tuc-azdigi/khuyen-mai/promo-live"],
            "promoteEndDate": [0, future_iso],
        }, ensure_ascii=False)
        body = f'<!DOCTYPE html><html><body><astro-island component-url="/_astro/PromotionPostCard.js" props="{html_lib.escape(props, quote=True)}"></astro-island></body></html>'
        stats = {}
        with patch("src.scraper.http_get", return_value=HttpResponse(200, body, {"Content-Type": "text/html"})):
            deals = hunt_new_deals([azdigi], set(), stats=stats)
        self.assertEqual(len(deals), 1)
        self.assertEqual(stats["feeds_ok"], 1)
        self.assertEqual(stats["results"][0]["status"], "ok")
        self.assertEqual(stats["results"][0]["candidates"], 1)


if __name__ == "__main__":
    unittest.main()
