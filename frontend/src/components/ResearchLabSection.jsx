import React, { useMemo, useState } from 'react';
import { ArrowUpRight, Award, BookMarked, CheckSquare, Code2, Compass, ExternalLink, Flame, FlaskConical, Newspaper, Search } from 'lucide-react';

const LAB_TABS = [
  { id: 'best', label: '필독 베스트', icon: Award },
  { id: 'code', label: '오픈소스 코드 랩', icon: Code2 },
  { id: 'lineage', label: '기술 계보 · 연표', icon: Compass },
  { id: 'glossary', label: 'AI 개념 도감', icon: BookMarked },
  { id: 'dossier', label: '에디토리얼 특집호', icon: Newspaper },
];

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

export default function ResearchLabSection({ lab, dossiers = [], papers = [], onSelectPaper }) {
  const [activeTab, setActiveTab] = useState('best');
  const [bestTopic, setBestTopic] = useState('전체 Top 20');
  const [codeTopic, setCodeTopic] = useState('전체');
  const [codeLimit, setCodeLimit] = useState(9);
  const [lineageMode, setLineageMode] = useState('topic'); // 'topic' | 'institution'
  const [selectedLineageTopic, setSelectedLineageTopic] = useState(null);
  const [glossaryCategory, setGlossaryCategory] = useState('전체');
  const [glossaryQuery, setGlossaryQuery] = useState('');
  const [activeDossierIdx, setActiveDossierIdx] = useState(0);

  const paperMap = useMemo(() => new Map(papers.map((p) => [p.id, p])), [papers]);

  const codePapers = useMemo(() => {
    const ids = lab?.code_lab?.paper_ids || [];
    const list = ids.map((id) => paperMap.get(id)).filter(Boolean);
    if (codeTopic === '전체') return list;
    return list.filter((p) => p.topic === codeTopic || p.tags?.includes(codeTopic));
  }, [lab, paperMap, codeTopic]);

  const lineageTopics = lab?.lineage?.by_topic || [];
  const activeLineageTopic = useMemo(() => {
    if (!lineageTopics.length) return null;
    if (selectedLineageTopic) {
      return lineageTopics.find((t) => t.topic === selectedLineageTopic) || lineageTopics[0];
    }
    return lineageTopics[0];
  }, [lineageTopics, selectedLineageTopic]);

  const lineageInstitutions = lab?.lineage?.by_institution || [];

  const glossaryList = lab?.glossary || [];
  const glossaryCategories = useMemo(() => {
    const set = new Set();
    glossaryList.forEach((g) => { if (g.category) set.add(g.category); });
    return ['전체', ...Array.from(set)];
  }, [glossaryList]);

  const filteredGlossary = useMemo(() => {
    const q = glossaryQuery.trim().toLowerCase();
    return glossaryList.filter((g) => {
      const catOk = glossaryCategory === '전체' || g.category === glossaryCategory;
      if (!catOk) return false;
      if (!q) return true;
      return `${g.term} ${g.korean_name} ${g.definition} ${g.category}`.toLowerCase().includes(q);
    });
  }, [glossaryList, glossaryCategory, glossaryQuery]);

  const activeDossier = dossiers[activeDossierIdx] || null;

  if (!lab && !dossiers.length) return null;

  const bestOverall = lab?.best_papers?.overall || [];
  const bestByTopic = lab?.best_papers?.by_topic || [];
  const activeBestEntries = useMemo(() => {
    if (bestTopic === '전체 Top 20') return bestOverall;
    const found = bestByTopic.find((g) => g.topic === bestTopic);
    return found?.items || bestOverall;
  }, [bestOverall, bestByTopic, bestTopic]);

  const tabCount = (id) => {
    if (id === 'best') return `Top ${bestOverall.length || 20}`;
    if (id === 'code') return `${lab?.code_lab?.total || 0}`;
    if (id === 'lineage') return `${lineageTopics.length}축`;
    if (id === 'glossary') return `${glossaryList.length}`;
    if (id === 'dossier') return `${dossiers.length}호`;
    return '';
  };

  return (
    <section id="lab" className="lab-section section-block" aria-labelledby="lab-heading">
      <div className="section-heading">
        <div>
          <p className="eyebrow"><FlaskConical size={14} /> RESEARCH LAB · 5-IN-1 CURATED STUDIO</p>
          <h2 id="lab-heading">리서치 랩</h2>
        </div>
        <p>축적된 {(lab?.total_papers || papers.length).toLocaleString()}편의 연구 데이터를 필독 베스트 Top 20 · 코드 랩 · 기술 진화 연표 · 개념 도감 · 특집 리포트 5가지 스튜디오로 재가공해 제공합니다.</p>
      </div>

      {/* 5-Studio Segmented Switcher */}
      <div className="lab-studio-tabs" role="tablist" aria-label="리서치 랩 스튜디오">
        {LAB_TABS.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              role="tab"
              aria-selected={active}
              className={`lab-tab-btn ${active ? 'active' : ''}`}
              onClick={() => setActiveTab(tab.id)}
            >
              <Icon size={16} />
              <span>{tab.label}</span>
              <em>{tabCount(tab.id)}</em>
            </button>
          );
        })}
      </div>

      <div className="lab-studio-stage">
        {/* STUDIO 0: HALL OF FAME BEST TOP 20 */}
        {activeTab === 'best' && (
          <div className="lab-panel">
            <div className="lab-panel-intro">
              <div>
                <p className="eyebrow">HALL OF FAME · QUALITY + CODE + LAB + FIGURE CURATION</p>
                <h3>분야별 필독 베스트 논문 {bestTopic === '전체 Top 20' ? 'Top 20' : `· ${bestTopic} Top 5`}</h3>
              </div>
              <div className="lab-pill-row">
                <button
                  className={bestTopic === '전체 Top 20' ? 'active' : ''}
                  onClick={() => setBestTopic('전체 Top 20')}
                >
                  전체 Top 20
                </button>
                {bestByTopic.map((g) => (
                  <button
                    key={g.topic}
                    className={bestTopic === g.topic ? 'active' : ''}
                    onClick={() => setBestTopic(g.topic)}
                  >
                    {g.topic} <span>Top {g.items.length}</span>
                  </button>
                ))}
              </div>
            </div>

            <div className="best-papers-grid">
              {activeBestEntries.map((entry) => {
                const paper = paperMap.get(entry.id);
                if (!paper) return null;
                return (
                  <article key={`${bestTopic}-${entry.id}`} className="best-paper-card">
                    <div className="best-paper-head">
                      <span className={`best-rank-badge ${entry.rank <= 3 ? `rank-${entry.rank}` : ''}`}>
                        #{String(entry.rank).padStart(2, '0')}
                      </span>
                      <span className="code-lab-topic">{paper.topic}</span>
                      <time>{paper.published}</time>
                    </div>
                    <h4>{paper.korean_title}</h4>
                    <p>{paper.korean_subtitle}</p>
                    <div className="best-reasons-row">
                      {(entry.reasons || []).map((r, i) => <span key={i}>{r}</span>)}
                    </div>
                    <div className="code-lab-actions">
                      {paper.github_url && (
                        <a className="code-gh-btn" href={paper.github_url} target="_blank" rel="noopener noreferrer">
                          🐙 코드 <ExternalLink size={12} />
                        </a>
                      )}
                      <button className="code-read-btn" onClick={() => onSelectPaper?.(paper)}>
                        해설 읽기 <ArrowUpRight size={14} />
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          </div>
        )}
        {/* STUDIO 1: OPEN CODE LAB */}
        {activeTab === 'code' && (
          <div className="lab-panel">
            <div className="lab-panel-intro">
              <div>
                <p className="eyebrow">OPEN CODE LAB · ZERO-TOKEN CURATION</p>
                <h3>바로 써먹는 오픈소스 AI 코드 랩</h3>
              </div>
              <div className="lab-pill-row">
                <button
                  className={codeTopic === '전체' ? 'active' : ''}
                  onClick={() => { setCodeTopic('전체'); setCodeLimit(9); }}
                >
                  전체 <span>{lab?.code_lab?.total || 0}</span>
                </button>
                {(lab?.code_lab?.topics || []).slice(0, 7).map((t) => (
                  <button
                    key={t.topic}
                    className={codeTopic === t.topic ? 'active' : ''}
                    onClick={() => { setCodeTopic(t.topic); setCodeLimit(9); }}
                  >
                    {t.topic} <span>{t.count}</span>
                  </button>
                ))}
              </div>
            </div>

            <div className="code-lab-grid">
              {codePapers.slice(0, codeLimit).map((paper) => (
                <article key={paper.id} className="code-lab-card">
                  <div className="code-lab-meta">
                    <span className="code-lab-topic">{paper.topic}</span>
                    {paper.institution && <span className="code-lab-inst">🏛 {paper.institution}</span>}
                    <time>{paper.published}</time>
                  </div>
                  <h4>{paper.korean_title}</h4>
                  <p>{paper.lens?.eng || paper.korean_subtitle}</p>
                  <div className="code-lab-actions">
                    <a className="code-gh-btn" href={paper.github_url} target="_blank" rel="noopener noreferrer">
                      🐙 GitHub 코드 <ExternalLink size={13} />
                    </a>
                    <button className="code-read-btn" onClick={() => onSelectPaper?.(paper)}>
                      해설 읽기 <ArrowUpRight size={14} />
                    </button>
                  </div>
                </article>
              ))}
            </div>

            {codePapers.length > codeLimit && (
              <div className="load-more-wrap">
                <button className="secondary-button" onClick={() => setCodeLimit((n) => n + 9)}>
                  코드 공개 논문 더 보기 (+{Math.min(9, codePapers.length - codeLimit)}편 · 남은 {codePapers.length - codeLimit}편)
                </button>
              </div>
            )}
          </div>
        )}

        {/* STUDIO 2: TECH LINEAGE & LAB TRACKER */}
        {activeTab === 'lineage' && (
          <div className="lab-panel">
            <div className="lab-panel-intro">
              <div>
                <p className="eyebrow">TECH LINEAGE · CHRONOLOGICAL EVOLUTION</p>
                <h3>{lineageMode === 'topic' ? '연구 축별 기술 진화 연표' : '글로벌 주요 연구소 트래커'}</h3>
              </div>
              <div className="lab-mode-toggle">
                <button className={lineageMode === 'topic' ? 'active' : ''} onClick={() => setLineageMode('topic')}>분야별 연표</button>
                <button className={lineageMode === 'institution' ? 'active' : ''} onClick={() => setLineageMode('institution')}>주요 기관 ({lineageInstitutions.length})</button>
              </div>
            </div>

            {lineageMode === 'topic' ? (
              <>
                <div className="lab-pill-row" style={{ marginBottom: '22px' }}>
                  {lineageTopics.map((item) => (
                    <button
                      key={item.topic}
                      className={activeLineageTopic?.topic === item.topic ? 'active' : ''}
                      onClick={() => setSelectedLineageTopic(item.topic)}
                    >
                      {item.topic} <span>{item.total}</span>
                    </button>
                  ))}
                </div>

                {activeLineageTopic && (
                  <div className="lineage-timeline">
                    {activeLineageTopic.months.map((m) => (
                      <div key={m.month} className="lineage-month-row">
                        <div className="lineage-month-marker">
                          <strong>{m.month}</strong>
                          <span>{m.count}편 발행</span>
                        </div>
                        <div className="lineage-month-cards">
                          {m.paper_ids.map((pid) => {
                            const p = paperMap.get(pid);
                            if (!p) return null;
                            return (
                              <button key={pid} className="lineage-paper-btn" onClick={() => onSelectPaper?.(p)}>
                                <div className="lineage-paper-top">
                                  <span>{p.published}</span>
                                  {p.institution && <em>🏛 {p.institution}</em>}
                                  {p.github_url && <em className="code-tag">🐙 코드</em>}
                                </div>
                                <strong>{p.korean_title}</strong>
                                <p>{p.korean_subtitle}</p>
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </>
            ) : (
              <div className="inst-tracker-grid">
                {lineageInstitutions.map((inst) => (
                  <article key={inst.institution} className="inst-card">
                    <div className="inst-card-head">
                      <strong>🏛 {inst.institution}</strong>
                      <span>{inst.count}편</span>
                    </div>
                    <div className="inst-paper-list">
                      {inst.paper_ids.slice(0, 4).map((pid) => {
                        const p = paperMap.get(pid);
                        if (!p) return null;
                        return (
                          <button key={pid} onClick={() => onSelectPaper?.(p)}>
                            <span>{p.korean_title}</span>
                            <ArrowUpRight size={13} />
                          </button>
                        );
                      })}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </div>
        )}

        {/* STUDIO 3: LIVE AI GLOSSARY */}
        {activeTab === 'glossary' && (
          <div className="lab-panel">
            <div className="lab-panel-intro">
              <div>
                <p className="eyebrow">LIVING AI GLOSSARY · {glossaryList.length} CORE CONCEPTS</p>
                <h3>살아있는 AI 핵심 개념 도감</h3>
              </div>
              <label className="lab-search-input">
                <Search size={15} />
                <input
                  value={glossaryQuery}
                  onChange={(e) => setGlossaryQuery(e.target.value)}
                  placeholder="예: GRPO, RAG, VLM, World Model..."
                  aria-label="AI 개념 검색"
                />
              </label>
            </div>

            <div className="lab-pill-row" style={{ marginBottom: '20px' }}>
              {glossaryCategories.map((cat) => (
                <button
                  key={cat}
                  className={glossaryCategory === cat ? 'active' : ''}
                  onClick={() => setGlossaryCategory(cat)}
                >
                  {cat}
                </button>
              ))}
            </div>

            <div className="glossary-grid">
              {filteredGlossary.map((entry) => (
                <article key={entry.slug} className="glossary-card">
                  <div className="glossary-top">
                    <span className="glossary-cat">{entry.category}</span>
                    <div className="glossary-stats">
                      {entry.momentum === 'rising' && (
                        <span className="glossary-rising"><Flame size={11} /> 급상승</span>
                      )}
                      <em>{entry.count.toLocaleString()}편</em>
                    </div>
                  </div>
                  <h4>{entry.term}</h4>
                  <p className="glossary-ko">{entry.korean_name}</p>
                  <p className="glossary-def">{entry.definition}</p>
                  <div className="glossary-links">
                    {(entry.paper_ids || []).slice(0, 2).map((pid) => {
                      const p = paperMap.get(pid);
                      if (!p) return null;
                      return (
                        <button key={pid} onClick={() => onSelectPaper?.(p)}>
                          <span>{p.korean_title}</span>
                          <ArrowUpRight size={13} />
                        </button>
                      );
                    })}
                  </div>
                </article>
              ))}
            </div>
          </div>
        )}

        {/* STUDIO 4: EDITORIAL DEEP DOSSIER */}
        {activeTab === 'dossier' && (
          <div className="lab-panel">
            {activeDossier ? (
              <div className="dossier-cover">
                <div className="showdown-top-bar">
                  <div className="showdown-badges">
                    <span className="briefing-badge"><Newspaper size={14} /> DEEP DOSSIER · ISSUE #{String(activeDossier.issue_no || 1).padStart(2, '0')} · {activeDossier.topic}</span>
                    <span className="showdown-date">발행 {formatKstDate(activeDossier.generated_at)} · 수록 {activeDossier.paper_count}편 · 격주 자동 발행</span>
                  </div>
                  {dossiers.length > 1 && (
                    <div className="briefing-switcher" aria-label="특집호 선택">
                      {dossiers.map((d, idx) => (
                        <button
                          key={d.id}
                          className={idx === activeDossierIdx ? 'active' : ''}
                          onClick={() => setActiveDossierIdx(idx)}
                          title={`${d.topic}: ${d.title}`}
                        >
                          #{d.issue_no || dossiers.length - idx} {d.topic}
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                <h3 className="dossier-title">{activeDossier.title}</h3>
                {activeDossier.subtitle && <p className="dossier-subtitle">{activeDossier.subtitle}</p>}
                {activeDossier.executive_summary && (
                  <div className="dossier-exec">{activeDossier.executive_summary}</div>
                )}

                <div className="briefing-themes">
                  {(activeDossier.three_shifts || []).map((shift, idx) => (
                    <article key={idx} className="briefing-theme-card">
                      <span>SHIFT 0{idx + 1}</span>
                      <h4>{shift.title}</h4>
                      <p>{shift.detail}</p>
                      <div className="briefing-paper-chips">
                        {(shift.paper_ids || []).map((pid) => {
                          const target = paperMap.get(pid);
                          if (!target) return null;
                          return (
                            <button key={pid} onClick={() => onSelectPaper?.(target)}>
                              <span>{target.korean_title}</span>
                              <ArrowUpRight size={13} />
                            </button>
                          );
                        })}
                      </div>
                    </article>
                  ))}
                </div>

                <div className="dossier-bottom-grid">
                  {activeDossier.adoption_checklist?.length > 0 && (
                    <div className="dossier-checklist">
                      <p className="eyebrow"><CheckSquare size={14} /> ENGINEERING ADOPTION CHECKLIST</p>
                      <h4>실무 팀 도입 체크리스트</h4>
                      <ul>
                        {activeDossier.adoption_checklist.map((item, idx) => (
                          <li key={idx}><span>0{idx + 1}</span><p>{item}</p></li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {activeDossier.reading_course?.length > 0 && (
                    <div className="dossier-course">
                      <p className="eyebrow">CURATED READING COURSE</p>
                      <h4>입문 → 최전선 4단계 필독 코스</h4>
                      <div className="dossier-course-list">
                        {activeDossier.reading_course.map((step, idx) => {
                          const target = paperMap.get(step.paper_id);
                          if (!target) return null;
                          return (
                            <button key={idx} onClick={() => onSelectPaper?.(target)}>
                              <span className="course-step-pill">{step.step_label}</span>
                              <strong>{target.korean_title}</strong>
                              <p>{step.note}</p>
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            ) : (
              <div className="briefing-empty">
                <strong>첫 번째 에디토리얼 특집 리포트를 준비 중입니다</strong>
                <p>매월 1일·15일, 가장 뜨거운 AI 주제 1개를 선정해 6~8편의 핵심 논문을 한 권의 특집 리포트로 엮어 자동 발행합니다.</p>
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
