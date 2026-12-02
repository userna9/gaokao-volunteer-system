<script setup lang="ts">
import { computed } from 'vue'
import type { AiToolActivity } from '../../ai-types'

const props = defineProps<{
  activities?: AiToolActivity[]
  steps?: string[]
  summary?: string
  active: boolean
  progress: string
}>()

const statusLabels: Record<AiToolActivity['status'], string> = {
  running: '查询中',
  complete: '已完成',
  empty: '无匹配结果',
  error: '查询失败',
  'needs-input': '待补充条件',
  interrupted: '已中断',
}

const running = computed(() => props.activities?.find(activity => activity.status === 'running'))
const caption = computed(() => {
  if (props.active) return running.value ? '正在' + running.value.label : props.progress
  return props.activities?.length ? props.activities.length + ' 次调用' : ''
})
</script>

<template>
  <details class="analysis-trace">
    <summary class="trace-heading">
      <svg class="trace-symbol" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M12 2.75 13.9 9l6.35 2-6.35 2-1.9 6.25L10.1 13l-6.35-2 6.35-2L12 2.75ZM19 15.5v5m-2.5-2.5h5"/>
      </svg>
      <span class="trace-title">分析与工具调用</span>
      <span v-if="caption" class="trace-caption" :role="active ? 'status' : undefined">{{ caption }}</span>
      <svg class="trace-chevron" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="m4 6 4 4 4-4"/>
      </svg>
    </summary>
    <div class="trace-content">
      <ol v-if="activities?.length" class="trace-list">
        <li v-for="activity in activities" :key="activity.id" class="trace-item" :data-status="activity.status">
          <span class="trace-marker" aria-hidden="true">
            <svg viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round">
              <path v-if="activity.kind === 'document'" d="M5 2.5h5l3 3v10H5zM10 2.5V6h3M7 9h4m-4 3h4"/>
              <template v-else-if="activity.kind === 'web'">
                <circle cx="9" cy="9" r="6"/>
                <path d="M3 9h12M9 3a10 10 0 0 1 0 12M9 3a10 10 0 0 0 0 12"/>
              </template>
              <template v-else>
                <ellipse cx="9" cy="5" rx="5" ry="2"/>
                <path d="M4 5v8c0 1.1 2.24 2 5 2s5-.9 5-2V5M4 9c0 1.1 2.24 2 5 2s5-.9 5-2"/>
              </template>
            </svg>
          </span>
          <div class="trace-item-body">
            <div class="trace-item-heading">
              <span>{{ activity.label }}</span>
              <span class="trace-status"><i aria-hidden="true"></i>{{ statusLabels[activity.status] }}</span>
            </div>
            <div v-if="activity.count || activity.source_ids?.length" class="trace-meta">
              <span v-if="activity.count">{{ activity.count }} 条结果</span>
              <span v-for="source in activity.source_ids" :key="source" class="trace-reference">{{ source }}</span>
            </div>
          </div>
        </li>
      </ol>
      <ol v-else-if="steps?.length && !summary" class="trace-list trace-legacy">
        <li v-for="step in steps" :key="step">{{ step }}</li>
      </ol>
      <div v-if="summary" class="trace-basis">
        <strong>判断依据</strong>
        <p>{{ summary }}</p>
      </div>
    </div>
  </details>
</template>

<style scoped>
.analysis-trace {
  --trace-ink: #284158;
  --trace-muted: #516b82;
  --trace-edge: #d7e2ec;
  --trace-surface: #f8fafc;
  --trace-icon: #e8f1f9;
  --trace-accent: #285e9a;
  --trace-good: #23704c;
  --trace-attention: #8a541c;
  inline-size: clamp(240px, 44vw, 500px);
  max-inline-size: 100%;
  border: 1px solid var(--trace-edge);
  border-radius: 13px;
  background: var(--trace-surface);
  color: var(--trace-ink);
  font-size: .82rem;
}

.analysis-trace:not(:last-child) { margin-block-end: 12px; }
.trace-heading {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 8px;
  min-block-size: 42px;
  padding: 7px 10px;
  border-radius: inherit;
  list-style: none;
  cursor: pointer;
}
.trace-heading::-webkit-details-marker { display: none; }
.trace-heading:hover { background: var(--trace-icon); }
.trace-heading:focus-visible { outline: 2px solid var(--trace-accent); outline-offset: 2px; }
.trace-title { font-weight: 650; flex: 1 0 auto; }
.trace-symbol, .trace-chevron { inline-size: 15px; block-size: 15px; flex: none; }
.trace-symbol { color: var(--trace-accent); }
.trace-chevron { color: var(--trace-muted); margin-inline-start: auto; transition: transform .18s ease; }
.analysis-trace[open] .trace-chevron { transform: rotate(180deg); }
.trace-caption { color: var(--trace-muted); font-size: .75rem; }
.trace-content { padding: 0 11px 11px; }
.trace-list {
  position: relative;
  list-style: none;
  margin: 0;
  padding: 0;
}
.trace-list::before {
  content: '';
  position: absolute;
  inset-block: 15px;
  inset-inline-start: 12px;
  border-inline-start: 1px solid var(--trace-edge);
}
.trace-item {
  position: relative;
  display: grid;
  grid-template-columns: 25px minmax(0, 1fr);
  align-items: start;
  gap: 8px;
  padding-block: 4px;
}
.trace-marker {
  display: grid;
  place-items: center;
  inline-size: 25px;
  block-size: 25px;
  border: 1px solid var(--trace-edge);
  border-radius: 50%;
  background: var(--trace-icon);
  color: var(--trace-accent);
}
.trace-marker svg { inline-size: 15px; block-size: 15px; }
.trace-item-body {
  min-inline-size: 0;
  padding: 4px 8px;
  border: 1px solid var(--trace-edge);
  border-radius: 8px;
  background: var(--trace-surface);
}
.trace-item-heading, .trace-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 8px; }
.trace-item-heading { justify-content: space-between; }
.trace-status, .trace-meta { color: var(--trace-muted); font-size: .74rem; }
.trace-status { display: inline-flex; align-items: center; gap: 4px; }
.trace-status i { inline-size: 5px; block-size: 5px; border-radius: 50%; background: currentColor; }
[data-status='complete'] .trace-status { color: var(--trace-good); }
[data-status='running'] .trace-status { color: var(--trace-accent); }
[data-status='running'] .trace-status i { animation: trace-pulse 1.2s ease-in-out infinite alternate; }
[data-status='needs-input'] .trace-status, [data-status='error'] .trace-status,
[data-status='interrupted'] .trace-status { color: var(--trace-attention); }
.trace-meta { margin-block-start: 3px; }
.trace-reference { color: var(--trace-accent); background: var(--trace-icon); border-radius: 4px; padding-inline: 4px; }
.trace-legacy { padding-inline-start: 26px; color: var(--trace-muted); }
.trace-legacy li { padding-block: 3px; }
.trace-basis { padding: 6px 1px 0; color: var(--trace-muted); }
.trace-list + .trace-basis { margin-block-start: 8px; border-block-start: 1px solid var(--trace-edge); }
.trace-basis strong { color: var(--trace-ink); font-weight: 650; }
.trace-basis p { margin: 4px 0 0; line-height: 1.6; }

:global(html[data-user-theme='dark'] .analysis-trace) {
  --trace-ink: #dce9f5;
  --trace-muted: #abc0d5;
  --trace-edge: #37516b;
  --trace-surface: #203247;
  --trace-icon: #2b425a;
  --trace-accent: #a6cfff;
  --trace-good: #9bd8b5;
  --trace-attention: #f5c592;
}
@keyframes trace-pulse { to { opacity: .35; } }
@media (prefers-reduced-motion: reduce) {
  .trace-chevron { transition: none; }
  [data-status='running'] .trace-status i { animation: none; }
}
</style>
