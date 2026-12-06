import hashlib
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


def rss(title="RackNerd VPS sale: $12/year", link="https://lowendbox.com/blog/new-sale/", date="2026-12-05", summary=""):
    return f"""<rss><channel><item><title>{title}</title><link>{link}</link>
    <description><![CDATA[{summary}]]></description><pubDate>{date}</pubDate>
    </item></channel></rss>"""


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
        self.assertEqual(extract_coupon("Coupon code 'BLACKFRIDAY'"), "BLACKFRIDAY")
        self.assertEqual(extract_coupon("Coupon code Details"), "")
        self.assertEqual(extract_coupon("Coupon code 'Summer'"), "Summer")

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
        self.assertEqual(stats, {"feeds_total": 1, "feeds_ok": 1, "feeds_failed": 0})
        with patch("src.scraper.http_get", side_effect=RuntimeError("offline fixture")):
            self.assertEqual(hunt_new_deals([RACKNERD], set(), stats=stats), [])
        self.assertEqual(stats, {"feeds_total": 1, "feeds_ok": 0, "feeds_failed": 1})


if __name__ == "__main__":
    unittest.main()
