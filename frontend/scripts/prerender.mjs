import { mkdir, readFile, unlink, writeFile } from 'node:fs/promises'
import { escape, firstPaint, heroPoster, pathFor, startStyle } from './first-paint.mjs'

const site = 'https://gaokao.xn--sqrp13btua.top'
const pages = JSON.parse(await readFile('src/pageMetadata.json', 'utf8'))
const manifest = JSON.parse(await readFile('dist/build-manifest.json', 'utf8'))
const shell = (await readFile('dist/index.html', 'utf8'))
  .replace('<link rel="stylesheet"', '<link rel="stylesheet" media="print" fetchpriority="high" data-app-styles')
const image = site + heroPoster
const publicPages = Object.keys(pages).filter(key => pages[key].index)
const routeChunks = {
  schools: 'Data2Catalog', specials: 'Data2Catalog', admissions: 'Data2Trial',
  'score-rank': 'Data2ScoreRank', groups: 'Data2Groups', plan: 'HistoricalPlan', dictionary: 'Data2Dictionary',
  library: 'ResourceLibrary', 'school-detail': 'Data2SchoolDetail', 'school-admin': 'SchoolContentAdmin',
  'popular-cities': 'PopularCities', 'popular-majors': 'PopularMajors', 'university-rankings': 'UniversityRankings',
  mentor: 'MentorDirectory', ai: 'AiAnalysis', account: 'AccountView', login: 'AuthView', register: 'AuthView',
}

for (const [key, page] of Object.entries(pages)) {
  const path = pathFor(key)
  const url = site + path
  const title = key === 'home' ? '海峡志愿 | 高考志愿查询与规划' : page.label + ' | 海峡志愿'
  const meta = [
    '<title>' + escape(title) + '</title>',
    '<link rel="canonical" href="' + url + '">',
    '<meta name="description" content="' + escape(page.description) + '">',
    '<meta name="robots" content="' + (page.index ? 'index,follow' : 'noindex,follow') + '">',
    ...Object.entries({
      type: 'website', site_name: '海峡志愿', locale: 'zh_CN', title, description: page.description,
      url, image, 'image:width': '1424', 'image:height': '752', 'image:alt': '海峡志愿校园海报',
    }).map(([name, value]) => '<meta property="og:' + name + '" content="' + escape(value) + '">'),
    '<meta name="twitter:card" content="summary_large_image">',
    startStyle,
  ]
  const chunk = manifest['src/components/' + routeChunks[key] + '.vue']
  if (chunk) {
    meta.push('<link rel="modulepreload" href="/' + chunk.file + '">')
    for (const css of chunk.css ?? []) meta.push('<link rel="preload" as="style" crossorigin href="/' + css + '">')
  }
  if (key === 'home') {
    meta.push('<link rel="preload" as="image" fetchpriority="high" href="' + heroPoster + '">')
  }
  if (key === 'score-rank') {
    meta.push('<link rel="preload" as="fetch" crossorigin="use-credentials" href="/api/data2/score-rank/options">')
  }
  const html = shell.replace('<title>海峡志愿</title>', meta.join('\n    '))
    .replace('<div id="app"></div>', '<div id="app">' + firstPaint(key, pages, publicPages) + '</div>')
  const dir = key === 'home' ? 'dist' : 'dist/' + key
  await mkdir(dir, { recursive: true })
  await writeFile(dir + '/index.html', html)
}

const sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
  publicPages.map(name => '  <url><loc>' + site + pathFor(name) + '</loc></url>').join('\n') + '\n</urlset>\n'
await writeFile('dist/sitemap.xml', sitemap)
await writeFile('dist/robots.txt', 'User-agent: *\nDisallow: /api/\nDisallow: /_AMapService/\nSitemap: ' + site + '/sitemap.xml\n')
await unlink('dist/build-manifest.json')

