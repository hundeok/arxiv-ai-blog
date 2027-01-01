import metrics from '../metrics-guide.json';
import { track } from './Analytics';
import React, { useState } from 'react';
import { ArrowUpRight, GitCompareArrows, Scale } from 'lucide-react';

function formatKstDate(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso.slice(0, 10);
  return new Intl.DateTimeFormat('ko-KR', {
    timeZone: 'Asia/Seoul',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(d);
}

export default function ShowdownSection({ showdowns = [], papers = [], onSelectPaper }) {
  const [activeIdx, setActiveIdx] = useState(0);
  const paperMap = new Map(papers.map((p) => [p.id, p]));
  const active = showdowns[activeIdx] || null;

  if (!active) return null;

  const paperA = paperMap.get(active.paper_a_id);
  const paperB = paperMap.get(active.paper_b_id);

  return (
    <section id="showdowns" className="showdown-section section-block" aria-labelledby="showdown-heading">
      <div className="section-heading">
        <div>
          <p className="eyebrow"><GitCompareArrows size={14} /> RESEARCH CROSS-CHECK · COMPARATIVE BRIEF</p>
          <h2 id="showdown-heading">논문 대조 분석</h2>
        </div>
        <p>같은 문제를 서로 다른 해법으로 푼 최신 논문 2편을 원문 아키텍처·실험 근거 중심으로 1:1 정밀 대조합니다.</p>
      </div>

      <div className="desk-guides">
        <a href={metrics.path} onClick={()=>track('guide_open',{guide_id:'metrics',placement:'compare'})}>
          <small>비교 읽기 03 · 평가 지표 계산기</small>{metrics.title} ↗
        </a>
      </div>
      <div className="showdown-card">
        <div className="showdown-top-bar">
          <div className="showdown-badges">
            <span className="showdown-badge"><Scale size={14} /> CROSS-CHECK · {active.topic}</span>
            <span className="showdown-date">발행 {formatKstDate(active.generated_at)} · 매주 화/금 자동 발행</span>
          </div>
          {showdowns.length > 1 && (
            <div className="briefing-switcher" aria-label="대조 분석 호수 선택">
              {showdowns.slice(0, 8).map((item, idx) => (
                <button
                  key={item.id}
                  className={idx === activeIdx ? 'active' : ''}
                  onClick={() => setActiveIdx(idx)}
                >
                  #{showdowns.length - idx}
                </button>
              ))}
            </div>
          )}
        </div>

        <h3 className="showdown-title">{active.title}</h3>
        {active.question && <p className="showdown-question">Q. {active.question}</p>}

        {active.shared_keywords?.length > 0 && (
          <div className="showdown-kw-row">
            {active.shared_keywords.map((kw) => <span key={kw}>#{kw}</span>)}
          </div>
        )}

        {/* Side-by-side Paper A vs Paper B Hero Cards */}
        <div className="showdown-vs-grid">
          <div className="showdown-contender contender-a">
            <span className="contender-label">PAPER A</span>
            <h4>{active.paper_a_title}</h4>
            <p>{active.paper_a_pitch}</p>
            {paperA && (
              <button className="contender-open" onClick={() => onSelectPaper?.(paperA)}>
                논문 A 전문 보기 <ArrowUpRight size={14} />
              </button>
            )}
          </div>

          <div className="showdown-vs-pill" aria-hidden="true">VS</div>

          <div className="showdown-contender contender-b">
            <span className="contender-label">PAPER B</span>
            <h4>{active.paper_b_title}</h4>
            <p>{active.paper_b_pitch}</p>
            {paperB && (
              <button className="contender-open" onClick={() => onSelectPaper?.(paperB)}>
                논문 B 전문 보기 <ArrowUpRight size={14} />
              </button>
            )}
          </div>
        </div>

        {/* Comparison Matrix */}
        <div className="showdown-matrix" role="table" aria-label="논문 A 대 논문 B 비교표">
          <div className="matrix-row matrix-head" role="row">
            <div role="columnheader">비교 항목</div>
            <div role="columnheader">PAPER A</div>
            <div role="columnheader">PAPER B</div>
          </div>
          {(active.matrix || []).map((row, idx) => (
            <div className="matrix-row" role="row" key={idx}>
              <div className="matrix-criterion" role="cell">{row.criterion}</div>
              <div role="cell">{row.paper_a}</div>
              <div role="cell">{row.paper_b}</div>
            </div>
          ))}
        </div>

        {/* Practical Verdicts */}
        <div className="showdown-verdicts">
          <div className="verdict-box verdict-a">
            <strong>✅ PAPER A를 선택해야 할 팀</strong>
            <p>{active.verdict_a}</p>
          </div>
          <div className="verdict-box verdict-b">
            <strong>✅ PAPER B를 선택해야 할 팀</strong>
            <p>{active.verdict_b}</p>
          </div>
        </div>

        {active.synthesis && (
          <div className="briefing-outlook" style={{ marginTop: '16px' }}>
            <strong>에디터 종합 판정</strong>
            <p>{active.synthesis}</p>
          </div>
        )}
      </div>
    </section>
  );
}
