<script setup lang="ts">
import { computed } from 'vue'
import DOMPurify from 'dompurify'
import { Marked } from 'marked'

const props = defineProps<{ content: string; partial?: boolean }>()

const markdown = new Marked({
  gfm: true,
  breaks: true,
  renderer: {
    heading({ depth, tokens }) {
      const level = Math.max(3, Math.min(depth + 1, 6))
      return '<h' + level + '>' + this.parser.parseInline(tokens) + '</h' + level + '>\n'
    },
    html({ text }) {
      return escapeText(text)
    },
    image({ text }) {
      return escapeText(text)
    },
  },
})

function escapeText(text: string) {
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
}

function answerMarkdown(text: string, partial: boolean) {
  const wrapper = text.match(/^\s*\x60{3}(?:markdown|md)[ \t]*\r?\n/i)
  if (wrapper) text = text.slice(wrapper[0].length).replace(/\r?\n[ \t]*\x60{3}[ \t]*$/, '')
  if (!partial) return text
  const tableDraft = text.match(/(?:^|\n)(?:[ \t]*\|[^\n]*(?:\n|$))+$/)
  if (tableDraft && tableDraft.index !== undefined) {
    const rows = tableDraft[0].trimStart().split('\n')
    const separator = /^\s*\|(?:\s*:?-{2,}:?\s*\|)+\s*$/
    if (!separator.test(rows[1] || '')) return text.slice(0, tableDraft.index)
    if (!text.endsWith('\n') && !/\|\s*$/.test(text)) return text.slice(0, text.lastIndexOf('\n') + 1)
  }
  const lineStart = text.lastIndexOf('\n') + 1
  const line = text.slice(lineStart)
  if (/^[ \t]*(?:#{1,6}|[-+*>]|\d+[.)])[ \t]*$/.test(line)) return text.slice(0, lineStart)
  const boldMarkers = line.match(/(?<!\\)\*\*/g)
  if (!line.includes('\x60') && boldMarkers && boldMarkers.length % 2 === 1) {
    return /\*\*\s*$/.test(line) ? text.replace(/\*\*\s*$/, '') : text.trimEnd() + '**'
  }
  return text
}

const html = computed(() => {
  const rendered = markdown.parse(answerMarkdown(props.content, Boolean(props.partial)), { async: false })
  return DOMPurify.sanitize(
    rendered.replace(/<table>/g, '<div class="ai-answer-table" role="region" aria-label="回答中的表格" tabindex="0"><table>')
      .replace(/<\/table>/g, '</table></div>'),
    {
      ALLOWED_TAGS: ['p', 'br', 'h3', 'h4', 'h5', 'h6', 'strong', 'em', 'del', 'ul', 'ol', 'li', 'blockquote',
        'hr', 'code', 'pre', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'div', 'a'],
      ALLOWED_ATTR: ['href', 'title', 'align', 'class', 'role', 'aria-label', 'tabindex', 'start'],
      ALLOW_DATA_ATTR: false,
      ADD_URI_SAFE_ATTR: ['tabindex', 'align', 'start', 'role'],
      ALLOWED_URI_REGEXP: /^(?:https?:\/\/|mailto:|\/(?![\/\\])|#)/i,
    },
  )
})
</script>

<template>
  <div class="ai-answer" v-html="html"></div>
</template>

<style scoped>
.ai-answer {
  --answer-heading: #142d4a;
  --answer-accent: #1e578d;
  --answer-rule: #cfdeed;
  --answer-soft: #e6f1fd;
  --answer-alternate: #f5f9fd;
  --answer-table: #fff;
  max-width: 100%;
  line-height: 1.76;
  font-size: clamp(14px, 1vw, 16px);
  overflow-wrap: anywhere;
}
html[data-user-theme="dark"] .ai-answer {
  --answer-heading: #f4f8ff;
  --answer-accent: #a9d3ff;
  --answer-rule: #4c6783;
  --answer-soft: #1d3754;
  --answer-alternate: #253c53;
  --answer-table: #1f3045;
}
.ai-answer :deep(> :first-child) { margin-block-start: 0; }
.ai-answer :deep(> :last-child) { margin-block-end: 0; }
.ai-answer :deep(p) { margin-block: 0 0.8em; }
.ai-answer :deep(:is(h3, h4, h5, h6)) {
  color: var(--answer-heading);
  line-height: 1.42;
  font-weight: 750;
  margin-block: 1.25em 0.42em;
}
.ai-answer :deep(h3) { font-size: 1.27em; }
.ai-answer :deep(h4) { font-size: 1.13em; }
.ai-answer :deep(:is(h5, h6)) { font-size: 1.02em; }
.ai-answer :deep(strong) { color: var(--answer-heading); font-weight: 740; }
.ai-answer :deep(:is(ul, ol)) { margin-block: 0.5em 1em; padding-inline-start: 1.45em; }
.ai-answer :deep(li + li) { margin-block-start: 0.35em; }
.ai-answer :deep(li::marker) { color: var(--answer-accent); font-weight: 700; }
.ai-answer :deep(li > p:last-child) { margin-block-end: 0; }
.ai-answer :deep(blockquote) {
  margin: 0.75em 0 1.05em;
  padding: 0.75em 1em;
  border-inline-start: 3px solid var(--answer-accent);
  border-radius: 0 10px 10px 0;
  background: var(--answer-soft);
}
.ai-answer :deep(blockquote > p:last-child) { margin-block-end: 0; }
.ai-answer :deep(blockquote strong) { color: var(--answer-accent); }
.ai-answer :deep(.ai-answer-table) {
  max-width: 100%;
  overflow-x: auto;
  overscroll-behavior-inline: contain;
  margin-block: 0.85em 1.1em;
  border: 1px solid var(--answer-rule);
  border-radius: 11px;
  background: var(--answer-table);
}
.ai-answer :deep(table) { width: 100%; min-width: max-content; border-collapse: collapse; font-size: 0.91em; }
.ai-answer :deep(:is(th, td)) {
  min-width: 6.5em;
  max-width: 24em;
  padding: 0.62em 0.8em;
  border-bottom: 1px solid var(--answer-rule);
  vertical-align: top;
  font-variant-numeric: tabular-nums;
}
.ai-answer :deep(th) { background: var(--answer-soft); color: var(--answer-heading); text-align: start; }
.ai-answer :deep([align="right"]) { text-align: right; }
.ai-answer :deep([align="center"]) { text-align: center; }
.ai-answer :deep(tbody tr:nth-child(even)) { background: var(--answer-alternate); }
.ai-answer :deep(tbody tr:last-child td) { border-bottom: 0; }
.ai-answer :deep(hr) { border: 0; border-top: 1px solid var(--answer-rule); margin-block: 1em; }
.ai-answer :deep(a) { color: var(--answer-accent); text-decoration: underline; text-underline-offset: 0.2em; }
.ai-answer :deep(a:focus-visible),
.ai-answer :deep(.ai-answer-table:focus-visible) { outline: 2px solid var(--answer-accent); outline-offset: 2px; }
.ai-answer :deep(pre) { overflow: auto; padding: 0.8em; margin-block: 0.8em; background: var(--answer-soft); border-radius: 8px; }
.ai-answer :deep(:not(pre) > code) { border-radius: 4px; background: var(--answer-soft); padding: 0.1em 0.25em; }
</style>

