// Some legacy exports append extra closing braces after a complete list.
// Never evaluate or invent missing text; accept only validated string fields.
export function scopeLabel(paper) {
  if (paper.review_scope === 'unconfirmed') return '출처 미확인 · 인용 보류';
  if (!paper.reviewed_on || !['abstract', 'selected_sections'].includes(paper.review_scope))
    return 'AI 해설 · 개별 대조 기록 없음';
  const scope = paper.review_scope === 'abstract' ? '공식 초록 대조' : '원문 일부 대조';
  return 'AI 해설 · '+scope+' · '+paper.reviewed_on;
}

export function parsePanel(raw) {
  if (typeof raw !== 'string') return [];
  try {
    const rows = JSON.parse(raw.replace(/(}\s*\])[\s}\]]+$/, '$1'));
    return Array.isArray(rows) ? rows.filter(row => typeof row?.content === 'string' &&
      ['role','avatar','author'].every(k => row[k] == null || typeof row[k] === 'string')) : [];
  } catch { return []; }
}
