import { pages, topicReports } from '../desk';
import { SavePaper } from './Shelf';
import { nextReading, observeReading } from '../next-reading';
import { parsePanel, scopeLabel } from '../panels';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';
import { ArrowLeft, ExternalLink, Headphones, Square } from 'lucide-react';
import Giscus from '@giscus/react';
import efficiency from '../efficiency-guide.json';
import metrics from '../metrics-guide.json';
import { track } from './Analytics';

const EMOJI_REGEX = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE00}-\u{FE0F}\u{200D}]/gu;

function canLoadComments() {
  try { return Boolean(window.localStorage); } catch { return false; }
}

function cleanSpokenLine(raw) {
  return String(raw || '')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\$\$[\s\S]*?\$\$/g, ' ')
    .replace(/\$[^$\n]+\$/g, ' ')
    .replace(/!\[[^\]]*\]\([^)]*\)/g, ' ')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/https?:\/\/\S+/g, ' ')
    .replace(EMOJI_REGEX, '')
    .replace(/^[\s>*\-•+]+/, '')
    .replace(/^\d+\.\s+/, '')
    .replace(/[*_~#`]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

function buildSpeechBriefingQueue(md, fallbackTitle) {
  const queue = [];
  const titleText = cleanSpokenLine(fallbackTitle);
  if (titleText) {
    queue.push({ section: '제목', text: titleText, pauseMs: 480 });
  }

  let currentSection = '핵심 요약';
  let skippingBlock = false;
  let inCodeFence = false;
  let startedBody = false;

  const lines = String(md || '').split(/\r?\n/);
  for (const rawLine of lines) {
    const trimmed = rawLine.trim();
    if (trimmed.startsWith('```')) {
      inCodeFence = !inCodeFence;
      continue;
    }
    if (inCodeFence || !trimmed) continue;

    // Skip H1 (already announced cleanly from Korean title)
    if (trimmed.startsWith('# ')) continue;

    // Skip metadata blockquotes (원본 논문 정보) and related links blockquotes
    if (trimmed.startsWith('>')) {
      if (
        !startedBody ||
        trimmed.includes('원본 논문 정보') ||
        trimmed.includes('함께 읽어볼 만한 관련 문서') ||
        /\*\*(제목|저자|발행일|PDF 링크):?\*\*/.test(trimmed) ||
        skippingBlock
      ) {
        if (trimmed.includes('함께 읽어볼 만한 관련 문서')) skippingBlock = true;
        continue;
      }
    }

    if (trimmed.startsWith('## ')) {
      const heading = cleanSpokenLine(trimmed.replace(/^##\s+/, ''));
      if (!heading || heading.includes('관련 문서') || heading.includes('AI 패널')) {
        skippingBlock = true;
        continue;
      }
      skippingBlock = false;
      startedBody = true;
      currentSection = heading;
      queue.push({ section: heading, text: heading, pauseMs: 300 });
      continue;
    }

    if (skippingBlock) continue;
    startedBody = true;

    const cleaned = cleanSpokenLine(trimmed);
    if (cleaned.length < 4) continue;

    // Split overly long paragraphs into natural spoken sentences (~140 chars max)
    const sentences = cleaned.match(/[^.!?。]+[.!?。]?/g) || [cleaned];
    for (const s of sentences) {
      const seg = s.trim();
      if (seg.length >= 3) {
        queue.push({ section: currentSection, text: seg, pauseMs: 170 });
      }
    }
  }

  return queue;
}

function pickBestKoreanVoice(voices) {
  const ko = (voices || []).filter((v) => /^ko\b/i.test(v.lang));
  if (!ko.length) return null;
  const preferred = [
    /yuna.*(premium|enhanced)/i,
    /sora.*(premium|enhanced)/i,
    /siri/i,
    /google.*한국/i,
    /sunhi|injoon|hyunsu/i,
    /yuna/i,
  ];
  for (const pat of preferred) {
    const found = ko.find((v) => pat.test(v.name));
    if (found) return found;
  }
  return ko.find((v) => v.localService) || ko[0];
}

const SPEECH_RATES = [1.0, 1.15, 1.3];

export default function MarkdownViewer({ filename, paper, papers = [], theme = 'light', onSelect, onBack }) {
  const [content, setContent] = useState('');
  const [aiComments, setAiComments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [figureFailed, setFigureFailed] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [speechSection, setSpeechSection] = useState('');
  const [speechProgress, setSpeechProgress] = useState({ current: 0, total: 0 });
  const [speechRate, setSpeechRate] = useState(1.0);
  const speechSessionRef = useRef(0);
  const speechTimerRef = useRef(null);
  const speechRateRef = useRef(1.0);
  const voicesRef = useRef([]);
  const speechSupported = typeof window !== 'undefined' && 'speechSynthesis' in window;

  useEffect(() => {
    if (!speechSupported) return;
    const syncVoices = () => {
      const list = window.speechSynthesis.getVoices();
      if (list && list.length) voicesRef.current = list;
    };
    syncVoices();
    window.speechSynthesis.addEventListener?.('voiceschanged', syncVoices);
    return () => {
      window.speechSynthesis.removeEventListener?.('voiceschanged', syncVoices);
    };
  }, [speechSupported]);

  useEffect(() => {
    speechRateRef.current = speechRate;
  }, [speechRate]);

  const stopSpeech = () => {
    speechSessionRef.current += 1;
    if (speechTimerRef.current) {
      clearTimeout(speechTimerRef.current);
      speechTimerRef.current = null;
    }
    if (speechSupported) window.speechSynthesis.cancel();
    setSpeaking(false);
    setSpeechSection('');
    setSpeechProgress({ current: 0, total: 0 });
  };

  useEffect(() => {
    if (!filename) return;
    setLoading(true);
    setFigureFailed(false);
    stopSpeech();
    const request = new AbortController();
    setAiComments([]);
    fetch(`/content/${filename}`, { signal: request.signal })
      .then(res => {
        if (!res.ok) throw new Error("Not Found");
        return res.text();
      })
      .then(text => {
        const commentsMatch = text.match(/<script type="application\/json" id="ai-comments">\s*([\s\S]*?)\s*<\/script>/);
        setAiComments(parsePanel(commentsMatch?.[1]));
        if (commentsMatch) text = text.replace(commentsMatch[0], '');
        setContent(text.replace(/^>.*\]\(\/go\/v1\/.*$/gm, '').replace(/^> \*\*🔗 함께 읽어볼 만한 관련 문서\*\*\s*(?![\s>])/gm, ''));
        setLoading(false);
      })
      .catch(err => {
        if (request.signal.aborted) return;
        console.error(err);
        setContent('# Error loading content\nFailed to load the translated paper.');
        setLoading(false);
      });
    return () => request.abort();
  }, [filename]);

  useEffect(() => {
    if (!paper) return;
    document.title = `${paper.korean_title} | ArXiv Research Desk`;
    const description = paper.korean_subtitle || paper.korean_title;
    let meta = document.querySelector('meta[name="description"]');
    if (!meta) { meta = document.createElement('meta'); meta.name = 'description'; document.head.appendChild(meta); }
    meta.content = description;
  }, [paper]);

  useEffect(() => {
    return () => {
      stopSpeech();
    };
  }, [filename]);

  const toggleSpeech = () => {
    if (!speechSupported) return;
    if (speaking) {
      stopSpeech();
      return;
    }
    const queue = buildSpeechBriefingQueue(content, paper?.korean_title);
    if (!queue.length) return;

    stopSpeech();
    const sessionId = speechSessionRef.current;
    const availableVoices = voicesRef.current.length ? voicesRef.current : window.speechSynthesis.getVoices();
    const voice = pickBestKoreanVoice(availableVoices);
    setSpeaking(true);

    const speakIndex = (idx) => {
      if (speechSessionRef.current !== sessionId) return;
      if (idx >= queue.length) {
        stopSpeech();
        return;
      }
      const item = queue[idx];
      setSpeechSection(item.section);
      setSpeechProgress({ current: idx + 1, total: queue.length });

      const utter = new SpeechSynthesisUtterance(item.text);
      utter.lang = 'ko-KR';
      if (voice) utter.voice = voice;
      utter.rate = speechRateRef.current;
      utter.pitch = 1.0;

      utter.onend = () => {
        if (speechSessionRef.current !== sessionId) return;
        speechTimerRef.current = setTimeout(() => speakIndex(idx + 1), item.pauseMs);
      };
      utter.onerror = () => {
        if (speechSessionRef.current === sessionId) stopSpeech();
      };
      window.speechSynthesis.speak(utter);
    };

    speakIndex(0);
  };

  const cycleSpeechRate = () => {
    const idx = SPEECH_RATES.indexOf(speechRate);
    const next = SPEECH_RATES[(idx + 1) % SPEECH_RATES.length];
    setSpeechRate(next);
  };

  const relatedPapers = useMemo(() => {
    if (!paper) return [];
    const byId = new Map(papers.map((p) => [p.id, p]));
    return nextReading(paper, byId);
  }, [paper, papers]);
  const relatedRef = useRef(null);
  useEffect(() => {
    if (!loading && relatedRef.current) return observeReading(relatedRef.current, track, 'reader');
  }, [loading, paper?.id, relatedPapers.length]);

  if (loading) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', padding: '4rem' }}>
        <div style={{ color: 'var(--accent)', fontSize: '1.25rem' }}>Loading paper...</div>
      </div>
    );
  }

  return (
    <div className="reader-shell">
      <SavePaper key={paper.id} paper={paper} />
      <p className="review-scope">{scopeLabel(paper)} · <a href="/about/">검토 기준</a>
        {' · '}<a href={'/contact/?paper='+encodeURIComponent(paper.id)}>이 해설 정정 요청</a></p>
      <div className="reader-top-actions">
        <button className="reader-back-btn" onClick={() => { stopSpeech(); onBack(); }}>
          <ArrowLeft size={19} />
          전체 논문으로 돌아가기
        </button>
        <div className="reader-util-actions">
          {paper?.github_url && (
            <a className="reader-code-link" href={paper.github_url} target="_blank" rel="noopener noreferrer">
              🐙 GitHub 코드 <ExternalLink size={14} />
            </a>
          )}
          {speechSupported && (
            <div className="tts-control-group">
              <button className={`tts-button ${speaking ? 'active' : ''}`} onClick={toggleSpeech} type="button">
                {speaking ? (
                  <>
                    <Square size={13} />
                    <span>{speechSection ? `${speechSection} · ${speechProgress.current}/${speechProgress.total}` : '멈춤'}</span>
                  </>
                ) : (
                  <>
                    <Headphones size={15} />
                    <span>음성 브리핑 듣기</span>
                  </>
                )}
              </button>
              <button
                className="tts-rate-btn"
                onClick={cycleSpeechRate}
                type="button"
                title="음성 브리핑 재생 속도"
              >
                {speechRate.toFixed(speechRate % 1 === 0 ? 1 : 2)}x
              </button>
            </div>
          )}
        </div>
      </div>

      <section className="reader-meta">
        <div>
          <span>연구 주제</span>
          <strong>{paper?.tags?.join(' · ') || 'AI 연구'}</strong>
        </div>
        <div>
          <span>원문 발행{paper?.institution ? ' · 연구 기관' : ''}</span>
          <strong>{paper?.published || '정보 없음'}{paper?.institution ? ` · 🏛 ${paper.institution}` : ''}</strong>
        </div>
        <div>
          <span>예상 읽기</span>
          <strong>약 {paper?.reading_minutes || 3}분</strong>
        </div>
      </section>

      {paper?.figure_url && !figureFailed && (
        <figure className="reader-figure-card">
          <div className="reader-figure-head">
            <span>📐 PAPER ARCHITECTURE · ARXIV OFFICIAL FIGURE</span>
            <a href={paper.figure_url} target="_blank" rel="noopener noreferrer">
              원본 크게 보기 <ExternalLink size={12} />
            </a>
          </div>
          <div className="reader-figure-stage">
            <img
              src={paper.figure_url}
              alt={`${paper.korean_title} 대표 아키텍처 도식`}
              loading="lazy"
              referrerPolicy="no-referrer"
              onError={() => setFigureFailed(true)}
            />
          </div>
        </figure>
      )}

      <div className="markdown-body">
        <ReactMarkdown 
          remarkPlugins={[remarkMath]} 
          rehypePlugins={[rehypeKatex]}
          components={{
            a: ({node, ...props}) => <a {...props} target="_blank" rel="noopener noreferrer" style={{ color: 'var(--accent)', textDecoration: 'none' }} />
          }}
        >
          {content}
        </ReactMarkdown>
      </div>

      {Object.entries({efficiency,metrics}).filter(([,guide])=>guide.papers.includes(paper?.id)).map(([id,guide])=>(
        <aside className="related-papers" key={id}>
          <a style={{ color: 'inherit' }} href={guide.path}
            onClick={() => track('guide_open', { guide_id: id, paper_id: paper.id })}>
            비교 읽기 · {guide.title} →
          </a>
        </aside>
      ))}
      {topicReports[paper?.id] && <aside className="related-papers">
        <a style={{color:'inherit'}} href={topicReports[paper.id]}>심층 읽기 · {pages[topicReports[paper.id]][1]} →</a>
      </aside>}
      {relatedPapers.length > 0 && (
        <section ref={relatedRef} data-source={paper.id} className="related-papers" aria-label="관련 논문">
          <h3>이어서 읽을 연구</h3>
          <div className="related-paper-list">
            {relatedPapers.map(({row,label},i) => <a key={row.id} href={'/papers/'+row.id}
              data-next={row.id} data-rank={i+1} onClick={event => {
                if (!onSelect || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
                event.preventDefault();
                onSelect(row);
              }}>
              <span>{label}</span>
              <strong>{row.korean_title}</strong>
              <small>{row.korean_subtitle}</small>
            </a>)}
          </div>
        </section>
      )}

      {/* AI Comments Section */}
      {aiComments.length > 0 && (
        <details className="ai-comments-panel" data-nosnippet="">
          <summary>이전 AI 가상 토론 보기 · 실제 발언 아님</summary>
          <div className="ai-comments-list">
            {aiComments.map((comment, i) => (
              <div key={i} className="ai-comment-item">
                <div className="ai-comment-avatar">{comment.avatar}</div>
                <div>
                  <div className="ai-comment-meta">
                    <strong>{comment.author}</strong>
                    <span>{comment.role}</span>
                  </div>
                  <p className="ai-comment-body">{comment.content}</p>
                </div>
              </div>
            ))}
          </div>
        </details>
      )}

      {/* Human Comments (Giscus) */}
      <div style={{ marginTop: '4rem' }}>
        <h3 style={{ fontSize: '1.25rem', marginBottom: '1.5rem', paddingBottom: '0.5rem', borderBottom: '2px solid var(--ink)' }}>
          독자 의견 남기기
        </h3>
        {canLoadComments() ? <Giscus
          id="comments"
          repo="hundeok/arxiv-ai-blog"
          repoId="R_kgDOTdtoLQ"
          category="General"
          categoryId="DIC_kwDOTdtoLc4DBzAq"
          mapping="specific"
          term={paper ? paper.korean_title : "ArXiv Research Desk"}
          strict="0"
          reactionsEnabled="1"
          emitMetadata="0"
          inputPosition="bottom"
          theme={theme === 'dark' ? 'dark' : 'light'}
          lang="ko"
        /> : <p>브라우저 저장소가 차단되어 댓글을 불러올 수 없습니다.</p>}
      </div>
    </div>
  );
}
