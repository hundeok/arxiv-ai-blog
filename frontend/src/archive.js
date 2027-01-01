export const PAGE_SIZE = 24;
const base = '/content/archive-v1';

function check(ok) {
  if (!ok) throw new Error('Invalid archive snapshot');
}

function validate(rows, size) {
  check(Array.isArray(rows) && rows.length === size && size > 0);
  check(rows.every(p => typeof p?.id === 'string' && p.id && p.korean_title &&
    (!p.tags || Array.isArray(p.tags)) && (!p.authors || Array.isArray(p.authors))));
  check(new Set(rows.map(p => p.id)).size === size);
}

export function summarize(rows) {
  validate(rows, rows?.length);
  const counts = new Map();
  for (const p of rows) {
    for (const tag of p.tags || []) counts.set(tag, (counts.get(tag) || 0) + 1);
  }
  return {
    total: rows.length,
    code: rows.filter(p => p.github_url).length,
    topics: [...counts].sort((a,b) => b[1] - a[1] || a[0].localeCompare(b[0], 'ko')),
  };
}

export function archiveFiles(rows, references, version) {
  const summary = summarize(rows);
  const ids = new Set();
  JSON.stringify(references, (_, value) => {
    if (typeof value === 'string') ids.add(value);
    return value;
  });
  const first = rows.slice(0, PAGE_SIZE);
  const extras = rows.slice(PAGE_SIZE).filter(p => ids.has(p.id)).map(p => ({
    id: p.id, topic: p.topic, korean_title: p.korean_title,
    korean_subtitle: p.korean_subtitle, published: p.published,
    github_url: p.github_url, institution: p.institution, tags: p.tags,
    lens: p.lens?.eng ? { eng: p.lens.eng } : undefined,
  }));
  const files = { 'home.json': { ...summary, version, first, extras } };
  for (let i = PAGE_SIZE; i < rows.length; i += PAGE_SIZE) {
    files[version + '/' + i + '.json'] = { version, offset: i, rows: rows.slice(i, i + PAGE_SIZE) };
  }
  const fields = ['id','original_title','korean_title','korean_subtitle','authors','tags',
    'institution','github_url','published','topic','reading_minutes','figure_url','lens'];
  files[version + '/search.json'] = { version, rows: rows.map(p =>
    Object.fromEntries(fields.map(key => [key, p[key]]))) };
  return files;
}

// One cache per mounted app. Never append a different deployment's page.
export function archiveReader(request = fetch) {
  const cache = new Map();
  function read(path) {
    if (!cache.has(path)) cache.set(path, request(path).then(res => {
      check(res.ok);
      return res.json();
    }));
    return cache.get(path);
  }
  let legacy = false;
  return async function load(mode, limit) {
    if (!legacy && mode !== 'full') {
      try {
        const home = await read(base + '/home.json');
        const { total, version, first, extras, topics, code } = home;
        check(Number.isSafeInteger(total) && /^[a-f0-9]{16}$/.test(version));
        check(Array.isArray(topics) && topics.every(t => Array.isArray(t) && t.length === 2)
          && Number.isInteger(code) && Array.isArray(extras));
        validate(first, Math.min(total, PAGE_SIZE));
        if (extras.length) validate(extras, extras.length);
        const path = base + '/' + version + '/';
        if (mode === 'search') {
          const index = await read(path + 'search.json');
          check(index.version === version);
          validate(index.rows, total);
          return { ...home, rows: index.rows };
        }
        const rows = first.slice();
        while (rows.length < Math.min(total, limit)) {
          const page = await read(path + rows.length + '.json');
          check(page.version === version && page.offset === rows.length);
          validate(page.rows, Math.min(PAGE_SIZE, total - rows.length));
          rows.push(...page.rows);
        }
        validate(rows, rows.length);
        return { ...home, rows };
      } catch {
        legacy = true;
      }
    }
    const rows = await read('/content/metadata.json');
    return { ...summarize(rows), rows, full: true };
  };
}
