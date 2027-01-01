export function nextReading(paper, byId) {
  const seen = new Set([paper.id]);
  const result = [];
  for (const id of paper.related_ids || []) {
    const row = byId.get(id);
    if (seen.has(id) || row?.quality?.status !== 'ready') continue;
    seen.add(id);
    const shared = (row.tags || []).filter(tag => paper.tags?.includes(tag)).slice(0, 2);
    const reason = shared.length ? '공통 주제 · ' + shared.join(' / ') : '관련 키워드 · ' + row.topic;
    result.push({ row, label: reason + ' · 약 ' + row.reading_minutes + '분' });
    if (result.length === 3) break;
  }
  return result;
}

export function observeReading(section, track, surface) {
  const params = { paper_id: section.dataset.source, surface };
  let seen = false;
  function show() {
    if (seen) return;
    seen = true;
    observer?.disconnect();
    track('related_view', params);
  }
  const observer = typeof IntersectionObserver === 'function'
    ? new IntersectionObserver(entries => {
        if (entries.some(entry => entry.isIntersecting)) show();
      }) : null;
  observer?.observe(section.querySelector('a'));
  function click(event) {
    const link = event.target.closest('a[data-next]');
    if (!link) return;
    show();
    track('related_open', { ...params, next_id: link.dataset.next, position: Number(link.dataset.rank) });
  }
  section.addEventListener('click', click);
  return () => {
    observer?.disconnect();
    section.removeEventListener('click', click);
  };
}
