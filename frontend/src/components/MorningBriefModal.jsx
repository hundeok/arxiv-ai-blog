import React, { useEffect, useState } from 'react';
import { ArrowLeft, ArrowRight, ArrowUpRight, CheckCircle2, Flame, Sparkles, X } from 'lucide-react';

const STREAK_KEY = 'arxiv-morning-brief-streak-v1';

function todayKey() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function readBriefStreak() {
  try {
    const raw = window.localStorage.getItem(STREAK_KEY);
    if (!raw) return { count: 0, lastDate: null, doneToday: false };
    const parsed = JSON.parse(raw);
    const today = todayKey();
    return {
      count: Number(parsed.count || 0),
      lastDate: parsed.lastDate || null,
      doneToday: parsed.lastDate === today,
    };
  } catch {
    return { count: 0, lastDate: null, doneToday: false };
  }
}

function markBriefComplete() {
  const today = todayKey();
  const prev = readBriefStreak();
  if (prev.lastDate === today) return prev;
  const yesterday = new Date(Date.now() - 86_400_000);
  const yKey = `${yesterday.getFullYear()}-${String(yesterday.getMonth() + 1).padStart(2, '0')}-${String(yesterday.getDate()).padStart(2, '0')}`;
  const nextCount = prev.lastDate === yKey ? prev.count + 1 : 1;
  const next = { count: nextCount, lastDate: today, doneToday: true };
  try {
    window.localStorage.setItem(STREAK_KEY, JSON.stringify({ count: nextCount, lastDate: today }));
  } catch {
    // Ignore storage quota errors
  }
  return next;
}

export default function MorningBriefModal({ papers = [], roleLens = 'all', onOpenPaper, onClose, onCompleted }) {
  const cards = papers.slice(0, 3);
  const [step, setStep] = useState(0);
  const [completedStreak, setCompletedStreak] = useState(null);

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') onClose?.();
      if (e.key === 'ArrowRight') handleNext();
      if (e.key === 'ArrowLeft') setStep((s) => Math.max(0, s - 1));
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [step, cards.length]);

  if (!cards.length) return null;

  const isDone = completedStreak !== null;
  const current = cards[Math.min(step, cards.length - 1)];

  const handleNext = () => {
    if (step + 1 < cards.length) {
      setStep(step + 1);
    } else {
      const updated = markBriefComplete();
      setCompletedStreak(updated);
      onCompleted?.(updated);
    }
  };

  const lensSummary = (paper) => {
    if (roleLens === 'eng' && paper.lens?.eng) return paper.lens.eng;
    if (roleLens === 'pm' && paper.lens?.pm) return paper.lens.pm;
    return paper.korean_subtitle || paper.original_title;
  };

  return (
    <div className="brief-modal-backdrop" role="dialog" aria-modal="true" aria-label="오늘의 3분 AI 모닝 브리핑">
      <div className="brief-modal-card">
        <div className="brief-modal-top">
          <div className="brief-progress-bars">
            {cards.map((c, idx) => (
              <span key={c.id} className={isDone || idx <= step ? 'filled' : ''} />
            ))}
          </div>
          <div className="brief-modal-head-row">
            <span className="brief-kicker"><Sparkles size={14} /> TODAY&apos;S 3-MIN AI BRIEF · {isDone ? 'DONE' : `${step + 1} / ${cards.length}`}</span>
            <button className="brief-close-btn" onClick={onClose} aria-label="닫기"><X size={18} /></button>
          </div>
        </div>

        {isDone ? (
          <div className="brief-done-body">
            <div className="brief-done-icon"><CheckCircle2 size={44} /></div>
            <h3>오늘의 AI 연구 흐름 체크 완료!</h3>
            <p className="brief-streak-pill"><Flame size={16} /> 연속 학습 <strong>{completedStreak.count}일째</strong> (기기에 로컬 저장됨)</p>
            <p className="brief-done-copy">핵심 논문 3편을 3분 만에 훑으셨습니다. 관심 가는 논문은 아카이브에서 언제든 6단계 전문 해설과 원문 PDF로 깊게 읽을 수 있습니다.</p>
            <div className="brief-done-actions">
              <button className="primary-button" onClick={onClose}>리서치 데스크로 돌아가기</button>
            </div>
          </div>
        ) : (
          <div className="brief-slide-body">
            <div className="brief-slide-badges">
              {(current.tags || []).slice(0, 3).map((t) => <span key={t} className="tag-pill">{t}</span>)}
              {current.institution && <span className="meta-pill">🏛 {current.institution}</span>}
              {current.github_url && <span className="meta-pill code-pill">🐙 코드 공개</span>}
            </div>

            <h3>{current.korean_title}</h3>
            <p className="brief-slide-orig">{current.original_title}</p>

            <div className="brief-slide-highlight">
              <span>{roleLens === 'eng' ? '💻 엔지니어 핵심' : roleLens === 'pm' ? '🚀 PM·비즈니스 핵심' : '✨ 30초 핵심 요약'}</span>
              <p>{lensSummary(current)}</p>
            </div>

            {current.lens?.eng && roleLens === 'all' && (
              <div className="brief-slide-subbox">
                <strong>기술 포인트</strong>
                <p>{current.lens.eng}</p>
              </div>
            )}

            <div className="brief-slide-footer">
              <button className="brief-nav-btn" disabled={step === 0} onClick={() => setStep((s) => Math.max(0, s - 1))}>
                <ArrowLeft size={16} /> 이전
              </button>
              <button className="brief-open-btn" onClick={() => { onClose?.(); onOpenPaper?.(current); }}>
                전문 해설 읽기 <ArrowUpRight size={15} />
              </button>
              <button className="brief-next-btn" onClick={handleNext}>
                {step + 1 < cards.length ? <>다음 카드 <ArrowRight size={16} /></> : <>완료 체크 <CheckCircle2 size={16} /></>}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
