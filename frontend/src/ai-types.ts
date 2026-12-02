export type AiSource = { id: string; title: string; url: string; note: string; kind?: 'web' | 'file' }
export type AiToolActivity = {
  id: number
  label: string
  kind: 'data' | 'document' | 'web'
  status: 'running' | 'complete' | 'empty' | 'error' | 'needs-input' | 'interrupted'
  count?: number
  source_ids?: string[]
}

export type ChatMessage = {
  role: 'user' | 'assistant'
  content: string
  sources?: AiSource[]
  steps?: string[]
  trace?: AiToolActivity[]
  truncated?: boolean
  incomplete?: boolean
}

const basisLabel = '【判断依据】'

export function splitAdvisorAnswer(content: string, partial = false) {
  const leading = content.trimStart()
  if (partial && basisLabel.startsWith(leading)) return { summary: '', answer: '' }
  if (!leading.startsWith(basisLabel)) return { summary: '', answer: content }

  const afterLabel = leading.slice(basisLabel.length)
  const newline = afterLabel.indexOf('\n')
  const summary = (newline < 0 ? afterLabel : afterLabel.slice(0, newline)).trim()
  const answer = newline < 0 ? '' : afterLabel.slice(newline + 1).trimStart()
  if (summary.length > 200 || (!summary && (!partial || answer))) return { summary: '', answer: content }
  return { summary, answer }
}
