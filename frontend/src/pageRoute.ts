import pages from './pageMetadata.json'

export type View = keyof typeof pages
export const canonicalOrigin = 'https://gaokao.xn--sqrp13btua.top'

function isView(name: string): name is View {
  return Object.prototype.hasOwnProperty.call(pages, name)
}

export function pageHref(view: View, params = new URLSearchParams()) {
  return (view === 'home' ? '/' : '/' + view + '/') + (params.size ? '?' + params : '')
}

export function currentPath() {
  const [legacy, query = ''] = location.hash.slice(1).split('?')
  if (legacy && isView(legacy)) return pageHref(legacy, new URLSearchParams(query))
  const segment = location.pathname.replace(/^\/|\/$/g, '')
  return pageHref(isView(segment) ? segment : 'home', new URLSearchParams(location.search))
}

export function readRoute(path: string) {
  const [pathname = '/', query = ''] = path.split('?')
  const segment = pathname.replace(/^\/|\/$/g, '')
  const target = isView(segment) ? segment : 'home'
  const params = new URLSearchParams(query)
  const schoolId = Number(params.get('id')) || 0
  const view = (target === 'school-detail' || target === 'school-admin') && schoolId < 1 ? 'schools' : target
  return { view, params, schoolId }
}

export function updatePageMetadata(view: View) {
  const page = pages[view]
  const title = view === 'home' ? '海峡志愿 | 高考志愿查询与规划' : page.label + ' | 海峡志愿'
  const canonical = canonicalOrigin + pageHref(view)
  document.title = title
  document.querySelector('link[rel=canonical]')?.setAttribute('href', canonical)
  document.querySelector('meta[name=description]')?.setAttribute('content', page.description)
  document.querySelector('meta[name=robots]')?.setAttribute('content', page.index ? 'index,follow' : 'noindex,follow')
  for (const [name, value] of Object.entries({ title, description: page.description, url: canonical })) {
    document.querySelector('meta[property="og:' + name + '"]')?.setAttribute('content', value)
  }
}

