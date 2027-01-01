import React from 'react';

export default function RunCost({ status }) {
  const usage = (status?.last_publication_run || status?.last_run)?.usage;
  const day = status?.cost_snapshot;
  if (!Number.isFinite(usage?.estimated_usd)) return <>발행 비용 집계 미확인</>;
  return <>
    최근 발행 추정 <strong>${usage.estimated_usd.toFixed(4)}</strong>
    {Number.isFinite(usage.total_tokens) && <> · {usage.total_tokens.toLocaleString()} tokens</>}
    {Number.isFinite(day?.day_estimated_usd) && <><br />{day.date_utc} UTC 전체 추정 ${day.day_estimated_usd.toFixed(4)}
      {day.day_unknown > 0 && <> · 미확인 {day.day_unknown}건</>}
      {Math.abs(day.state_minus_ledger_usd) > 0.00000001 && <> · 장부 대조 필요</>}
    </>}
  </>;
}
