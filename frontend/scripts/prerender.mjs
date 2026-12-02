import { mkdir, readFile, unlink, writeFile } from 'node:fs/promises'

const site = 'https://gaokao.xn--sqrp13btua.top'
const pages = JSON.parse(await readFile('src/pageMetadata.json', 'utf8'))
const manifest = JSON.parse(await readFile('dist/build-manifest.json', 'utf8'))
const shell = await readFile('dist/index.html', 'utf8')
const pathFor = key => key === 'home' ? '/' : '/' + key + '/'
const escape = text => text.replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])
const heroPoster = '/images/cinematic/hero-campus.jpg'
const image = site + heroPoster
const publicPages = Object.keys(pages).filter(key => pages[key].index)
const routeChunks = {
  schools: 'Data2Catalog', specials: 'Data2Catalog', admissions: 'Data2Trial',
  'score-rank': 'Data2ScoreRank', groups: 'Data2Groups', plan: 'HistoricalPlan', dictionary: 'Data2Dictionary',
  library: 'ResourceLibrary', 'school-detail': 'Data2SchoolDetail', 'school-admin': 'SchoolContentAdmin',
  'popular-cities': 'PopularCities', 'popular-majors': 'PopularMajors', 'university-rankings': 'UniversityRankings',
  mentor: 'MentorDirectory', ai: 'AiAnalysis', account: 'AccountView', login: 'AuthView', register: 'AuthView',
}
const baseStyle = '<style>.site-preview{max-width:69rem;margin:3rem auto;padding:0 5vw;color:#142b44;font:1rem/1.65 system-ui,sans-serif}.site-preview nav{display:flex;flex-wrap:wrap;gap:.45rem 1.15rem}.site-preview h1{font-size:clamp(2.2rem,6vw,3.8rem);line-height:1.15;margin:2rem 0 1rem}.site-preview p{max-width:48rem}.site-preview a{color:#075dbe}.site-preview .site-preview-brand{font-size:1.25rem;font-weight:700;text-decoration:none}@media(prefers-color-scheme:dark){.site-preview{color:#f3f7ff}.site-preview a{color:#8fbeff}}</style>'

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
    baseStyle,
  ]
  const chunk = manifest['src/components/' + routeChunks[key] + '.vue']
  if (chunk) {
    meta.push('<link rel="modulepreload" href="/' + chunk.file + '">')
  }
  if (key === 'home') {
    meta.push('<link rel="preload" as="image" fetchpriority="high" href="' + heroPoster + '">')
  }
  if (key === 'score-rank') {
    meta.push('<link rel="preload" as="fetch" crossorigin="use-credentials" href="/api/data2/score-rank/options">')
  }
  const nav = publicPages.filter(name => name !== 'home' && name !== key)
    .map(name => '<a href="' + pathFor(name) + '">' + escape(pages[name].label) + '</a>').join('')
  const markup = '<main class="site-preview"><a class="site-preview-brand" href="/">海峡志愿</a>' +
    '<h1>' + escape(page.headline) + '</h1><p>' + escape(page.description) + '</p>' +
    (page.detail ? '<p>' + escape(page.detail) + '</p>' : '') +
    '<nav aria-label="网站导航">' + nav + '</nav></main>'
  const html = shell.replace('<title>海峡志愿</title>', meta.join('\n    '))
    .replace('<div id="app"></div>', '<div id="app">' + markup + '</div>')
  const dir = key === 'home' ? 'dist' : 'dist/' + key
  await mkdir(dir, { recursive: true })
  await writeFile(dir + '/index.html', html)
}

const sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
  publicPages.map(name => '  <url><loc>' + site + pathFor(name) + '</loc></url>').join('\n') + '\n</urlset>\n'
await writeFile('dist/sitemap.xml', sitemap)
await writeFile('dist/robots.txt', 'User-agent: *\nDisallow: /api/\nDisallow: /_AMapService/\nSitemap: ' + site + '/sitemap.xml\n')
await unlink('dist/build-manifest.json')

