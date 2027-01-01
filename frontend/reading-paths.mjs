import { pages, topicReports } from './src/desk.js';
import { nextReading } from './src/next-reading.js';
import { parsePanel, scopeLabel } from './src/panels.js';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import React from 'react';
import { renderToStaticMarkup as render } from 'react-dom/server';

const h = React.createElement;
const escapedPanel = /<p>&lt;script type=&quot;application\/json&quot; id=&quot;ai-comments&quot;&gt;<\/p>[\s\S]*?<p>&lt;\/script&gt;<\/p>/g;
function panel(filename) {
  const raw = readFileSync('dist/content/' + filename, 'utf8');
  const json = raw.match(/<script type="application\/json" id="ai-comments">([\s\S]*?)<\/script>/)?.[1];
  const cards = parsePanel(json).map((entry,i) =>
    h('div',{key:i,className:'panel-card'}, h('strong',null,String(entry.author || 'AI 패널')), h('p',null,entry.content)));
  return cards.length ? render(h('details',{'data-nosnippet':''},
    h('summary',null,'이전 AI 가상 토론 보기 · 실제 발언 아님'),
    h('div',{className:'panel-list'},cards))) : '';
}

export function buildReadingPaths(all, papers, template, site) {
  const months = new Map();
  for (const p of papers) {
    const month = p.published.slice(0,7);
    if (!/^\d{4}-\d{2}$/.test(month)) throw Error('Invalid month: '+p.id);
    if (!months.has(month)) months.set(month, []);
    months.get(month).push(p);
  }
  const urls = [];
  const path = month => '/archive/' + month + '/';
  const monthNav = render(h('nav',{'aria-label':'원논문 발표월',className:'month-nav'},
    [...months.keys()].map(m=>h('a',{key:m,href:path(m)},m))));
  for (const [month, rows] of months) {
    const title = month.replace('-','년 ') + '월 AI 논문 해설';
    const topics = new Map();
    for (const p of rows) {
      const key = p.topic || 'AI 연구';
      if (!topics.has(key)) topics.set(key,[]);
      topics.get(key).push(p);
    }
    const content = render(h('main',{className:'site-shell'},
      h('p',null,h('a',{href:'/'},'ArXiv Research Desk'), ' / ',h('a',{href:'/archive/'},'전체 검색')),
      h('h1',null,title), h('p',null,'원논문 발표일 기준 · '+rows.length+'편 · 대표 주제별로 모았습니다.'),
      h('nav',{className:'month-nav'},[...topics.keys()].map((t,i)=>h('a',{key:t,href:'#group-'+i},t))),
      [...topics].map(([topic,items],i)=>h('section',{key:topic,id:'group-'+i},
        h('h2',null,topic+' · '+items.length+'편'),
        items.map(p=>h('p',{key:p.id},h('time',null,p.published.slice(5)),' · ',
          h('a',{href:'/papers/'+p.id},p.korean_title)))))));
    const head = template.split('</head>')[0].replace(/<script type="module"[^>]*><\/script>/g,'')
      .replace(/<title>[\s\S]*?<script async data-ga=/,()=>render(h(React.Fragment,null,
        h('title',null,title+' | ArXiv Research Desk'),
        h('meta',{name:'description',content:title+' '+rows.length+'편. '+[...topics.keys()].slice(0,5).join(', ')+' 등 주제별 해설과 원문 링크.'}),
        h('link',{rel:'canonical',href:site+path(month)})))+'<script async data-ga=')
      .replace('send_page_view: false','send_page_view: true');
    mkdirSync('dist'+path(month),{recursive:true});
    writeFileSync('dist'+path(month)+'index.html',head+'</head><body>'+content+'<footer class="site-shell">'+monthNav+'</footer></body></html>');
    urls.push(path(month));
  }
  let fixed = 0;
  const byId = new Map(papers.map(p => [p.id, p]));
  const metrics = JSON.parse(readFileSync('src/metrics-guide.json','utf8'));
  const module = readFileSync('src/next-reading.js','utf8');
  writeFileSync('dist/shelf.js', readFileSync('src/shelf.js','utf8') + `
const save = document.querySelector('[data-save]');
const guide = document.querySelector('[data-metrics]');
guide?.addEventListener('click',()=>window.gtag?.('event','guide_open',{
  guide_id:'metrics',paper_id:guide.dataset.metrics
}));
if (save) {
  const item = {id:save.dataset.save,title:document.querySelector('article h1').textContent};
  const update = () => {
    const saved = !!readShelf()?.some(row => row.id === item.id);
    save.setAttribute('aria-pressed',String(saved));
    save.textContent = saved ? '✓ 저장됨 · 해제' : '＋ 나중에 읽기';
    save.hidden = false;
  };
  onShelfChange(update);
  update();
  save.onclick = () => {
    document.getElementById('save-status').textContent = toggleSaved(item)
      ? '' : '브라우저 저장 공간을 확인하세요.';
  };
}
`);
  writeFileSync('dist/next-reading.js', module + `
const section = document.querySelector('[data-source]');
if (section) observeReading(section, (name, params) => window.gtag?.('event', name, params), 'static');
`);
  for (const p of all) {
    const links = nextReading(p, byId);
    const related = links.length ? render(h('section', {className:'related','data-source':p.id,'aria-label':'관련 논문'},
      h('h2',null,'이어서 읽을 연구'),
      h('ul',null,links.map(({row,label},i)=>h('li',{key:row.id},
        h('a',{href:'/papers/'+row.id,'data-next':row.id,'data-rank':i+1},
          h('span',null,label),h('strong',null,row.korean_title),h('span',null,row.korean_subtitle)))))))
      + '<script type="module" src="/next-reading.js"></script>' : '';
    const file = 'dist/papers/'+p.id+'/index.html';
    const reportPath = topicReports[p.id];
    const report = reportPath ? render(h('aside',{className:'related'},
      h('a',{href:reportPath},'심층 읽기 · '+pages[reportPath][1]+' →'))) : '';
    const compare = metrics.papers.includes(p.id) ? render(h('aside',{className:'related'},
      h('a',{href:metrics.path,'data-metrics':p.id},'비교 읽기 · '+metrics.title+' →'))) : '';
    const month = p.published.slice(0,7);
    const hasMonth = byId.has(p.id) && months.has(month);
    const tools = render(h('div',{className:'save-actions'},
      h('button',{hidden:true,type:'button','data-save':p.id},'＋ 나중에 읽기'),
      h('a',{href:'/archive/#saved'},'내 서재'),
      hasMonth && h('a',{href:path(month)},month+' 발표 논문'),
      h('span',{id:'save-status',role:'status'})));
    const html = readFileSync(file,'utf8')
      .replace(/<span>· 구조 품질 \d+점<\/span>/,()=>render(h('span',null,scopeLabel(p))))
      .replace('</article>',()=>render(h('p',null,
        h('a',{href:'/about/'},'검토 기준'), ' · ',
        h('a',{href:'/contact/?paper='+encodeURIComponent(p.id)},'이 해설 정정 요청')))+ '</article>')
      .replace('</article>',()=>'</article>'+compare+report)
      .replace(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g,(tag, raw)=>{
        const schema = JSON.parse(raw);
        if (!hasMonth || schema['@type'] !== 'BreadcrumbList') return tag;
        Object.assign(schema.itemListElement[1], {name:month+' 발표 논문',item:site+path(month)});
        return tag.replace(raw,()=>JSON.stringify(schema).replaceAll('<','\\u003c'));
      })
      .replace('</h1>',()=>'</h1>'+tools+'<script type="module" src="/shelf.js"></script>')
      .replace('</head>','<link rel="stylesheet" href="/shelf.css"></head>')
      .replace(/<section class="related" aria-label="관련 논문">[\s\S]*?<\/section>/,()=>related)
      .replace(/<p>[^<]*\]\(\/go\/v1\/[^<]*<\/p>/g,'')
      .replace(/<blockquote>\s*<p><strong>🔗 함께 읽어볼 만한 관련 문서<\/strong><\/p>\s*<\/blockquote>/g,'')
      .replace(escapedPanel,()=>{fixed++;return panel(p.filename);})
      .replace('href="/?p='+p.id+'"','href="/#read='+encodeURIComponent(p.id)+'"')
      .replace('</nav>',()=>'<a href="/archive/">논문 검색</a><a href="/compare/">대조 분석</a></nav>');
    if (html.includes('&lt;script type=&quot;application/json')) throw Error('Unconverted panel '+p.id);
    writeFileSync(file,html);
  }
  console.log('Static panels processed:',fixed);
  return {urls,monthNav};
}
