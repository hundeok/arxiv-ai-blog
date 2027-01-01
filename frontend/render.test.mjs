import { test, after } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { create, act } from 'react-test-renderer';
import { createServer } from 'vite';

const root = fileURLToPath(new URL('.', import.meta.url));
const server = await createServer({
  root, configFile: false, publicDir: false, appType: 'custom',
  server: { middlewareMode: true, hmr: false, ws: false, watch: null },
  optimizeDeps: { noDiscovery: true },
});
after(() => server.close());
const read = name => JSON.parse(readFileSync(root + 'public/content/' + name + '.json', 'utf8'));
const papers = read('metadata');
const lab = read('research-lab');
const { dossiers } = read('deep-dossiers');
const insights = read('insights');
const { briefings } = read('weekly-briefings');

// Keep the same React instance mounted: remounting hides hook-order regressions.
async function sequence(component, steps) {
  const { default: View } = await server.ssrLoadModule('/src/components/' + component + '.jsx');
  let tree;
  try {
    for (const props of steps) {
      const element = React.createElement(View, props);
      act(() => {
        if (tree) tree.update(element);
        else tree = create(element);
      });
    }
    assert.ok(tree.toJSON(), component + ' stayed blank');
    return JSON.stringify(tree.toJSON());
  } finally {
    if (tree) act(() => tree.unmount());
  }
}

test('lab arrives after empty state; cards survive refresh and alternate response order', async () => {
  const full = { lab, dossiers, papers };
  for (const early of [{ lab }, { dossiers }, { papers }]) {
    const output = await sequence('ResearchLabSection', [{}, early, full, {}, full]);
    const first = papers.find(p => p.id === lab.best_papers.overall[0].id);
    assert.ok(first && output.includes(JSON.stringify(first.korean_title)));
  }
});

test('insights and briefings can arrive independently; failed metrics stay unavailable', async () => {
  const full = { insights, briefings, papers };
  const failed = { ...insights, performance: {
    ...insights.performance, ga4_status: 'warning', gsc_status: 'ok',
    site_28d: { page_views: 987654321, search_impressions: 0, search_clicks: 0 },
  } };
  for (const early of [{ insights }, { briefings }]) {
    const output = await sequence('InsightsSection', [{}, early, full, { ...full, insights: failed }]);
    assert.match(output, /집계 미확인/);
    assert.doesNotMatch(output, /987,?654,?321/);
    assert.match(output, /—/);
  }
});
