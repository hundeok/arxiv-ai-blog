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

test('manual analytics waits for a resolved paper and tracks A → B → A exactly once per visit',async t=>{
  const {default: Analytics} = await server.ssrLoadModule('/src/components/Analytics.jsx');
  const calls = [];
  globalThis.window = {location:new URL('https://example.org/#read=1'),gtag:(_,name,p)=>calls.push([name,p])};
  globalThis.document = {querySelector:()=>true};
  t.after(()=>{delete globalThis.window;delete globalThis.document;});
  let tree;
  for (const id of [null,'a','a','b','a']) {
    const view = React.createElement(Analytics,{page:id && '/papers/'+id,title:id,paperId:id});
    act(()=>{if(tree) tree.update(view); else tree=create(view);});
  }
  act(()=>tree.unmount());
  assert.deepEqual(calls.map(([name,p])=>[name,p.page_location,p.page_title]),
    ['a','b','a'].flatMap(id=>['page_view','paper_view'].map(name=>[name,'https://example.org/papers/'+id,id+' | ArXiv Research Desk'])));
});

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

test('topic trends use adjacent periods only, including after legacy data', async () => {
  const render = delta => ({ insights: { ...insights, topic_distribution: [
    { ...insights.topic_distribution[0], trend_delta_pct: 98.7, period_delta_pct: delta }
  ] } });
  const before = await sequence('InsightsSection', [render(undefined), render(null)]);
  assert.doesNotMatch(before, /98\.7%p|null%p|undefined%p/);
  const after = await sequence('InsightsSection', [render(null), render(1.5)]);
  assert.match(after, /\+1\.5%p/);
  assert.match(after, /직전 30일/);
});

test('insights and briefings can arrive independently; operator metrics stay off reader pages', async () => {
  const full = { insights, briefings, papers };
  const failed = { ...insights, performance: {
    ...insights.performance, ga4_status: 'warning', gsc_status: 'ok',
    site_28d: { page_views: 987654321, search_impressions: 0, search_clicks: 0 },
  } };
  for (const early of [{ insights }, { briefings }]) {
    const output = await sequence('InsightsSection', [{}, early, full, { ...full, insights: failed }]);
    assert.doesNotMatch(output, /집계 미확인|사이트 조회|형식 검사 통과|GA4/);
    assert.doesNotMatch(output, /987,?654,?321/);
    assert.match(output, /주제 비중/);
  }
});

test('evidence selector switches both cohorts, including a zero-count recent period', async () => {
  const {default: View} = await server.ssrLoadModule('/src/components/EvidenceRadar.jsx');
  const sample = {topic_distribution: [
    {topic:'A',period_delta_pct:10,previous_count:0,recent_count:5},
    {topic:'B',period_delta_pct:-9,previous_count:5,recent_count:0}],
    comparison_windows:{
      recent:{size:50,by_topic:{A:['1','2','3','4','5']}},
      previous:{size:56,by_topic:{B:['6','7','8','9','10']}}
    }};
  const index = new Map(Array.from({length:10},(_,i)=>[String(i+1),{id:String(i+1),published:'2026-12-01',korean_title:'연구'}]));
  let tree;
  act(()=>{tree=create(React.createElement(View,{insights:sample,papers:index}));});
  assert.equal(tree.root.findAllByType('a')[0].props.href,'/papers/1');
  act(()=>tree.root.findAllByType('button')[1].props.onClick());
  assert.equal(tree.root.findAllByType('a')[0].props.href,'/papers/6');
  assert.match(JSON.stringify(tree.toJSON()),/수록된 논문이 없습니다/);
  act(()=>tree.unmount());
});
