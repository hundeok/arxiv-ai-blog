import React, { useState, useEffect, useMemo, lazy, Suspense } from 'react';
import { Analytics as VercelAnalytics } from '@vercel/analytics/react';
import { Menu, Moon, Search, Sun, X } from 'lucide-react';
import PaperCard from './components/PaperCard';
import FrontPage from './components/FrontPage';
import { pages, readerId, searchId } from './desk';
import { Shelf } from './components/Shelf';
import ArchiveMode from './components/ArchiveMode';
import TrendingTicker from './components/TrendingTicker';
import InsightsSection from './components/InsightsSection';
import ShowdownSection from './components/ShowdownSection';
import ResearchLabSection from './components/ResearchLabSection';
import PlatformHubFooter from './components/PlatformHubFooter';
import Analytics, { track } from './components/Analytics';

const ResearchTools = lazy(() => import('./components/ResearchTools'));
const MarkdownViewer = lazy(() => import('./components/MarkdownViewer'));
import { archiveReader, PAGE_SIZE } from './archive';

const ROLE_LENSES = [
  { id: 'all', label: '전체 관점' },
  { id: 'eng', label: '💻 엔지니어' },
  { id: 'pm', label: '🚀 PM·창업가' },
  { id: 'researcher', label: '🎓 연구자' },
];

const path = window.location.pathname.replace(/\/?$/, '/');
const page = pages[path] ? path : '/';
const params = new URLSearchParams(window.location.search);
const hashValue = key => new URLSearchParams(window.location.hash.slice(1)).get(key);
const navigation = ['/', '/insights/', '/compare/', '/lab/', '/tools/', '/archive/'];
const legacyLinks = { archive:'/archive/', insights:'/insights/', lab:'/lab/', showdowns:'/compare/' };

function parseRouteId(pathname, search) {
  const params = new URLSearchParams(search);
  const legacyPaper = readerId(params.get('p')) || readerId(hashValue('read'));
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

function preference(key) {
  try { return window.localStorage.getItem(key); } catch { return null; }
}

function App() {
  const [sectionError, setSectionError] = useState(false);
  const [months, setMonths] = useState([]);
  const [reader, setReader] = useState(() => archiveReader());
  const [snapshot, setSnapshot] = useState(null);
  const [failed, setFailed] = useState(false);
  const [pipelineStatus, setPipelineStatus] = useState(null);
  const [insights, setInsights] = useState(null);
  const [briefings, setBriefings] = useState([]);
  const [showdowns, setShowdowns] = useState([]);
  const [researchLab, setResearchLab] = useState(null);
  const [dossiers, setDossiers] = useState([]);
  const [activeTopic, setActiveTopic] = useState(params.get('topic') || '전체');
  const [roleLens, setRoleLens] = useState(() => preference('arxiv-role-lens') || 'all');
  const [onlyWithCode, setOnlyWithCode] = useState(false);
  const [query, setQuery] = useState(hashValue('keyword') || '');
  const [subject, setSubject] = useState(params.get('subject'));
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);
  const [theme, setTheme] = useState(() => preference('arxiv-research-theme') || 'light');
  const [viewMode, setViewMode] = useState(() => page === '/' && !window.location.hash ? preference('arxiv-view-mode') || 'desk' : 'desk');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const initialRoute = parseRouteId(window.location.pathname, window.location.search);
  const [selectedId, setSelectedId] = useState(initialRoute.rawId);
  const filtering = Boolean(subject || query.trim() || onlyWithCode || activeTopic !== '전체');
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
    if (page === '/archive/') fetch('/content/months.json').then(r=>r.json()).then(setMonths).catch(()=>setMonths([]));
    const target = legacyLinks[window.location.hash.slice(1)];
    if (page === '/' && target) window.location.replace(target);
    if (initialRoute.legacy && initialRoute.rawId) {
      window.history.replaceState({}, '', `/papers/${initialRoute.rawId}`);
    }
    const get = (name, save) => fetch('/content/' + name + '.json').then(res => {
      if (!res.ok) throw Error(name);
      return res.json();
    }).then(save).catch(() => setSectionError(true));
    get('pipeline-status', setPipelineStatus);
    if (['/', '/insights/'].includes(page)) {
      get('insights', setInsights);
      get('weekly-briefings', data => setBriefings(data.briefings || []));
    }
    if (['/', '/compare/'].includes(page)) get('paper-showdowns', data => setShowdowns(data.showdowns || []));
    if (page.startsWith('/lab/')) {
      get('research-lab', setResearchLab);
      get('deep-dossiers', data => setDossiers(data.dossiers || []));
    }
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = viewMode === 'archive' ? 'dark' : theme;
    try {
      window.localStorage.setItem('arxiv-research-theme', theme);
      if (page === '/') window.localStorage.setItem('arxiv-view-mode', viewMode);
      window.localStorage.setItem('arxiv-role-lens', roleLens);
    } catch { /* Browsing still works with storage disabled. */ }
  }, [theme, viewMode, roleLens]);

  useEffect(() => {
    const onPopState = () => {
      const route = parseRouteId(window.location.pathname, window.location.search);
      setSelectedId(route.rawId);
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  useEffect(() => {
    const canonical = document.querySelector('link[rel="canonical"]');
    canonical.href = 'https://arxiv-ai-blog.vercel.app' + (selectedId ? '/papers/' + (selectedPaper?.id || selectedId) : page);
    if (!selectedId) {
      document.title = pages[page][1] + ' | ArXiv Research Desk';
      document.querySelector('meta[name="description"]').content = pages[page][2];
    }
  }, [selectedId, snapshot]);

  const topicCounts = snapshot?.topics || [];
  const topTopics = topicCounts;

  const selectedPaper = useMemo(() => {
    if (!selectedId) return undefined;
    const exact = papers.find((paper) => paper.id === selectedId);
    if (exact) return exact;
    const normalized = selectedId.replace(/\./g, '_').replace(/v\d+$/i, '');
    return papers.find((paper) => paper.id.replace(/v\d+$/i, '') === normalized);
  }, [papers, selectedId]);

  const codePaperCount = snapshot?.code ?? 0;

  const lookup = searchId(query);
  const visiblePapers = useMemo(() => papers.filter((paper) => {
    const text = `${paper.korean_title} ${paper.korean_subtitle} ${paper.original_title} ${paper.institution || ''} ${(paper.authors || []).join(' ')} ${(paper.tags || []).join(' ')}`.toLowerCase();
    if (subject && paper.topic !== subject) return false;
    const matchTopic = activeTopic === '전체' || paper.tags?.includes(activeTopic);
    const matchQuery = lookup ? (paper.id === lookup || paper.id.replace(/v\d+$/, '') === lookup)
      : !query.trim() || text.includes(query.trim().toLowerCase());
    const matchCode = !onlyWithCode || Boolean(paper.github_url);
    return matchTopic && matchQuery && matchCode;
  }), [papers, activeTopic, query, lookup, onlyWithCode, subject]);

  const pagedPapers = visiblePapers.slice(0, visibleCount);
  const resultCount = filtering ? visiblePapers.length : snapshot?.total ?? 0;
  const remainingPapers = Math.max(0, resultCount - pagedPapers.length);
  const pending = failed ? (
    <div className="empty-state" role="alert">논문 목록을 불러오지 못했습니다.
      <button onClick={() => setReader(() => archiveReader())}>다시 시도</button>
    </div>
  ) : <div className="loading-state" role="status">논문 목록을 불러오는 중입니다…</div>;
  const effectiveTheme = viewMode === 'archive' ? 'dark' : theme;
  const selectPaper = (paper) => { track('paper_open', { paper_id: paper.id, topic: paper.topic || 'unknown' }); window.history.pushState({fromDesk:true}, '', `/papers/${paper.id}`); setSelectedId(paper.id); window.scrollTo({ top: 0, behavior: 'instant' }); };
  const goHome = () => window.location.assign('/');
  const chooseTopic = topic => {
    if (page !== '/archive/') return window.location.assign('/archive/?subject=' + encodeURIComponent(topic));
    setSubject(null); setActiveTopic(topic); setQuery(''); setVisibleCount(PAGE_SIZE);
    window.history.replaceState({}, '', topic === '전체' ? '/archive/' : '/archive/?topic=' + encodeURIComponent(topic));
    track('archive_filter', { topic });
  };
  const chooseKeyword = kw => window.location.assign('/archive/#keyword=' + encodeURIComponent(kw));
  const links = <>
    {navigation.map(url => <a key={url} href={url} aria-current={!selectedId && (page === url || (url === '/lab/' && page.startsWith(url))) ? 'page' : undefined}>{pages[url][0]}</a>)}
    <a href="#download-hub" onClick={() => setMobileMenuOpen(false)}>앱 다운로드</a>
    <a href="/about/">운영 원칙</a>
  </>;

  return (
    <div className={`site-shell ${viewMode === 'archive' ? 'archive-shell' : ''}`}>
      <Analytics page={!selectedId ? page : ready && selectedPaper ? '/papers/'+selectedPaper.id : null}
        title={selectedId ? selectedPaper?.korean_title : pages[page][1]} paperId={selectedPaper?.id} />
      <VercelAnalytics />
      <header className="site-header">
        <button className="wordmark" onClick={goHome} aria-label="ArXiv Research Desk 홈">
          <span className="wordmark-mark">A</span><span>ArXiv<br />Research Desk</span>
        </button>
        <nav className="desktop-nav" aria-label="주요 메뉴">{links}</nav>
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
        <nav className="mobile-nav-drawer" aria-label="모바일 빠른 탐색">{links}</nav>
      )}

      {!ready && (selectedId || viewMode === 'archive') ? pending : selectedId ? (
        <Suspense fallback={<div className="loading-state">논문 해설을 펼치는 중입니다…</div>}>
          {selectedPaper ? (
            <MarkdownViewer filename={selectedPaper.filename} paper={selectedPaper} papers={papers} theme={effectiveTheme} onSelect={selectPaper} onBack={() => window.history.state?.fromDesk ? window.history.back() : goHome()} />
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
          {page === '/' && <Shelf compact />}
          {page === '/' && <>
            <TrendingTicker />
            <FrontPage papers={papers} insights={insights} briefing={briefings[0]} comparison={showdowns[0]} total={total} pending={pending}/>
          </>}
          {sectionError && <p role="alert">일부 자료를 불러오지 못했습니다. <a href={page}>다시 불러오기</a></p>}
          {page !== '/' && <h1 className="section-mast">{pages[page][1]}</h1>}
          {(page === '/tools/' || page.startsWith('/topics/')) &&
            <Suspense fallback={<p role="status">연구 자료를 여는 중입니다…</p>}>
              <ResearchTools path={page}/>
            </Suspense>}
          {!sectionError && ((page === '/compare/' && !showdowns.length) || (page === '/insights/' && !insights) || (page.startsWith('/lab/') && !researchLab)) && <p role="status">연구 자료를 불러오는 중입니다…</p>}
          {page === '/insights/' && <InsightsSection
            insights={insights}
            briefings={briefings}
            papers={sectionPapers}
            onSelectPaper={selectPaper}
            onSelectTopic={chooseTopic}
            onSelectKeyword={chooseKeyword}
          />}

          {page === '/compare/' && <ShowdownSection
            showdowns={showdowns}
            papers={sectionPapers}
            onSelectPaper={selectPaper}
          />}

          {page.startsWith('/lab/') && <ResearchLabSection activeTab={page.split('/')[2] || 'best'}
            lab={researchLab}
            dossiers={dossiers}
            papers={sectionPapers}
            onSelectPaper={selectPaper}
          />}

          {page === '/archive/' && <section id="archive" className="archive-section section-block" aria-labelledby="archive-heading">
            <Shelf />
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
              <label className="search-box"><Search size={19} /><input value={query} onChange={(event) => { setQuery(event.target.value); setVisibleCount(PAGE_SIZE); }} onBlur={() => { if (query.trim() && ready) track("archive_search", { result_count: resultCount }); }} placeholder="제목·저자·주제·arXiv 번호 또는 링크" aria-label="논문 검색" /></label>
              <div className="filter-list" aria-label="주제 필터"><button className={!subject && activeTopic === '전체' ? 'active' : ''} onClick={() => chooseTopic('전체')}>전체 <span>{total}</span></button>{topTopics.map(([topic, count]) => <button key={topic} className={activeTopic === topic ? 'active' : ''} onClick={() => chooseTopic(topic)}>{topic} <span>{count}</span></button>)}</div>
            </div>
            <div className="archive-meta"><span>{subject ? '대표 주제 · ' + subject : activeTopic === '전체' ? '전체 아카이브' : activeTopic}{onlyWithCode ? ' · 🐙 코드 공개' : ''}{query.trim() ? ` · "${query.trim()}"` : ''}</span><strong>{pagedPapers.length} / {ready ? resultCount : '…'}편</strong></div>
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
            <nav className="month-nav" aria-label="원논문 발표월">{months.map(m=><a key={m} href={`/archive/${m}/`}>{m}</a>)}</nav>
          </section>}
        </main>
      )}

      <PlatformHubFooter totalPapers={total} scheduleHours={pipelineStatus?.schedule_hours || 6} />
    </div>
  );
}

export default App;
