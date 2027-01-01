import React, { useState } from 'react';
import { ArrowUpRight, BarChart3, Flame, Sparkles, TrendingDown, TrendingUp } from 'lucide-react';

function formatPublishedKST(iso) {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  return new Intl.DateTimeFormat('ko-KR', {
    timeZone: 'Asia/Seoul',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    weekday: 'short',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(date) + ' KST';
}

export default function InsightsSection({ insights, briefings = [], papers = [], onSelectPaper, onSelectTopic, onSelectKeyword }) {
  const [briefingIndex, setBriefingIndex] = useState(0);
  const paperById = new Map(papers.map((paper) => [paper.id, paper]));
  const activeBriefing = briefings[briefingIndex] || null;
  const overview = insights?.overview;
  const topics = (insights?.topic_distribution || []).slice(0, 8);
  const keywords = insights?.hot_keywords || [];
  const picks = (insights?.editorial_picks || []).slice(0, 6);
  const performance = insights?.performance;
  const gaReady = performance?.ga4_status === 'ok';
  const searchReady = performance?.gsc_status === 'ok';
  const metric = (ready, value, unit = '') =>
    ready && Number.isFinite(value) ? value.toLocaleString('ko-KR') + unit : '—';
  const popularPapers = performance?.popular_papers || [];
  const monthly = insights?.monthly_velocity || [];
  const maxMonthCount = Math.max(1, ...monthly.map((m) => m.count));

  if (!insights && !activeBriefing) return null;

  return (
    <section id="insights" className="insights-section section-block" aria-labelledby="insights-heading">
      <div className="section-heading">
        <div>
          <p className="eyebrow"><BarChart3 size={14} /> RESEARCH INSIGHTS &amp; WEEKLY BRIEFING</p>
          <h2 id="insights-heading">인사이트 &amp; 주간 브리핑</h2>
        </div>
        <p>아카이브 전체의 주제 흐름은 결정론적 집계로, 주간 핵심 흐름과 논문 간 연결은 주 1회 에디토리얼 브리핑으로 정리합니다.</p>
      </div>

      {/* Weekly AI Editorial Briefing */}
      <div className="briefing-card">
        <div className="briefing-card-top">
          <span className="briefing-badge"><Sparkles size={14} /> WEEKLY EDITORIAL BRIEFING</span>
          {briefings.length > 1 && (
            <div className="briefing-switcher" aria-label="주차 선택">
              {briefings.slice(0, 6).map((item, idx) => (
                <button
                  key={item.week_id}
                  className={idx === briefingIndex ? 'active' : ''}
                  onClick={() => setBriefingIndex(idx)}
                >
                  {item.week_id}
                </button>
              ))}
            </div>
          )}
        </div>

        {activeBriefing ? (
          <>
            <div className="briefing-header">
              <div>
                <p className="briefing-period">
                  <strong>{activeBriefing.week_id}</strong>
                  {activeBriefing.generated_at ? ` · 발행 ${formatPublishedKST(activeBriefing.generated_at)}` : ''}
                  {' · 매주 월요일 자동 발행'}
                </p>
                <p className="briefing-period" style={{ opacity: 0.78, marginTop: '2px' }}>
                  수록 논문 기간 {activeBriefing.period_start} ~ {activeBriefing.period_end} · 대표 논문 {activeBriefing.paper_count}편 종합
                </p>
                <h3>{activeBriefing.headline}</h3>
                <p className="briefing-deck">{activeBriefing.deck}</p>
              </div>
            </div>

            <div className="briefing-themes">
              {(activeBriefing.themes || []).map((theme, idx) => (
                <article key={idx} className="briefing-theme-card">
                  <span>TREND 0{idx + 1}</span>
                  <h4>{theme.title}</h4>
                  <p>{theme.summary}</p>
                  {theme.paper_ids?.length > 0 && (
                    <div className="briefing-paper-chips">
                      {theme.paper_ids.map((pid) => {
                        const target = paperById.get(pid);
                        if (!target) return null;
                        return (
                          <button key={pid} onClick={() => onSelectPaper?.(target)}>
                            {target.korean_title} <ArrowUpRight size={13} />
                          </button>
                        );
                      })}
                    </div>
                  )}
                </article>
              ))}
            </div>

            {activeBriefing.must_reads?.length > 0 && (
              <div className="briefing-must-reads">
                <p className="eyebrow">EDITOR&apos;S MUST-READS</p>
                <div className="must-read-grid">
                  {activeBriefing.must_reads.map((pick, idx) => {
                    const target = paperById.get(pick.paper_id);
                    if (!target) return null;
                    return (
                      <button key={pick.paper_id} className="must-read-item" onClick={() => onSelectPaper?.(target)}>
                        <span>0{idx + 1} · {target.topic}</span>
                        <strong>{target.korean_title}</strong>
                        <p>{pick.why}</p>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {activeBriefing.outlook && (
              <div className="briefing-outlook">
                <strong>실무 시사점</strong>
                <p>{activeBriefing.outlook}</p>
              </div>
            )}
          </>
        ) : (
          <div className="briefing-empty">
            <strong>첫 번째 주간 AI 연구 브리핑을 준비 중입니다.</strong>
            <p>매주 월요일 오전 9시(KST)마다 한 주간의 핵심 논문을 엮어 3대 트렌드와 필독 논문을 자동 발행합니다.</p>
          </div>
        )}
      </div>

      {/* Deterministic Archive Insights (0 API calls) */}
      {overview && (
        <div className="insights-grid">
          <div className="insights-panel">
            <div className="insights-panel-head">
              <p className="eyebrow">TOPIC MOMENTUM</p>
              <h3>주제 비중 &amp; 최근 흐름</h3>
            </div>
            <div className="insight-kpis">
              <div><strong>{overview.total_papers.toLocaleString()}</strong><span>누적 논문</span></div>
              <div><strong>{overview.ready_ratio}%</strong><span>형식 검사 통과</span></div>
              <div><strong>{overview.average_quality}</strong><span>평균 형식 점수 / 90</span></div>
              <div><strong>{overview.recent_30d_count}</strong><span>30일 내 원논문</span></div>
            </div>
            <p>누적 분포 · 증감은 수록 논문의 원문 발표일 기준 최근 30일과 직전 30일의 비중 차이입니다.
              {Number.isInteger(overview.previous_30d_count) && <> (최근 {overview.recent_30d_count}편 / 직전 {overview.previous_30d_count}편)</>}
              {' '}표본이 작거나 비교 자료가 없으면 증감을 생략합니다.</p>
            <div className="topic-bars">
              {topics.map((item) => (
                <button key={item.topic} className="topic-bar-row" onClick={() => onSelectTopic?.(item.topic)}>
                  <div className="topic-bar-meta">
                    <strong>{item.topic}</strong>
                    <span>
                      {item.count}편 ({item.share_pct}%)
                      {Number.isFinite(item.period_delta_pct) && item.period_delta_pct !== 0 && (
                        <em className={item.period_delta_pct > 0 ? 'up' : 'down'}>
                          {item.period_delta_pct > 0 ? <TrendingUp size={12} /> : <TrendingDown size={12} />}
                          {`${item.period_delta_pct > 0 ? '+' : ''}${item.period_delta_pct}%p`}
                        </em>
                      )}
                    </span>
                  </div>
                  <div className="topic-bar-track">
                    <div className="topic-bar-fill" style={{ width: `${Math.max(4, item.share_pct)}%` }} />
                  </div>
                </button>
              ))}
            </div>
          </div>

          <div className="insights-panel">
            <div className="insights-panel-head">
              <p className="eyebrow"><Flame size={13} /> EMERGING SIGNALS</p>
              <h3>최근 급상승 키워드 &amp; 월별 추이</h3>
            </div>

            {keywords.length > 0 && (
              <div className="keyword-cloud">
                {keywords.map((kw) => (
                  <button key={kw.keyword} onClick={() => onSelectKeyword?.(kw.keyword)}>
                    #{kw.keyword} <span>{kw.count}</span>
                  </button>
                ))}
              </div>
            )}

            {monthly.length > 0 && (
              <div className="monthly-bars" aria-label="월별 발행 추이">
                {monthly.map((m) => (
                  <div key={m.month} className="monthly-col">
                    <span className="monthly-count">{m.count}</span>
                    <div className="monthly-bar-wrap">
                      <div className="monthly-bar" style={{ height: `${Math.max(8, Math.round((m.count / maxMonthCount) * 100))}%` }} />
                    </div>
                    <span className="monthly-label">{m.month.slice(2)}</span>
                  </div>
                ))}
              </div>
            )}

            {picks.length > 0 && (
              <div className="editorial-picks">
                <p className="eyebrow">CURATED CANDIDATES</p>
                <div className="editorial-pick-list">
                  {picks.map((pick) => {
                    const target = paperById.get(pick.id);
                    if (!target) return null;
                    return (
                      <button key={pick.id} onClick={() => onSelectPaper?.(target)}>
                        <div>
                          <span>{pick.reasons?.slice(0, 3).join(' · ') || pick.topic}</span>
                          <strong>{pick.title}</strong>
                        </div>
                        <ArrowUpRight size={16} />
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {performance && (
              <div className="editorial-picks" style={{ marginTop: '18px' }}>
                <p className="eyebrow">READER &amp; SEARCH SIGNALS</p>
                <p>GA4 · {gaReady ? (performance.ga4_scope === 'site_complete_days' ? '전일까지 ' + performance.window_days + '일' : '상위 250경로') : '집계 미확인'} · 마지막 수집 {formatPublishedKST(performance.ga4_collected_at) || '미확인'}</p>
                <p>검색 · {searchReady && performance.gsc_start_date && performance.gsc_end_date ? performance.gsc_start_date + ' ~ ' + performance.gsc_end_date : searchReady ? performance.window_days + '일' : '집계 미확인'} · 마지막 수집 {formatPublishedKST(performance.gsc_collected_at) || '미확인'}</p>
                {(!gaReady || !searchReady) && <p>갱신하지 못한 지표는 순위에서 제외했습니다.</p>}
                <div className="insight-kpis" style={{ marginTop: '10px', marginBottom: '12px' }}>
                  <div><strong>{metric(gaReady, performance.site_28d?.page_views)}</strong><span>{performance.ga4_scope === 'site_complete_days' ? '사이트 조회' : '수집 경로 조회'}</span></div>
                  <div><strong>{metric(gaReady, performance.site_28d?.engagement_rate_pct, '%')}</strong><span>참여율</span></div>
                  <div><strong>{metric(searchReady, performance.site_28d?.search_clicks)}</strong><span>검색 클릭</span></div>
                  <div><strong>{metric(searchReady, performance.site_28d?.search_impressions)}</strong><span>검색 노출</span></div>
                </div>
                {popularPapers.length > 0 && (
                  <div className="editorial-pick-list">
                    {popularPapers.map((pop) => {
                      const target = paperById.get(pop.id);
                      if (!target) return null;
                      return (
                        <button key={pop.id} onClick={() => onSelectPaper?.(target)}>
                          <div>
                            <span>{pop.topic} · 조회 {metric(gaReady && pop.has_ga4_row !== false, pop.views)} · 검색 클릭 {metric(searchReady && pop.has_gsc_row !== false, pop.clicks)}</span>
                            <strong>{pop.title}</strong>
                          </div>
                          <ArrowUpRight size={16} />
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
