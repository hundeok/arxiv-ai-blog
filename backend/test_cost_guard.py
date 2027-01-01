import ast
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).parent))
import cost_guard as guard
import pipeline


class CostTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for context in (patch.object(guard, "LEDGER", Path(folder.name) / "ledger.json"),
                        patch.object(guard, "today", return_value="2027-01-31"),
                        patch.dict(os.environ, {"GEMINI_API_KEY": "fake"}, clear=True)):
            context.start()
            self.addCleanup(context.stop)
        guard.save({"version": 1, "days": {}})
        self.client = Mock()
        self.generate = self.client.models.generate_content
        self.response = SimpleNamespace(text="invalid", usage_metadata=SimpleNamespace(
            prompt_token_count=100, candidates_token_count=10, thoughts_token_count=2,
            total_token_count=112))
        self.generate.return_value = self.response
        self.state = {}

    def test_editorial_spend_updates_both_views_not_publication_time(self):
        root = guard.LEDGER.parent
        with patch.multiple(pipeline, STATUS_PATH=root/"status.json", INSIGHTS_PATH=root/"insights.json",
                            STATE_PATH=root/"state.json"):
            pipeline.atomic_json_write(pipeline.STATUS_PATH, {"last_publication_run": {"finished_at": "prior"}})
            pipeline.atomic_json_write(pipeline.INSIGHTS_PATH, {"overview": {}, "generated_at": "prior"})
            self.call("showdown")
            self.state["daily_usage"]["date"] = guard.today()
            pipeline.save_editorial_state(self.state)
            status = pipeline.read_archive(pipeline.STATUS_PATH)
            insights = pipeline.read_archive(pipeline.INSIGHTS_PATH)
            self.assertEqual(status["last_publication_run"]["finished_at"], "prior")
            self.assertEqual(insights["generated_at"], "prior")
            self.assertEqual(status["usage_total"]["requests"], 1)
            self.assertEqual(status["cost_snapshot"]["state_minus_ledger_usd"], 0)
            self.assertEqual(insights["overview"]["estimated_total_usd"],
                             round(self.state["usage_total"]["estimated_usd"], 4))

    def test_unresolved_cost_not_counted_as_confirmed(self):
        guard.save({"version": 1, "days": {guard.today(): {"attempts": 1, "unknown": 1, "held": 0.02}}})
        snap = pipeline.usage_snapshot({})["cost_snapshot"]
        self.assertEqual(snap["day_estimated_usd"], 0)
        self.assertEqual(snap["day_held_usd"], 0.02)
        self.assertEqual(snap["month_including_holds_usd"], 0.02)
        self.assertIsNone(snap["state_minus_ledger_usd"])

    def call(self, purpose="paper"):
        return pipeline.metered_generate(self.client, purpose, self.state, model=guard.MODEL,
            contents="비공개 본문", config=SimpleNamespace(max_output_tokens=100))

    def test_reserve_before_transport_and_settle_once(self):
        def transport(**kwargs):
            day = guard.load()["days"][guard.today()]
            self.assertGreater(day["held"], 0)
            self.assertEqual(day["unknown"], 1)
            return self.response
        self.generate.side_effect = transport
        self.call()
        self.call("weekly")
        day = guard.load()["days"][guard.today()]
        self.assertEqual((day["unknown"], day["held"], day["requests"]), (0, 0, 2))
        self.assertEqual(day["usd"], 0.000086)
        self.assertEqual(day["usd"], self.state["usage_total"]["estimated_usd"])
        self.assertEqual(day["by_task"]["weekly"]["requests"], 1)
        self.assertNotIn("비공개", guard.LEDGER.read_text())

    def test_day_and_month_preflight(self):
        for key in ("DAILY_BUDGET_USD", "MONTHLY_BUDGET_USD"):
            with patch.dict(os.environ, {key: "0.00001"}), self.assertRaises(guard.BudgetStop):
                self.call()
        self.generate.assert_not_called()
        self.assertEqual(guard.summary(guard.load(), guard.today())["blocked"], 2)

    def test_month_carry_and_rollover(self):
        guard.save({"version": 1, "days": {"2027-01-01": {"usd": 2.99, "held": 0.01}}})
        self.assertTrue(guard.summary(guard.load(), guard.today())["warning"])
        with self.assertRaises(guard.BudgetStop):
            self.call("dossier")
        guard.today.return_value = "2027-02-01"
        self.call()
        self.assertFalse(guard.summary(guard.load(), guard.today())["warning"])

    def test_payment_failure_stops_even_after_restart_but_429_does_not(self):
        self.generate.side_effect = RuntimeError("429 RESOURCE_EXHAUSTED request 40215")
        with self.assertRaises(RuntimeError):
            self.call()
        self.assertFalse(pipeline.is_fatal_billing_error(self.generate.side_effect))
        self.generate.side_effect = RuntimeError("402 PaymentRequired")
        with self.assertRaisesRegex(RuntimeError, "PaymentRequired"):
            self.call()
        self.generate.side_effect = None
        with self.assertRaises(guard.BudgetStop):
            self.call("weekly")
        self.assertEqual(self.generate.call_count, 2)
        guard.today.return_value = "2027-02-01"
        self.call()

    def test_timeout_missing_usage_and_restart(self):
        self.generate.side_effect = TimeoutError("sensitive")
        with self.assertRaises(TimeoutError):
            self.call()
        self.generate.side_effect = None
        self.response.usage_metadata = None
        self.call("comments")
        self.call("card_retry")
        self.state = {}
        with self.assertRaises(guard.BudgetStop):
            self.call()
        day = guard.load()["days"][guard.today()]
        self.assertGreater(day["held"], 0)
        self.assertEqual(day["unknown"], 3)
        self.assertNotIn("sensitive", guard.LEDGER.read_text())
        self.assertEqual(self.generate.call_count, 3)

    def test_missing_ledger_invalid_limit_and_request_cap(self):
        guard.LEDGER = guard.LEDGER.with_name("missing.json")
        with self.assertRaises(FileNotFoundError):
            self.call()
        guard.save({"version": 1, "days": {guard.today(): {"attempts": 48, "requests": 48, "usd": 0.03}}})
        with self.assertRaises(guard.BudgetStop):
            self.call()
        with patch.dict(os.environ, MONTHLY_BUDGET_USD="nan"), self.assertRaises(ValueError):
            self.call()
        self.generate.assert_not_called()

    def test_normal_run_silent_and_provider_stop_deduped_across_workflows(self):
        from io import BytesIO
        from unittest.mock import MagicMock
        ok = MagicMock()
        ok.__enter__.return_value = BytesIO(b'{"ok":true}')
        def check():
            data = guard.load()
            guard.notify(data, guard.summary(data, guard.today()))
        with patch.dict(os.environ, TELEGRAM_BOT_TOKEN="fake", TELEGRAM_CHAT_ID="existing"), \
                patch.object(guard, "urlopen", return_value=ok) as send:
            self.call()
            check()
            send.assert_not_called()
            self.generate.side_effect = RuntimeError("402 PaymentRequired private-canary")
            with self.assertRaises(RuntimeError):
                self.call()
            check()
            with self.assertRaises(guard.BudgetStop):
                self.call("weekly")
            check()
            send.assert_called_once()
            message = json.loads(send.call_args.args[0].data)
            self.assertEqual(message["chat_id"], "existing")
            self.assertIn("생성 제한", message["text"])
            self.assertNotIn("private-canary", message["text"])

    def test_alert_retries_failed_delivery_and_deduplicates_success(self):
        from io import BytesIO
        from unittest.mock import MagicMock
        data = {"version": 1, "days": {guard.today(): {"usd": 1.9, "blocked": 1}}}
        status = guard.summary(data, guard.today())
        ok = MagicMock()
        ok.__enter__.return_value = BytesIO(b'{"ok":true}')
        with patch.dict(os.environ, TELEGRAM_BOT_TOKEN="fake", TELEGRAM_CHAT_ID="fake"), \
                patch.object(guard, "urlopen", side_effect=[TimeoutError(), ok]) as send, \
                patch("builtins.print"):
            guard.notify(data, status)
            self.assertNotIn("alerts", data)
            guard.notify(data, status)
            guard.notify(guard.load(), status)
            self.assertEqual(send.call_count, 2)
            self.assertNotIn("fake", guard.LEDGER.read_text())

    def test_manual_card_audit_continues_and_no_double_charge(self):
        self.state["papers"] = {str(i): {"id": str(i), "status": "published",
                              "paper": {"title": "paper"}} for i in range(24)}
        batches = []
        def transport(**kwargs):
            ids = json.loads(kwargs["contents"].strip().splitlines()[-1])
            batches.append(set(ids))
            self.response.text = json.dumps({key: {"title": "논문", "subtitle": "해설"} for key in ids})
            return self.response
        self.generate.side_effect = transport
        with patch.object(pipeline, "make_client", return_value=self.client), \
                patch.object(pipeline, "is_korean_title", return_value=True), \
                patch.object(pipeline, "is_korean_card_subtitle", return_value=True):
            pipeline.audit_card_copy(self.state)
            pipeline.audit_card_copy(self.state)
        self.assertEqual(list(map(len, batches)), [20, 4])
        self.assertFalse(batches[0] & batches[1])
        self.assertEqual(self.state["usage_total"]["requests"], 2)

    def test_bad_response_still_metered(self):
        self.state["papers"] = {"id": {"id": "id", "status": "published", "paper": {"title": "test"}}}
        with patch.object(pipeline, "make_client", return_value=self.client), self.assertRaises(RuntimeError):
            pipeline.translate_titles(self.state)
        self.assertEqual(guard.load()["days"][guard.today()]["requests"], 1)

    def test_reconcile_utc_window_and_missing_days(self):
        data = {"tracking_from_utc": "2027-01-01", "days": {"2027-01-02": {
            "attempts": 2, "requests": 2, "prompt_tokens": 30, "output_tokens": 12, "thought_tokens": 1}}}
        exact = guard.reconcile(data, "2027-01-02", "2027-01-02", 2, 0, 30, 13)
        self.assertFalse(any(exact.values()))
        check = guard.reconcile(data, "2027-01-01", "2027-01-02", 4, 1, 33, 13)
        self.assertEqual(check["days_without_records"], 1)
        self.assertEqual(check["non_error_minus_metered"], 1)
        self.assertEqual(check["input_delta"], 3)
        for date in ("2026-12-31", guard.today()):
            with self.assertRaises(ValueError):
                guard.reconcile(data, date, date, 2, 0, 30, 13)

    def test_publish_pause_keeps_candidate_and_skips_paid_catchup(self):
        record = {"id": "pending", "status": "pending", "paper": {}, "attempts": 0}
        self.state["papers"] = {"pending": record}
        with patch.dict(os.environ, MONTHLY_BUDGET_USD="0"), \
             patch.object(pipeline, "load_state", return_value=self.state), \
             patch.object(pipeline, "fetch_trending_papers", return_value=[]), \
             patch.object(pipeline, "select_work", return_value=[record]), \
             patch.object(pipeline, "review_reason", return_value=None), \
             patch.object(pipeline, "download_pdf_text", return_value="text"), \
             patch.object(pipeline, "prompt_for", return_value="text"), \
             patch.object(pipeline, "make_client", return_value=self.client), \
             patch.object(pipeline, "generate_weekly_briefing") as weekly, \
             patch.object(pipeline, "rebuild_metadata"), \
             patch.object(pipeline, "atomic_json_write"), patch("builtins.print"):
            result = pipeline.run()
        self.generate.assert_not_called()
        weekly.assert_not_called()
        self.assertEqual((record["attempts"], record["status"]), (0, "pending"))
        self.assertTrue(result["budget_reached"])
        self.assertEqual((result["health"], result["skipped"], result["failed"]), ("warning", 1, 0))

    def test_duplicate_ledger_or_malformed_stop_never_calls_model(self):
        guard.LEDGER.write_text('{"version":1,"days":{},"days":{}}')
        with self.assertRaises(ValueError):
            self.call()
        for row in ({"provider_stop": 0}, {"usd": True}, {"held": -1}):
            guard.save({"version": 1, "days": {guard.today(): row}})
            with self.assertRaises(ValueError):
                self.call()
        self.generate.assert_not_called()

    def test_cost_summary_never_sends_by_default(self):
        import subprocess
        before = Path(__file__).parent / "state" / "cost-ledger.json"
        snapshot = before.read_bytes()
        with tempfile.TemporaryDirectory() as folder:
            summary_file = Path(folder) / "summary"
            subprocess.run([sys.executable, "-B", guard.__file__, "--summary"],
                           env={"GITHUB_STEP_SUMMARY": str(summary_file)}, check=True, capture_output=True)
            self.assertIn("Gemini", summary_file.read_text())
        self.assertEqual(snapshot, before.read_bytes())

    def test_all_production_call_sites_metered(self):
        calls = [n for n in ast.walk(ast.parse(Path(pipeline.__file__).read_text())) if isinstance(n, ast.Call)]
        self.assertFalse(any(getattr(n.func, "attr", "") == "generate_content" for n in calls))
        self.assertEqual({n.args[1].value for n in calls if getattr(n.func, "id", "") == "metered_generate"},
                         {"paper", "comments", "title_retry", "legacy_titles", "legacy_title_retry",
                          "card_audit", "card_retry", "weekly", "showdown", "dossier"})
