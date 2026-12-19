import React, { useEffect, useMemo, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';
import { ArrowLeft, ExternalLink, Square, Volume2 } from 'lucide-react';
import Giscus from '@giscus/react';

function stripMarkdownForSpeech(md) {
  return String(md || '')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`[^`]*`/g, ' ')
    .replace(/\$\$[\s\S]*?\$\$/g, ' ')
    .replace(/\$[^$]*\$/g, ' ')
    .replace(/!\[[^\]]*\]\([^)]*\)/g, ' ')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/[#>*_~|]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 2400);
}

export default function MarkdownViewer({ filename, paper, papers = [], theme = 'light', onSelect, onBack }) {
  const [content, setContent] = useState('');
  const [aiComments, setAiComments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [speaking, setSpeaking] = useState(false);
  const speechSupported = typeof window !== 'undefined' && 'speechSynthesis' in window;

  useEffect(() => {
    if (!filename) return;
    setLoading(true);
    fetch(`/content/${filename}`)
      .then(res => {
        if (!res.ok) throw new Error("Not Found");
        return res.text();
      })
      .then(text => {
        const commentsMatch = text.match(/<script type="application\/json" id="ai-comments">\s*([\s\S]*?)\s*<\/script>/);
        if (commentsMatch) {
          try {
            setAiComments(JSON.parse(commentsMatch[1]));
            text = text.replace(commentsMatch[0], '');
          } catch (e) {
            console.error("Failed to parse AI comments", e);
          }
        } else {
          setAiComments([]);
        }
        setContent(text);
        setLoading(false);
      })
      .catch(err => {
        console.error(err);
        setContent('# Error loading content\nFailed to load the translated paper.');
        setLoading(false);
      });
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
      if (speechSupported) window.speechSynthesis.cancel();
    };
  }, [filename, speechSupported]);

  const toggleSpeech = () => {
    if (!speechSupported) return;
    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
      return;
    }
    window.speechSynthesis.cancel();
    const text = `${paper?.korean_title || ''}. ${stripMarkdownForSpeech(content)}`;
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = 'ko-KR';
    utter.rate = 1.05;
    utter.onend = () => setSpeaking(false);
    utter.onerror = () => setSpeaking(false);
    setSpeaking(true);
    window.speechSynthesis.speak(utter);
  };

  const relatedPapers = useMemo(() => {
    if (!paper) return [];
    const byId = new Map(papers.map((p) => [p.id, p]));
    const semantic = (paper.related_ids || []).map((rid) => byId.get(rid)).filter(Boolean);
    if (semantic.length > 0) return semantic.slice(0, 3);
    return papers
      .filter((candidate) => candidate.id !== paper.id && candidate.tags?.some((tag) => paper.tags?.includes(tag)))
      .sort((a, b) => b.tags.filter((tag) => paper.tags.includes(tag)).length - a.tags.filter((tag) => paper.tags.includes(tag)).length)
      .slice(0, 3);
  }, [paper, papers]);

  if (loading) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', padding: '4rem' }}>
        <div style={{ color: 'var(--accent)', fontSize: '1.25rem' }}>Loading paper...</div>
      </div>
    );
  }

  return (
    <div className="reader-shell">
      <div className="reader-top-actions">
        <button className="reader-back-btn" onClick={() => { if (speechSupported) window.speechSynthesis.cancel(); onBack(); }}>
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
            <button className={`tts-button ${speaking ? 'active' : ''}`} onClick={toggleSpeech} type="button">
              {speaking ? <><Square size={14} /> 읽기 멈춤</> : <><Volume2 size={15} /> 음성으로 듣기</>}
            </button>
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

      {relatedPapers.length > 0 && (
        <section className="related-papers" aria-label="관련 논문 계보">
          <p className="eyebrow">SEMANTIC LINEAGE · TF-IDF RELATED</p>
          <h3>함께 읽을 연결 연구</h3>
          <div className="related-paper-list">
            {relatedPapers.map((related) => <button key={related.id} onClick={() => onSelect?.(related)}>
              <span>{(related.tags || []).slice(0, 2).join(' · ')}{related.institution ? ` · 🏛 ${related.institution}` : ''}</span>
              <strong>{related.korean_title}</strong>
            </button>)}
          </div>
        </section>
      )}

      {/* AI Comments Section */}
      {aiComments.length > 0 && (
        <div className="ai-comments-panel">
          <h3>AI 전문가 패널 토론</h3>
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
        </div>
      )}

      {/* Human Comments (Giscus) */}
      <div style={{ marginTop: '4rem' }}>
        <h3 style={{ fontSize: '1.25rem', marginBottom: '1.5rem', paddingBottom: '0.5rem', borderBottom: '2px solid var(--ink)' }}>
          독자 의견 남기기
        </h3>
        <Giscus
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
        />
      </div>
    </div>
  );
}
