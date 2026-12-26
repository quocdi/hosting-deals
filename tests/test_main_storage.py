"""Offline orchestration tests: no live feeds, AI requests, or social messages."""
import io
import json
import tempfile
import unittest
from contextlib import ExitStack, redirect_stdout
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import main as app
from src.config import Settings
from src.models import DealCandidate, PublishedArticle
from src.models import Provider
from src.storage import ArticleStore, StoreError


class MainStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.now = datetime.now(timezone.utc)
        self.today = self.now.strftime("%Y-%m-%d")
        self.settings = Settings(
            providers_file=self.root / "config/providers.json",
            articles_file=self.root / "data/articles.json",
            output_dir=self.root / "docs",
            languages=["en"],
            fb_page_id="configured-page", fb_page_access_token="configured-token",
            telegram_bot_token="configured-token", telegram_chat_id="configured-chat",
        )
        self.provider = Provider(
            "example", "ExampleHost", "VPS", "#2563eb", ["https://example.com/feed"],
            "https://example.com/affiliate/owner", signup_url="https://example.com/affiliates",
        )
        self.settings.providers_file.parent.mkdir(parents=True)
        self.settings.providers_file.write_text(json.dumps([asdict(self.provider)]), encoding="utf-8")
        self.settings.articles_file.parent.mkdir(parents=True)
        self.settings.output_dir.mkdir()
        (self.settings.output_dir / "index.html").write_text("existing website", encoding="utf-8")
        (self.settings.articles_file.parent / "run_status.json").write_text("existing status", encoding="utf-8")
        self.seed([])

    def candidate(self, source_id="new-source", source_url="https://example.com/new-offer", **changes):
        values = dict(
            source_id=source_id, provider=self.provider, raw_title="ExampleHost VPS sale: 50% off",
            source_url=source_url, summary="Coupon code Summer50 for selected VPS plans.",
            published_at=self.today, detected_discount="50% OFF", detected_coupon="Summer50",
        )
        values.update(changes)
        return DealCandidate(**values)

    def article(self, source_id="existing-source", slug="existing-offer", source_url="https://example.com/offer", **changes):
        values = dict(
            source_id=source_id, slug=slug, provider_id="example", provider_name="ExampleHost",
            region="Global", badge_color="#2563eb", category="VPS", coupon_code="OldCode",
            affiliate_url="https://example.com/old-affiliate", source_url=source_url,
            published_at="2026-01-02", title="Existing offer", body_html="<p>Existing details.</p>",
            source_published_at=self.today, source_fingerprint="existing-signature", status="published",
        )
        values.update(changes)
        return PublishedArticle(**values)

    def seed(self, articles):
        self.settings.articles_file.write_text(json.dumps({"articles": [a.to_dict() for a in articles]}), encoding="utf-8")

    def snapshot(self):
        return {str(path.relative_to(self.root)): path.read_bytes() for path in self.root.rglob("*") if path.is_file()}

    def run_bot(self, args=(), candidates=(), fail_all=False):
        def collect(*_args, **kwargs):
            kwargs["stats"].update(feeds_total=1, feeds_ok=0 if fail_all else 1, feeds_failed=1 if fail_all else 0)
            return list(candidates)

        writer = MagicMock()

        def write(deal, existing_slugs):
            return self.article(
                source_id=deal.source_id, slug=f"generated-{deal.source_id}", source_url=deal.source_url,
                title=deal.raw_title, coupon_code=deal.detected_coupon,
                source_fingerprint="", published_at=self.today,
            )

        writer.write.side_effect = write
        builder = MagicMock()

        def build(_articles, _providers):
            self.settings.output_dir.mkdir(parents=True, exist_ok=True)
            index = self.settings.output_dir / "index.html"
            index.write_text("rebuilt website", encoding="utf-8")
            return index

        builder.build.side_effect = build
        with ExitStack() as stack:
            stack.enter_context(patch("main.Settings.load", return_value=self.settings))
            stack.enter_context(patch("main._configure_utf8"))
            stack.enter_context(patch("main._setup_logging"))
            collector = stack.enter_context(patch("main.hunt_new_deals", side_effect=collect))
            stack.enter_context(patch("main.SeoArticleWriter", return_value=writer))
            builder_class = stack.enter_context(patch("main.SiteBuilder", return_value=builder))
            sharer = stack.enter_context(patch("src.social_sharer.SocialSharer"))
            stack.enter_context(redirect_stdout(io.StringIO()))
            result = app.main(list(args))
        return result, writer, builder_class, collector, sharer

    def test_dry_run_changes_no_files_even_when_share_and_affiliate_sync_requested(self):
        self.seed([self.article()])
        before = self.snapshot()
        result, writer, builder, _collector, sharer = self.run_bot(["--dry-run", "--share"], [self.candidate()])
        self.assertEqual(result, 0)
        writer.write.assert_called_once()
        builder.assert_not_called()
        sharer.assert_not_called()
        self.assertEqual(self.snapshot(), before)

    def test_dry_run_build_and_check_are_read_only_and_do_not_fetch(self):
        self.seed([self.article()])
        before = self.snapshot()
        for args in (["--dry-run", "--build-only"], ["--check"], ["--review-list"], ["--review-list", "--status", "needs_review"]):
            with self.subTest(args=args):
                result, writer, builder, collector, sharer = self.run_bot(args)
                self.assertEqual(result, 0)
                writer.write.assert_not_called()
                builder.assert_not_called()
                collector.assert_not_called()
                sharer.assert_not_called()
                self.assertEqual(self.snapshot(), before)

    def test_all_feed_failures_preserve_database_output_and_last_success_report(self):
        self.seed([self.article()])
        protected = [self.settings.articles_file, self.settings.output_dir / "index.html", self.settings.articles_file.parent / "run_status.json"]
        before = {path: path.read_bytes() for path in protected}
        result, writer, builder, _collector, sharer = self.run_bot(fail_all=True)
        self.assertEqual(result, 1)
        writer.write.assert_not_called()
        builder.assert_not_called()
        sharer.assert_not_called()
        self.assertEqual({path: path.read_bytes() for path in protected}, before)

    def test_default_never_shares_even_with_all_social_credentials(self):
        result, _writer, _builder, _collector, sharer = self.run_bot(candidates=[self.candidate()])
        self.assertEqual(result, 0)
        sharer.assert_not_called()
        self.assertEqual(len(ArticleStore(self.settings.articles_file).articles), 1)

    def test_source_refresh_keeps_slug_date_alias_and_does_not_duplicate_canonical_url(self):
        old = self.article()
        self.seed([old])
        incoming = self.candidate(source_id="alternate-source", source_url="https://www.example.com/offer/?utm_source=feed#campaign")
        result, writer, _builder, _collector, _sharer = self.run_bot(candidates=[incoming])
        self.assertEqual(result, 0)
        writer.write.assert_called_once()
        records = ArticleStore(self.settings.articles_file).articles
        self.assertEqual(len(records), 1)
        current = records[0]
        self.assertEqual(current.slug, old.slug)
        self.assertEqual(current.published_at, old.published_at)
        self.assertEqual(current.source_id, old.source_id)
        self.assertIn("alternate-source", current.alias_source_ids)
        self.assertEqual(current.coupon_code, "Summer50")
        self.assertEqual(current.source_fingerprint, app._fingerprint(incoming))
        result, writer, _builder, _collector, _sharer = self.run_bot(candidates=[incoming])
        self.assertEqual(result, 0)
        writer.write.assert_not_called()
        self.assertEqual(len(ArticleStore(self.settings.articles_file).articles), 1)

    def test_count_limits_new_articles_but_later_existing_updates_still_run(self):
        old = self.article()
        self.seed([old])
        candidates = [
            self.candidate("new-one", "https://example.com/one"),
            self.candidate("new-two", "https://example.com/two"),
            self.candidate(old.source_id, old.source_url, summary="Coupon code New50 and updated terms."),
            self.candidate("new-three", "https://example.com/three"),
        ]
        result, writer, _builder, _collector, _sharer = self.run_bot(["--count", "1"], candidates)
        self.assertEqual(result, 0)
        self.assertEqual(writer.write.call_count, 2)
        store = ArticleStore(self.settings.articles_file)
        self.assertEqual(len(store.articles), 2)
        self.assertIsNotNone(store.find("new-one"))
        self.assertIsNone(store.find("new-two"))
        self.assertEqual(store.find(old.source_id).source_fingerprint, app._fingerprint(candidates[2]))

    def test_zero_count_still_refreshes_existing_article(self):
        old = self.article()
        self.seed([old])
        result, writer, _builder, _collector, _sharer = self.run_bot(
            ["--count", "0"], [self.candidate(), self.candidate(old.source_id, old.source_url)]
        )
        self.assertEqual(result, 0)
        writer.write.assert_called_once()
        self.assertEqual(len(ArticleStore(self.settings.articles_file).articles), 1)

    def test_corrupt_or_wrong_shape_database_fails_closed(self):
        for payload in (b"{broken", b'{"articles": {}}', b'{"articles":[{}]}'):
            with self.subTest(payload=payload):
                self.settings.articles_file.write_bytes(payload)
                result, _writer, builder, collector, _sharer = self.run_bot()
                self.assertEqual(result, 1)
                self.assertEqual(self.settings.articles_file.read_bytes(), payload)
                self.assertEqual((self.settings.output_dir / "index.html").read_text(), "existing website")
                builder.assert_not_called()
                collector.assert_not_called()

    def test_database_slug_traversal_is_rejected_before_build(self):
        self.seed([self.article(slug="../../outside")])
        before = self.settings.articles_file.read_bytes()
        with self.assertRaises(StoreError):
            ArticleStore(self.settings.articles_file)
        result, _writer, builder, collector, _sharer = self.run_bot(["--build-only"])
        self.assertEqual(result, 1)
        builder.assert_not_called()
        collector.assert_not_called()
        self.assertEqual(self.settings.articles_file.read_bytes(), before)

    def test_review_refuses_invalid_or_past_expiration_without_persisting(self):
        self.seed([self.article(status="needs_review", review_reason="manual_review")])
        before = self.settings.articles_file.read_bytes()
        for deadline in ("not-a-date", "2026-02-31", "2000-01-01"):
            with self.subTest(deadline=deadline):
                result, _writer, builder, collector, _sharer = self.run_bot(
                    ["--review", "existing-offer", "--status", "published", "--expires-at", deadline]
                )
                self.assertEqual(result, 1)
                builder.assert_not_called()
                collector.assert_not_called()
                self.assertEqual(self.settings.articles_file.read_bytes(), before)

    def test_review_date_deadline_uses_end_of_utc_day_and_can_be_dry_run(self):
        self.seed([self.article(status="needs_review", review_reason="manual_review")])
        future = (self.now + timedelta(days=2)).strftime("%Y-%m-%d")
        args = ["--review", "existing-offer", "--status", "published", "--expires-at", future]
        before = self.snapshot()
        self.assertEqual(self.run_bot(args + ["--dry-run"])[0], 0)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.run_bot(args)[0], 0)
        current = ArticleStore(self.settings.articles_file).articles[0]
        self.assertEqual(current.expires_at, future + "T23:59:59Z")
        self.assertEqual(current.status, "published")
        self.assertTrue(current.reviewed_at)

    def test_lifecycle_distinguishes_stale_source_from_confirmed_expiration(self):
        stale = self.article(source_id="stale", slug="stale", source_published_at=(self.now - timedelta(days=40)).strftime("%Y-%m-%d"))
        expired = self.article(source_id="expired", slug="expired", source_url="https://example.com/expired", expires_at=(self.now - timedelta(days=1)).isoformat())
        self.seed([stale, expired])
        store = ArticleStore(self.settings.articles_file)
        app._apply_lifecycle(store, 30, self.now)
        self.assertEqual((store.find("stale").status, store.find("stale").review_reason), ("needs_review", "stale_source"))
        self.assertEqual((store.find("expired").status, store.find("expired").review_reason), ("expired", "deadline"))

    def test_manual_review_hold_is_not_lost_when_source_refreshes(self):
        old = self.article(status="needs_review", review_reason="manual_review", reviewed_at=self.now.isoformat())
        self.seed([old])
        self.assertEqual(self.run_bot(candidates=[self.candidate(old.source_id, old.source_url)])[0], 0)
        current = ArticleStore(self.settings.articles_file).articles[0]
        self.assertEqual((current.status, current.review_reason), ("needs_review", "manual_review"))

    def test_source_deadline_is_saved_and_expires_without_another_source_refresh(self):
        deadline = (self.now + timedelta(days=1)).isoformat()
        self.assertEqual(self.run_bot(candidates=[self.candidate(expires_at=deadline)])[0], 0)
        store = ArticleStore(self.settings.articles_file)
        current = store.articles[0]
        self.assertEqual(current.expires_at, deadline)
        self.assertEqual(current.status, "published")
        app._apply_lifecycle(store, 30, self.now + timedelta(days=2))
        self.assertEqual((current.status, current.review_reason), ("expired", "deadline"))

    def test_source_refresh_can_add_a_previously_missing_deadline(self):
        old = self.article()
        self.seed([old])
        deadline = (self.now + timedelta(days=1)).isoformat()
        candidate = self.candidate(old.source_id, old.source_url, expires_at=deadline)
        self.assertEqual(self.run_bot(candidates=[candidate])[0], 0)
        current = ArticleStore(self.settings.articles_file).articles[0]
        self.assertEqual(current.expires_at, deadline)
        self.assertEqual(current.slug, old.slug)

    def test_source_refresh_does_not_extend_an_existing_manual_deadline(self):
        deadline = (self.now + timedelta(days=1)).isoformat()
        old = self.article(expires_at=deadline, reviewed_at=self.now.isoformat())
        self.seed([old])
        candidate = self.candidate(old.source_id, old.source_url,
                                   expires_at=(self.now + timedelta(days=10)).isoformat())
        self.assertEqual(self.run_bot(candidates=[candidate])[0], 0)
        current = ArticleStore(self.settings.articles_file).articles[0]
        self.assertEqual(current.expires_at, deadline)

    def test_source_refresh_can_shorten_a_known_deadline(self):
        old = self.article(expires_at=(self.now + timedelta(days=10)).isoformat())
        self.seed([old])
        deadline = (self.now + timedelta(days=1)).isoformat()
        candidate = self.candidate(old.source_id, old.source_url, expires_at=deadline)
        self.assertEqual(self.run_bot(candidates=[candidate])[0], 0)
        self.assertEqual(ArticleStore(self.settings.articles_file).articles[0].expires_at, deadline)

    def test_changed_source_cannot_reuse_the_previous_approval_timestamp(self):
        old = self.article(reviewed_at=self.now.isoformat())
        self.seed([old])
        store = ArticleStore(self.settings.articles_file)
        replacement = self.article(source_fingerprint="changed-price", reviewed_at=old.reviewed_at)
        store.upsert(replacement)
        current = store.articles[0]
        self.assertEqual((current.status, current.review_reason), ("needs_review", "source_changed"))
        self.assertEqual(current.reviewed_at, "")

    def test_unchanged_feed_refresh_keeps_checked_billing_details(self):
        old = self.article(reviewed_at=self.now.isoformat(),
                           body_html="<p>Pay 1,287,000 VND in advance for 60 months.</p>")
        self.seed([old])
        store = ArticleStore(self.settings.articles_file)
        replacement = self.article(source_id="second-source", title="Generic announcement",
                                   body_html="<p>Read the announcement.</p>", status="needs_review",
                                   review_reason="unverified_source", last_seen_at=self.today)
        store.upsert(replacement)
        current = store.articles[0]
        self.assertEqual(current.status, "published")
        self.assertEqual(current.body_html, old.body_html)
        self.assertEqual(current.title, old.title)
        self.assertEqual(current.reviewed_at, old.reviewed_at)
        self.assertEqual(current.last_seen_at, self.today)
        self.assertIn("second-source", current.alias_source_ids)

    def test_changed_body_without_a_source_fingerprint_needs_a_new_review(self):
        old = self.article(source_fingerprint="", reviewed_at=self.now.isoformat())
        self.seed([old])
        store = ArticleStore(self.settings.articles_file)
        store.upsert(self.article(source_fingerprint="", body_html="<p>A different price.</p>"))
        self.assertEqual(store.articles[0].status, "needs_review")
        self.assertEqual(store.articles[0].reviewed_at, "")

    def test_fresh_verification_can_lift_automatic_holds_without_extending_expiry(self):
        for reason in ["unverified_source", "source_changed", "verification_stale", "source_unavailable"]:
            with self.subTest(reason=reason):
                deadline = (self.now + timedelta(days=1)).isoformat()
                old = self.article(status="needs_review", review_reason=reason, expires_at=deadline,
                                   reviewed_at=(self.now - timedelta(days=1)).isoformat())
                self.seed([old])
                store = ArticleStore(self.settings.articles_file)
                replacement = self.article(source_fingerprint="freshly-checked", reviewed_at=self.now.isoformat(),
                                           expires_at=(self.now + timedelta(days=10)).isoformat())
                store.upsert(replacement)
                current = store.articles[0]
                self.assertEqual((current.status, current.review_reason), ("published", ""))
                self.assertEqual(current.reviewed_at, self.now.isoformat())
                self.assertEqual(current.expires_at, deadline)

    def test_fresh_automatic_verification_cannot_lift_an_explicit_manual_hold(self):
        old = self.article(status="needs_review", review_reason="manual_review",
                           reviewed_at=(self.now - timedelta(days=1)).isoformat())
        self.seed([old])
        store = ArticleStore(self.settings.articles_file)
        store.upsert(self.article(source_fingerprint="freshly-checked", reviewed_at=self.now.isoformat()))
        current = store.articles[0]
        self.assertEqual((current.status, current.review_reason), ("needs_review", "manual_review"))
        self.assertEqual(current.reviewed_at, "")


if __name__ == "__main__":
    unittest.main()
