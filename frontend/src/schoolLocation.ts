// Accept a school or whole campus, excluding facilities inside/near the school.
export function matchesSchoolPoi(school: string, poi: { name?: string; type?: string }) {
  const normalize = (s: string) => s.normalize('NFKC').replace(/\s/g, '')
  const expected = normalize(school), actual = normalize(poi.name || '')
  if (actual === expected) return true
  if (!actual.startsWith(expected)) return false
  const suffix = actual.slice(expected.length)
  if (/附属|医院|幼儿|中学|小学|停车|餐厅|宾馆|宿舍|学院/.test(suffix)) return false
  if (!poi.type?.includes('高等院校')) return false
  return /^\([^)]*(?:校区|校本部|本部|东院|西院|南院|北院)[^)]*\)$/.test(suffix) || /^[^()\-—]{1,20}校区$/.test(suffix)
}
