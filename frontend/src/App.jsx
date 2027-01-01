import React, { useState, useEffect, useMemo, lazy, Suspense } from 'react';
import { Analytics as VercelAnalytics } from '@vercel/analytics/react';
import { ArrowDown, ArrowUpRight, BookOpen, Menu, Moon, Search, Sparkles, Sun, X } from 'lucide-react';
import PaperCard from './components/PaperCard';
import SystemStatus from './components/SystemStatus';
import ArchiveMode from './components/ArchiveMode';
import TrendingTicker from './components/TrendingTicker';
import InsightsSection from './components/InsightsSection';
import ShowdownSection from './components/ShowdownSection';
import ResearchLabSection from './components/ResearchLabSection';
import PlatformHubFooter from './components/PlatformHubFooter';
import Analytics, { track } from './components/Analytics';

const MarkdownViewer = lazy(() => import('./components/MarkdownViewer'));
import { archiveReader, PAGE_SIZE } from './archive';

const ROLE_LENSES = [
  { id: 'all', label: '전체 관점' },
  { id: 'eng', label: '💻 엔지니어' },
  { id: 'pm', label: '🚀 PM·창업가' },
  { id: 'researcher', label: '🎓 연구자' },
];

function scrollTo(id) {
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function parseRouteId(pathname, search) {
  const params = new URLSearchParams(search);
  const legacyPaper = params.get('p');
  if (legacyPaper) return { rawId: legacyPaper, isShortcut: false, legacy: true };
  const paperMatch = pathname.match(/^\/(?:app\/)?papers\/([^/]+)\/?$/);
  if (paperMatch) return { rawId: paperMatch[1], isShortcut: false, legacy: false };
  const absMatch = pathname.match(/^\/(?:abs|pdf)\/([^/]+)\/?$/);
  if (absMatch) {
    const cleaned = absMatch[1].replace(/\.pdf$/i, '').replace(/\./g, '_');
    return { rawId: cleaned, isShortcut: true, legacy: false };
  }
  return { rawId: null, isShortcut: false, legacy: false };
}

function App() {
  const [reader, setReader] = useState(() => archiveReader());
  const [snapshot, setSnapshot] = useState(null);
  const [failed, setFailed] = useState(false);
  const [pipelineStatus, setPipelineStatus] = useState(null);
  const [insights, setInsights] = useState(null);
  const [briefings, setBriefings] = useState([]);
  const [showdowns, setShowdowns] = useState([]);
  const [researchLab, setResearchLab] = useState(null);
  const [dossiers, setDossiers] = useState([]);
  const [activeTopic, setActiveTopic] = useState('전체');
  const [roleLens, setRoleLens] = useState(() => window.localStorage.getItem('arxiv-role-lens') || 'all');
  const [onlyWithCode, setOnlyWithCode] = useState(false);
  const [query, setQuery] = useState('');
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);
  const [theme, setTheme] = useState(() => window.localStorage.getItem('arxiv-research-theme') || 'light');
  const [viewMode, setViewMode] = useState(() => window.localStorage.getItem('arxiv-view-mode') || 'desk');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const initialRoute = parseRouteId(window.location.pathname, window.location.search);
  const [selectedId, setSelectedId] = useState(initialRoute.rawId);
  const filtering = Boolean(query.trim() || onlyWithCode || activeTopic !== '전체');
  const mode = selectedId || viewMode === 'archive' || import.meta.env.DEV
    ? 'full' : filtering ? 'search' : 'list';
  const limit = mode === 'list' ? visibleCount : PAGE_SIZE;
  const ready = snapshot?.full || (snapshot?.mode === mode && snapshot.limit >= limit);
  const papers = snapshot?.rows || [];
  const total = snapshot?.total ?? '…';
  const sectionPapers = useMemo(() => snapshot?.mode === 'list' && snapshot.extras
    ? snapshot.first.concat(snapshot.extras) : papers, [snapshot]);

  useEffect(() => {
    if (ready) return;
    let active = true;
    setFailed(false);
    reader(mode, limit).then(data => {
      if (active) setSnapshot({ ...data, mode, limit });
    }).catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [reader, mode, limit, ready]);

  useEffect(() => {
    if (initialRoute.legacy && initialRoute.rawId) {
      window.history.replaceState({}, '', `/papers/${initialRoute.rawId}`);
    }
    fetch('/content/pipeline-status.json').then((res) => res.ok ? res.json() : null).then(setPipelineStatus).catch(() => setPipelineStatus(null));
    fetch('/content/insights.json').then((res) => res.ok ? res.json() : null).then(setInsights).catch(() => setInsights(null));
    fetch('/content/weekly-briefings.json').then((res) => res.ok ? res.json() : null).then((data) => setBriefings(data?.briefings || [])).catch(() => setBriefings([]));
    fetch('/content/paper-showdowns.json').then((res) => res.ok ? res.json() : null).then((data) => setShowdowns(data?.showdowns || [])).catch(() => setShowdowns([]));
    fetch('/content/research-lab.json').then((res) => res.ok ? res.json() : null).then(setResearchLab).catch(() => setResearchLab(null));
    fetch('/content/deep-dossiers.json').then((res) => res.ok ? res.json() : null).then((data) => setDossiers(data?.dossiers || [])).catch(() => setDossiers([]));
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = viewMode === 'archive' ? 'dark' : theme;
    window.localStorage.setItem('arxiv-research-theme', theme);
    window.localStorage.setItem('arxiv-view-mode', viewMode);
    window.localStorage.setItem('arxiv-role-lens', roleLens);
  }, [theme, viewMode, roleLens]);

  useEffect(() => {
    const onPopState = () => {
      const route = parseRouteId(window.location.pathname, window.location.search);
      setSelectedId(route.rawId);
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  const topicCounts = snapshot?.topics || [];
  const topTopics = topicCounts.slice(0, 8);

  const selectedPaper = useMemo(() => {
    if (!selectedId) return undefined;
    const exact = papers.find((paper) => paper.id === selectedId);
    if (exact) return exact;
    const normalized = selectedId.replace(/\./g, '_').replace(/v\d+$/i, '');
    return papers.find((paper) => paper.id.replace(/v\d+$/i, '') === normalized);
  }, [papers, selectedId]);

  const codePaperCount = snapshot?.code ?? 0;

  const visiblePapers = useMemo(() => papers.filter((paper) => {
    const text = `${paper.korean_title} ${paper.korean_subtitle} ${paper.original_title} ${paper.institution || ''} ${(paper.authors || []).join(' ')} ${(paper.tags || []).join(' ')}`.toLowerCase();
    const matchTopic = activeTopic === '전체' || paper.tags?.includes(activeTopic);
    const matchQuery = !query.trim() || text.includes(query.trim().toLowerCase());
    const matchCode = !onlyWithCode || Boolean(paper.github_url);
    return matchTopic && matchQuery && matchCode;
  }), [papers, activeTopic, query, onlyWithCode]);

  const pagedPapers = visiblePapers.slice(0, visibleCount);
  const resultCount = filtering ? visiblePapers.length : snapshot?.total ?? 0;
  const remainingPapers = Math.max(0, resultCount - pagedPapers.length);
  const pending = failed ? (
    <div className="empty-state" role="alert">논문 목록을 불러오지 못했습니다.
      <button onClick={() => setReader(() => archiveReader())}>다시 시도</button>
    </div>
  ) : <div className="loading-state" role="status">논문 목록을 불러오는 중입니다…</div>;
  const featured = papers.slice(0, 3);
  const effectiveTheme = viewMode === 'archive' ? 'dark' : theme;
  const selectPaper = (paper) => { track('paper_open', { paper_id: paper.id, topic: paper.topic || 'unknown' }); window.history.pushState({}, '', `/papers/${paper.id}`); setSelectedId(paper.id); window.scrollTo({ top: 0, behavior: 'instant' }); };
  const goHome = () => { window.history.pushState({}, '', '/'); setSelectedId(null); window.scrollTo({ top: 0, behavior: 'instant' }); };
  const chooseTopic = (topic) => { setActiveTopic(topic); setQuery(''); setVisibleCount(PAGE_SIZE); scrollTo('archive'); };
  const chooseKeyword = (kw) => { setActiveTopic('전체'); setQuery(kw); setVisibleCount(PAGE_SIZE); scrollTo('archive'); };

  return (
    <div className={`site-shell ${viewMode === 'archive' ? 'archive-shell' : ''}`}>
      <Analytics page={selectedId ? `/papers/${selectedId}` : '/'} paperId={selectedId} />
      <VercelAnalytics />
      <header className="site-header">
        <button className="wordmark" onClick={goHome} aria-label="ArXiv Research Desk 홈">
          <span className="wordmark-mark">A</span><span>ArXiv<br />Research Desk</span>
        </button>
        <nav className="desktop-nav" aria-label="주요 메뉴">
          <button onClick={goHome}>최신 해설</button>
          <button onClick={() => { goHome(); setTimeout(() => scrollTo('insights'), 30); }}>인사이트</button>
          {showdowns.length > 0 && (
            <button onClick={() => { goHome(); setTimeout(() => scrollTo('showdowns'), 30); }}>대조 분석</button>
          )}
          <button onClick={() => { goHome(); setTimeout(() => scrollTo('lab'), 30); }}>리서치 랩</button>
          <button onClick={() => { goHome(); setTimeout(() => scrollTo('archive'), 30); }}>논문 아카이브</button>
          <button onClick={() => { goHome(); setTimeout(() => scrollTo('download-hub'), 30); }}>앱 다운로드</button>
          <a href="/about/">운영 원칙</a>
        </nav>
        <div className="header-actions">
          {viewMode === 'desk' && <button className="theme-toggle" onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')} aria-label={theme === 'light' ? '다크 테마로 전환' : '라이트 테마로 전환'}>
            {theme === 'light' ? <Moon size={16} /> : <Sun size={16} />}<span>{theme === 'light' ? 'Dark' : 'Light'}</span>
          </button>}
          <button className="mode-toggle" onClick={() => setViewMode(viewMode === 'desk' ? 'archive' : 'desk')}>
            {viewMode === 'desk' ? 'Archive Mode' : 'Desk Mode'}
          </button>
          <button
            className="menu-button"
            onClick={() => setMobileMenuOpen((open) => !open)}
            aria-label={mobileMenuOpen ? '메뉴 닫기' : '전체 메뉴 열기'}
            aria-expanded={mobileMenuOpen}
          >
            {mobileMenuOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
        </div>
      </header>

      {mobileMenuOpen && (
        <nav className="mobile-nav-drawer" aria-label="모바일 빠른 탐색">
          <button onClick={() => { setMobileMenuOpen(false); goHome(); }}>최신 해설</button>
          <button onClick={() => { setMobileMenuOpen(false); goHome(); setTimeout(() => scrollTo('insights'), 30); }}>인사이트 · 주간 브리핑</button>
          {showdowns.length > 0 && (
            <button onClick={() => { setMobileMenuOpen(false); goHome(); setTimeout(() => scrollTo('showdowns'), 30); }}>논문 대조 분석</button>
          )}
          <button onClick={() => { setMobileMenuOpen(false); goHome(); setTimeout(() => scrollTo('lab'), 30); }}>리서치 랩 (5-in-1)</button>
          <button onClick={() => { setMobileMenuOpen(false); goHome(); setTimeout(() => scrollTo('archive'), 30); }}>논문 아카이브</button>
          <button onClick={() => { setMobileMenuOpen(false); goHome(); setTimeout(() => scrollTo('download-hub'), 30); }}>앱 다운로드 (iOS · Mac · Android)</button>
          <a href="/about/" onClick={() => setMobileMenuOpen(false)}>운영 원칙</a>
        </nav>
      )}

      {!ready && (selectedId || viewMode === 'archive') ? pending : selectedId ? (
        <Suspense fallback={<div className="loading-state">논문 해설을 펼치는 중입니다…</div>}>
          {selectedPaper ? (
            <MarkdownViewer filename={selectedPaper.filename} paper={selectedPaper} papers={papers} theme={effectiveTheme} onSelect={selectPaper} onBack={goHome} />
          ) : papers.length > 0 ? (
            <div className="empty-state" style={{ margin: '48px 0' }}>
              <h3>아직 아카이브에 등록되지 않은 arXiv ID입니다 ({selectedId.replace(/_/g, '.')})</h3>
              <p>ArXiv Research Desk는 매일 6시간마다 가장 영향력 있는 최신 AI 논문을 선별해 한국어로 해설합니다.</p>
              <button className="primary-button" style={{ margin: '18px auto 0' }} onClick={goHome}>전체 아카이브로 돌아가기</button>
            </div>
          ) : (
            <div className="loading-state">논문 정보를 불러오는 중입니다…</div>
          )}
        </Suspense>
      ) : viewMode === 'archive' ? (
        <ArchiveMode papers={papers} status={pipelineStatus} onSelect={selectPaper} onExit={() => setViewMode('desk')} />
      ) : (
        <main>
          <section className="hero-grid" aria-labelledby="hero-title">
            <aside className="research-rail">
              <p className="rail-label"><Sparkles size={14} /> RESEARCH INDEX</p>
              <p>관심 있는 연구 축을 고르면, 쌓여 있는 해설을 바로 탐색할 수 있습니다.</p>
              <div className="rail-links">
                {topTopics.slice(0, 5).map(([topic], index) => <button key={topic} onClick={() => chooseTopic(topic)}><span>{String(index + 1).padStart(2, '0')}</span>{topic}<ArrowUpRight size={15} /></button>)}
              </div>
            </aside>
            <div className="hero-content">
              <p className="eyebrow">KOREAN AI RESEARCH ARCHIVE · UPDATED EVERY {pipelineStatus?.schedule_hours || 6} HOURS</p>
              <h1 id="hero-title">오늘의 AI 연구를<br /><em>맥락까지</em><span className="h1-tail"> 읽습니다.</span></h1>
              <p className="hero-copy">쏟아지는 arXiv 논문에서 실제로 흐름을 만드는 연구를 찾아, 핵심·한계·실무적 의미까지 한국어로 정리합니다.</p>
              <div className="hero-actions">
                <button className="primary-button" onClick={() => scrollTo('archive')}>최신 해설 읽기 <ArrowDown size={16} /></button>
                <button className="secondary-button" onClick={() => scrollTo('lab')}>🏆 필독 베스트 Top 20</button>
                <button className="text-button" onClick={() => scrollTo('insights')}>인사이트 · 주간 브리핑</button>
              </div>
              <div className="hero-stats">
                <div><strong>{total}</strong><span>누적 해설</span></div>
                <div><strong>{topicCounts.length}</strong><span>연구 축</span></div>
                <div><strong>{codePaperCount}</strong><span>코드 공개</span></div>
                <div><strong>{pipelineStatus?.schedule_hours || 6}h</strong><span>갱신 주기</span></div>
              </div>
            </div>
          </section>

          <SystemStatus totalPapers={total} status={pipelineStatus} />
          <TrendingTicker />

          <nav className="desk-guides" aria-label="비교 읽기">
            <a href="/guides/retrieval/"><small>01 · 검색 평가</small>검색 점수가 오르면 답변도 좋아질까? ↗</a>
            <a href="/guides/efficiency/"><small>02 · 추론 비용</small>긴 문맥, 어디서 줄여야 더 빨라질까? ↗</a>
          </nav>

          <InsightsSection
            insights={insights}
            briefings={briefings}
            papers={sectionPapers}
            onSelectPaper={selectPaper}
            onSelectTopic={chooseTopic}
            onSelectKeyword={chooseKeyword}
          />

          <ShowdownSection
            showdowns={showdowns}
            papers={sectionPapers}
            onSelectPaper={selectPaper}
          />

          <ResearchLabSection
            lab={researchLab}
            dossiers={dossiers}
            papers={sectionPapers}
            onSelectPaper={selectPaper}
          />

          <section id="topics" className="topic-section section-block" aria-labelledby="topic-heading">
            <div className="section-heading"><div><p className="eyebrow">EXPLORE THE MAP</p><h2 id="topic-heading">연구 주제 지도</h2></div><p>언어·국가 정보가 아닌, 논문이 실제로 푸는 문제와 사용한 접근법을 기준으로 분류합니다.</p></div>
            <div className="topic-board">
              {topTopics.map(([topic, count], index) => <button key={topic} className={`topic-tile topic-tile-${index % 4}`} onClick={() => chooseTopic(topic)}><span>0{index + 1}</span><strong>{topic}</strong><small>{count}편의 해설 <ArrowUpRight size={14} /></small></button>)}
            </div>
          </section>

          <section className="brief-section section-block" aria-labelledby="brief-heading">
            <div className="brief-label"><BookOpen size={18} /><span>NEWLY DECODED</span></div>
            <div className="section-heading"><div><p className="eyebrow">START HERE</p><h2 id="brief-heading">최근 발표된 연구</h2></div><p>원논문 발표일순으로 해설을 훑어보고, 관심 주제로 더 깊게 들어가세요.</p></div>
            <div className="feature-strip">
              {featured.map((paper, index) => <button className="feature-paper" key={paper.id} onClick={() => selectPaper(paper)}><span>0{index + 1}</span><div><p>{(paper.tags || []).slice(0, 2).join(' · ')}{paper.institution ? ` · 🏛 ${paper.institution}` : ''}</p><strong>{paper.korean_title}</strong></div><ArrowUpRight size={20} /></button>)}
            </div>
          </section>

          <section id="archive" className="archive-section section-block" aria-labelledby="archive-heading">
            <div className="section-heading archive-title"><div><p className="eyebrow">THE ARCHIVE</p><h2 id="archive-heading">모든 연구 해설</h2></div><p>발행한 글은 유지하고, 새 글이 위로 쌓이는 살아 있는 연구 데이터베이스입니다.</p></div>

            <div className="role-lens-bar" role="group" aria-label="직군별 관점 렌즈">
              <span className="role-lens-label">🎯 관점 렌즈</span>
              <div className="role-lens-pills">
                {ROLE_LENSES.map((lens) => (
                  <button
                    key={lens.id}
                    className={roleLens === lens.id ? 'active' : ''}
                    onClick={() => setRoleLens(lens.id)}
                  >
                    {lens.label}
                  </button>
                ))}
              </div>
              <button
                className={`code-filter-toggle ${onlyWithCode ? 'active' : ''}`}
                onClick={() => { setOnlyWithCode((v) => !v); setVisibleCount(PAGE_SIZE); }}
              >
                🐙 코드 공개만 ({codePaperCount})
              </button>
            </div>

            <div className="archive-controls">
              <label className="search-box"><Search size={19} /><input value={query} onChange={(event) => { setQuery(event.target.value); setVisibleCount(PAGE_SIZE); }} placeholder="제목, 저자, 기관, 주제로 검색" aria-label="논문 검색" /></label>
              <div className="filter-list" aria-label="주제 필터"><button className={activeTopic === '전체' ? 'active' : ''} onClick={() => chooseTopic('전체')}>전체 <span>{total}</span></button>{topTopics.map(([topic, count]) => <button key={topic} className={activeTopic === topic ? 'active' : ''} onClick={() => chooseTopic(topic)}>{topic} <span>{count}</span></button>)}</div>
            </div>
            <div className="archive-meta"><span>{activeTopic === '전체' ? '전체 아카이브' : activeTopic}{onlyWithCode ? ' · 🐙 코드 공개' : ''}{query.trim() ? ` · "${query.trim()}"` : ''}</span><strong>{pagedPapers.length} / {ready ? resultCount : '…'}편</strong></div>
            {!ready && (filtering || !snapshot || snapshot.mode !== mode) ? pending : pagedPapers.length ? (
              <>
                <div className="paper-grid">{pagedPapers.map((paper) => <PaperCard key={paper.id} paper={paper} roleLens={roleLens} onClick={() => selectPaper(paper)} />)}</div>
                {!ready ? pending : remainingPapers > 0 && (
                  <div className="load-more-wrap">
                    <button className="primary-button" onClick={() => setVisibleCount((count) => count + PAGE_SIZE)}>
                      해설 더 보기 (+{Math.min(PAGE_SIZE, remainingPapers)}편 · 남은 {remainingPapers.toLocaleString()}편)
                    </button>
                  </div>
                )}
              </>
            ) : <div className="empty-state">검색 조건에 맞는 논문이 없습니다. 다른 주제나 검색어를 시도해 보세요.</div>}
          </section>
        </main>
      )}

      <PlatformHubFooter totalPapers={total} scheduleHours={pipelineStatus?.schedule_hours || 6} />
    </div>
  );
}

export default App;
