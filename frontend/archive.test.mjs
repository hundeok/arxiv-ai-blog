import { latency, selection, revision } from './src/research-tools.js';
import { compare } from './public/guides/metrics/metrics.js';
import { searchId } from './src/desk.js';
import { readShelf, toggleSaved } from './src/shelf.js';
import { nextReading, observeReading } from './src/next-reading.js';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { archiveReader, PAGE_SIZE, summarize } from './src/archive.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const raw = read('./public/content/metadata.json');
const source = JSON.parse(raw);
test('serial stages preserve overhead and separate acceleration from elapsed time',()=>{
  assert.deepEqual(latency([400,1200,400,2,1]),{before:2000,after:1400,speed:2000/1400,saved:30});
  assert.equal(latency([400,400,1200,2,1]).saved,10);
  assert.equal(latency([100,0,0,1,2]).speed,1);
  for (const args of [[0,0,0,1,1],[1,1,1,0,1],[-1,1,1,1,1],[1,NaN,0,1,1]]) assert.equal(latency(args),null);
});
test('selection counts distinguish omissions, excess and undefined denominators',()=>{
  assert.deepEqual(selection([2,1,0]),{precision:100,recall:200/3,f1:80,exact:false});
  assert.equal(selection([2,0,1]).precision,200/3);
  assert.equal(selection([0,1,0]).precision,null);
  assert.equal(selection([0,0,1]).recall,null);
  assert.equal(selection([1,0,0]).exact,true);
  for(const args of [[0,0,0],[1,0.1,1],[1,-1,0]]) assert.equal(selection(args),null);
});
test('crawler entry points and editorial pages are reachable without JavaScript',()=>{
  const site='https://arxiv-ai-blog.vercel.app';
  assert.ok(read('./dist/robots.txt').includes('Sitemap: '+site+'/sitemap-index.xml'));
  assert.ok(read('./dist/sitemap-index.xml').includes('<loc>'+site+'/sitemap.xml</loc>'));
  const map=read('./dist/sitemap.xml');
  for(const path of ['/about/','/contact/','/ai-policy/','/privacy/']){
    const html=read('./dist'+path+'index.html');
    assert.ok(html.includes('rel="canonical" href="'+site+path+'"') && html.includes('<h1>'),path);
    assert.ok(map.includes('<loc>'+site+path+'</loc>'),path);
    for(const entry of ['/','/archive/','/tools/','/topics/self-correction/'])
      assert.ok(read('./dist'+entry+'index.html').includes('href="'+path+'"'),entry+path);
  }
  assert.match(read('./dist/ads.txt'),/^google\.com, pub-8295877269663675, DIRECT, f08c47fec0942fa0\s*$/m);
});
test('paired answers separate net change from lost correct answers',()=>{
  const a=revision([80,0,5,15]), b=revision([70,10,15,5]);
  assert.equal(a.delta,b.delta);
  assert.deepEqual(b,{total:100,before:80,after:85,delta:5,net:5,recovery:75,regression:12.5});
  assert.equal(revision([0,0,1,0]).regression,null);
  assert.equal(revision([0,1,0,0]).recovery,null);
  assert.equal(revision([65,15,5,15]).delta,-10);
  for(const n of [NaN,0,-1,0.1,1e9+1]) assert.equal(revision([0,0,0,n]),null);
});
test('tool and report pages link to one another and indexable papers',()=>{
  const tools=read('./dist/tools/index.html');
  const map=read('./dist/sitemap.xml');
  for(const [slug,id] of [['long-context','latency'],['agent-evaluation','selection'],['self-correction','revision']]){
    const path='/topics/'+slug+'/';
    const html=read('./dist'+path+'index.html');
    assert.ok(read('./dist/index.html').includes('href="'+path+'"'));
    assert.ok(map.includes('https://arxiv-ai-blog.vercel.app'+path+'</loc>'));
    assert.ok(html.includes('rel="canonical" href="https://arxiv-ai-blog.vercel.app'+path+'"'));
    assert.ok(tools.includes('href="'+path+'"') && tools.includes('id="'+id+'"'));
    assert.ok(html.includes('href="/tools/#'+id+'"'));
    const links=[...html.matchAll(/href="(\/papers\/[^"]+)"/g)];
    assert.equal(links.length,2);
    for(const [,href] of links) {
      assert.ok(map.includes(href+'</loc>'));
      assert.ok(read('./dist'+href+'/index.html').includes('href="'+path+'"'));
    }
  }
});
test('accuracy changes distinguish points from relative rates and undefined values',()=>{
  assert.deepEqual(compare(80,90),[10,12.5,50]);
  assert.deepEqual(compare(50,60),[10,20,20]);
  assert.equal(compare(90,80)[2],-100);
  assert.deepEqual(compare(100,100),[0,0,null]);
  assert.deepEqual(compare(0,10),[10,null,10]);
  for (const n of [NaN,Infinity,-1,101,null]) assert.equal(compare(n,80),null);
});

test('metrics guide is discoverable, linked both ways and cites matching versions',()=>{
  const {path,title,papers}=JSON.parse(read('./src/metrics-guide.json'));
  const guide=read('./dist'+path+'index.html');
  assert.ok(guide.includes('<h1>'+title+'</h1>'));
  assert.ok(read('./dist/sitemap.xml').includes(path+'</loc>'));
  for(const page of ['/','/compare/',...papers.map(id=>'/papers/'+id+'/')])
    assert.ok(read('./dist'+page+'index.html').includes('href="'+path+'"'),page);
  for(const id of papers){
    assert.ok(guide.includes('href="/papers/'+id+'"'));
    assert.ok(guide.includes('https://arxiv.org/html/'+id.replace('_','.')));
    assert.ok(read('./dist/papers/'+id+'/index.html').includes('data-metrics="'+id+'"'));
  }
});
test('identifier search accepts arXiv links, not lookalike hosts', () => {
  for (const query of ['arXiv:2610.37571v1', 'https://arxiv.org/abs/2610.37571v1',
    'https://arxiv.org/pdf/2610.37571v1.pdf?download=1', '2610_37571v1'])
    assert.equal(searchId(query),'2610_37571v1');
  assert.equal(searchId('https://arxiv.org.example/pdf/2610.37571'),null);
  assert.equal(searchId('2610.37571'),'2610_37571');
});

test('saved list only writes id and title; malformed storage is preserved', t => {
  let raw = null;
  globalThis.localStorage = {getItem:()=>raw,setItem:(_,s)=>{raw=s;}};
  globalThis.window = new EventTarget();
  t.after(()=>{delete globalThis.localStorage;delete globalThis.window;});
  const item = {id:'2610_37571v1',title:'TeamGym'};
  assert.ok(toggleSaved({...item, query:'not for storage'}));
  assert.deepEqual(readShelf(),[item]);
  assert.ok(toggleSaved(item));
  assert.deepEqual(readShelf(),[]);
  raw = 'invalid';
  assert.equal(toggleSaved(item),false);
  assert.equal(raw,'invalid');
});

test('all paper routes offer saving and indexable breadcrumbs match the visible month',()=>{
  for (const row of source) {
    const html = read('./dist/papers/'+row.id+'/index.html');
    assert.ok(html.includes('data-save="'+row.id+'"'));
    if (html.includes('noindex,follow')) continue;
    const path = '/archive/'+row.published.slice(0,7)+'/';
    const crumb = [...html.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)]
      .map(m=>JSON.parse(m[1])).find(s=>s['@type']==='BreadcrumbList');
    assert.equal(crumb.itemListElement[1].item,'https://arxiv-ai-blog.vercel.app'+path);
    assert.ok(html.includes('href="'+path+'"'));
  }
});
test('static and reader recommendations agree and exclude unverified pages', () => {
  const byId = new Map(source.map(row => [row.id,row]));
  const sitemap = read('./dist/sitemap.xml');
  let total = 0;
  for (const row of source) {
    const html = read('./dist/papers/'+row.id+'/index.html');
    const ids = [...html.matchAll(/href="\/papers\/([^"]+)" data-next="\1"/g)].map(m=>m[1]);
    assert.deepEqual(ids,nextReading(row,byId).map(x=>x.row.id),row.id);
    assert.ok(ids.length > 0 && ids.length <= 3 && !ids.includes(row.id));
    assert.equal(new Set(ids).size,ids.length);
    for (const id of ids) assert.ok(sitemap.includes('/papers/'+id+'</loc>'));
    total += ids.length;
  }
  console.log('Verified next links:',total);
});

test('recommendations record one visibility event, destination, rank and cleanup', t => {
  let callback, listener;
  const events = [];
  globalThis.IntersectionObserver = class {
    constructor(cb){callback=cb;}
    observe(){}
    disconnect(){}
  };
  t.after(()=>{delete globalThis.IntersectionObserver;});
  const stop = observeReading({dataset:{source:'a'},querySelector:()=>({}),
    addEventListener:(_,fn)=>{listener=fn;},removeEventListener:(_,fn)=>assert.equal(fn,listener)},
    (name,params)=>events.push([name,params]),'reader');
  callback([{isIntersecting:false}]);
  assert.equal(events.length,0);
  callback([{isIntersecting:true}]);
  callback([{isIntersecting:true}]);
  listener({target:{closest:()=>({dataset:{next:'b',rank:'2'}})}});
  assert.deepEqual(events,[['related_view',{paper_id:'a',surface:'reader'}],
    ['related_open',{paper_id:'a',surface:'reader',next_id:'b',position:2}]]);
  stop();
});
test('comparison guide and all three paper routes link both ways in production output', () => {
  const { path, papers, title } = JSON.parse(read('./src/efficiency-guide.json'));
  const guide = read('./dist' + path + 'index.html');
  assert.ok(guide.includes('<h1>' + title + '</h1>'));
  assert.ok(guide.includes('guide_paper_open'));
  assert.ok(read('./dist/sitemap.xml').includes(path + '</loc>'));
  assert.equal(new Set(papers).size, 3);
  for (const id of papers) {
    assert.ok(source.some(row => row.id === id));
    assert.ok(guide.includes('href="/papers/' + id + '"'));
    const article = read('./dist/papers/' + id + '/index.html');
    assert.equal(article.split('href="' + path + '"').length, 2);
    assert.ok(article.includes('guide_open'));
  }
});

test('every built paper has one canonical; unverified articles stay out of sitemap and ads', () => {
  const site = 'https://arxiv-ai-blog.vercel.app';
  const urls = [...read('./dist/sitemap.xml').matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1]);
  const listed = new Set(urls);
  assert.equal(listed.size, urls.length);
  for (const { id, filename } of source) {
    const path = '/papers/' + id;
    const page = read('./dist' + path + '/index.html');
    const excluded = read('./dist/content/' + filename).startsWith('> **출처 미확인**');
    assert.doesNotMatch(page,/\/go\/v1\/|&lt;script type=&quot;application|href="\/\?p=/);
    assert.equal(readerId(id),id);
    assert.ok(page.includes('href="/#read='+id+'"'));
    assert.equal(page.split('rel="canonical"').length, 2, id);
    assert.ok(page.includes('rel="canonical" href="' + site + path + '"'), id);
    assert.equal(page.includes('content="noindex,follow"'), excluded, id);
    assert.equal(listed.has(site + path), !excluded, id);
    if (excluded) assert.doesNotMatch(page, /adsbygoogle\.js/, id);
    listed.delete(site + path);
  }
  assert.deepEqual([...listed].filter(url => url.startsWith(site + '/papers/')), []);
});

function client(change = (_, value) => value) {
  const paths = [];
  const load = archiveReader(async path => {
    paths.push(path);
    return { ok: true, json: () => change(path, JSON.parse(read('./dist' + path))) };
  });
  return { paths, load };
}

test('home requests one file; all section references and totals survive', async () => {
  const { paths, load } = client();
  const home = await load('list', PAGE_SIZE);
  assert.deepEqual(paths, ['/content/archive-v1/home.json']);
  assert.deepEqual(home.rows, source.slice(0, PAGE_SIZE));
  const summary = summarize(source);
  for (const key of Object.keys(summary)) assert.deepEqual(home[key], summary[key]);
  const ids = new Set([...home.first, ...home.extras].map(p => p.id));
  const refs = ['research-lab','deep-dossiers','weekly-briefings','paper-showdowns','insights']
    .map(name => read('./public/content/' + name + '.json')).join('');
  for (const p of source) if (refs.includes(JSON.stringify(p.id))) assert.ok(ids.has(p.id), p.id);
});

test('all pages reconstruct the ordered original, no overlap or repeated downloads', async () => {
  const { paths, load } = client();
  await load('list', PAGE_SIZE * 2);
  assert.deepEqual((await load('list', source.length)).rows, source);
  assert.equal(paths.length, Math.ceil(source.length / PAGE_SIZE));
});

test('global search retains every search, filter and display field in order', async () => {
  const { paths, load } = client();
  const { rows } = await load('search');
  assert.equal(paths.length, 2);
  assert.ok(paths[1].endsWith('/search.json'));
  assert.equal(rows.length, source.length);
  rows.forEach((p,i) => {
    for (const k of 'id original_title korean_title korean_subtitle institution authors tags github_url lens published topic figure_url reading_minutes'.split(' ')) {
      assert.deepEqual(p[k], source[i][k]);
    }
  });
});

test('legacy app file unchanged; deep links and archive mode get complete records', async () => {
  assert.equal(read('./dist/content/metadata.json'), raw);
  assert.deepEqual((await client().load('full')).rows, source);
});

test('stale shard, invalid search and broken home fall back without mixing', async () => {
  for (const [suffix, mode] of [['/24.json','list'], ['/search.json','search'], ['/home.json','list']]) {
    const { load } = client((path, data) => path.endsWith(suffix) ? { ...data, version: 'stale' } : data);
    const result = await load(mode, 48);
    assert.equal(result.full, true);
    assert.deepEqual(result.rows, source);
  }
});

test('double failure is reported, not rendered as an empty archive', async () => {
  await assert.rejects(client(() => null).load('list', 24));
});

import { pages, keywordGroups, movements, readerId } from './src/desk.js';
test('desk routes contain real initial content, canonical, tracking and sitemap entry', () => {
  const map = read('./dist/sitemap.xml');
  const site = 'https://arxiv-ai-blog.vercel.app';
  for (const path of Object.keys(pages)) {
    const html = read('./dist'+path+'index.html');
    assert.ok(map.includes('<loc>'+site+path+'</loc>'),path);
    assert.equal(html.split('rel="canonical"').length,2);
    assert.ok(html.includes('rel="canonical" href="'+site+path+'"'),path);
    assert.ok(html.includes('type="module"') && html.includes('data-ga='));
    assert.match(html,/<h1[ >]/);
    assert.doesNotMatch(html,/사이트 조회|GA4 ·|형식 검사 통과|추정 비용|READER &amp; SEARCH/);
  }
});
test('month directories cover exactly the indexable papers without duplicates',()=>{
  const map=read('./dist/sitemap.xml');
  const expected=[...map.matchAll(/<loc>https:\/\/arxiv-ai-blog\.vercel\.app\/papers\/([^<]+)<\/loc>/g)].map(m=>m[1]);
  const linked=[];
  for(const month of JSON.parse(read('./dist/content/months.json'))){
    const path='/archive/'+month+'/';
    const html=read('./dist'+path+'index.html');
    assert.ok(read('./dist/archive/index.html').includes('href="'+path+'"'));
    assert.ok(map.includes(path+'</loc>'));
    assert.ok(html.includes('rel="canonical" href="https://arxiv-ai-blog.vercel.app'+path+'"'));
    assert.doesNotMatch(html,/type="module"/);
    linked.push(...[...html.matchAll(/href="\/papers\/([^"]+)"/g)].map(m=>m[1]));
  }
  assert.deepEqual(linked.sort(),expected.sort());
});
test('related keywords are not added together, unknown deltas are not zero',()=>{
  assert.equal(keywordGroups(['agent','agents','agentic'].map(keyword=>({keyword}))).length,1);
  assert.deepEqual(movements({topic_distribution:[{period_delta_pct:null},{period_delta_pct:0}]}),[{period_delta_pct:0}]);
});

import { parsePanel, scopeLabel } from './src/panels.js';
import { correction } from './public/contact/correction.js';
test('corrections stay on fixed destinations and reject malformed IDs',()=>{
  for(const id of [null,'','../','post_&bcc=x','post_a\r\nbcc:x','https://x','post_<script>'])
    assert.equal(correction(id),null);
  const {mail,issue,article}=correction('2609_11864v1');
  assert.equal(mail.split('?')[0],'mailto:hundeok@naver.com');
  assert.equal(issue.split('?')[0],'https://github.com/hundeok/arxiv-ai-blog/issues/new');
  for(const href of [mail,issue]) assert.ok(new URL(href).searchParams.get('body').includes(article));
});
test('every paper identifies review scope, correction target and optional historical discussion',()=>{
  assert.equal(scopeLabel({reviewed_on:'2027-01-01'}),scopeLabel({}));
  assert.equal(scopeLabel({review_scope:'unknown',reviewed_on:'2027-01-01'}),scopeLabel({}));
  for(const paper of source){
    const {id}=paper;
    const html=read('./dist/papers/'+id+'/index.html');
    assert.ok(correction(id) && html.includes('href="/contact/?paper='+id+'"'),id);
    assert.ok(html.includes(scopeLabel(paper)) && !html.includes('구조 품질 '),id);
    if(html.includes('class="panel-card"')) assert.match(html,/<details data-nosnippet=""><summary>이전 AI 가상 토론 보기 · 실제 발언 아님<\/summary>/,id);
  }
});
test('recover only complete panels, never synthesize broken comments',()=>{
  assert.equal(parsePanel('[{"content":"ok"}]\n } ]').length,1);
  assert.deepEqual(parsePanel('[{"content":"broken"'),[]);
  assert.deepEqual(parsePanel('[{"content":{}}]'),[]);
});

test('radar links and counts match the two disjoint windows', () => {
  const data = JSON.parse(read('./dist/content/insights.json'));
  const seen = new Set();
  const byId = new Map(source.map(p=>[p.id,p]));
  for (const key of ['recent','previous']) {
    const win = data.comparison_windows[key];
    const expected = source.filter(p => p.published >= win.start && p.published <= win.end);
    assert.equal(win.size, expected.length);
    assert.equal(Object.values(win.by_topic).flat().length, win.size);
    for (const t of data.topic_distribution) {
      const ids = win.by_topic[t.topic] || [];
      assert.equal(ids.length,t[key+'_count']);
      assert.deepEqual(ids,expected.filter(p=>p.topic===t.topic).map(p=>p.id));
      for (const id of ids) {
        assert.ok(byId.has(id) && !seen.has(id));
        seen.add(id);
      }
    }
  }
  if (data.topic_distribution.some(t=>Number.isFinite(t.period_delta_pct)))
    assert.match(read('./dist/insights/index.html'),/주제별 근거 논문/);
});

test('reader rejects path segments and normalizes arXiv numbers',()=>{
  assert.equal(readerId('post_../bad'),null);
  assert.equal(readerId('2607.18230v1'),'2607_18230v1');
  assert.equal(readerId('https://example.org'),null);
});
