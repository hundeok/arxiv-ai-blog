const key = 'desk.saved.v1';
const valid = row => /^(?:\d{4}_\d{4,5}(?:v\d+)?|post_[A-Za-z0-9_-]{1,120})$/.test(row?.id)
  && typeof row.title === 'string' && row.title.length > 0;

export function readShelf() {
  try {
    const rows = JSON.parse(localStorage.getItem(key) ?? '[]');
    if (Array.isArray(rows) && rows.every(valid)) return rows;
  } catch { /* storage disabled */ }
  return null;
}

export function toggleSaved(item) {
  const rows = readShelf();
  if (!rows || !valid(item)) return false;
  const rest = rows.filter(row => row.id !== item.id);
  if (rest.length === rows.length) rest.unshift({id:item.id,title:item.title});
  try { localStorage.setItem(key, JSON.stringify(rest)); }
  catch { return false; }
  window.dispatchEvent(new Event('desk-saved'));
  return true;
}

export function onShelfChange(update) {
  const events = ['storage','desk-saved','pageshow'];
  events.forEach(name => window.addEventListener(name, update));
  return () => events.forEach(name => window.removeEventListener(name, update));
}
