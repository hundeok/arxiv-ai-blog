import React, { useState } from 'react';
import { ArrowUpRight } from 'lucide-react';

export default function PaperCard({ paper, roleLens = 'all', onClick }) {
  const [imgFailed, setImgFailed] = useState(false);

  const summaryText =
    roleLens === 'eng' && paper.lens?.eng
      ? paper.lens.eng
      : roleLens === 'pm' && paper.lens?.pm
        ? paper.lens.pm
        : roleLens === 'researcher' ? paper.original_title : paper.korean_subtitle || paper.original_title;

  const lensTag =
    roleLens === 'eng' && paper.lens?.eng
      ? '💻 엔지니어 포인트'
      : roleLens === 'pm' && paper.lens?.pm
        ? '🚀 PM·비즈니스 포인트'
        : null;

  return (
    <article className="paper-card">
      <a className="paper-card-button" href={`/papers/${paper.id}`} onClick={event => {
        if (onClick && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) { event.preventDefault(); onClick(paper); }
      }}>
        <div className="paper-card-top">
          <span className="paper-number">#{paper.id.replace('_', '.')}</span>
          <time>{paper.published}</time>
        </div>
        {paper.figure_url && !imgFailed ? (
          <div className="paper-card-figure">
            <img
              src={paper.figure_url}
              alt={paper.korean_title}
              loading="lazy"
              referrerPolicy="no-referrer"
              onError={() => setImgFailed(true)}
            />
          </div>
        ) : <div className="paper-card-figure type-cover" aria-hidden="true"><span>ARXIV / {paper.published?.slice(0,7)}</span><strong>{paper.topic || paper.tags?.[0] || 'AI 연구'}</strong></div>}
        <div className="paper-tags">
          {(paper.tags || []).slice(0, 3).map((tag) => <span key={tag}>{tag}</span>)}
          {paper.institution && <span className="paper-badge-inst">🏛 {paper.institution}</span>}
          {paper.github_url && <span className="paper-badge-code">🐙 코드</span>}
        </div>
        <h3>{paper.korean_title}</h3>
        {lensTag && <div className="paper-lens-kicker">{lensTag}</div>}
        <p>{summaryText}</p>
        <div className="paper-card-bottom">
          <span>{paper.authors?.join(', ') || 'arXiv 연구팀'}</span>
          <span>약 {paper.reading_minutes || 3}분 <ArrowUpRight size={16} /></span>
        </div>
      </a>
    </article>
  );
}
