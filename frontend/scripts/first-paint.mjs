import { readFile } from 'node:fs/promises'

export const startStyle = '<style>' + (await readFile('scripts/first-paint.css', 'utf8')).trim() + '</style>'
export const heroPoster = '/images/cinematic/hero-campus.jpg'
export const escape = text => text.replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])
export const pathFor = key => key === 'home' ? '/' : '/' + key + '/'

const primaryLinks = [['home', '首页'], ['schools', '院校库'], ['admissions', '历年录取'], ['ai', 'AI 规划'], ['library', '高考资料库']]

function startHeader(key) {
  const nav = primaryLinks.map(([target, text]) => {
    const current = key === target ? ' aria-current="page"' : ''
    return '<a href="' + pathFor(target) + '"' + current + '>' + text + '</a>'
  }).join('')
  return `<header class="start-header">
    <div class="start-header-inner">
      <a class="start-brand" href="/" aria-label="海峡志愿首页">
        <img src="/images/brand/haixia-strait-mark.svg" width="40" height="40" alt="">
        <span><strong>海峡志愿</strong><small>让选择更有方向</small></span>
      </a>
      <nav class="start-nav" aria-label="主导航">${nav}</nav>
      <div class="start-account"><a class="start-login" href="/login/">登录</a><a class="start-register" href="/register/">注册</a></div>
    </div>
  </header>`
}

function homeIntro(page) {
  return `<section class="start-hero" aria-labelledby="start-title">
    <img class="start-poster" src="${heroPoster}" width="1424" height="752" fetchpriority="high" alt="">
    <div class="start-hero-inner">
      <p class="start-tagline">${escape(page.heroTagline)}</p>
      <h1 id="start-title">${escape(page.headline)}</h1>
      <p class="start-hero-copy">${escape(page.heroSubtitle)}</p>
      <div class="start-actions"><a href="/schools/">探索院校 <span aria-hidden="true">→</span></a><a href="/ai/">AI 志愿规划</a></div>
    </div>
    <div class="start-hero-foot"><span>01 / 05 · Campus Exploration</span><a href="#start-directory">向下探索</a></div>
  </section>`
}

function pageIntro(page) {
  return `<section class="start-page-intro" aria-labelledby="start-title">
    <div class="start-content">
      <p class="start-breadcrumb"><a href="/">首页</a> / ${escape(page.label)}</p>
      <h1 id="start-title">${escape(page.headline)}</h1>
      <p class="start-description">${escape(page.description)}</p>
    </div>
  </section>`
}

export function firstPaint(key, pages, publicPages) {
  const page = pages[key]
  const home = key === 'home'
  const links = publicPages.filter(name => name !== 'home' && name !== key)
    .map(name => '<a href="' + pathFor(name) + '">' + escape(pages[name].label) + '</a>').join('')
  const detail = home ? page.description + ' ' + page.detail : page.detail
  return `<div class="site-start${home ? ' start-home' : ''}" data-start-page="${key}">
    ${startHeader(key)}
    <main>
      ${home ? homeIntro(page) : pageIntro(page)}
      <div class="start-content" id="start-directory">
        ${detail ? '<p class="start-detail">' + escape(detail) + '</p>' : ''}
        <nav class="start-links" aria-label="网站导航">${links}</nav>
      </div>
    </main>
  </div>`
}
