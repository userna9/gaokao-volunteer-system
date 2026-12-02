export interface IntroFact { label: string; value: string; unit: string; quote: string }
export interface IntroTopic { title: string; quote: string }
export function prepareIntro(source: string | null | undefined) {
  const text = (source || '').replace(/\s+/gu, ' ').trim()
  const paragraphs: string[] = []
  let buffer = ''
  for (const sentence of text.split(/(?<=[。！？])/u).filter(Boolean)) {
    const clauses = sentence.length > 320 ? sentence.split(/(?<=[；，])/u).filter(Boolean) : [sentence]
    for (const clause of clauses) {
      if (buffer && buffer.length + clause.length > 240) { paragraphs.push(buffer); buffer = '' }
      buffer += clause
    }
  }
  if (buffer) paragraphs.push(buffer)

  // Only explicitly stated counts with their original approximate qualifiers.
  const count = '(?<value>(?:(?:约|近|逾|超过|超)(?:有|为)?)?\\d+(?:\\.\\d+)?(?:万)?(?:余|多|左右)?)'
  const definitions = [
    { label: '在校生', patterns: [`(?:全日制)?在校(?:本科)?(?:学生|生)(?:人数|规模)?(?:共有|有|为|达到|达|总数为|约为)?\\s*${count}\\s*(?<unit>人)`] },
    { label: '本科专业', patterns: [`${count}\\s*(?<unit>个)(?:招生)?本科专业`, `(?:招生)?本科专业(?:共有|共|有|为|数量为)?\\s*${count}\\s*(?<unit>个)`] },
    { label: '学院', patterns: [`(?:设有|设置|下设|现有|拥有)\\s*${count}\\s*(?<unit>个|所)(?:二级|教学)?学院`, `(?:二级|教学)学院(?:共有|共|有|为)?\\s*${count}\\s*(?<unit>个|所)`] },
    { label: '教职工', patterns: [`(?:现有)?教职工(?:总数)?(?:共有|有|为|达到|达|约为)?\\s*${count}\\s*(?<unit>人)`] }
  ]
  const facts: IntroFact[] = []
  for (const definition of definitions) {
    for (const pattern of definition.patterns) {
      const match = new RegExp(pattern, 'u').exec(text)
      if (!match?.groups) continue
      // Do not interpret the final number of a range as the complete count.
      const prefix = text.slice(Math.max(0, match.index - 12), match.index)
      if (/(?:\d|至|到|—|–|~|～|-|不足|不到|不满|少于|多于|超过|至少|至多|接近|大约|不)\s*$/u.test(prefix) && /^(?:\d|超过|超)/u.test(match[0])) continue
      const context = text.slice(Math.max(0, match.index - 60), match.index).split(/[。；]/u).pop() || ''
      if (/(?:附属医院|附属中学|附属小学)/u.test(context)) continue
      facts.push({ label: definition.label === '在校生' && match[0].includes('本科') ? '在校本科生' : definition.label === '学院' && match[0].includes('教学') ? '教学学院' : definition.label,
        value: match.groups.value!, unit: match.groups.unit!, quote: match[0] })
      break
    }
  }
  const clauses = text.split(/(?<=[。！？；])/u).filter(Boolean)
  const topics: IntroTopic[] = []
  const used = new Set<string>()
  const topicRules = [
    { title: '办学定位', patterns: [/学校(?:立足|坚持|秉承|致力|面向)/u, /(?:是一所|是.*?直属|办学定位|以.*?教育为)/u] },
    { title: '专业与培养', patterns: [/(?:专业群|学科专业体系)/u, /(?:一流本科专业|本科专业)/u, /(?:人才培养|培养模式)/u] },
    { title: '师资与科研', patterns: [/(?:教职工|专任教师|教授.*?人)/u, /(?:重点实验室|科研平台|工程研究中心)/u, /师资队伍/u] },
    { title: '校史沿革', patterns: [/(?:创办于|创建于|溯源于|肇始于|始建于|前身为)/u, /(?:更名为|升格为|改为现名)/u] }
  ]
  for (const rule of topicRules) {
    let quote: string | undefined
    for (const pattern of rule.patterns) {
      quote = clauses.find(clause => pattern.test(clause) && !used.has(clause) && clause.trim().length >= 12)
      if (quote) break
    }
    if (quote) { used.add(quote); topics.push({ title: rule.title, quote }) }
  }
  return { text, paragraphs, facts, topics }
}
