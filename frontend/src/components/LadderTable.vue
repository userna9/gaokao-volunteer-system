<script setup lang="ts">
import { computed } from 'vue'
import type { Item } from '../api'
import { tierTheme } from '../tierTheme'

const props = defineProps<{ items: Item[]; selectedId?: string }>()
const emit = defineEmits<{ (e: 'select', item: Item): void }>()
const groups = computed(() => tierTheme.map(t => ({ ...t, items: props.items.filter(i => i.tier === t.key) })))
const clamp = (n: number) => Math.max(0, Math.min(100, n * 100))
function jump(id: string) {
  document.getElementById(`tier-${id}`)?.scrollIntoView({ block: 'start', behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' })
}
</script>

<template>
  <div class="tier-plan">
    <nav class="tier-jump" aria-label="冲稳保区域导航">
      <button v-for="t in groups" :key="t.key" type="button" :style="{ '--tier': t.color, '--tint': t.tint, '--edge': t.edge }" :aria-label="`跳转到${t.title}，${t.items.length}项`" @click="jump(t.id)">
        <span class="jump-symbol">{{ t.key }}</span><span class="jump-label">{{ t.title }}<small>点击定位</small></span><strong>{{ t.items.length }}<small>项</small></strong>
      </button>
    </nav>
    <p class="tier-guide">按专业组比较，不等于能报考该校全部专业。历史模型值不是实际录取率；单年样本不推荐，不足3年不列保底。</p>
    <section v-for="t in groups" :id="`tier-${t.id}`" :key="t.key" class="tier-block" :data-tier="t.key" :aria-labelledby="`tier-title-${t.id}`" :style="{ '--tier': t.color, '--tint': t.tint, '--edge': t.edge }">
      <header class="tier-header">
        <span class="tier-symbol" aria-hidden="true">{{ t.key }}</span>
        <div class="tier-heading"><h3 :id="`tier-title-${t.id}`">{{ t.title }}</h3><p>{{ t.note }}</p></div>
        <span class="tier-total"><strong>{{ t.items.length }}</strong> 个专业组</span>
        <svg class="tier-icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="t.icon" /></svg>
      </header>
      <div v-if="t.items.length" class="tier-columns" aria-hidden="true"><span>顺序</span><span>院校与专业组</span><span>历史依据</span><span>历史测算</span></div>
      <div class="tier-rows">
        <button v-for="it in t.items" :key="it.group_id" type="button" class="school-row" :class="{ selected: it.group_id === selectedId }" :aria-pressed="it.group_id === selectedId" :aria-label="`${it.college}，${it.group_name}，${t.title}，历史测算${Math.round(it.prob * 100)}%`" @click="emit('select', it)">
          <span class="school-index">{{ String(it.index).padStart(2, '0') }}</span>
          <span class="school-info"><span class="school-name">{{ it.college }}<span v-if="it.group_id === selectedId" class="school-selected">查看中</span></span><span class="school-group">{{ it.group_name }}<span v-if="it.category"> / {{ it.category }}</span></span><span v-if="it.reference_year" class="school-reference">{{ it.reference_year }}年最低 {{ it.reference_score || '未公开' }}分<span v-if="it.reference_rank"> / {{ it.reference_rank.toLocaleString() }}名</span></span><span v-if="it.evidence_note" class="school-evidence-note">{{ it.evidence_note }}</span><span class="school-tags"><span>{{ it.province }}{{ it.city && it.city !== it.province ? ' / ' + it.city : '' }}</span><span class="school-level">{{ it.level }}</span></span></span>
          <span class="school-evidence"><strong>{{ it.sample }} 年样本</strong><span>{{ it.years.join('、') }}</span><small v-if="it.sample < 3">样本偏少</small></span>
          <span class="school-probability"><strong>{{ Math.round(it.prob * 100) }}<small>%</small></strong><span class="probability-track" :title="`历史测算区间 ${Math.round(it.low * 100)}%—${Math.round(it.high * 100)}%`"><span class="probability-range" :style="{ left: `${clamp(it.low)}%`, width: `${Math.max(1, clamp(it.high) - clamp(it.low))}%` }"></span><span class="probability-dot" :style="{ left: `${Math.min(99, Math.max(1, clamp(it.prob)))}%` }"></span></span><span class="school-interval">区间 {{ Math.round(it.low * 100) }}—{{ Math.round(it.high * 100) }}%</span></span>
        </button>
        <p v-if="!t.items.length" class="tier-empty">该档暂无符合样本和风险要求的专业组。数据不足时保留空缺，不凑数。</p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.tier-plan { margin-top: 18px; }
.tier-jump { position: sticky; top: 0; z-index: 5; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; padding: 12px 0; background: var(--paper); }
.tier-jump button { display: flex; align-items: center; gap: 12px; min-width: 0; border: 1px solid var(--edge); border-top: 4px solid var(--tier); border-radius: 8px; background: var(--tint); padding: 14px; text-align: left; color: var(--tier); }
.tier-jump button:hover { border-color: var(--tier); background: var(--white); }
.jump-symbol { display: grid; place-items: center; width: 34px; height: 34px; flex-shrink: 0; border-radius: 7px; color: white; background: var(--tier); font-size: 18px; font-weight: 750; }
.jump-label { font-size: 14px; font-weight: 700; }
.jump-label small { display: block; margin-top: 1px; font-size: 11px; font-weight: 400; color: var(--slate); }
.tier-jump strong { margin-left: auto; font-size: 24px; font-variant-numeric: tabular-nums; }
.tier-jump strong small { font-size: 11px; font-weight: 400; margin-left: 4px; }
.tier-guide { color: var(--slate); font-size: 12px; margin: 6px 0 20px; line-height: 1.7; }
.tier-block { scroll-margin-top: 112px; overflow: hidden; margin-bottom: 32px; border: 1px solid var(--edge); border-radius: 12px; background: var(--white); }
.tier-header { display: flex; align-items: center; gap: 16px; background: var(--tier); color: white; padding: 19px 22px; }
.tier-symbol { display: grid; place-items: center; flex: 0 0 42px; height: 42px; font-size: 26px; font-weight: 750; border: 1px solid #ffffff70; border-radius: 8px; }
.tier-heading { min-width: 0; }
.tier-heading h3 { margin: 0; font-size: 19px; font-weight: 750; line-height: 1.4; }
.tier-heading p { margin: 3px 0 0; color: #ffffffeb; font-size: 12px; }
.tier-total { margin-left: auto; font-size: 12px; white-space: nowrap; }
.tier-total strong { font-size: 26px; margin-right: 3px; font-variant-numeric: tabular-nums; }
.tier-icon { width: 25px; height: 25px; flex-shrink: 0; }
.tier-columns, .school-row { display: grid; grid-template-columns: 32px minmax(0, 1fr) 110px 150px; gap: 16px; align-items: center; }
.tier-columns { background: var(--tint); border-bottom: 1px solid var(--edge); padding: 10px 22px; color: var(--tier); font-size: 11px; font-weight: 600; }
.tier-columns > :last-child { text-align: right; }
.school-row { width: 100%; border: 0; border-left: 4px solid transparent; border-bottom: 1px solid var(--line); background: var(--white); padding: 18px 22px 18px 18px; text-align: left; color: var(--ink); transition: background .15s; }
.school-row:last-child { border-bottom: 0; }
.school-row:hover { background: var(--tint); }
.school-row.selected { background: var(--tint); border-left-color: var(--tier); box-shadow: inset 0 0 0 1px var(--edge); }
.school-row:focus-visible { position: relative; outline: 3px solid var(--tier); outline-offset: -3px; }
.school-index { font-size: 12px; color: var(--slate); font-variant-numeric: tabular-nums; }
.school-row.selected .school-index { color: var(--tier); font-weight: 700; }
.school-info { min-width: 0; }
.school-name { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; font-weight: 750; font-size: 16px; line-height: 1.6; }
.school-selected { background: var(--tier); color: white; border-radius: 4px; padding: 1px 6px; font-size: 10px; font-weight: 500; }
.school-group { display: block; color: var(--ink-soft); font-size: 13px; margin-top: 2px; }
.school-reference { display: block; font-size: 12px; color: var(--ink-soft); margin-top: 4px; }
.school-evidence-note { display: block; color: #854d0e; font-size: 11px; margin-top: 4px; line-height: 1.7; }
.school-tags { display: flex; flex-wrap: wrap; gap: 5px 12px; color: var(--slate); font-size: 11px; margin-top: 5px; align-items: center; }
.school-level { padding: 1px 5px; border: 1px solid var(--line); border-radius: 3px; background: var(--white); }
.school-evidence { display: flex; flex-direction: column; gap: 3px; color: var(--slate); font-size: 11px; overflow-wrap: anywhere; }
.school-evidence strong { color: var(--ink-soft); font-weight: 500; font-size: 12px; }
.school-evidence small { font-size: 10px; color: #92400e; }
.school-probability { display: flex; flex-direction: column; align-items: end; gap: 7px; }
.school-probability > strong { color: var(--tier); font-size: 23px; font-weight: 750; font-variant-numeric: tabular-nums; line-height: 1; }
.school-probability > strong small { font-size: 12px; margin-left: 2px; }
.probability-track { display: block; position: relative; width: 100%; height: 6px; background: var(--line); border-radius: 3px; overflow: visible; }
.probability-range { position: absolute; top: 0; bottom: 0; background: var(--tier); border-radius: 3px; opacity: .45; }
.probability-dot { position: absolute; top: -2px; height: 10px; width: 3px; border-radius: 2px; background: var(--tier); }
.school-interval { font-size: 10px; color: var(--slate); font-variant-numeric: tabular-nums; }
.tier-empty { margin: 0; padding: 30px 22px; font-size: 13px; color: var(--slate); }
@media (max-width: 1100px) {
  .tier-columns, .school-row { grid-template-columns: 26px minmax(0, 1fr) 88px 100px; gap: 12px; }
  .tier-jump button { gap: 8px; padding: 12px 10px; }
  .jump-label { font-size: 12px; }
  .tier-jump strong { font-size: 21px; }
}
@media (max-width: 600px) {
  .tier-jump { gap: 6px; padding: 8px 0; }
  .tier-jump button { display: grid; grid-template-columns: 25px minmax(0, 1fr); padding: 10px 8px; gap: 4px 5px; }
  .jump-symbol { width: 25px; height: 25px; font-size: 14px; border-radius: 5px; }
  .jump-label { font-size: 11px; white-space: nowrap; }
  .jump-label small { display: none; }
  .tier-jump strong { grid-column: 2; margin: 0; font-size: 18px; line-height: 1.1; }
  .tier-jump strong small { display: inline; font-size: 10px; }
  .tier-block { scroll-margin-top: 82px; border-radius: 9px; margin-bottom: 24px; }
  .tier-header { padding: 16px 12px; gap: 10px; align-items: start; }
  .tier-symbol { flex-basis: 32px; height: 32px; font-size: 21px; }
  .tier-heading h3 { font-size: 17px; }
  .tier-heading p { font-size: 11px; max-width: 180px; }
  .tier-total { font-size: 10px; }
  .tier-total strong { font-size: 20px; }
  .tier-icon { display: none; }
  .tier-columns { display: none; }
  .school-row { grid-template-columns: 21px minmax(0, 1fr) 68px; gap: 9px; padding: 16px 12px 16px 8px; }
  .school-name { font-size: 15px; gap: 4px; }
  .school-evidence { grid-column: 2; grid-row: 2; flex-direction: row; flex-wrap: wrap; align-items: center; gap: 3px 6px; margin-top: -3px; }
  .school-evidence strong { font-size: 10px; }
  .school-evidence span { font-size: 10px; }
  .school-probability { grid-column: 3; grid-row: 1 / span 2; }
  .school-probability > strong { font-size: 21px; }
  .school-interval { font-size: 9px; }
}
@media (prefers-reduced-motion: reduce) { .school-row { transition: none; } }
</style>
