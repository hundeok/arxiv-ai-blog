import React, { useState } from 'react';
import { movements } from '../desk';
import { track } from './Analytics';

function Period({ period, name, topic, papers }) {
  const ids = period.by_topic[topic] || [];
  const share = period.size ? (100 * ids.length / period.size).toFixed(1) + '%' : '—';
  const entries = ids.map(id => papers.get(id)).filter(Boolean);
  return <div className="period">
    <small>{name} · {period.start} ~ {period.end}</small>
    <h4>{ids.length}편 / {period.size}편 <b>{share}</b></h4>
    <div className="fraction" aria-hidden="true"><i style={{width: period.size ? share : '0%'}}/></div>
    {!ids.length && <p>이 기간에 수록된 논문이 없습니다.</p>}
    {entries.length < ids.length && <p>일부 해설을 표시할 수 없습니다.</p>}
    <ol>{entries.map(p => <li key={p.id}>
      <a href={'/papers/' + p.id} onClick={() => track('evidence_open', {paper_id:p.id, topic, period_start:period.start})}>
        <time>{p.published.slice(5)}</time> {p.korean_title}
      </a>
    </li>)}</ol>
  </div>;
}

export default function EvidenceRadar({ insights, papers }) {
  const [selected, select] = useState('');
  const windows = insights?.comparison_windows;
  const topics = movements(insights);
  if (!windows?.recent?.by_topic || !windows.previous?.by_topic || !topics.length) return null;
  const row = topics.find(t=>t.topic===selected) || topics[0];
  const {topic,period_delta_pct: delta,previous_count: before,recent_count: after} = row;
  const direction = delta > 0 ? '상승' : delta < 0 ? '하락' : '변동 없음';
  return <section className="evidence" aria-label="주제별 근거 논문">
    <div className="folio">RESEARCH RADAR <span>30일 비교</span></div>
    <h3>어떤 논문이 이 변화를 만들었을까?</h3>
    <p>원논문 발표일(UTC) 기준으로 이 아카이브의 대표 주제 하나씩만 셉니다. 전체 AI 연구량을 뜻하지 않습니다.</p>
    <div className="evidence-tabs">{topics.map(t=>
      <button key={t.topic} aria-pressed={topic===t.topic} onClick={() => {
        select(t.topic); track('evidence_topic', {topic:t.topic});
      }}>{t.topic} {t.period_delta_pct > 0 ? '+' : ''}{t.period_delta_pct}%p</button>)}</div>
    <div key={topic}>
      <p className="change-line" aria-live="polite"><strong>{topic} · {before}편 → {after}편</strong>
        {delta ? '비중 ' + Math.abs(delta) + '%p ' + direction : '비중 변동 없음'}
      </p>
      {(after-before)*delta < 0 && <p>논문 수와 비중의 방향이 다릅니다. 두 기간의 전체 수록 편수가 다르기 때문입니다.</p>}
      <div className="periods">
        <Period name="최근 30일" period={windows.recent} topic={topic} papers={papers}/>
        <Period name="직전 30일" period={windows.previous} topic={topic} papers={papers}/>
      </div>
    </div>
    <small>두 기간 각각 30편 이상, 해당 주제 합계 5편 이상만 표시합니다. 반올림 전 비중으로 차이를 계산합니다. 수록 지연과 분류 변경에 따라 수치가 달라질 수 있습니다.</small>
  </section>;
}
