// Some legacy exports append extra closing braces after a complete list.
// Never evaluate or invent missing text; accept only validated string fields.
export function parsePanel(raw) {
  if (typeof raw !== 'string') return [];
  try {
    const rows = JSON.parse(raw.replace(/(}\s*\])[\s}\]]+$/, '$1'));
    return Array.isArray(rows) ? rows.filter(row => typeof row?.content === 'string' &&
      ['role','avatar','author'].every(k => row[k] == null || typeof row[k] === 'string')) : [];
  } catch { return []; }
}
