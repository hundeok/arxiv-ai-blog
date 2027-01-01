import React from 'react';

const ago = (iso) => {
  if (!iso) return '상태 확인 중';
  const minutes = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 60000));
  if (minutes < 60) return `${minutes || 1}분 전`;
  if (minutes < 1440) return `${Math.floor(minutes / 60)}시간 전`;
  return `${Math.floor(minutes / 1440)}일 전`;
};

export default function SystemStatus({ totalPapers, status }) {
  const lastRun = status?.last_publication_run || status?.last_run;
  const generated = lastRun?.generated ?? 0;
  const health = lastRun?.health || 'healthy';
  const stale = Date.now() - Date.parse(lastRun?.finished_at) > (status?.schedule_hours || 6) * 7200000;
  const overdue = Date.now() - Date.parse(status?.next_retry_at) > 86400000;
  const healthy = Boolean(lastRun) && !stale && !overdue && health === 'healthy';
  const usage = lastRun?.usage || status?.last_run?.usage;
  const cost = Number(usage?.estimated_usd || 0);
  const tokens = Number(usage?.total_tokens || 0);
  const headline = !lastRun ? '발행 상태 미확인' : stale ? '예정 주기의 두 배 이상 갱신 지연'
    : lastRun.budget_reached ? '비용 보호 기준에 따라 생성 일시 중지'
    : health === 'degraded'
    ? '자동 발행 점검이 필요합니다.'
    : overdue ? '재시도 기한이 하루 이상 지난 논문이 있습니다.'
    : health === 'warning'
      ? '발행 후보 또는 보류 내역 확인 필요'
      : '연구 아카이브가 정상적으로 갱신 중입니다.';
  return <section className="system-note" aria-label="발행 현황"><span className={`system-dot ${healthy ? '' : 'warning'}`} /><p><strong>{headline}</strong> 최근 실행 {ago(lastRun?.finished_at)} · 이번 실행 {generated}편 · 누적 {totalPapers}편</p><span className="system-cost">최근 API 추정 <strong>${cost.toFixed(4)}</strong> · {tokens.toLocaleString()} tokens</span><span className="system-quiet">자동 발행 · 품질 검증 · 영구 아카이브</span></section>;
}
