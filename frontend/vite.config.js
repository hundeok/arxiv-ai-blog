import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { createHash } from 'node:crypto'
import { archiveFiles } from './src/archive.js'

function currentArchive() {
  return {
    name: 'current-archive',
    apply: 'build',
    generateBundle() {
      const read = name => JSON.parse(readFileSync(resolve('public/content', name + '.json'), 'utf8'))
      const rows = read('metadata')
      const version = createHash('sha256').update(JSON.stringify(rows)).digest('hex').slice(0, 16)
      const refs = ['insights', 'weekly-briefings', 'paper-showdowns', 'research-lab', 'deep-dossiers'].map(read)
      for (const [name, data] of Object.entries(archiveFiles(rows, refs, version))) {
        this.emitFile({ type: 'asset', fileName: 'content/archive-v1/' + name, source: JSON.stringify(data) })
      }
    },
    transformIndexHtml(html) {
      const read = name => JSON.parse(readFileSync(resolve('public/content', name + '.json'), 'utf8'))
      const escape = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
      const items = read('metadata')
      const links = items.slice(0, 6).map(item =>
        '<li><a href="/papers/' + encodeURIComponent(item.id) + '">' + escape(item.korean_title) + '</a></li>')
      const briefing = read('weekly-briefings').briefings[0]
      return html.replaceAll('2,000+편', items.length.toLocaleString('en-US') + '편')
        .replace('<!--LATEST-->', () => links.join(''))
        .replace('<!--WEEKLY-->', () => escape(briefing?.headline || '지난 호 모아보기'))
    },
  }
}

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react(), currentArchive()],
})
