import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pipeline


class ArchiveContractTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        from unittest.mock import patch
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        paths = patch.multiple(pipeline, STATE_PATH=self.root / "state.json",
                               LEGACY_STATE_PATH=self.root / "legacy.json",
                               METADATA_PATH=self.root / "metadata.json", CONTENT_DIR=self.root)
        paths.start()
        self.addCleanup(paths.stop)
        self.record = {"id": "a", "filename": "post_a.md", "status": "published"}
        self.state = {"papers": {"a": self.record}}
        pipeline.atomic_json_write(pipeline.METADATA_PATH, [self.record])
        pipeline.atomic_json_write(pipeline.STATE_PATH, self.state)
        self.source = self.root / "post_a.md"
        self.source.write_text("# 글", encoding="utf-8")

    def test_missing_article_stops_before_discovery_or_overwrite(self):
        from unittest.mock import patch
        self.source.rename(self.root / "moved.md")
        with patch.object(pipeline, "fetch_trending_papers") as fetch, \
                patch.object(pipeline, "atomic_json_write") as write:
            with self.assertRaisesRegex(ValueError, "missing or empty"):
                pipeline.run()
            with self.assertRaises(ValueError):
                pipeline.rebuild_metadata(self.state)
            write.assert_not_called()
            fetch.assert_not_called()

    def test_corrupt_or_missing_state_never_silently_resets(self):
        for broken in ("{", '{"papers":{},"papers":{}}', '{"papers":{}}'):
            pipeline.STATE_PATH.write_text(broken)
            with self.assertRaises(ValueError):
                pipeline.load_state()
        pipeline.STATE_PATH.rename(self.root / "broken.json")
        with self.assertRaises(FileNotFoundError):
            pipeline.load_state()
        self.assertEqual(pipeline.load_state(bootstrap=True)["papers"]["a"]["filename"], "post_a.md")

    def test_archive_identity_and_links(self):
        self.assertEqual(pipeline.load_state(), self.state)
        for change in ({"status": "pending"}, {"id": "other"}, {"filename": "../post_a.md"}):
            with self.assertRaises(ValueError):
                pipeline.published_records({"papers": {"a": {**self.record, **change}}},
                                           self.root, pipeline.METADATA_PATH)
        for links in (["a"], ["missing"], ["b", "b"]):
            with self.assertRaises(ValueError):
                pipeline.validate_related([{"id": "a", "related_ids": links}, {"id": "b", "related_ids": []}])


class PipelineUnitTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        from unittest.mock import patch
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        guard = patch.object(pipeline.cost_guard, "LEDGER", Path(folder.name) / "cost.json")
        guard.start()
        self.addCleanup(guard.stop)
        pipeline.cost_guard.save({"version": 1, "days": {}})

    def test_publication_failure_excludes_provider_body(self):
        from unittest.mock import patch
        record = {"id": "example", "paper": {}}
        state = {"papers": {"example": record}}
        with patch.object(pipeline, "load_state", return_value=state), \
             patch.object(pipeline, "fetch_trending_papers", return_value=[]), \
             patch.object(pipeline, "select_work", return_value=[record]), \
             patch.object(pipeline, "review_reason", return_value=None), \
             patch.object(pipeline, "download_pdf_text", return_value="text"), \
             patch.object(pipeline, "generate_markdown", side_effect=RuntimeError("402 secret-canary")), \
             patch.object(pipeline, "notify_telegram_error") as notify, \
             patch.object(pipeline, "rebuild_metadata"), \
             patch.object(pipeline, "atomic_json_write") as writes, patch("builtins.print") as logs:
            report = pipeline.run()
        self.assertEqual(report["health"], "degraded")
        self.assertEqual(record["last_error"], "billing_or_quota")
        self.assertTrue(notify.called)
        self.assertNotIn("secret-canary", repr((writes.call_args_list, notify.call_args_list, logs.call_args_list)))

    def test_monitor_detects_stopped_publisher_even_when_reporting_is_current(self):
        from monitor import issues
        now = pipeline.datetime.now(pipeline.timezone.utc)
        ok = {"collected_at": now.isoformat(), "status": "ok"}
        reports = {"ga4": ok, "gsc": ok}
        run = {"finished_at": (now - pipeline.timedelta(hours=19)).isoformat()}
        status = {"last_run": {"finished_at": now.isoformat()}, "last_publication_run": run}
        self.assertEqual(issues(status, reports, now), ["publication_missing_or_stale"])
        run["finished_at"] = now.isoformat()
        self.assertFalse(issues(status, reports, now))
        reports["ga4"] = {**ok, "status": "warning"}
        reports["gsc"] = {"status": "ok", "collected_at": "invalid"}
        self.assertEqual(issues(status, reports, now), ["ga4_missing_or_stale", "gsc_missing_or_stale"])

    def test_reporting_preserves_metrics_without_exception_text(self):
        import fetch_reporting
        from unittest.mock import patch
        previous = {"ga4": {"total_page_views": 42}, "gsc": {"site_clicks": 7}}
        with patch.object(pipeline, "load_json", return_value=previous), \
             patch.object(fetch_reporting, "_load_credentials", side_effect=ValueError("secret-canary")), \
             patch.object(pipeline, "atomic_json_write") as writes, patch("builtins.print") as logs:
            result = fetch_reporting.collect_reporting_metrics()
        self.assertEqual(result["ga4"]["total_page_views"], 42)
        self.assertEqual(result["gsc"]["site_clicks"], 7)
        self.assertEqual(result["ga4"]["error"], "invalid_data")
        self.assertNotIn("secret-canary", repr((writes.call_args_list, logs.call_args_list)))

    def test_published_source_cannot_be_replaced_by_new_revision(self):
        old = {"title": "Example", "pdf_link": "https://arxiv.org/pdf/2601.12345v1"}
        record = {"id": "2601_12345v1", "paper": old, "status": "published"}
        pipeline.merge_discovery({"papers": {record["id"]: record}},
                                 [{**old, "pdf_link": "https://arxiv.org/pdf/2601.12345v2"}])
        self.assertEqual(record["paper"], old)

    def test_version_check_handles_abstract_links_but_not_related_papers(self):
        import tempfile
        from review_sample import version_drift
        with tempfile.TemporaryDirectory() as folder:
            key = "2601_12345v1"
            record = {key: {"status": "published", "filename": "article.md",
                            "paper": {"pdf_link": "https://arxiv.org/pdf/2601.12345v2"}}}
            (Path(folder) / "article.md").write_text(
                "> https://arxiv.org/abs/2601.12345v1\n## More\nhttps://arxiv.org/pdf/2601.12345v2")
            self.assertEqual(version_drift(record, Path(folder))[key]["body"], key)
            record[key]["paper"]["pdf_link"] = "https://arxiv.org/pdf/2601.12345v1"
            self.assertEqual(version_drift(record, Path(folder)), {})

    def test_pending_revision_keeps_original_and_mismatch_is_held(self):
        old = {"title": "Example", "pdf_link": "https://arxiv.org/pdf/2601.12345v1"}
        new = {**old, "pdf_link": "https://arxiv.org/pdf/2601.12345v2"}
        state = {"papers": {}}
        pipeline.merge_discovery(state, [old, new])
        pipeline.merge_discovery(state, [new])
        self.assertEqual(len(state["papers"]), 1)
        record = state["papers"]["2601_12345v1"]
        self.assertEqual(record["paper"], old)
        self.assertIsNone(pipeline.review_reason(record, state))
        record["paper"] = new
        self.assertEqual(pipeline.review_reason(record, state), "source_version_mismatch")

    def test_three_silent_publications_raise_alert_and_one_success_resets(self):
        from unittest.mock import patch
        state = {"papers": {}}
        with patch.multiple(pipeline, load_state=lambda: state, fetch_trending_papers=lambda **kw: [],
                            download_pdf_text=lambda p: "text", generate_markdown=lambda *a, **kw: ("# 제목", {}),
                            extract_arxiv_figure_url=lambda k: None, notify_telegram=lambda *a: None,
                            rebuild_metadata=lambda s: None, atomic_json_write=lambda *a: None,
                            atomic_text_write=lambda *a: None, generate_weekly_briefing=lambda **kw: None), patch("builtins.print"):
            reports = [pipeline.run() for _ in range(3)]
            self.assertEqual([r["health"] for r in reports], ["warning", "warning", "degraded"])
            self.assertEqual(reports[-1]["alert_reason"], "three_empty_publications")
            state["papers"]["example"] = pipeline.default_record({"title": "example", "summary": "test",
                                                                  "published": "2020-01-01"})
            recovered = pipeline.run()
        self.assertEqual(recovered["zero_streak"], 0)
        self.assertEqual(recovered["health"], "healthy")
        self.assertEqual(recovered["published_by_origin"]["backfill"], 1)

    def test_unverified_archive_keeps_page_without_ads(self):
        item = {"id": "legacy", "korean_title": "시험 문서", "authors": [], "published": "2026-07-21"}
        page = pipeline.build_static_paper_page(item, "> **출처 미확인**\n\n본문", [])
        self.assertIn("noindex,follow", page)
        self.assertNotIn("adsbygoogle.js", page)
        self.assertIn("본문", page)

    def test_audit_checks_structure_outside_panel(self):
        item = {"id": "2601_12345v1", "korean_subtitle": "제목과 다른 설명"}
        line = "동일한 연구 설명이 계속해서 반복되는 현상을 진단하기 위한 검사 문장입니다."
        source = f"> https://arxiv.org/pdf/2601.12345v1.pdf\n{line}\n{line}\n## 실험 결과 분석\n<script>42</script>"
        audit = pipeline.audit_article(item, source, ["실험 결과 분석", "배경"])
        self.assertEqual(audit["flags"], ["empty:실험 결과 분석", "missing:배경", "repeated_line"])
        self.assertFalse(audit["has_numeric_result"])

    def test_audit_subheadings_and_editorial_warnings(self):
        item = {"id": "legacy", "authors": ["Jane Doe"], "korean_subtitle": "해설"}
        source = ("> https://arxiv.org/abs/2607.16175v1\n## 배경\n### 소제목\n본문입니다.\n"
                  "## 방법\n### 빈 항목\n## 실험 결과 분석\n### 수치\nF1 0.63,\n<script>panel</script>")
        audit = pipeline.audit_article(item, source, ["배경", "방법", "실험 결과 분석"])
        self.assertEqual(audit["flags"], ["check_placeholder_author", "check_truncated_ending", "empty:방법"])
        self.assertTrue(audit["has_numeric_result"])

    def test_ga4_site_totals_do_not_depend_on_top_paths(self):
        import fetch_reporting
        from unittest.mock import patch
        row = {"dimensionValues": [{"value": "/"}], "metricValues": [{"value": "8"}, {"value": "1"}]}
        site = {"metricValues": [{"value": "100"}, {"value": "0.53"}]}
        with patch.object(fetch_reporting, "_post_json", side_effect=[{"rows": [row]}, {"rows": [site]}]) as api:
            data = fetch_reporting.fetch_ga4_metrics("fake", "123")
        self.assertEqual(data["total_page_views"], 100)
        self.assertEqual(data["engagement_rate_pct"], 53)
        self.assertNotIn("dimensions", api.call_args.args[2])
        self.assertEqual(api.call_args.args[2]["dateRanges"][0]["endDate"], "yesterday")

    def test_invalid_response_counts_and_blocks_next_attempt(self):
        from unittest.mock import patch
        state = {"usage_total": pipeline.empty_usage()}
        report = {"usage": pipeline.empty_usage()}
        with patch.dict(pipeline.os.environ, GEMINI_API_KEY="fake"), patch.object(
            pipeline.genai, "Client"
        ) as client, patch.object(pipeline, "prompt_for", return_value="test"):
            generate = client.return_value.models.generate_content
            generate.return_value.text = ""
            generate.return_value.usage_metadata.prompt_token_count = 10000000
            generate.return_value.usage_metadata.candidates_token_count = 1
            generate.return_value.usage_metadata.total_token_count = 10000001
            with self.assertRaisesRegex(RuntimeError, "daily_budget_reached"):
                pipeline.generate_markdown({}, "paper", state=state, report=report)
            self.assertEqual(generate.call_count, 1)
            self.assertEqual(report["usage"]["requests"], 1)
            self.assertEqual(state["usage_total"]["estimated_usd"], state["daily_usage"]["estimated_usd"])

    def test_results_context_and_optional_panel(self):
        check = pipeline.assess_claims
        self.assertIn("empty_results", check("## 📊 실험 결과 분석\n** **\n## 다음\n내용", "")[0])
        self.assertIn("results_locator_missing", check("## 실험 결과 분석\n정확도 80%", "80")[1])
        self.assertEqual(check("## 실험 결과 분석\n표 2 정확도 80%", "80"), ([], []))
        self.assertEqual(pipeline.validated_panel('[{"content":"incomplete"}]'), "")
        self.assertEqual(pipeline.validated_panel("[]]"), "")
        panel = pipeline.validated_panel('[{"author":"A","role":"R","avatar":"a","content":"</script>"}]')
        self.assertTrue(panel)
        self.assertNotIn("<", panel)
        self.assertEqual(pipeline.fetch_related_links({"pdf_link":"/go/v1/not-source"}), "")
        self.assertIn("abs/2608.01247v1", pipeline.fetch_related_links({"pdf_link":"https://arxiv.org/pdf/2608.01247v1"}))

    def test_point_arithmetic_and_nonblocking_warnings(self):
        check = pipeline.assess_claims
        self.assertEqual(check("46.67% → 64.00% (+17.33%p)", "46.67 64 17.33"), ([], []))
        self.assertEqual(check("90%에서 80%로 -10%포인트", "90 80 10"), ([], []))
        self.assertEqual(check("90%에서 80%로 5%p", "")[0], ["point_delta_mismatch"])
        self.assertEqual(check("10% → 15% (+50%)", "")[0], [])
        self.assertEqual(check("−5% → 2% (+7%p)", "")[0], [])
        self.assertEqual(check("80% → 90% (+9.8%p)", "")[0], [])
        self.assertEqual(check("30% → 20% (10%p 감소)", "")[0], [])
        self.assertEqual(check("30% → 20% (+10%p)", "")[0], ["point_delta_mismatch"])
        self.assertEqual(check("40% → 50% (15% probability)", "")[0], [])
        self.assertEqual(check("증가폭 4.5%p. 완벽하게 해결했다.", "14.5")[1],
                         ["absolute_language", "percent_needs_source", "point_baseline_unclear"])
        self.assertEqual(check("완벽하게 해결하지 않는다.<script>30% → 40% (+3%p)</script>", ""), ([], []))
        self.assertEqual(check("반드시 개선되지는 않음을 확인했다.", ""), ([], []))
        self.assertEqual(check("반드시 개선되지는 않는다. 완벽하게 해결했다.", "")[1], ["absolute_language"])
        self.assertEqual(check("문장이 끊겨서,\n", "")[0], ["truncated_ending"])

    def test_held_claim_charges_once_without_retry_or_comments(self):
        from unittest.mock import patch
        state = {"usage_total": pipeline.empty_usage()}
        report = {"usage": pipeline.empty_usage()}
        with patch.dict(pipeline.os.environ, GEMINI_API_KEY="fake"), patch.object(
            pipeline.genai, "Client"
        ) as client, patch.object(pipeline, "prompt_for", return_value="test"):
            generate = client.return_value.models.generate_content
            generate.return_value.text = "20% → 40% (+8%p)"
            generate.return_value.usage_metadata.prompt_token_count = 100
            generate.return_value.usage_metadata.candidates_token_count = 20
            with self.assertRaisesRegex(pipeline.ClaimReview, "point_delta_mismatch"):
                pipeline.generate_markdown({}, "paper", state=state, report=report)
            self.assertEqual(generate.call_count, 1)
            self.assertEqual(report["usage"]["requests"], 1)
            self.assertGreater(state["usage_total"]["estimated_usd"], 0)

    def test_panel_does_not_buy_a_passing_score(self):
        row = {"korean_title":"논문 실험 해설"}
        self.assertEqual(pipeline.assess_content_quality(row,"본문"),
                         pipeline.assess_content_quality(row,"본문<script>"+"내용"*1000+"</script>"))

    def test_one_call_for_valid_paper_and_no_retry_for_template(self):
        from unittest.mock import patch
        paper = {"title":"Benchmark", "authors":["A"], "published":"2026-12-01",
                 "pdf_link":"https://arxiv.org/pdf/2612.12345v1"}
        with patch.dict(pipeline.os.environ, GEMINI_API_KEY="fake"), patch.object(pipeline.genai, "Client") as client:
            generate = client.return_value.models.generate_content
            response = generate.return_value
            response.usage_metadata.prompt_token_count = 120
            response.usage_metadata.candidates_token_count = 30
            response.text = "# 실험 조건 비교하기\n" + "\n".join(
                "## "+s+"\n"+s+" 근거"*62 for s in pipeline.REQUIRED_SECTIONS)
            text, usage = pipeline.generate_markdown(paper, "abstract", state={})
            self.assertNotIn("ai-comments", text)
            self.assertEqual(usage["requests"], 1)
            for code, draft in [("template_copy","블로그 독자 여러분"),
                                ("unexpected_panel","<script>"),
                                ("repeated_paragraph",("실험의 근거를 확인합니다."*6+"\n")*2)]:
                response.text = draft
                with self.assertRaisesRegex(pipeline.ClaimReview, code):
                    pipeline.generate_markdown(paper, "abstract", state={})
            self.assertEqual(generate.call_count, 4)

    def test_claim_review_is_not_a_retry_and_next_paper_publishes(self):
        from unittest.mock import patch
        rows = [{"id": k, "paper": {"title": k}, "filename": k + ".md", "status": "pending"}
                for k in ("held", "good")]
        state = {"papers": {r["id"]: r for r in rows}}
        def generate(paper, text, **kwargs):
            if paper["title"] == "held":
                raise pipeline.ClaimReview("truncated_ending")
            kwargs["claim_notes"].append("percent_needs_source")
            return "# 정상 논문 해설\n본문", {}
        with patch.multiple(pipeline, load_state=lambda: state, fetch_trending_papers=lambda **kw: [],
                            select_work=lambda s: rows, download_pdf_text=lambda p: "source",
                            generate_markdown=generate, extract_arxiv_figure_url=lambda k: None,
                            notify_telegram=lambda *a: None, rebuild_metadata=lambda s: None,
                            atomic_json_write=lambda *a: None, generate_weekly_briefing=lambda **kw: None), \
             patch.object(pipeline, "atomic_text_write") as write, patch("builtins.print"):
            report = pipeline.run()
        self.assertEqual([r["status"] for r in rows], ["review", "published"])
        self.assertFalse(pipeline.retry_due(rows[0], None))
        self.assertEqual(write.call_count, 1)
        self.assertEqual(write.call_args.args[0].name, "good.md")
        self.assertEqual(report["claim_reviews"], 1)
        self.assertEqual(report["claim_warnings"], {"percent_needs_source": 1})
        self.assertEqual(report["health"], "warning")

    def test_empty_window_and_unavailable_reporting(self):
        data = {"ga4": {"status": "warning", "papers": {"x": {"views": 200}}}}
        self.assertEqual(pipeline._bounded_performance_bonus("x", data)[0], 0)
        out = pipeline.build_insights([{"published": "2001-01-01", "original_title": "OldTerm"}], {}, {}, [])
        self.assertEqual(out["hot_keywords"], [])
        self.assertIsNone(out["topic_distribution"][0]["period_delta_pct"])
        self.assertEqual(out["topic_distribution"][0]["trend_delta_pct"], 0)

    def test_period_change_uses_adjacent_windows_and_suppresses_sparse_topics(self):
        today = pipeline.datetime.now(pipeline.timezone.utc).date()
        rows = []
        for age, topic, count in [(0, "A", 15), (29, "B", 14), (2, "C", 1),
                                  (30, "A", 12), (59, "B", 18), (60, "A", 50), (-1, "A", 7)]:
            stamp = (today - pipeline.timedelta(days=age)).isoformat()
            rows.extend({"published": stamp, "topic": topic} for _ in range(count))
        data = pipeline.build_insights(rows, {}, {}, [])
        topics = {r["topic"]: r for r in data["topic_distribution"]}
        self.assertEqual(data["overview"]["previous_30d_count"], 30)
        self.assertEqual(data["overview"]["recent_30d_count"], 30)
        self.assertEqual(topics["A"]["period_delta_pct"], 10)
        self.assertIsNone(topics["C"]["period_delta_pct"])

    def test_pdf_reference_scan_is_scoped_and_not_a_review(self):
        text = "표 7\n## 📊 실험 결과 분석\n표 2와 그림 4, Table 12.\n## 한계\n그림 3"
        scan = pipeline.pdf_locators(text, "Table 22, Fig. 4, Table 12")
        self.assertEqual(scan["not_found"], ["table:2"])
        self.assertEqual(len(scan["requested"]), 3)
        row = pipeline.inspect_draft({"id":"x","paper":{}, "pdf_locators":scan}, text,
                                     {"flags":[], "mentions_limit":True})
        self.assertIn("pdf_locator_not_found", row["issues"])
        self.assertIsNone(row["reviewed_on"])
        self.assertFalse(row["urgent"])

    def test_comparison_drafts_ignore_unsafe_and_duplicate_versions(self):
        keys = ["2601_12345v1","2601_12345v2","2601_12346v1","2601_12347v1"]
        items = [{"id":key, "topic":"추론", "quality":{"status":"ready"}, "published":"2026-01-01",
                  "korean_title":key, "related_ids":keys} for key in keys]
        rows = [{"id":key,"result":"실험 1","issues":[],"urgent":key==keys[2]} for key in keys]
        report = {"gsc":{"status":"ok","papers":{keys[0]:{"clicks":1}}}}
        drafts = pipeline.comparison_drafts(items, rows, report)
        self.assertEqual(len(drafts),1)
        self.assertEqual([p["id"] for p in drafts[0]["papers"]], [keys[0], keys[3]])
        self.assertEqual(drafts[0]["papers"][0]["source"],"https://arxiv.org/abs/2601.12345v1")

    def test_review_queue_never_equates_missing_with_zero(self):
        rows = [{"id": key, "reviewed_on": None, "issues": ["check_limits"], "urgent": False}
                for key in ["a", "b", "c", "d"]]
        rows[1]["urgent"] = True
        rows[2]["reviewed_on"] = "2027-01-01"
        gsc = {"status": "ok", "papers": {"a": {"impressions": 0}, "d": {"impressions": 10}}}
        result = pipeline.review_queue(rows, {"gsc": gsc})
        self.assertEqual([r["id"] for r in result["next"]], ["b", "d", "a"])
        self.assertEqual([r["impressions"] for r in result["next"]], [None, 10, 0])
        gsc["status"] = "warning"
        self.assertTrue(all(r["impressions"] is None for r in pipeline.review_queue(rows, {"gsc":gsc})["next"]))

    def test_drilldown_periods_exclude_future_and_sort_latest_first(self):
        today = pipeline.datetime.now(pipeline.timezone.utc).date()
        rows = [{"id": str(age), "topic": "a", "published": (today-pipeline.timedelta(days=age)).isoformat()}
                for age in [59, 60, 30, 29, 0, -1]]
        windows = pipeline.build_insights(rows, {}, {}, [])["comparison_windows"]
        self.assertEqual(windows["recent"]["by_topic"]["a"], ["0", "29"])
        self.assertEqual(windows["previous"]["by_topic"]["a"], ["30", "59"])

    def test_topics_ignore_substrings_links_and_generated_comments(self):
        body = 'World Early Storage Average https://example.org/rl\n<script>agent</script>'
        self.assertEqual(pipeline.classify_paper({}, {}, body), ["AI 연구"])
        tags = pipeline.classify_paper({"title": "RLHF with RAG"}, {}, "agent " * 20)
        self.assertEqual(tags, ["검색 증강", "강화학습", "AI 에이전트"])

    def test_curation_reads_real_reporting_shape_and_caps_bonus(self):
        items = [{"id": i, "topic": "추론", "published": "2020-01-01"} for i in ("a", "b")]
        data = {"ga4": {"papers": {"a": {"views": 5}}},
                "gsc": {"papers": {"a": {"clicks": 1}}}}
        def first():
            return pipeline.build_best_papers_curation(items, data)["overall"][0]
        self.assertEqual((first()["id"], first()["score"]), ("a", 91))
        data["ga4"]["papers"]["a"]["views"] = 1000
        self.assertEqual(first()["score"], 93)
        data["ga4"]["status"] = "error"
        self.assertEqual(first()["score"], 88)

    def test_overdue_retry_gets_one_slot(self):
        from unittest.mock import patch
        records = {str(i): {"status": "pending", "paper": {"title": t}} for i, t in
                   enumerate(["agent benchmark", "code retrieval", "reasoning safety"])}
        records["old"] = {"status": "retry", "next_retry_at": "2020-01-01T00:00:00Z",
                          "paper": {"title": "deferred"}}
        with patch.object(pipeline, "BATCH_SIZE", 2):
            work = pipeline.select_work({"papers": records})
        self.assertEqual(len(work), 2)
        self.assertIs(work[0], records["old"])

    def test_new_papers_get_space_without_losing_backfill(self):
        from unittest.mock import patch
        records = {t: {"status": "pending", "paper": {"title": t, "published": date}}
                   for t, date in [("agent benchmark code", "2020-01-01"),
                                   ("reasoning safety", "2020-01-02"),
                                   ("geometry", pipeline.now_iso())]}
        with patch.object(pipeline, "BATCH_SIZE", 2):
            work = pipeline.select_work({"papers": records})
        self.assertEqual(work, [records["geometry"], records["agent benchmark code"]])

    def test_compact_text_keeps_beginning_and_end(self):
        text = "A" * 100 + "MIDDLE" * 100 + "Z" * 100
        compact = pipeline.compact_text(text, 200)
        self.assertTrue(compact.startswith("A"))
        self.assertTrue(compact.endswith("Z"))
        self.assertIn("Introduction 끝", compact)
        self.assertIn("Methodology 끝", compact)

    def test_markdown_validation_requires_structure(self):
        valid = "# 검증 가능한 한국어 제목\n\n" + "\n".join(f"## {section}\n" + "내용 " * 100 for section in pipeline.REQUIRED_SECTIONS)
        pipeline.validate_markdown(valid)
        with self.assertRaises(ValueError):
            pipeline.validate_markdown("## ✨ 3줄 핵심 요약\n짧은 글")

    def test_paper_key_uses_arxiv_identifier(self):
        self.assertEqual(
            pipeline.paper_key({"pdf_link": "https://arxiv.org/pdf/2607.18228v1.pdf", "title": "Ignored"}),
            "2607_18228v1",
        )

    def test_title_validation_rejects_english_fallback(self):
        self.assertTrue(pipeline.is_korean_title("긴 문맥 추론을 개선하는 AI 기법"))
        self.assertFalse(pipeline.is_korean_title("A Long English Research Paper Title"))
        # Proper nouns may remain when the Korean title itself is meaningful.
        self.assertTrue(pipeline.is_korean_title("Appearance Pointers: 확산 모델 영역 제어"))

    def test_usage_estimation_accumulates(self):
        total = pipeline.empty_usage()
        pipeline.add_usage(total, {"model": "test", "requests": 1, "prompt_tokens": 1_000_000, "output_tokens": 1_000_000, "thought_tokens": 0, "total_tokens": 2_000_000, "estimated_usd": 1.75})
        self.assertEqual(total["requests"], 1)
        self.assertEqual(total["estimated_usd"], 1.75)

    def test_metadata_order_prefers_full_arxiv_timestamp(self):
        newer = {"id": "new", "filename": "new.md", "status": "published", "paper": {"published": "2026-07-21T18:00:00+00:00"}}
        older = {"id": "old", "filename": "old.md", "status": "published", "paper": {"published": "2026-07-21T10:00:00+00:00"}}
        self.assertEqual(sorted([older, newer], key=lambda record: (record["paper"]["published"], record["id"]), reverse=True)[0]["id"], "new")

    def test_discovery_never_prunes_published_archive(self):
        state = {"papers": {"kept": {"id": "kept", "status": "published", "paper": {"title": "Archived", "published": "2026-01-01"}}}}
        pipeline.merge_discovery(state, [])
        self.assertIn("kept", state["papers"])

    def test_static_pages_include_same_analytics_events_as_spa(self):
        tag = pipeline.static_analytics_tag("/papers/2607_20379v1", "2607_20379v1")
        self.assertIn("G-V4G2FBSDMG", tag)
        self.assertIn("'page_view'", tag)
        self.assertIn("'paper_view'", tag)
        self.assertIn('"paper_id": "2607_20379v1"', tag)

    def test_paper_classifier_prefers_reader_useful_topics(self):
        tags = pipeline.classify_paper(
            {"title": "Efficient multi-agent retrieval for LLM reasoning"},
            {"korean_title": "언어 모델 에이전트의 검색 기반 추론"},
        )
        self.assertEqual(tags, ["AI 에이전트", "대규모 언어 모델", "검색 증강"])

    def test_quality_audit_is_deterministic_and_does_not_need_a_model(self):
        source = "# 제목\n\n> **원본 논문 정보**\n\n" + "\n".join(
            f"## {section}\n" + "내용 " * 100 for section in pipeline.REQUIRED_SECTIONS
        )
        quality = pipeline.assess_content_quality(
            {"korean_title": "검증 가능한 한국어 제목", "korean_subtitle": "연구의 문제와 해결 방법을 쉽게 설명하는 짧은 한국어 문장입니다."},
            source,
        )
        self.assertEqual(quality["status"], "ready")
        self.assertEqual(quality["algorithm_version"], "quality-v1")
        self.assertTrue(quality["checks"]["required_sections"])

    def test_editorial_candidates_preserve_topic_diversity(self):
        items = [
            {"id": str(index), "topic": "AI 에이전트" if index < 4 else "추론", "korean_title": "한국어 제목", "published": "2026-08-16", "quality": {"status": "ready", "score": 90}}
            for index in range(8)
        ]
        candidates = pipeline.select_editorial_candidates(items)
        self.assertEqual(len([item for item in candidates if item["topic"] == "AI 에이전트"]), 3)
        self.assertEqual(len([item for item in candidates if item["topic"] == "추론"]), 3)

    def test_extract_korean_subtitle_prefers_explicit_then_summary_bullet(self):
        explicit_md = "# 제목\n> 한줄요약: GUI 에이전트의 정확도와 반응 속도를 인간 기준으로 통합 평가합니다.\n\n## ✨ 3줄 핵심 요약\n* 다른 요약입니다."
        self.assertEqual(
            pipeline.extract_korean_subtitle(explicit_md, "제목"),
            "GUI 에이전트의 정확도와 반응 속도를 인간 기준으로 통합 평가합니다.",
        )
        legacy_md = "# 제목\n\n## ✨ 3줄 핵심 요약\n* **TriPhysBench** 벤치마크로 체화형 에이전트의 물리 지능을 평가합니다.\n* 두 번째 줄"
        self.assertEqual(
            pipeline.extract_korean_subtitle(legacy_md, "제목"),
            "TriPhysBench 벤치마크로 체화형 에이전트의 물리 지능을 평가합니다.",
        )

    def test_fatal_billing_error_detection(self):
        self.assertTrue(pipeline.is_fatal_billing_error("402 RESOURCE_EXHAUSTED. Your prepayment credits are depleted."))
        self.assertTrue(pipeline.is_fatal_billing_error("API_KEY_INVALID"))
        self.assertFalse(pipeline.is_fatal_billing_error("503 ServiceUnavailable: try again later"))

    def test_build_insights_is_deterministic_without_api(self):
        items = [
            {
                "id": "2612_00001v1",
                "topic": "AI 에이전트",
                "korean_title": "에이전트 벤치마크 연구",
                "korean_subtitle": "에이전트 성능을 평가하는 새 기준입니다.",
                "original_title": "Agentic Benchmark for Embodied Planning",
                "published": pipeline.now_iso()[:10],
                "reading_minutes": 4,
                "quality": {"status": "ready", "score": 90},
            },
            {
                "id": "2612_00002v1",
                "topic": "추론",
                "korean_title": "장문 추론 개선 연구",
                "korean_subtitle": "추론 모델의 일관성을 높이는 기법입니다.",
                "original_title": "Verifiable Reasoning with Agentic Search",
                "published": "2026-12-05",
                "reading_minutes": 5,
                "quality": {"status": "ready", "score": 88},
            },
        ]
        state = {"papers": {"2612_00001v1": {"status": "published"}, "2612_00002v1": {"status": "published"}}, "usage_total": {"estimated_usd": 6.0}}
        insights = pipeline.build_insights(items, state, {"ready": 2, "average_score": 89.0}, pipeline.select_editorial_candidates(items))
        self.assertEqual(insights["algorithm_version"], "insights-v1")
        self.assertEqual(insights["overview"]["total_papers"], 2)
        self.assertEqual(len(insights["topic_distribution"]), 2)
        self.assertTrue(any(k["keyword"] == "agentic" for k in insights["hot_keywords"]))

    def test_reporting_performance_signal_is_bounded_and_safe(self):
        import fetch_reporting

        self.assertEqual(fetch_reporting.extract_paper_id_from_path("/papers/2611_41659v1"), "2611_41659v1")
        self.assertEqual(
            fetch_reporting.extract_paper_id_from_path("https://arxiv-ai-blog.vercel.app/papers/2611_01934v1/"),
            "2611_01934v1",
        )
        self.assertIsNone(fetch_reporting.extract_paper_id_from_path("/about/"))

        reporting = {
            "window_days": 28,
            "updated_at": "2026-12-07T08:30:00+00:00",
            "ga4": {
                "status": "ok",
                "total_page_views": 5000,
                "engagement_rate_pct": 62.5,
                "papers": {"2612_00001v1": {"views": 100000, "engagement_rate": 0.7}},
            },
            "gsc": {
                "status": "ok",
                "site_clicks": 420,
                "site_impressions": 12000,
                "avg_ctr_pct": 3.5,
                "avg_position": 14.2,
                "papers": {"2612_00001v1": {"clicks": 200, "impressions": 3000, "avg_position": 8.4}},
            },
        }
        bonus, _ = pipeline._bounded_performance_bonus("2612_00001v1", reporting)
        self.assertLessEqual(bonus, 12)
        self.assertGreater(bonus, 0)

        items = [
            {
                "id": "2612_00001v1",
                "topic": "AI 에이전트",
                "korean_title": "인기 에이전트 연구",
                "korean_subtitle": "독자 관심이 높은 연구입니다.",
                "original_title": "Popular Agent Study",
                "published": "2026-12-06",
                "reading_minutes": 4,
                "quality": {"status": "ready", "score": 85},
            }
        ]
        insights = pipeline.build_insights(
            items,
            {"papers": {"2612_00001v1": {"status": "published"}}, "usage_total": {"estimated_usd": 6.0}},
            {"ready": 1, "average_score": 85.0},
            pipeline.select_editorial_candidates(items, reporting),
            reporting,
        )
        self.assertEqual(insights["performance"]["site_28d"]["page_views"], 5000)
        self.assertEqual(insights["performance"]["popular_papers"][0]["id"], "2612_00001v1")
        reporting["ga4"].update(status="warning", collected_at="previous")
        partial = pipeline.build_insights(items, {}, {}, [], reporting)["performance"]
        self.assertEqual(partial["ga4_collected_at"], "previous")
        self.assertFalse(partial["popular_papers"][0]["has_ga4_row"])
        self.assertEqual(partial["popular_papers"][0]["views"], 0)
        self.assertEqual(partial["popular_papers"][0]["clicks"], 200)
        reporting["gsc"]["status"] = "warning"
        self.assertEqual(pipeline.build_insights(items, {}, {}, [], reporting)["performance"]["popular_papers"], [])

    def test_static_paper_html_renders_semantic_markup_without_cloaking_or_raw_json(self):
        md = (
            "# 테스트 논문 제목\n\n"
            "> **원본 논문 정보**\n"
            "> - **PDF 링크:** [PDF](https://arxiv.org/pdf/2612_00001v1)\n\n"
            "## ✨ 3줄 핵심 요약\n"
            "* **핵심:** 매우 중요한 결과입니다.\n\n"
            "## 💬 AI 패널 토론\n"
            "```json\n"
            '[{"author":"김교수","avatar":"🎓","role":"AI Lab","content":"실무 가치가 높습니다."}]\n'
            "```\n"
        )
        rendered = pipeline.render_markdown_to_semantic_html(md)
        self.assertIn("<h2>✨ 3줄 핵심 요약</h2>", rendered)
        self.assertIn("<li><strong>핵심:</strong> 매우 중요한 결과입니다.</li>", rendered)
        self.assertIn("panel-card", rendered)
        self.assertIn("실무 가치가 높습니다.", rendered)
        self.assertNotIn('"author"', rendered)
        self.assertNotIn("<pre>", rendered)

        page = pipeline.build_static_paper_page(
            {
                "id": "2612_00001v1",
                "korean_title": "테스트 논문 제목",
                "korean_subtitle": "핵심 요약 문장입니다.",
                "topic": "AI 에이전트",
                "published": "2026-12-11",
                "authors": ["Alice Kim"],
                "reading_minutes": 4,
                "quality": {"score": 92},
            },
            md,
            [{"id": "2612_00002v1", "korean_title": "관련 논문", "korean_subtitle": "관련 요약"}],
        )
        self.assertNotIn("window.location.replace", page)
        self.assertIn("ca-pub-8295877269663675", page)
        self.assertIn("/briefing/", page)
        self.assertIn("/papers/2612_00002v1", page)

    def test_v11_enrichment_badges_tfidf_lineage_and_showdown_pairing(self):
        md = (
            "# GUI 에이전트 속도 벤치마크\n\n"
            "> **원본 논문 정보**\n"
            "> - Stanford University 연구진이 공개한 코드: https://github.com/stanford-nlp/gui-bench\n\n"
            "## 핵심 기술 및 아키텍처\n"
            "* **H-GATE 지표:** 지연 시간과 정확도를 통합 평가하는 경량 파이프라인입니다.\n\n"
            "## 세상에 미치는 영향\n"
            "* 실무 제품 팀이 GUI 자동화 에이전트의 응답성 기준을 바로 수립할 수 있습니다.\n"
        )
        self.assertEqual(pipeline.extract_github_url(md), "https://github.com/stanford-nlp/gui-bench")
        self.assertEqual(pipeline.extract_institution(md), "Stanford")
        lens = pipeline.extract_role_lenses(md, "기본 부제")
        self.assertIn("H-GATE", lens["eng"])
        self.assertIn("GUI 자동화", lens["pm"])

        items = [
            {
                "id": "p1",
                "topic": "AI 에이전트",
                "tags": ["AI 에이전트", "추론"],
                "original_title": "GUI Grounding Benchmark for Computer Agents",
                "korean_title": "GUI 접지 에이전트 벤치마크",
                "quality": {"score": 92},
            },
            {
                "id": "p2",
                "topic": "AI 에이전트",
                "tags": ["AI 에이전트", "추론"],
                "original_title": "Fast GUI Grounding Policy for Computer Agents",
                "korean_title": "고속 GUI 접지 컴퓨터 에이전트 정책",
                "quality": {"score": 90},
            },
            {
                "id": "p3",
                "topic": "로보틱스",
                "tags": ["로보틱스"],
                "original_title": "Quadruped Locomotion on Rough Terrain",
                "korean_title": "사족 보행 로봇 험지 이동",
                "quality": {"score": 91},
            },
        ]
        related = pipeline.compute_tfidf_related_map(items, top_k=2)
        self.assertEqual(related["p1"][0], "p2")
        pair = pipeline.select_best_showdown_pair(items, [])
        self.assertIsNotNone(pair)
        a, b, kw = pair
        self.assertEqual({a["id"], b["id"]}, {"p1", "p2"})
        self.assertTrue(len(kw) >= 2)


if __name__ == "__main__":
    unittest.main()
