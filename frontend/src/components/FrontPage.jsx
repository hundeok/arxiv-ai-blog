import metrics from '../metrics-guide.json';
import React from 'react';
import { ArrowUpRight, Search } from 'lucide-react';
import { movements, pages } from '../desk';
import PaperCard from './PaperCard';
import { track } from './Analytics';

export function Radar({ insights }) {
  const rows = movements(insights).slice(0, 5);
  const max = Math.max(1, ...rows.map(r => Math.abs(r.period_delta_pct)));
  return <aside className="pulse-panel">
    <div className="folio">RESEARCH RADAR <span>30D</span></div>
    <h2>연구 비중 변화</h2>
    <p>수록 논문 기준 · 최근 30일 vs 직전 30일</p>
    {rows.length ? rows.map(({topic,period_delta_pct: delta}) =>
      <a key={topic} href={'/archive/?subject=' + encodeURIComponent(topic)} onClick={() => track('radar_open', { topic })}>
        <strong>{topic}</strong>
        <span className="delta" aria-hidden="true"><i style={{
          width: Math.abs(delta) / max * 50 + '%', [delta < 0 ? 'right' : 'left']: '50%',
          background: delta < 0 ? 'var(--blue)' : 'var(--pink)'
        }}/></span>
        <b>{delta > 0 ? '+' : ''}{delta}%p</b>
      </a>) : <p>비교 가능한 주제가 아직 없습니다.</p>}
    <a className="pulse-more" href="/insights/">표본과 전체 흐름 보기 ↗</a>
  </aside>;
}

export default function FrontPage({papers, insights, briefing, comparison, total, pending}) {
  const [lead, ...rest] = papers;
  return <div className="front">
    <div className="edition">
      <span>한국어 AI 논문 해설 · <b>{total.toLocaleString('ko-KR')}편</b></span>
      <a href="/archive/"><Search size={16}/>제목 · 저자 · 기관 검색</a>
    </div>
    <div className="spread">
      {lead ? <article className="lead-story">
        <div className="folio"><span>최신 연구 / {lead.topic}</span><time>원논문 {lead.published}</time></div>
        <h1><a href={'/papers/' + lead.id} onClick={() => track('paper_open', {paper_id:lead.id, placement:'lead'})}>{lead.korean_title}</a></h1>
        <p>{lead.korean_subtitle}</p>
        <a className="primary-button" href={'/papers/' + lead.id} onClick={() => track('paper_open', {paper_id:lead.id, placement:'lead'})}>핵심과 한계 읽기 <ArrowUpRight size={18}/></a>
      </article> : pending}
      <Radar insights={insights}/>
    </div>
    <div className="section-line" id="latest"><h2>최근 발표된 연구</h2><a href="/archive/">전체 해설 ↗</a></div>
    <div className="paper-grid">{rest.slice(0,3).map(p => <PaperCard key={p.id} paper={p} onClick={paper => {track("paper_open", {paper_id:paper.id, placement:"latest"}); window.location.assign("/papers/" + paper.id);}}/>)}</div>
    <div className="section-line"><h2>함께 읽는 논문</h2></div>
    <div className="desk-guides highlights">
      {briefing && <a href="/insights/"><small>주간 브리핑 · {briefing.week_id}</small>{briefing.headline} ↗</a>}
      {comparison && <a href="/compare/"><small>대조 분석 · {comparison.topic}</small>{comparison.title} ↗</a>}
    </div>
    <nav className="desk-guides" aria-label="비교 읽기">
      <a href={metrics.path} onClick={()=>track('guide_open',{guide_id:'metrics',placement:'home'})}><small>03 · 평가 지표 계산기</small>{metrics.title} ↗</a>
      <a href="/guides/retrieval/"><small>01 · 검색 평가</small>검색 점수가 오르면 답변도 좋아질까? ↗</a>
      <a href="/guides/efficiency/"><small>02 · 추론 비용</small>긴 문맥, 어디서 줄여야 더 빨라질까? ↗</a>
    </nav>
    <div className="section-line"><h2>리서치 랩</h2></div>
    <nav className="desk-guides" aria-label="주제별 심층 읽기">
      <a href="/tools/"><small>직접 계산하기</small>AI 연구 도구함 ↗</a>
      <a href="/topics/self-correction/"><small>LLM 자기수정</small>답을 고치면 더 정확해질까? ↗</a>
      <a href="/topics/long-context/"><small>긴 문맥 처리</small>속도와 캐시 품질을 따로 재는 법 ↗</a>
      <a href="/topics/agent-evaluation/"><small>에이전트 평가</small>선택 오류인가, 전달 실패인가? ↗</a>
    </nav>
    <nav className="studio-index">{Object.entries(pages).filter(([path])=>path.startsWith('/lab/')).map(([path,[label,title]],i)=>
      <a key={path} href={path}><small>0{i+1} / {i ? label : '필독 베스트'}</small>{title} ↗</a>)}</nav>
  </div>;
}
