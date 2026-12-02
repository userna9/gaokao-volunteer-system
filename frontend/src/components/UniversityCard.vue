<script setup lang="ts">
import { computed } from 'vue'
import SchoolBadge from './SchoolBadge.vue'

const props = defineProps<{
  row: Record<string, unknown>
  priority?: boolean
  planSaved?: boolean
  planBusy?: boolean
  planFeedback?: { text: string; error: boolean }
}>()

const emit = defineEmits<{
  detail: [id: number]
  action: [schoolName: string, target: 'specials' | 'groups' | 'admissions']
  volunteer: [id: number]
}>()

const schoolId = computed(() => Number(props.row.id) || 0)
const schoolName = computed(() => String(props.row.name || '未知院校'))

const locationText = computed(() => {
  const p = String(props.row.province || '').trim()
  const c = String(props.row.city || '').trim()
  if (p && c && p !== c) return `${p} · ${c}`
  return p || c || '所在地待补充'
})

const badges = computed(() => {
  const list: { text: string; tone: 'brand' | 'navy' | 'neutral' }[] = []
  if (Number(props.row.is_985) === 1) list.push({ text: '985 工程', tone: 'brand' })
  if (Number(props.row.is_211) === 1) list.push({ text: '211 工程', tone: 'navy' })
  const dual = String(props.row.dual_class || '').trim()
  if (dual && !['0', '-', '无', '否', '未知', '非双一流', '其他'].includes(dual)) {
    list.push({ text: dual, tone: 'brand' })
  }
  for (const key of ['type_name', 'school_type', 'school_nature']) {
    const val = String(props.row[key] || '').trim()
    if (val && !list.some(item => item.text === val)) {
      list.push({ text: val, tone: 'neutral' })
    }
  }
  return list
})

function hasMetric(val: unknown): boolean {
  return val !== null && val !== undefined && String(val).trim() !== '' && String(val).trim() !== '0'
}
</script>

<template>
  <article class="ds-uni-card" :aria-label="schoolName">
    <div class="uni-main" @click="emit('detail', schoolId)">
      <div class="uni-badge-box">
        <SchoolBadge :id="schoolId" :name="schoolName" :priority="priority" />
      </div>

      <div class="uni-info">
        <div class="uni-title-row">
          <h2>
            <a :href="`/school-detail/?id=${schoolId}`" @click.stop.prevent="emit('detail', schoolId)">
              {{ schoolName }}
            </a>
          </h2>
          <span class="uni-location">{{ locationText }}</span>
        </div>

        <div v-if="badges.length" class="uni-tags" aria-label="院校属性">
          <span
            v-for="tag in badges"
            :key="tag.text"
            class="ds-badge"
            :class="{
              'ds-badge-brand': tag.tone === 'brand',
              'ds-badge-navy': tag.tone === 'navy',
            }"
          >{{ tag.text }}</span>
        </div>
      </div>
    </div>

    <dl class="uni-metrics">
      <div class="metric-cell">
        <dt>软科排名</dt>
        <dd class="ds-tabular">{{ hasMetric(row.ruanke_rank) ? '#' + row.ruanke_rank : '—' }}</dd>
      </div>
      <div class="metric-cell">
        <dt>保研率<small>原值</small></dt>
        <dd class="ds-tabular">{{ hasMetric(row.recommend_master_rate) ? String(row.recommend_master_rate).replace(/[%％]$/, '') + '%' : '—' }}</dd>
      </div>
    </dl>

    <div class="uni-primary">
      <button type="button" class="uni-open button-arrow" @click="emit('detail', schoolId)">查看详情 <span class="button-glyph" aria-hidden="true">↗</span></button>
      <button
        type="button" class="uni-plan" :class="{ 'is-saved': planSaved }"
        :disabled="planBusy || !schoolId"
        :aria-label="(planSaved ? '查看志愿表，已加入' : '加入志愿表，') + schoolName"
        :title="planSaved ? '查看志愿表' : '加入志愿表'"
        @click="emit('volunteer', schoolId)"
      >
        <svg viewBox="0 0 20 20" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path v-if="planSaved" d="m4 10 4 4 8-8" />
          <path v-else d="M10 4v12M4 10h12" />
        </svg>
      </button>
    </div>

    <div class="uni-actions" aria-label="院校关联查询">
      <button type="button" @click="emit('action', schoolName, 'admissions')">历年录取</button>
      <button type="button" @click="emit('action', schoolName, 'groups')">专业组</button>
      <button type="button" @click="emit('action', schoolName, 'specials')">开设专业</button>
      <span v-if="planFeedback" class="uni-plan-note" :class="{ 'is-error': planFeedback.error }" :role="planFeedback.error ? 'alert' : 'status'">{{ planFeedback.text }}</span>
    </div>
  </article>
</template>

<style scoped>
.ds-uni-card {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(142px, .32fr) auto;
  align-items: center;
  gap: 9px 20px;
  padding: 16px 20px 10px;
  border: 1px solid var(--ds-border);
  border-radius: 16px;
  background: var(--ds-surface);
  box-shadow: var(--ds-shadow-xs);
  transition: border-color 180ms ease, box-shadow 180ms ease;
}
.ds-uni-card:is(:hover, :focus-within) {
  border-color: var(--ds-brand-border);
  box-shadow: var(--ds-shadow-sm);
}
.uni-main { display: flex; align-items: center; min-width: 0; gap: 14px; cursor: pointer; }
.uni-badge-box {
  display: grid;
  place-items: center;
  flex: none;
  width: 58px;
  height: 58px;
  padding: 5px;
  border: 1px solid var(--ds-border-soft);
  border-radius: 14px;
  background: #fff;
}
.uni-badge-box :deep(.school-badge) { width: 100%; height: 100%; }
.uni-info { min-width: 0; display: grid; gap: 7px; }
.uni-title-row { display: flex; flex-wrap: wrap; align-items: baseline; gap: 3px 11px; }
.uni-title-row h2 { margin: 0; font-size: clamp(17px, 1.6vw, 22px); line-height: 1.3; overflow-wrap: anywhere; }
.uni-title-row a { color: var(--ds-ink); text-decoration: none; }
.uni-title-row a:hover { color: var(--ds-brand); }
.uni-location { color: var(--ds-ink-3); font-size: 12px; }
.uni-tags { display: flex; flex-wrap: wrap; gap: 4px; }
.uni-tags .ds-badge { font-size: 11px; padding: 2px 7px; }
.uni-metrics {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin: 0;
  padding-left: 14px;
  border-left: 1px solid var(--ds-border-soft);
}
.metric-cell dt { color: var(--ds-ink-3); font-size: 11px; white-space: nowrap; }
.metric-cell dt small { font-size: 10px; margin-left: 2px; }
.metric-cell dd { margin: 3px 0 0; color: var(--ds-ink); font-size: 17px; line-height: 1.2; font-weight: 700; }
.uni-open {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 38px;
  padding: 0 13px;
  border: 1px solid var(--ds-brand-border);
  border-radius: 11px;
  background: var(--ds-brand-soft);
  color: var(--ds-brand);
  font: inherit;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
}
.uni-open:hover { border-color: var(--ds-brand); }
.uni-primary { display: flex; align-items: center; gap: 7px; }
.uni-plan {
  display: grid;
  place-items: center;
  flex: none;
  width: 38px;
  height: 38px;
  padding: 0;
  border: 1px solid var(--ds-border);
  border-radius: 11px;
  background: var(--ds-surface);
  color: var(--ds-brand);
  cursor: pointer;
}
.uni-plan:is(:hover, .is-saved) { background: var(--ds-brand-soft); border-color: var(--ds-brand-border); }
.uni-plan:disabled { opacity: .55; cursor: wait; }
.uni-plan-note { align-self: center; overflow-wrap: anywhere; font-size: 12px; color: var(--ds-brand); }
.uni-plan-note.is-error { color: var(--ds-ink); }
.uni-actions { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 3px 18px; margin-left: 72px; }
.uni-actions button {
  min-height: 32px;
  padding: 3px 0;
  border: 0;
  background: transparent;
  color: var(--ds-ink-3);
  font: inherit;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}
.uni-actions button:hover { color: var(--ds-brand); text-decoration: underline; text-underline-offset: 3px; }

@media (max-width: 760px) {
  .ds-uni-card { grid-template-columns: minmax(0, 1fr) auto; padding: 13px; gap: 10px 12px; }
  .uni-main { grid-column: 1 / -1; }
  .uni-badge-box { width: 50px; height: 50px; }
  .uni-metrics { padding-left: 0; border-left: 0; grid-template-columns: repeat(2, minmax(0, 92px)); }
  .uni-open { min-height: 44px; }
  .uni-plan { width: 44px; height: 44px; }
  .uni-primary { gap: 5px; }
  .uni-open { padding-inline: 8px; }
  .uni-actions { margin-left: 0; gap: 4px 19px; }
  .uni-actions button { min-height: 42px; }
}
@media (max-width: 360px) {
  .uni-metrics { grid-template-columns: repeat(2, minmax(0, 61px)); gap: 5px; }
}
@media (prefers-reduced-motion: reduce) {
  .ds-uni-card { transition: none; }
}
</style>
