"""Offline CLI integration for verified product pages and discovery drafts."""
import io
import json
import tempfile
import unittest
from contextlib import ExitStack, redirect_stdout
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import main as app
from src.config import Settings
from src.models import DealCandidate, Provider, PublishedArticle
from src.official_offers import HOSTING_URL, VPS_URL
from src.seo_writer import SeoArticleWriter
from src.storage import ArticleStore


NOW = datetime(2026, 12, 7, 10, tzinfo=timezone.utc)


class FixedClock(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW.astimezone(tz) if tz else NOW.replace(tzinfo=None)


class OfficialFlowTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.settings = Settings(
            providers_file=self.root / "config/providers.json",
            articles_file=self.root / "data/articles.json",
            output_dir=self.root / "docs", languages=["en"],
        )
        self.tino = Provider(
            "tinohost", "Tino", "Hosting", "#008000", ["https://tino.vn/feed"],
            "https://tino.vn/?affid=16082", offer_pages=[HOSTING_URL, VPS_URL],
            affiliate_landing_urls={
                HOSTING_URL: HOSTING_URL + "?affid=16082",
                VPS_URL: VPS_URL + "?affid=16082",
            },
        )
        self.racknerd = Provider(
            "racknerd", "RackNerd", "VPS", "#2563eb", ["https://blog.racknerd.com/feed/"],
            "https://my.racknerd.com/aff.php?aff=22828", affiliate_enabled=False,
        )
        self.providers = [self.tino, self.racknerd]
        self.settings.providers_file.parent.mkdir(parents=True)
        self.settings.articles_file.parent.mkdir(parents=True)
        self.settings.output_dir.mkdir()
        (self.settings.output_dir / "index.html").write_text("existing website", encoding="utf-8")
        self.status_file = self.settings.articles_file.parent / "run_status.json"
        self.status_file.write_text("existing run status", encoding="utf-8")
        self.seed([])

    def article(self, kind="hosting", **changes):
        values = dict(
            source_id="official-" + kind, slug="tino-" + kind + "-plan",
            provider_id=self.tino.id, provider_name=self.tino.name, region="Vietnam",
            badge_color=self.tino.badge_color, category="Hosting" if kind == "hosting" else "VPS",
            coupon_code="", affiliate_url=self.tino.affiliate_url,
            source_url=HOSTING_URL if kind == "hosting" else VPS_URL,
            published_at="2026-11-30", title="Checked " + kind + " plan",
            body_html="<p>Full upfront charge and billing term checked at the source.</p>",
            source_title=kind + " plan", source_fingerprint=kind + "-checked-facts",
            reviewed_at=NOW.isoformat(), last_seen_at=NOW.isoformat(),
            updated_at=NOW.isoformat(), verification_method="official_product_page",
            status="published",
        )
        values.update(changes)
        return PublishedArticle(**values)

    def candidate(self, suffix="new", **changes):
        values = dict(
            source_id="feed-" + suffix, provider=self.tino,
            raw_title="Tino hosting announcement " + suffix,
            source_url="https://tino.vn/announcement-" + suffix,
            summary="The provider has announced a hosting promotion.",
            published_at=NOW.date().isoformat(),
        )
        values.update(changes)
        return DealCandidate(**values)

    def seed(self, articles):
        self.settings.articles_file.write_text(
            json.dumps({"articles": [a.to_dict() for a in articles]}), encoding="utf-8",
        )

    def records(self):
        return {a.source_id: a for a in ArticleStore(self.settings.articles_file).articles}

    def remove_official_pages(self):
        self.tino.offer_pages = []
        self.tino.affiliate_landing_urls = {}

    def run_bot(self, args=(), *, official=(), candidates=(), unavailable=(), feeds_fail=False):
        self.settings.providers_file.write_text(
            json.dumps([asdict(p) for p in self.providers]), encoding="utf-8",
        )
        events = []

        def collect(_providers, *, now, stats):
            events.append("official")
            self.assertEqual(now, NOW)
            stats.update(
                pages_total=len(official) + len(unavailable), pages_ok=len(official),
                pages_failed=len(unavailable), offers=len(official),
                unavailable_source_urls=list(unavailable), errors=[],
            )
            return deepcopy(list(official))

        def hunt(providers, **kwargs):
            events.append("feeds")
            total = sum(len(provider.feeds) for provider in providers)
            kwargs["stats"].update(
                feeds_total=total, feeds_ok=0 if feeds_fail else total,
                feeds_failed=total if feeds_fail else 0,
            )
            return list(candidates)

        writer = MagicMock(wraps=SeoArticleWriter(self.settings))
        builder = MagicMock()

        def build(_articles, _providers):
            index = self.settings.output_dir / "index.html"
            index.write_text("offline build", encoding="utf-8")
            return index

        builder.build.side_effect = build
        with ExitStack() as stack:
            stack.enter_context(patch("main.Settings.load", return_value=self.settings))
            stack.enter_context(patch("main.datetime", FixedClock))
            stack.enter_context(patch("main._configure_utf8"))
            stack.enter_context(patch("main._setup_logging"))
            official_collector = stack.enter_context(patch("main.collect_official_offers", side_effect=collect))
            feed_collector = stack.enter_context(patch("main.hunt_new_deals", side_effect=hunt))
            stack.enter_context(patch("main.SeoArticleWriter", return_value=writer))
            stack.enter_context(patch("main.SiteBuilder", return_value=builder))
            # Fail immediately if a future code path bypasses the offline stubs.
            stack.enter_context(patch("src.official_offers.http_get", side_effect=AssertionError("Unexpected live fetch")))
            stack.enter_context(patch("src.scraper.http_get", side_effect=AssertionError("Unexpected live feed")))
            ai = stack.enter_context(patch("src.seo_writer.http_post", side_effect=AssertionError("Unexpected AI request")))
            social = stack.enter_context(patch("src.social_sharer.SocialSharer"))
            stack.enter_context(redirect_stdout(io.StringIO()))
            result = app.main(list(args))
        ai.assert_not_called()
        social.assert_not_called()
        report = json.loads(self.status_file.read_text(encoding="utf-8")) if result == 0 and "--build-only" not in args else None
        return SimpleNamespace(
            result=result, report=report, writer=writer, builder=builder,
            official_collector=official_collector, feed_collector=feed_collector, events=events,
        )

    def test_official_offers_take_global_new_article_budget_before_feed_drafts(self):
        result = self.run_bot(
            ["--count", "1"], official=[self.article(), self.article("vps")],
            candidates=[self.candidate()],
        )
        self.assertEqual(result.result, 0)
        self.assertEqual(result.events, ["official", "feeds"])
        self.assertEqual(set(self.records()), {"official-hosting"})
        self.assertEqual(self.records()["official-hosting"].status, "published")
        self.assertEqual(result.report["created"], 1)
        result.writer.write.assert_not_called()
        self.assertIn("official-hosting", result.feed_collector.call_args.kwargs["seen_ids"])

    def test_remaining_global_budget_creates_feed_drafts_without_approving_them(self):
        result = self.run_bot(
            ["--count", "2"], official=[self.article()],
            candidates=[self.candidate("one"), self.candidate("two")],
        )
        self.assertEqual(result.result, 0)
        records = self.records()
        self.assertEqual(set(records), {"official-hosting", "feed-one"})
        self.assertEqual(result.report["created"], 2)
        self.assertEqual(result.report["published"], 1)
        self.assertEqual(result.report["needs_review"], 1)
        self.assertEqual(records["feed-one"].review_reason, "unverified_source")
        self.assertEqual(records["feed-one"].reviewed_at, "")
        result.writer.write.assert_called_once()

    def test_count_zero_still_refreshes_unchanged_official_verification(self):
        prior = (NOW - timedelta(hours=6)).isoformat()
        old = self.article(reviewed_at=prior, updated_at=prior, last_seen_at=prior)
        self.seed([old])
        result = self.run_bot(
            ["--count", "0"], official=[self.article(), self.article("vps")],
            candidates=[self.candidate()],
        )
        self.assertEqual(result.result, 0)
        self.assertEqual(set(self.records()), {old.source_id})
        current = self.records()[old.source_id]
        self.assertEqual(current.reviewed_at, NOW.isoformat())
        self.assertEqual(current.updated_at, NOW.isoformat())
        self.assertEqual(current.last_seen_at, NOW.isoformat())
        self.assertEqual(current.published_at, old.published_at)
        self.assertEqual(current.slug, old.slug)
        self.assertEqual(current.source_fingerprint, old.source_fingerprint)
        self.assertEqual(result.report["unchanged"], 1)
        self.assertEqual(result.report["created"], 0)
        result.writer.write.assert_not_called()

    def test_feed_matching_official_page_cannot_replace_verified_body_or_bypass_a_hold(self):
        for source_fails in (False, True):
            with self.subTest(source_fails=source_fails):
                old = self.article(reviewed_at=(NOW - timedelta(hours=1)).isoformat())
                self.seed([old])
                result = self.run_bot(
                    official=[] if source_fails else [self.article()],
                    unavailable=[HOSTING_URL, VPS_URL] if source_fails else [],
                    candidates=[self.candidate(source_url=HOSTING_URL, summary="Changed feed announcement")],
                )
                self.assertEqual(result.result, 0)
                current = self.records()[old.source_id]
                self.assertEqual(current.body_html, old.body_html)
                self.assertEqual(current.verification_method, "official_product_page")
                self.assertEqual(current.status, "needs_review" if source_fails else "published")
                result.writer.write.assert_not_called()

    def test_failed_official_check_saves_and_rebuilds_held_state_when_all_feeds_fail(self):
        self.seed([self.article(reviewed_at=(NOW - timedelta(hours=1)).isoformat())])
        result = self.run_bot(unavailable=[HOSTING_URL, VPS_URL], feeds_fail=True)
        self.assertEqual(result.result, 0)
        current = self.records()["official-hosting"]
        self.assertEqual((current.status, current.review_reason), ("needs_review", "source_unavailable"))
        self.assertTrue(result.report["feeds_degraded"])
        self.assertEqual(result.report["withdrawn_after_check"], 1)
        self.assertEqual(result.report["published"], 0)
        result.builder.build.assert_called_once()
        built = result.builder.build.call_args.args[0]
        self.assertEqual([(a.source_id, a.status) for a in built], [("official-hosting", "needs_review")])
        self.assertEqual((self.settings.output_dir / "index.html").read_text(encoding="utf-8"), "offline build")

    def test_generic_only_all_feed_failure_preserves_existing_files(self):
        self.remove_official_pages()
        self.seed([self.article(verification_method="")])
        protected = [self.settings.articles_file, self.status_file, self.settings.output_dir / "index.html"]
        before = {path: path.read_bytes() for path in protected}
        result = self.run_bot(feeds_fail=True)
        self.assertEqual(result.result, 1)
        result.official_collector.assert_called_once()
        result.builder.build.assert_not_called()
        result.writer.write.assert_not_called()
        self.assertEqual({path: path.read_bytes() for path in protected}, before)

    def test_unconfigured_official_offer_is_held_after_48_hours_without_a_recheck(self):
        self.remove_official_pages()
        for age, expected in (
            (timedelta(hours=47, minutes=59), "published"),
            (timedelta(hours=48), "published"),
            (timedelta(hours=48, seconds=1), "needs_review"),
        ):
            with self.subTest(age=age):
                checked = (NOW - age).isoformat()
                self.seed([self.article(reviewed_at=checked)])
                result = self.run_bot(["--count", "0"])
                self.assertEqual(result.result, 0)
                current = self.records()["official-hosting"]
                self.assertEqual(current.status, expected)
                self.assertEqual(current.reviewed_at, checked)
                self.assertEqual(current.review_reason, "verification_stale" if expected == "needs_review" else "")
                self.assertEqual(result.builder.build.call_args.args[0][0].status, expected)

    def test_stale_official_hold_is_saved_when_source_was_removed_and_all_feeds_fail(self):
        self.remove_official_pages()
        self.seed([self.article(reviewed_at=(NOW - timedelta(hours=49)).isoformat())])
        result = self.run_bot(["--count", "0"], feeds_fail=True)
        self.assertEqual(result.result, 0)
        current = self.records()["official-hosting"]
        self.assertEqual((current.status, current.review_reason), ("needs_review", "verification_stale"))
        self.assertTrue(result.report["feeds_degraded"])
        self.assertEqual(result.report["published"], 0)
        result.builder.build.assert_called_once()
        self.assertEqual(result.builder.build.call_args.args[0][0].status, "needs_review")

    def test_recheck_recovers_automatic_holds_and_preserves_manual_holds(self):
        for automatic_reason in ("source_unavailable", "verification_stale"):
            with self.subTest(automatic_reason=automatic_reason):
                prior = (NOW - timedelta(hours=49)).isoformat()
                automatic = self.article(status="needs_review", review_reason=automatic_reason, reviewed_at=prior)
                manual = self.article("vps", status="needs_review", review_reason="manual_review", reviewed_at=prior)
                self.seed([automatic, manual])
                result = self.run_bot(["--count", "0"], official=[self.article(), self.article("vps")])
                self.assertEqual(result.result, 0)
                records = self.records()
                recovered = records[automatic.source_id]
                held = records[manual.source_id]
                self.assertEqual((recovered.status, recovered.review_reason), ("published", ""))
                self.assertEqual(recovered.reviewed_at, NOW.isoformat())
                self.assertEqual((held.status, held.review_reason), ("needs_review", "manual_review"))
                self.assertEqual(held.reviewed_at, prior)
                self.assertEqual(result.report["published"], 1)
                self.assertEqual(result.report["needs_review"], 1)

    def test_provider_sync_uses_exact_approved_landing_links_and_clears_disabled_racknerd(self):
        generic = self.article(
            source_id="generic-tino", slug="generic-tino", source_url="https://tino.vn/announcement",
            verification_method="", affiliate_url="https://tino.vn/?affid=old",
        )
        racknerd = self.article(
            source_id="racknerd-legacy", slug="racknerd-legacy", source_url="https://www.racknerd.com/",
            provider_id=self.racknerd.id, provider_name=self.racknerd.name,
            verification_method="", affiliate_url=self.racknerd.affiliate_url,
        )
        self.seed([self.article(), self.article("vps"), generic, racknerd])
        result = self.run_bot(["--count", "0"], official=[self.article(), self.article("vps")])
        self.assertEqual(result.result, 0)
        records = self.records()
        self.assertEqual(records["official-hosting"].affiliate_url, HOSTING_URL + "?affid=16082")
        self.assertEqual(records["official-vps"].affiliate_url, VPS_URL + "?affid=16082")
        self.assertEqual(records["generic-tino"].affiliate_url, "https://tino.vn/?affid=16082")
        self.assertEqual(records["racknerd-legacy"].affiliate_url, "")
        built_articles, built_providers = result.builder.build.call_args.args
        self.assertEqual(next(a.affiliate_url for a in built_articles if a.provider_id == "racknerd"), "")
        self.assertFalse(built_providers["racknerd"].affiliate_enabled)
        self.assertEqual(built_providers["racknerd"].affiliate_url, "https://my.racknerd.com/aff.php?aff=22828")


if __name__ == "__main__":
    unittest.main()
