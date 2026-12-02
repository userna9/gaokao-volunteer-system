<script setup lang="ts">
import ResearchAction from './ui/ResearchAction.vue'
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import FilterPanel from './FilterPanel.vue'
import DataTable, { type DataTableColumn } from './DataTable.vue'

const ScoreRankChart = defineAsyncComponent(() => import('./ScoreRankChart.vue'))

interface Scope {
  province: string
  year: number
  track: string
  row_count: number
  min_score: number
  max_score: number
}

interface Row {
  score: number
  seg: number | null
  cum: number | null
  rank_low: number | null
  rank_high: number | null
  highest_band_uncertain: boolean
}

interface ChartRow {
  score: number | null
  seg: number | null
  cum: number | null
  highest_band_uncertain: boolean
}

interface RankReference {
  url: string
  note: string
}

const scopes = ref<Scope[]>([])
const province = ref('')
const year = ref(0)
const track = ref('')
const score = ref('')
const appliedScore = ref<number | null>(null)
const chartSection = ref<HTMLElement | null>(null)
const tableSection = ref<HTMLElement | null>(null)
const items = ref<Row[]>([])
const total = ref(0)
const page = ref(0)
const caption = ref('')
const reference = ref<RankReference>()
const loading = ref(false)
const searched = ref(false)
const error = ref('')
const chartItems = ref<ChartRow[]>([])
const chartLoading = ref(false)
const chartError = ref('')
const chartCaption = ref('')
const duplicateScores = ref(false)
const size = 50
let controller: AbortController | null = null
let sequence = 0
let chartController: AbortController | null = null
let chartSequence = 0

const columns: DataTableColumn[] = [
  { key: 'score', label: '分数档', align: 'right', numeric: true, emphasis: true },
  { key: 'seg', label: '本档人数', align: 'right', numeric: true },
  { key: 'cum', label: '累计人数', align: 'right', numeric: true, emphasis: true },
  { key: 'rank_range', label: '同分位次区间（计算）', align: 'right', numeric: true, emphasis: true },
]

const provinces = computed(() => [...new Set(scopes.value.map(s => s.province))])
const years = computed(() => [...new Set(scopes.value.filter(s => s.province === province.value).map(s => s.year))].sort((a, b) => b - a))
const tracks = computed(() => scopes.value.filter(s => s.province === province.value && s.year === year.value).map(s => s.track))
const current = computed(() => scopes.value.find(s => s.province === province.value && s.year === year.value && s.track === track.value))
const locatedRow = computed(() => appliedScore.value === null || loading.value ? undefined : items.value.find(row => row.score === appliedScore.value))
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / size)))

function align() {
  if (!years.value.includes(year.value)) year.value = years.value[0] || 0
  if (!tracks.value.includes(track.value)) track.value = tracks.value[0] || ''
}

async function loadOptions() {
  loading.value = true
  error.value = ''
  try {
    const response = await fetch('/api/data2/score-rank/options', { credentials: 'include' })
    const data = await response.json()
    if (!response.ok) throw new Error(data.detail || '无法读取一分一段范围')
    scopes.value = data.items
    province.value = provinces.value.includes('湖南') ? '湖南' : provinces.value[0] || ''
    align()
    if (province.value) await Promise.all([search(), loadChart()])
  } catch (e: unknown) {
    error.value = e instanceof Error ? e.message : '读取失败，请重试。'
  } finally {
    loading.value = false
  }
}

async function search(reset = true, destination?: 'chart' | 'table') {
  if (reset) page.value = 0
  controller?.abort()
  controller = new AbortController()
  const id = ++sequence
  loading.value = true
  error.value = ''
  try {
    const q = new URLSearchParams({
      province: province.value,
      year: String(year.value),
      track: track.value,
      limit: String(size),
      offset: String(page.value * size),
    })
    if (score.value !== '') q.set('score', String(score.value))
    const requestedScore = score.value === '' ? null : Number(score.value)
    const response = await fetch('/api/data2/score-rank/table?' + q, { signal: controller.signal })
    const data = await response.json()
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '查询条件有误。')
    if (id === sequence) {
      caption.value = `${province.value} · ${year.value} 年 · ${track.value}`
      reference.value = data.references?.find((item: RankReference) => /^https:\/\//i.test(item.url))
      items.value = data.items
      total.value = data.total
      appliedScore.value = requestedScore
      searched.value = true
      if (destination && requestedScore !== null) {
        await nextTick()
        if (id === sequence) {
          const target = destination === 'chart' ? chartSection.value : tableSection.value
          target?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' })
        }
      }
    }
  } catch (e: unknown) {
    if (id === sequence && !(e instanceof DOMException && e.name === 'AbortError')) {
      error.value = e instanceof Error ? e.message : '查询失败，请重试。'
    }
  } finally {
    if (id === sequence) loading.value = false
  }
}

async function loadChart() {
  chartController?.abort()
  chartController = new AbortController()
  const id = ++chartSequence
  chartLoading.value = true
  chartError.value = ''
  chartItems.value = []
  try {
    const query = new URLSearchParams({
      province: province.value,
      year: String(year.value),
      track: track.value,
    })
    const response = await fetch('/api/data2/score-rank/chart?' + query, { signal: chartController.signal })
    const data = await response.json()
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '图表数据加载失败。')
    if (id === chartSequence) {
      chartItems.value = data.items
      duplicateScores.value = data.duplicate_scores
      chartCaption.value = `${province.value} · ${year.value} 年 · ${track.value}`
    }
  } catch (e: unknown) {
    if (id === chartSequence && !(e instanceof DOMException && e.name === 'AbortError')) {
      chartError.value = e instanceof Error ? e.message : '图表加载失败，请重试。'
    }
  } finally {
    if (id === chartSequence) chartLoading.value = false
  }
}

function scopeChanged() {
  reference.value = undefined
  score.value = ''
  appliedScore.value = null
  align()
  void search(true)
  void loadChart()
}

function selectScore(value: number) {
  score.value = String(value)
  void search(true, 'table')
}

function clearScoreFilter() {
  score.value = ''
  appliedScore.value = null
  void search(true)
}

function goToPage(p1Based: number) {
  page.value = Math.max(0, p1Based - 1)
  void search(false)
}

onMounted(loadOptions)
onBeforeUnmount(() => {
  sequence++
  controller?.abort()
  chartSequence++
  chartController?.abort()
})
</script>

<template>
  <section class="score-rank-workspace" aria-label="一分一段表">
    <form v-if="scopes.length" @submit.prevent="search(true, 'chart')">
      <FilterPanel
        mode="toolbar"
        :show-reset="score !== ''"
        @reset="clearScoreFilter"
      >
        <label class="ds-field">
          <span>生源省份</span>
          <select v-model="province" class="ds-select" :disabled="loading" @change="scopeChanged">
            <option v-for="p in provinces" :key="p" :value="p">{{ p }}</option>
          </select>
        </label>

        <label class="ds-field">
          <span>年份</span>
          <select v-model.number="year" class="ds-select" :disabled="loading" @change="scopeChanged">
            <option v-for="y in years" :key="y" :value="y">{{ y }} 年</option>
          </select>
        </label>

        <label class="ds-field">
          <span>科类（原文）</span>
          <select v-model="track" class="ds-select" :disabled="loading" @change="scopeChanged">
            <option v-for="t in tracks" :key="t" :value="t">{{ t }}</option>
          </select>
        </label>

        <label class="ds-field">
          <span>定位特定分数</span>
          <input
            v-model="score"
            class="ds-input"
            :disabled="loading"
            type="number"
            min="0"
            max="900"
            placeholder="留空显示全部"
          />
        </label>

        <template #actions>
          <ResearchAction variant="locate" type="submit" :busy="loading">
            {{ loading ? '读取中…' : '查询位次' }}
          </ResearchAction>
        </template>
      </FilterPanel>
    </form>

    <div v-if="error" role="alert" class="ds-notice ds-notice-error">
      <span>{{ error }}</span>
      <ResearchAction v-if="!scopes.length" variant="refresh" small :busy="loading" @click="loadOptions">重新加载</ResearchAction>
    </div>

    <div v-if="chartError" role="alert" class="ds-notice ds-notice-error">
      <span>{{ chartError }}</span>
      <ResearchAction variant="refresh" small :busy="chartLoading" @click="loadChart">重试图表</ResearchAction>
    </div>

    <div ref="chartSection" class="score-location-target">
      <div v-if="locatedRow" class="score-result-strip" role="status">
        <div><span>已定位分数</span><strong class="ds-tabular">{{ locatedRow.score }}<small> 分</small></strong><small>{{ current?.province }} · {{ current?.year }} 年 · {{ current?.track }}</small></div>
        <div><span>同分位次区间</span><strong class="ds-tabular">{{ locatedRow.rank_low != null && locatedRow.rank_high != null ? locatedRow.rank_low.toLocaleString() + '–' + locatedRow.rank_high.toLocaleString() : '—' }}</strong></div>
        <div><span>本档人数</span><strong class="ds-tabular">{{ locatedRow.seg?.toLocaleString() ?? '—' }}</strong></div>
        <div><span>累计人数</span><strong class="ds-tabular">{{ locatedRow.cum?.toLocaleString() ?? '—' }}</strong></div>
        <small v-if="locatedRow.highest_band_uncertain" class="score-band-note">最高档可能合并多个分数，以原表口径为准</small>
      </div>
      <div v-else-if="current" class="score-scope-line">
        <strong>{{ current.province }} · {{ current.year }} 年 · {{ current.track }}</strong>
        <span>{{ current.row_count.toLocaleString() }} 个分数档 · {{ current.min_score }}–{{ current.max_score }} 分</span>
        <span v-if="appliedScore !== null && !loading && (chartLoading || chartError || duplicateScores || !chartItems.length)">未找到 {{ appliedScore }} 分对应的分数档</span>
      </div>
      <ScoreRankChart
        v-if="!chartLoading && !chartError && chartItems.length"
        :items="chartItems"
        :title="chartCaption"
        :duplicate-scores="duplicateScores"
        :selected-score="appliedScore"
        :summary-outside-chart="!!locatedRow"
        @select="selectScore"
      />
    </div>

    <div ref="tableSection" class="score-location-target">
    <DataTable
      v-if="searched || loading"
      :columns="columns"
      :rows="items"
      row-key="score"
      :loading="loading"
      :caption="caption || '一分一段明细'"
      :total="total"
      :page="page + 1"
      :total-pages="totalPages"
      empty-title="该分数未找到独立记录"
      empty-description="原表可能按多个分数合并公布，请核对发布原表。"
      @change-page="goToPage"
    >
      <template #cell-score="{ row }">
        <span class="score-num">{{ row.score }} 分</span>
        <span v-if="row.score === appliedScore" class="selected-score-badge">当前分数</span>
        <span v-if="row.highest_band_uncertain" class="ds-badge ds-badge-warn" style="margin-left: 8px">最高档合并</span>
      </template>
      <template #cell-seg="{ row }">
        <span>{{ row.seg != null ? row.seg.toLocaleString() : '—' }}</span>
      </template>
      <template #cell-cum="{ row }">
        <span>{{ row.cum != null ? row.cum.toLocaleString() : '—' }}</span>
      </template>
      <template #cell-rank_range="{ row }">
        <span v-if="row.rank_low != null && row.rank_high != null" class="rank-pill">
          {{ row.rank_low.toLocaleString() }} — {{ row.rank_high.toLocaleString() }} 名
        </span>
        <span v-else class="is-muted">未知</span>
      </template>
    </DataTable>
    </div>

    <p v-if="reference" class="ds-notice ds-notice-info">
      <span>{{ reference.note }}</span>
      <a :href="reference.url" target="_blank" rel="noopener noreferrer">查看发布原表 ↗</a>
    </p>
    <p v-else class="ds-notice ds-notice-info">
      口径提示：数据来自已导入的 gaokao_data2，仅显示库中已有省份、年份与科类。分数档可能合并公布，正式填报请核对省教育考试院原表。
    </p>
  </section>
</template>

<style scoped>
.score-rank-workspace {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.score-num {
  color: var(--ds-brand);
  font-weight: 700;
}

.score-location-target { scroll-margin-top: 100px; }
.score-location-target:has(.score-result-strip, .score-scope-line) { display: grid; gap: 14px; }
.selected-score-badge { margin-left: 8px; padding: 3px 8px; border-radius: 999px; background: #fff3d6; color: #865000; font-size: 12px; font-weight: 700; white-space: nowrap; }

.rank-pill {
  color: var(--ds-ink);
  font-weight: 700;
}

.is-muted {
  color: var(--ds-ink-muted);
  font-weight: 400;
}

.score-scope-line { display:flex; flex-wrap:wrap; align-items:center; gap:6px 16px; padding:9px 0; border-bottom:1px solid var(--ds-border); color:var(--ds-ink-3); font-size:12px; }
.score-scope-line strong { color:var(--ds-ink); font-size:13px; }
.score-result-strip {
  display:grid; grid-template-columns: minmax(0,1.1fr) minmax(0,1.35fr) repeat(2,minmax(0,.8fr));
  border:1px solid var(--ds-brand-border); border-radius:15px; background:var(--ds-brand-soft); overflow:hidden;
}
.score-result-strip > div { display:grid; align-content:center; gap:3px; padding:12px 15px; border-right:1px solid var(--ds-brand-border); min-width:0; }
.score-result-strip > div:nth-child(4) { border-right:0; }
.score-result-strip span, .score-result-strip small { color:var(--ds-ink-3); font-size:11px; font-weight:500; }
.score-result-strip strong { color:var(--ds-ink); font-size:clamp(16px,2.1vw,26px); line-height:1.2; overflow-wrap:anywhere; }
.score-band-note { grid-column:1/-1; border-top:1px solid var(--ds-brand-border); padding:8px 15px; }
@media (max-width:650px) {
  .score-result-strip { grid-template-columns:repeat(2,minmax(0,1fr)); }
  .score-result-strip > div:nth-child(2) { border-right:0; }
  .score-result-strip > div:nth-child(-n+2) { border-bottom:1px solid var(--ds-brand-border); }
}
</style>
