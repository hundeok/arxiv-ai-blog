import { buildReadingPaths } from './reading-paths.mjs';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { createServer } from 'vite';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { pages } from './src/desk.js';

const site = 'https://arxiv-ai-blog.vercel.app';
const read = file => readFileSync('dist/' + file, 'utf8');
const data = name => JSON.parse(read('content/' + name + '.json'));
const template = read('index.html');
const sitemap = read('sitemap.xml');
const papers = data('metadata').filter(p => sitemap.includes(site + '/papers/' + p.id + '</loc>'));
const {urls: months, monthNav} = buildReadingPaths(data('metadata'),papers,template,site);
const server = await createServer({configFile:false, publicDir:false, appType:'custom',
  server:{middlewareMode:true,hmr:false,ws:false,watch:null},optimizeDeps:{noDiscovery:true}});
const h = React.createElement;
const load = async name => (await server.ssrLoadModule('/src/components/' + name + '.jsx')).default;
try {
  const [Front, Insights, Compare, Lab, Card] = await Promise.all(
    ['FrontPage','InsightsSection','ShowdownSection','ResearchLabSection','PaperCard'].map(load));
  const insights = data('insights');
  const {briefings} = data('weekly-briefings');
  const {showdowns} = data('paper-showdowns');
  const lab = data('research-lab');
  const {dossiers} = data('deep-dossiers');
  const Tools = await load('ResearchTools');
  const views = {
    ...Object.fromEntries(Object.keys(pages).filter(path=>path==='/tools/' || path.startsWith('/topics/'))
      .map(path=>[path,h(Tools,{path})])),
    '/': h(Front,{papers,insights,total:lab.total_papers,briefing:briefings[0],comparison:showdowns[0]}),
    '/insights/':h(Insights,{papers,insights,briefings}),
    '/compare/':h(Compare,{papers,showdowns}),
    '/archive/': h('div',{className:'paper-grid'},papers.slice(0,24).map(paper=>h(Card,{key:paper.id,paper}))),
  };
  for (const [path,[,heading,description]] of Object.entries(pages)) {
    const title = heading + ' | ArXiv Research Desk';
    const schema = { '@context':'https://schema.org','@type':path==='/'?'WebSite':path.startsWith('/topics/')?'Article':'CollectionPage',
      name:path==='/'?'ArXiv Research Desk':heading,description,url:site+path,inLanguage:'ko' };
    const body = renderToStaticMarkup(h('main',{className:'site-shell'},
      h('nav',{className:'studio-index'},Object.entries(pages).map(([url,[label]])=>h('a',{key:url,href:url},label))),
      path==='/'?null:h('h1',null,heading),
      views[path] || h(Lab,{lab,papers,dossiers,activeTab:path.split('/')[2] || 'best'}),
      h('nav',{className:'studio-index','aria-label':'사이트 안내'},
        h('a',{href:'/about/'},'운영 원칙'),
        h('a',{href:'/ai-policy/'},'AI·저작권 고지'),
        h('a',{href:'/privacy/'},'개인정보처리방침'),
        h('a',{href:'/contact/'},'문의·정정'))));
    const html = template.replace(/<title>.*?<\/title>/,'<title>'+ title +'</title>')
      .replace(/((?:name|property)="(?:twitter:|og:)?description" content=")[^"]*/g,'$1'+description)
      .replace(/((?:name|property)="(?:twitter:|og:)title" content=")[^"]*/g,'$1'+title)
      .replace(/(rel="canonical" href="|property="og:url" content=")[^"]*/g,'$1'+site+path)
      .replace(/<script type="application\/ld\+json">[\s\S]*?<\/script>/,()=>'<script type="application/ld+json">'+JSON.stringify(schema)+'</script>')
      .replace(/<div id="root">[\s\S]*?<\/body>/,()=>'<div id="root">'+body+(path==='/archive/' ? monthNav : '')+'</div></body>');
    mkdirSync('dist'+path,{recursive:true});
    writeFileSync('dist'+path+'index.html',html);
  }
  writeFileSync('dist/content/months.json',JSON.stringify(months.map(p=>p.split('/')[2])));
  const urls = Object.keys(pages).slice(1).concat(months).map(path=>'  <url><loc>'+site+path+'</loc></url>').join('\n');
  writeFileSync('dist/sitemap.xml',sitemap.replace('</urlset>',urls+'\n</urlset>'));
} finally {await server.close();}
