"""Offline discovery, similarity, performance signals and research lab projections."""
from __future__ import annotations

import math
from collections import Counter
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from desk_settings import SCHEDULE_HOURS, now_iso


def _bounded_performance_bonus(paper_id: str, reporting: dict[str, Any] | None) -> tuple[int, dict[str, int]]:
    """Return a bounded (0..12) engagement/search boost so viral hits never crowd out new topics."""
    if not reporting:
        return 0, {"views": 0, "clicks": 0, "impressions": 0}
    def metrics(key):
        data = reporting.get(key) or {}
        return data.get("papers", {}).get(paper_id, {}) if data.get("status", "ok") == "ok" else {}
    ga4_p, gsc_p = metrics("ga4"), metrics("gsc")
    views = int(ga4_p.get("views", 0) or 0)
    clicks = int(gsc_p.get("clicks", 0) or 0)
    impressions = int(gsc_p.get("impressions", 0) or 0)
    raw = views + clicks * 3 + impressions * 0.05
    bonus = min(12, round(math.log1p(max(0.0, raw)) * 2.5)) if raw > 0 else 0
    return bonus, {"views": views, "clicks": clicks, "impressions": impressions}


def select_editorial_candidates(
    items: list[dict[str, Any]],
    reporting: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return a diverse, deterministic manual-review shortlist.

    The shortlist never controls publication. It gives an editor a compact set
    of strong and recent papers to turn into genuinely original deep dives.
    """
    scored: list[tuple[int, int, dict[str, Any], int, dict[str, int]]] = []
    for rank, item in enumerate(items):
        quality = item.get("quality", {})
        if quality.get("status") != "ready":
            continue
        perf_bonus, perf_stats = _bounded_performance_bonus(item["id"], reporting)
        base_priority = int(quality.get("score", 0)) + max(0, 18 - rank // 12)
        priority = min(100, base_priority + perf_bonus)
        scored.append((priority, -rank, item, perf_bonus, perf_stats))

    scored.sort(key=lambda row: (row[0], row[1]), reverse=True)

    selected: list[dict[str, Any]] = []
    per_topic: dict[str, int] = {}
    for priority, neg_rank, item, perf_bonus, perf_stats in scored:
        rank = -neg_rank
        quality = item.get("quality", {})
        topic = str(item.get("topic", "AI 연구"))
        if per_topic.get(topic, 0) >= 3:
            continue
        reasons = [
            f"{topic} 대표",
            f"품질 {quality['score']}점",
            f"읽기 약 {item.get('reading_minutes', 3)}분",
        ]
        if perf_bonus >= 3:
            reasons.append("독자 관심")
        elif rank < 30:
            reasons.append("최신 발행")
        selected.append({
            "id": item["id"],
            "topic": topic,
            "title": item["korean_title"],
            "subtitle": item.get("korean_subtitle", ""),
            "published": item["published"],
            "reading_minutes": item.get("reading_minutes", 3),
            "quality_score": quality["score"],
            "performance_bonus": perf_bonus,
            "priority_score": priority,
            "reasons": reasons,
        })
        per_topic[topic] = per_topic.get(topic, 0) + 1
        if len(selected) == 24:
            break
    return selected


KEYWORD_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "beyond", "by", "can", "data",
    "deep", "for", "from", "how", "in", "into", "is", "it", "its", "large",
    "learning", "model", "models", "neural", "new", "not", "of", "on", "or",
    "our", "paper", "study", "system", "systems", "task", "tasks", "that",
    "the", "their", "this", "through", "to", "toward", "towards", "using",
    "via", "what", "when", "with", "without", "your", "ai", "llm", "llms",
    "based", "driven", "aware", "free", "open", "unified", "general", "end",
    "efficient", "scalable", "robust", "adaptive", "dynamic", "framework",
    "method", "approach", "analysis", "survey", "towards", "understanding",
    "improving", "enhancing", "learning", "training", "language", "models",
}


def build_insights(
    items: list[dict[str, Any]],
    state: dict[str, Any],
    quality_summary: dict[str, Any],
    editorial_candidates: list[dict[str, Any]],
    reporting: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute deterministic archive insights with zero API calls."""
    now = datetime.now(timezone.utc)
    cutoff_7d = (now - timedelta(days=6)).date().isoformat()
    cutoff_30d = (now - timedelta(days=29)).date().isoformat()

    total = len(items)
    today = now.date().isoformat()
    cutoff_60d = (now - timedelta(days=59)).date().isoformat()
    recent_7d = [item for item in items if cutoff_7d <= item.get("published", "")[:10] <= today]
    recent_30d = [item for item in items if cutoff_30d <= item.get("published", "")[:10] <= today]
    previous = [item for item in items if cutoff_60d <= item.get("published", "")[:10] < cutoff_30d]
    previous_topics = Counter(str(item.get("topic", "AI 연구")) for item in previous)
    momentum_window = recent_30d

    topic_total: dict[str, int] = {}
    topic_recent: dict[str, int] = {}
    monthly_counts: dict[str, int] = {}

    for item in items:
        topic = str(item.get("topic", "AI 연구"))
        topic_total[topic] = topic_total.get(topic, 0) + 1
        month = str(item.get("published", ""))[:7]
        if len(month) == 7:
            monthly_counts[month] = monthly_counts.get(month, 0) + 1

    for item in momentum_window:
        topic = str(item.get("topic", "AI 연구"))
        topic_recent[topic] = topic_recent.get(topic, 0) + 1

    momentum_total = max(1, len(momentum_window))
    topic_distribution = []
    for topic, count in sorted(topic_total.items(), key=lambda pair: (-pair[1], pair[0])):
        share = round(count / total * 100, 1) if total else 0.0
        rec_count = topic_recent.get(topic, 0)
        rec_share = round(rec_count / momentum_total * 100, 1)
        prior = previous_topics[topic]
        # Descriptive archive shares only. Suppress unstable small samples.
        comparable = min(len(previous), len(recent_30d)) >= 30 and prior + rec_count >= 5
        change = round(100 * (rec_count / len(recent_30d) - prior / len(previous)), 1) if comparable else None
        topic_distribution.append({
            "topic": topic,
            "count": count,
            "share_pct": share,
            "recent_count": rec_count,
            "recent_share_pct": rec_share,
            "trend_delta_pct": round(rec_share - share, 1) if momentum_window else 0.0,
            "previous_count": prior,
            "period_delta_pct": change,
        })

    def period(rows, start, end):
        buckets = {}
        for row in sorted(rows, key=lambda p: p["published"], reverse=True):
            if row.get("id"):
                buckets.setdefault(row.get("topic", "AI 연구"), []).append(row["id"])
        return {"start": start, "end": end, "size": len(rows), "by_topic": buckets}

    windows = {
        "recent": period(recent_30d, cutoff_30d, today),
        "previous": period(previous, cutoff_60d, (now - timedelta(days=30)).date().isoformat()),
    }
    keyword_counts: dict[str, int] = {}
    for item in momentum_window:
        title = str(item.get("original_title", ""))
        tokens = set(re.findall(r"[A-Za-z][A-Za-z0-9-]{2,}", title))
        for tok in tokens:
            norm = tok.lower().strip("-")
            if len(norm) < 3 or norm in KEYWORD_STOPWORDS or norm.isdigit():
                continue
            label = tok if tok.isupper() and len(tok) <= 6 else norm
            keyword_counts[label] = keyword_counts.get(label, 0) + 1

    hot_keywords = [
        {"keyword": kw, "count": cnt}
        for kw, cnt in sorted(keyword_counts.items(), key=lambda pair: (-pair[1], pair[0]))[:12]
    ]

    monthly_velocity = [
        {"month": month, "count": monthly_counts[month]}
        for month in sorted(monthly_counts.keys())[-6:]
    ]

    papers_map = state.get("papers", {})
    last_run = state.get("last_publication_run") or state.get("last_run") or {}

    performance = None
    if reporting:
        ga4 = reporting.get("ga4", {})
        gsc = reporting.get("gsc", {})
        ga_rows = ga4.get("papers", {}) if ga4.get("status") == "ok" else {}
        search_rows = gsc.get("papers", {}) if gsc.get("status") == "ok" else {}
        by_id = {item["id"]: item for item in items}
        popular = []
        seen_ids = set(ga_rows) | set(search_rows)
        for pid in sorted(seen_ids):
            item = by_id.get(pid)
            if not item:
                continue
            views = int(ga_rows.get(pid, {}).get("views", 0) or 0)
            clicks = int(search_rows.get(pid, {}).get("clicks", 0) or 0)
            impressions = int(search_rows.get(pid, {}).get("impressions", 0) or 0)
            if views + clicks + impressions <= 0:
                continue
            popular.append({
                "id": pid,
                "title": item["korean_title"],
                "topic": item["topic"],
                "views": views,
                "clicks": clicks,
                "impressions": impressions,
                "has_ga4_row": pid in ga_rows,
                "has_gsc_row": pid in search_rows,
            })
        popular.sort(key=lambda row: (row["views"] + row["clicks"] * 3, row["impressions"]), reverse=True)
        performance = {
            "window_days": int(reporting.get("window_days", 28)),
            "collected_at": reporting.get("updated_at"),
            "ga4_collected_at": ga4.get("collected_at"),
            "gsc_collected_at": gsc.get("collected_at"),
            "gsc_start_date": gsc.get("start_date"),
            "gsc_end_date": gsc.get("end_date"),
            "ga4_status": ga4.get("status", "unconfigured"),
            "ga4_scope": ga4.get("scope", "legacy"),
            "gsc_status": gsc.get("status", "unconfigured"),
            "site_28d": {
                "page_views": int(ga4.get("total_page_views", 0) or 0),
                "engagement_rate_pct": float(ga4.get("engagement_rate_pct", 0.0) or 0.0),
                "search_clicks": int(gsc.get("site_clicks", 0) or 0),
                "search_impressions": int(gsc.get("site_impressions", 0) or 0),
                "avg_ctr_pct": float(gsc.get("avg_ctr_pct", 0.0) or 0.0),
                "avg_position": float(gsc.get("avg_position", 0.0) or 0.0),
            },
            "popular_papers": popular[:5],
        }

    return {
        "algorithm_version": "insights-v1",
        "generated_at": now_iso(),
        "overview": {
            "total_papers": total,
            "total_topics": len(topic_total),
            "recent_7d_count": len(recent_7d),
            "recent_30d_count": len(recent_30d),
            "momentum_sample_size": len(momentum_window),
            "previous_30d_count": len(previous),
            "average_quality": quality_summary.get("average_score", 0),
            "ready_count": quality_summary.get("ready", 0),
            "ready_ratio": round(quality_summary.get("ready", 0) / total * 100, 1) if total else 0.0,
            "schedule_hours": SCHEDULE_HOURS,
            "estimated_total_usd": round(float(state.get("usage_total", {}).get("estimated_usd", 0.0)), 4),
        },
        "topic_distribution": topic_distribution,
        "comparison_windows": windows,
        "monthly_velocity": monthly_velocity,
        "hot_keywords": hot_keywords,
        "editorial_picks": editorial_candidates[:8],
        "performance": performance,
        "queue_health": {
            "published": sum(r.get("status") == "published" for r in papers_map.values()),
            "pending": sum(r.get("status") == "pending" for r in papers_map.values()),
            "retry": sum(r.get("status") == "retry" for r in papers_map.values()),
            "review": sum(r.get("status") == "review" for r in papers_map.values()),
            "health": last_run.get("health", "healthy"),
        },
    }


_SHOWDOWN_STOPWORDS = frozenset({
    "the", "and", "for", "with", "from", "that", "this", "into", "using", "via", "towards",
    "toward", "over", "under", "based", "large", "language", "model", "models", "llm", "llms",
    "neural", "deep", "learning", "machine", "artificial", "intelligence", "paper", "study",
    "framework", "method", "approach", "system", "systems", "analysis", "evaluation", "survey",
    "data", "task", "tasks", "training", "improving", "efficient", "better", "new", "novel",
    "beyond", "through", "across", "multi", "high", "real", "world", "open", "unified",
})


def _tokenize_for_similarity(item: dict[str, Any]) -> list[str]:
    text = f"{item.get('original_title', '')} {item.get('korean_title', '')} {' '.join(item.get('tags', []))}"
    raw_tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9-]{2,}|[가-힣]{2,}", text.lower())
    return [tok for tok in raw_tokens if tok not in _SHOWDOWN_STOPWORDS]


def compute_tfidf_related_map(items: list[dict[str, Any]], top_k: int = 3) -> dict[str, list[str]]:
    """Compute top-K semantically related archive paper IDs for every paper using pure-Python TF-IDF."""
    n = len(items)
    if n <= 1:
        return {item["id"]: [] for item in items}

    doc_tokens: list[list[str]] = [_tokenize_for_similarity(item) for item in items]
    df: dict[str, int] = {}
    for tokens in doc_tokens:
        for tok in set(tokens):
            df[tok] = df.get(tok, 0) + 1

    idf = {tok: math.log((n + 1) / (count + 1)) + 1.0 for tok, count in df.items() if count < n * 0.45}

    vectors: list[dict[str, float]] = []
    norms: list[float] = []
    inv_index: dict[str, list[int]] = {}
    for idx, tokens in enumerate(doc_tokens):
        tf: dict[str, float] = {}
        for tok in tokens:
            if tok in idf:
                tf[tok] = tf.get(tok, 0.0) + 1.0
        vec = {tok: freq * idf[tok] for tok, freq in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        vectors.append(vec)
        norms.append(norm)
        # Index top 12 highest-weight tokens per paper for fast candidate retrieval
        for tok, _ in sorted(vec.items(), key=lambda kv: kv[1], reverse=True)[:12]:
            inv_index.setdefault(tok, []).append(idx)

    related_map: dict[str, list[str]] = {}
    for idx, item in enumerate(items):
        vec_a = vectors[idx]
        norm_a = norms[idx]
        candidate_dots: dict[int, float] = {}
        for tok, wa in vec_a.items():
            postings = inv_index.get(tok)
            if not postings or len(postings) > 220:
                continue
            for j in postings:
                if j != idx:
                    candidate_dots[j] = candidate_dots.get(j, 0.0) + wa * vectors[j].get(tok, 0.0)

        scored: list[tuple[float, str]] = []
        topic_a = item.get("topic")
        for j, dot in candidate_dots.items():
            cos = dot / (norm_a * norms[j])
            if items[j].get("topic") == topic_a:
                cos += 0.04
            scored.append((cos, items[j]["id"]))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        picked = [pid for _, pid in scored[:top_k]]
        if len(picked) < top_k:
            for cand in items:
                cid = cand["id"]
                if cid != item["id"] and cid not in picked and cand.get("topic") == topic_a:
                    picked.append(cid)
                    if len(picked) == top_k:
                        break
        related_map[item["id"]] = picked
    return related_map


def select_best_showdown_pair(
    items: list[dict[str, Any]],
    existing_showdowns: list[dict[str, Any]],
    pool_size: int = 80,
) -> tuple[dict[str, Any], dict[str, Any], list[str]] | None:
    """Select the highest-signal pair of recent papers solving the same concrete problem (0 API calls)."""
    pool = [it for it in items[:pool_size] if it.get("quality", {}).get("score", 0) >= 80]
    if len(pool) < 2:
        pool = items[:pool_size]
    if len(pool) < 2:
        return None

    used_pairs = {
        tuple(sorted((str(s.get("paper_a_id", "")), str(s.get("paper_b_id", "")))))
        for s in existing_showdowns
    }
    recently_used_ids = set()
    for s in existing_showdowns[:4]:
        recently_used_ids.add(str(s.get("paper_a_id", "")))
        recently_used_ids.add(str(s.get("paper_b_id", "")))

    token_sets = [set(_tokenize_for_similarity(it)) for it in pool]
    best: tuple[float, int, int, list[str]] | None = None
    for i in range(len(pool)):
        for j in range(i + 1, len(pool)):
            pair_key = tuple(sorted((pool[i]["id"], pool[j]["id"])))
            if pair_key in used_pairs:
                continue
            shared = sorted(token_sets[i] & token_sets[j])
            if len(shared) < 2:
                continue
            # Require genuine overlap, not identical title revisions
            union_size = len(token_sets[i] | token_sets[j]) or 1
            jaccard = len(shared) / union_size
            if jaccard > 0.72:
                continue
            score = jaccard * 10.0 + min(len(shared), 5) * 0.6
            if pool[i].get("topic") == pool[j].get("topic"):
                score += 1.2
            if pool[i]["id"] in recently_used_ids or pool[j]["id"] in recently_used_ids:
                score -= 2.5
            if best is None or score > best[0]:
                best = (score, i, j, shared[:5])

    if best is None:
        return None
    _, i, j, shared_kw = best
    return pool[i], pool[j], shared_kw


# Curated high-signal AI concept catalog for zero-token live glossary generation.
GLOSSARY_CATALOG: tuple[dict[str, Any], ...] = (
    {"slug": "ai-agent", "term": "AI Agent", "korean_name": "자율 AI 에이전트", "category": "에이전트", "definition": "환경을 관찰하고 계획·도구 호출·피드백 루프를 자율적으로 수행해 장기 목표를 달성하는 AI 시스템입니다.", "pattern": r"\bagent(?:s|ic)?\b|에이전트"},
    {"slug": "reasoning", "term": "Reasoning Model", "korean_name": "추론 특화 모델", "category": "추론", "definition": "단순 패턴 생성이 아니라 단계적 사고, 검증, 탐색을 통해 수학·코딩·논리 난제를 해결하는 모델 계열입니다.", "pattern": r"\breasoning\b|\bo1\b|\br1\b|추론"},
    {"slug": "multimodal", "term": "Multimodal AI", "korean_name": "멀티모달 AI", "category": "멀티모달", "definition": "텍스트·이미지·오디오·비디오·3D 등 이질적 모달리티를 단일 표현 공간에서 통합 이해·생성하는 기술입니다.", "pattern": r"\bmultimodal\b|\bmllm\b|멀티모달"},
    {"slug": "vlm", "term": "VLM", "korean_name": "비전-언어 모델", "category": "멀티모달", "definition": "시각 인코더와 대형 언어 모델을 결합해 이미지·영상 속 맥락을 읽고 질의응답 및 추론을 수행합니다.", "pattern": r"\bvlm(?:s)?\b|\bvision-language\b|비전-?언어"},
    {"slug": "diffusion", "term": "Diffusion Model", "korean_name": "확산 생성 모델", "category": "생성 모델", "definition": "노이즈를 점진적으로 제거하는 역확산 과정을 학습해 고해상도 이미지·영상·오디오·3D를 생성합니다.", "pattern": r"\bdiffusion\b|\bflow matching\b|확산\s*모델"},
    {"slug": "rl", "term": "Reinforcement Learning", "korean_name": "강화학습 (RL)", "category": "학습", "definition": "보상 신호를 극대화하도록 정책을 반복 개선하는 학습 패러다임으로, 최신 추론·에이전트 학습의 핵심입니다.", "pattern": r"\breinforcement learning\b|\brl\b|\bppo\b|\brlvr\b|강화학습"},
    {"slug": "grpo", "term": "GRPO", "korean_name": "그룹 상대 정책 최적화", "category": "학습", "definition": "별도의 가치 모델(Critic) 없이 동일 프롬프트의 그룹 내 상대 보상으로 정책을 최적화해 RL 메모리 비용을 크게 줄입니다.", "pattern": r"\bgrpo\b|그룹\s*상대\s*정책"},
    {"slug": "rlhf-dpo", "term": "RLHF / DPO", "korean_name": "선호도 정렬 학습", "category": "정렬", "definition": "인간 또는 AI의 선호 피드백 데이터를 바탕으로 모델 응답을 더 유용하고 안전하게 정렬하는 사후 학습 기법입니다.", "pattern": r"\brlhf\b|\bdpo\b|\bpreference optimization\b|선호도\s*정렬"},
    {"slug": "benchmark", "term": "Benchmark", "korean_name": "평가 벤치마크", "category": "평가", "definition": "모델의 추론·코딩·안전성·장기 수행력을 객관적이고 재현 가능한 지표로 측정하는 표준 시험 체계입니다.", "pattern": r"\bbenchmark(?:ing|s)?\b|벤치마크"},
    {"slug": "rag", "term": "RAG", "korean_name": "검색 증강 생성", "category": "지식·메모리", "definition": "외부 지식 베이스에서 관련 문서를 실시간 검색해 프롬프트에 주입함으로써 환각을 줄이고 최신성을 확보합니다.", "pattern": r"\brag\b|\bretrieval-augmented\b|검색\s*증강"},
    {"slug": "memory", "term": "Agent Memory", "korean_name": "장기 메모리 아키텍처", "category": "지식·메모리", "definition": "에이전트가 과거 상호작용·경험·사실을 구조화해 저장·회상함으로써 장기 과제 일관성을 유지하게 합니다.", "pattern": r"\bmemory\b|\bepisodic\b|장기\s*메모리"},
    {"slug": "moe", "term": "MoE", "korean_name": "전문가 혼합 (Mixture of Experts)", "category": "아키텍처", "definition": "입력 토큰마다 전체 파라미터 중 일부 전문가 서브네트워크만 활성화해 초거대 용량과 빠른 추론을 동시에 달성합니다.", "pattern": r"\bmoe\b|\bmixture of experts\b|전문가\s*혼합"},
    {"slug": "kv-cache", "term": "KV Cache", "korean_name": "키-값 캐시 최적화", "category": "효율·인프라", "definition": "어텐션 연산의 Key/Value 텐서를 재사용하고 압축·오프로딩해 장문 추론 지연 시간과 GPU 메모리를 절감합니다.", "pattern": r"\bkv[- ]cache\b|키-?값\s*캐시"},
    {"slug": "quantization", "term": "Quantization", "korean_name": "모델 양자화", "category": "효율·인프라", "definition": "가중치와 활성값을 FP8·INT4 등 저정밀도로 압축해 정확도 손실을 최소화하면서 추론 속도와 VRAM 효율을 높입니다.", "pattern": r"\bquantization\b|\bfp4\b|\bfp8\b|\bint4\b|양자화"},
    {"slug": "distillation", "term": "Knowledge Distillation", "korean_name": "지식 증류", "category": "효율·인프라", "definition": "대형 교사 모델의 추론 궤적과 출력 분포를 경량 학생 모델로 전이해 저비용 고성능 모델을 구축합니다.", "pattern": r"\bdistillation\b|\bdistill\b|지식\s*증류"},
    {"slug": "lora", "term": "LoRA / PEFT", "korean_name": "저랭크 적응 파인튜닝", "category": "학습", "definition": "원본 가중치를 동결한 채 소규모 저랭크 행렬만 학습해 최소 GPU 자원으로 도메인 특화 성능을 끌어올립니다.", "pattern": r"\blora\b|\bpeft\b|\blow-rank adaptation\b"},
    {"slug": "cot", "term": "Chain-of-Thought", "korean_name": "사고의 사슬 (CoT)", "category": "추론", "definition": "최종 답을 바로 출력하지 않고 중간 추론 단계를 명시적으로 전개하도록 유도해 복합 문제 해결 정확도를 높입니다.", "pattern": r"\bchain-of-thought\b|\bcot\b|사고의\s*사슬"},
    {"slug": "test-time", "term": "Test-Time Compute", "korean_name": "추론 시점 연산 확장", "category": "추론", "definition": "학습 크기를 키우는 대신 답변 생성 시 더 많은 탐색·검증·자기수정 연산을 투입해 지능을 끌어올리는 전략입니다.", "pattern": r"\btest-time\b|\binference-time\b|추론\s*시점"},
    {"slug": "world-model", "term": "World Model", "korean_name": "월드 모델", "category": "로보틱스·3D", "definition": "물리 세계의 역학과 인과관계를 내부 잠재 공간에 시뮬레이션해 미래 상태와 행동 결과를 예측하는 모델입니다.", "pattern": r"\bworld model(?:s)?\b|월드\s*모델"},
    {"slug": "robotics-vla", "term": "Robotics / VLA", "korean_name": "로보틱스 · 비전-언어-행동", "category": "로보틱스·3D", "definition": "시각 인식과 언어 지시를 로봇 관절·제어 액션으로 직접 매핑해 물리 환경 작업을 수행하는 체화 지능(Embodied AI)입니다.", "pattern": r"\brobot(?:ic|ics|s)?\b|\bvla\b|\bembodied\b|로보틱스|체화"},
    {"slug": "3d-gen", "term": "3D & Gaussian Splatting", "korean_name": "3D 생성 · 가우시안 스플래팅", "category": "로보틱스·3D", "definition": "단일/다중 시점 이미지나 텍스트에서 실시간 렌더링 가능한 3D 메시·가우시안 장면을 복원하거나 생성합니다.", "pattern": r"\b3d\b|\bgaussian splatting\b|\bnerf\b|3d\s*생성"},
    {"slug": "video-gen", "term": "Video Understanding & Gen", "korean_name": "비디오 이해 · 생성", "category": "멀티모달", "definition": "시간 축 일관성과 물리적 움직임을 유지하며 긴 영상을 분석하거나 고화질 비디오를 합성하는 연구 영역입니다.", "pattern": r"\bvideo\b|비디오"},
    {"slug": "code-gen", "term": "Code & SWE Agent", "korean_name": "코딩 · 소프트웨어 에이전트", "category": "에이전트", "definition": "저장소 탐색, 패치 작성, 테스트 실행, 디버깅까지 실제 소프트웨어 엔지니어링 파이프라인을 자동화합니다.", "pattern": r"\bcode generation\b|\bcoding agent\b|\bswe-bench\b|\bprogram synthesis\b|코드\s*생성|코딩\s*에이전트"},
    {"slug": "gui-agent", "term": "GUI / Computer-Use Agent", "korean_name": "컴퓨터·GUI 제어 에이전트", "category": "에이전트", "definition": "화면 스크린샷과 접근성 트리를 이해하고 클릭·타이핑·스크롤로 웹·OS 앱을 직접 조작하는 에이전트입니다.", "pattern": r"\bgui\b|\bcomputer[- ]use\b|\bweb agent\b|\bmobile agent\b|gui\s*에이전트"},
    {"slug": "tool-use", "term": "Tool Use / Function Calling", "korean_name": "도구 호출 · MCP 연동", "category": "에이전트", "definition": "언어 모델이 검색엔진, 코드 인터프리터, 데이터베이스, 외부 API를 구조화된 스키마로 호출해 한계를 확장합니다.", "pattern": r"\btool[- ]use\b|\bfunction calling\b|\bmcp\b|도구\s*호출"},
    {"slug": "multi-agent", "term": "Multi-Agent System", "korean_name": "멀티 에이전트 협업", "category": "에이전트", "definition": "역할이 분화된 다수의 에이전트가 토론·검증·분업 프로토콜로 협력해 단일 모델보다 높은 신뢰성을 달성합니다.", "pattern": r"\bmulti-agent\b|멀티\s*에이전트"},
    {"slug": "hallucination", "term": "Hallucination Mitigation", "korean_name": "환각 탐지 · 완화", "category": "정렬", "definition": "근거 없는 사실 생성을 탐지·교정하고 출처 기반 응답과 불확실성 보정(Calibration)을 강화하는 기술입니다.", "pattern": r"\bhallucination(?:s)?\b|환각"},
    {"slug": "safety", "term": "AI Safety & Red-Teaming", "korean_name": "AI 안전 · 레드티밍", "category": "정렬", "definition": "탈옥(Jailbreak)·프롬프트 인젝션·유해 출력을 사전에 공격 테스트하고 가드레일을 설계하는 보안·안전 분야입니다.", "pattern": r"\bsafety\b|\bjailbreak\b|\bred[- ]team\b|\bguardrail\b|안전성|레드티밍"},
    {"slug": "long-context", "term": "Long Context", "korean_name": "초장문 컨텍스트 처리", "category": "아키텍처", "definition": "수십만~수백만 토큰 입력에서도 정보 손실 없이 핵심을 찾아내는 위치 인코딩·희소 어텐션 기법입니다.", "pattern": r"\blong[- ]context\b|장문\s*컨텍스트"},
    {"slug": "attention", "term": "Efficient Attention", "korean_name": "어텐션 메커니즘 혁신", "category": "아키텍처", "definition": "선형·희소·플래시 어텐션 및 상태공간모델(SSM/Mamba)로 시퀀스 길이에 따른 제곱 복잡도 병목을 해소합니다.", "pattern": r"\battention\b|\bflashattention\b|\bmamba\b|\bstate space\b|어텐션"},
    {"slug": "synthetic-data", "term": "Synthetic Data", "korean_name": "합성 학습 데이터", "category": "학습", "definition": "강력한 모델이나 시뮬레이터로 고품질 문제·풀이·궤적 데이터를 생성해 인간 데이터 고갈 문제를 돌파합니다.", "pattern": r"\bsynthetic data\b|\bdata synthesis\b|합성\s*데이터"},
    {"slug": "verification", "term": "Verifier / Reward Model", "korean_name": "검증기 · 보상 모델", "category": "추론", "definition": "모델의 중간 추론 과정(PRM)이나 최종 결과(ORM)의 정오를 채점해 탐색 효율과 정확도를 끌어올립니다.", "pattern": r"\breward model\b|\bverifier\b|\bprocess reward\b|보상\s*모델|검증기"},
    {"slug": "speculative", "term": "Speculative Decoding", "korean_name": "추측 디코딩 가속", "category": "효율·인프라", "definition": "작은 초안 모델이 여러 토큰을 미리 제안하고 대형 모델이 한 번에 병렬 검증해 품질 저하 없이 생성 속도를 2~3배 높입니다.", "pattern": r"\bspeculative decoding\b|추측\s*디코딩"},
    {"slug": "audio-speech", "term": "Audio & Speech AI", "korean_name": "음성 · 오디오 AI", "category": "멀티모달", "definition": "저지연 음성 인식·합성·실시간 대화형 보이스 모델을 통합해 자연스러운 청각 인터페이스를 구현합니다.", "pattern": r"\bspeech\b|\baudio\b|\btts\b|\basr\b|음성\s*인식|오디오"},
    {"slug": "medical-bio", "term": "Medical & Bio AI", "korean_name": "의료 · 바이오 AI", "category": "응용", "definition": "임상 진단, 의료 영상 판독, 단백질·신약 설계 등 생명과학 난제에 특화된 도메인 파운데이션 모델 연구입니다.", "pattern": r"\bmedical\b|\bclinical\b|\bprotein\b|\bdrug discovery\b|의료|임상"},
    {"slug": "scaling", "term": "Scaling Laws", "korean_name": "스케일링 법칙", "category": "아키텍처", "definition": "모델 크기·데이터 양·연산량 증가에 따른 성능 향상을 수학적으로 예측해 최적의 학습 예산 배분을 설계합니다.", "pattern": r"\bscaling law\b|\bscaling\b|스케일링"},
)


def build_best_papers_curation(
    items: list[dict[str, Any]],
    reporting: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministically curate overall Top 20 Hall of Fame and per-topic Top 5 must-reads (0 API calls)."""
    now_dt = datetime.now(timezone.utc)
    cutoff_45d = (now_dt - timedelta(days=45)).strftime("%Y-%m-%d")

    def metrics(provider: str, field: str) -> dict[str, int]:
        data = (reporting or {}).get(provider) or {}
        if data.get("status", "ok") != "ok":
            return {}
        return {pid: int(row.get(field) or 0) for pid, row in (data.get("papers") or {}).items()}

    ga_views = metrics("ga4", "views")
    gsc_clicks = metrics("gsc", "clicks")

    scored: list[tuple[float, dict[str, Any], list[str]]] = []
    for it in items:
        q_score = int((it.get("quality") or {}).get("score", 85))
        score = float(q_score)
        reasons: list[str] = [f"품질 {q_score}점"]
        if it.get("github_url"):
            score += 8.0
            reasons.append("🐙 코드 공개")
        if it.get("institution"):
            score += 7.0
            reasons.append(f"🏛 {it['institution']}")
        if it.get("figure_url"):
            score += 4.0
            reasons.append("📐 Figure")
        views = ga_views.get(it["id"], 0)
        clicks = gsc_clicks.get(it["id"], 0)
        if views > 0 or clicks > 0:
            score += min(8.0, views * 0.6 + clicks * 3.0)
            reasons.append("🔥 독자 인기")
        if str(it.get("published", "")) >= cutoff_45d:
            score += 5.0
            reasons.append("✨ 최신 핵심")
        scored.append((score, it, reasons[:4]))

    scored.sort(key=lambda row: (row[0], str(row[1].get("published", "")), row[1]["id"]), reverse=True)

    # Overall Top 20 with topic diversity cap (max 4 per primary topic)
    overall: list[dict[str, Any]] = []
    topic_cap: dict[str, int] = {}
    for score, it, reasons in scored:
        t = str(it.get("topic", "AI 연구"))
        if topic_cap.get(t, 0) >= 4:
            continue
        topic_cap[t] = topic_cap.get(t, 0) + 1
        overall.append({
            "id": it["id"],
            "rank": len(overall) + 1,
            "score": round(score, 1),
            "topic": t,
            "reasons": reasons,
        })
        if len(overall) >= 20:
            break

    # Per-topic Top 5 for top 8 research axes
    topic_totals: dict[str, int] = {}
    for it in items:
        t = str(it.get("topic", "AI 연구"))
        topic_totals[t] = topic_totals.get(t, 0) + 1
    top_axes = [t for t, _ in sorted(topic_totals.items(), key=lambda kv: (-kv[1], kv[0]))[:8]]

    by_topic: list[dict[str, Any]] = []
    for axis in top_axes:
        axis_entries = []
        for score, it, reasons in scored:
            if it.get("topic") == axis or axis in (it.get("tags") or []):
                axis_entries.append({
                    "id": it["id"],
                    "rank": len(axis_entries) + 1,
                    "score": round(score, 1),
                    "topic": axis,
                    "reasons": reasons,
                })
                if len(axis_entries) >= 5:
                    break
        if axis_entries:
            by_topic.append({"topic": axis, "items": axis_entries})

    return {"overall": overall, "by_topic": by_topic}


def build_research_lab(
    items: list[dict[str, Any]],
    reporting: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build zero-token Research Lab bundle: Best Top 20, Open Code Lab, Tech Lineage, and AI Glossary."""
    now_dt = datetime.now(timezone.utc)
    cutoff_30d = (now_dt - timedelta(days=30)).strftime("%Y-%m-%d")
    total_papers = max(1, len(items))
    recent_30d_total = max(1, sum(1 for it in items if str(it.get("published", "")) >= cutoff_30d))

    # 1. Open Code Lab (papers with verified GitHub URLs)
    code_papers = [it for it in items if it.get("github_url")]
    code_topic_counts: dict[str, int] = {}
    for cp in code_papers:
        t = str(cp.get("topic", "AI 연구"))
        code_topic_counts[t] = code_topic_counts.get(t, 0) + 1
    code_topics = [
        {"topic": t, "count": c}
        for t, c in sorted(code_topic_counts.items(), key=lambda x: (-x[1], x[0]))[:10]
    ]

    # 2. Tech Lineage (chronological monthly evolution by topic + top research institutions)
    topic_groups: dict[str, list[dict[str, Any]]] = {}
    inst_groups: dict[str, list[dict[str, Any]]] = {}
    for it in items:
        topic_groups.setdefault(str(it.get("topic", "AI 연구")), []).append(it)
        inst = str(it.get("institution", "")).strip()
        if inst:
            inst_groups.setdefault(inst, []).append(it)

    lineage_by_topic = []
    for topic, grp in sorted(topic_groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:8]:
        by_month: dict[str, list[dict[str, Any]]] = {}
        for p in grp:
            m = str(p.get("published", ""))[:7]
            if len(m) == 7:
                by_month.setdefault(m, []).append(p)
        months_list = []
        for m in sorted(by_month.keys(), reverse=True)[:6]:
            mp = by_month[m]
            ranked = sorted(
                mp,
                key=lambda x: (
                    1 if x.get("github_url") else 0,
                    1 if x.get("institution") else 0,
                    int((x.get("quality") or {}).get("score", 85)),
                    str(x.get("published", "")),
                ),
                reverse=True,
            )
            months_list.append({
                "month": m,
                "count": len(mp),
                "paper_ids": [p["id"] for p in ranked[:3]],
            })
        lineage_by_topic.append({
            "topic": topic,
            "total": len(grp),
            "months": months_list,
        })

    lineage_by_institution = [
        {
            "institution": inst,
            "count": len(grp),
            "paper_ids": [p["id"] for p in grp[:6]],
        }
        for inst, grp in sorted(inst_groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:12]
    ]

    # 3. Live AI Glossary (curated definitions matched across all 1,800+ papers)
    searchable = [
        (
            it,
            f"{it.get('original_title', '')} {it.get('korean_title', '')} {it.get('korean_subtitle', '')} {' '.join(it.get('tags', []))}".lower(),
        )
        for it in items
    ]
    glossary_entries = []
    for spec in GLOSSARY_CATALOG:
        pat = re.compile(spec["pattern"], re.IGNORECASE)
        matched = [it for it, blob in searchable if pat.search(blob)]
        if len(matched) < 3:
            continue
        recent_cnt = sum(1 for it in matched if str(it.get("published", "")) >= cutoff_30d)
        overall_share = len(matched) / total_papers
        recent_share = recent_cnt / recent_30d_total
        momentum = "rising" if (recent_cnt >= 3 and recent_share >= overall_share * 1.15) else "steady"
        top_matches = sorted(
            matched,
            key=lambda x: (
                str(x.get("published", ""))[:7],
                1 if x.get("github_url") else 0,
                int((x.get("quality") or {}).get("score", 85)),
            ),
            reverse=True,
        )
        glossary_entries.append({
            "slug": spec["slug"],
            "term": spec["term"],
            "korean_name": spec["korean_name"],
            "category": spec["category"],
            "definition": spec["definition"],
            "count": len(matched),
            "recent_30d_count": recent_cnt,
            "momentum": momentum,
            "paper_ids": [p["id"] for p in top_matches[:4]],
        })

    glossary_entries.sort(key=lambda e: (-e["recent_30d_count"], -e["count"], e["term"]))

    return {
        "algorithm_version": "research-lab-v2",
        "generated_at": now_iso(),
        "total_papers": len(items),
        "best_papers": build_best_papers_curation(items, reporting),
        "code_lab": {
            "total": len(code_papers),
            "topics": code_topics,
            "paper_ids": [p["id"] for p in code_papers],
        },
        "lineage": {
            "by_topic": lineage_by_topic,
            "by_institution": lineage_by_institution,
        },
        "glossary": glossary_entries,
    }
