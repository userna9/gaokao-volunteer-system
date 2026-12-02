<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import ResearchAction from './ui/ResearchAction.vue'
import MajorCover from './MajorCover.vue'

const props = withDefaults(defineProps<{ preview?: boolean }>(), { preview: false })
const emit = defineEmits<{ (e: 'all'): void; (e: 'major', name: string): void }>()

type Period = 'week' | 'month' | 'total'
type MajorRow = { id: string; name: string; rank: number; heat: number; code: string; discipline: string; category: string }
type Ranking = {
  items: MajorRow[]
  total: number
  scope_total: number
  max_heat: number
  metric: string
  fetched_at: string
  next_refresh_at: string
  stale: boolean
  cached: boolean
  cache_seconds: number
  source: { name: string; url: string }
  note: string
}

const periods: { key: Period; label: string }[] = [
  { key: 'week', label: '周关注榜' },
  { key: 'month', label: '月关注榜' },
  { key: 'total', label: '累计关注榜' },
]

const period = ref<Period>('week')
const ranking = ref<Ranking | null>(null)
const page = ref(0)
const searchText = ref('')
const appliedQuery = ref('')
const loading = ref(true)
const error = ref('')
const size = props.preview ? 6 : 24

const items = computed(() => ranking.value?.items || [])
const total = computed(() => ranking.value?.total || 0)
const featuredItems = computed(() => !props.preview && page.value === 0 && !appliedQuery.value ? items.value.slice(0, 3) : [])
const listItems = computed(() => featuredItems.value.length ? items.value.slice(featuredItems.value.length) : items.value)
let request: AbortController | null = null
let sequence = 0
let timer: ReturnType<typeof setInterval> | null = null

function formatTime(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? '暂未获取'
    : new Intl.DateTimeFormat('zh-CN', {
        timeZone: 'Asia/Shanghai',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false,
      }).format(date)
}

function barWidth(heat: number) {
  return `${ranking.value?.max_heat ? Math.min(100, (heat / ranking.value.max_heat) * 100) : 0}%`
}

async function load(reset = false) {
  if (reset) {
    page.value = 0
    appliedQuery.value = searchText.value.trim()
  }
  request?.abort()
  request = new AbortController()
  const current = ++sequence
  loading.value = true
  error.value = ''
  const query = new URLSearchParams({
    period: period.value,
    q: appliedQuery.value,
    limit: String(size),
    offset: String(page.value * size),
  })
  try {
    const response = await fetch(`/api/majors/heat?${query}`, { signal: request.signal })
    const data = await response.json()
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '专业关注榜暂时无法读取，请稍后重试。')
    if (current === sequence) ranking.value = data
  } catch (e) {
    if (current === sequence && !(e instanceof DOMException && e.name === 'AbortError')) {
      error.value = e instanceof Error ? e.message : '专业关注榜暂时无法读取，请稍后重试。'
    }
  } finally {
    if (current === sequence) loading.value = false
  }
}

function changePeriod(next: Period) {
  if (next !== period.value) {
    period.value = next
    page.value = 0
    void load()
  }
}

function changePage(delta: number) {
  page.value += delta
  void load()
}

function checkRefresh() {
  if (document.visibilityState === 'visible' && !loading.value && (!ranking.value || Date.now() >= Date.parse(ranking.value.next_refresh_at))) {
    void load()
  }
}

onMounted(() => {
  void load()
  timer = setInterval(checkRefresh, 60000)
  document.addEventListener('visibilitychange', checkRefresh)
})

onBeforeUnmount(() => {
  sequence++
  request?.abort()
  if (timer) clearInterval(timer)
  document.removeEventListener('visibilitychange', checkRefresh)
})
</script>

<template>
  <section class="majors-leaderboard" :class="{ 'is-preview': preview }" aria-label="热门专业关注榜" :aria-busy="loading">
    <!-- 顶部控制栏 -->
    <div class="majors-toolbar">
      <div class="ds-segmented period-segments" role="group" aria-label="关注统计周期" :style="{ '--period-index': periods.findIndex(option => option.key === period) }">
        <span class="period-active-plate" aria-hidden="true"></span>
        <button
          v-for="option in periods"
          :key="option.key"
          type="button"
          :aria-pressed="period === option.key"
          :class="{ active: period === option.key }"
          @click="changePeriod(option.key)"
        >{{ option.label }}</button>
      </div>

      <div class="toolbar-right">
        <form v-if="!preview" class="major-search-form" @submit.prevent="load(true)">
          <input
            v-model="searchText"
            class="ds-input"
            type="search"
            maxlength="100"
            placeholder="搜索专业名称或代码（如：080901）…"
            aria-label="搜索专业名称或代码"
          />
          <ResearchAction type="submit" variant="query" small :busy="loading">搜索</ResearchAction>
        </form>

        <a v-if="preview" href="/popular-majors/" class="ds-btn ds-btn-secondary ds-btn-sm" @click.prevent="emit('all')">
          查看完整榜单 →
        </a>
        <ResearchAction v-else variant="refresh" :busy="loading" @click="load()">
          {{ loading ? '同步中…' : '刷新数据' }}
        </ResearchAction>
      </div>
    </div>

    <!-- 数据源与更新时间状态条 -->
    <div v-if="ranking && !preview" class="source-strip">
      <div class="source-items">
        <span>数据来源：<a :href="ranking.source.url" target="_blank" rel="noopener noreferrer">{{ ranking.source.name }} ↗</a></span>
        <span class="ds-tabular">最近读取：<time :datetime="ranking.fetched_at">{{ formatTime(ranking.fetched_at) }}</time>（北京时间）</span>
        <span :class="{ 'is-stale': ranking.stale }">
          {{ ranking.stale ? '源站响应超时 · 当前显示最近缓存副本' : `每 ${ranking.cache_seconds / 60} 分钟自动校验更新` }}
        </span>
      </div>
      <span class="ds-tabular">
        {{ appliedQuery ? `匹配 ${total.toLocaleString()} 个专业` : `共覆盖 ${total.toLocaleString()} 个本科专业` }}
      </span>
    </div>

    <div v-if="error" class="ds-notice ds-notice-error" role="alert">
      <span>{{ error }}</span>
      <ResearchAction variant="refresh" small :busy="loading" @click="load()">重试</ResearchAction>
    </div>

    <div v-else-if="loading && !ranking" class="majors-loading" role="status" aria-live="polite">
      <span class="spinner" aria-hidden="true"></span>
      <strong>正在获取普通本科专业关注榜…</strong>
      <p>正在同步各学科门类热度指标，请稍候</p>
      <div class="research-loading-shelf" aria-hidden="true"><div><i></i><i></i><i></i></div></div>
    </div>

    <template v-else-if="ranking">
      <div v-if="featuredItems.length" class="major-spotlight">
        <div class="major-section-heading"><h2>本期关注焦点</h2><span>从热门出发，继续了解适合自己的方向</span></div>
        <div class="major-spotlight-grid">
          <a
            v-for="(item, index) in featuredItems"
            :key="item.id"
            :href="'#specials?q=' + encodeURIComponent(item.name)"
            class="major-feature"
            :class="{ 'is-lead': index === 0 }"
            @click.prevent="emit('major', item.name)"
          >
            <div class="major-feature-image">
              <MajorCover
                :name="item.name"
                :group="item.category || item.discipline"
                :priority="index === 0"
                :sizes="index === 0 ? '(max-width: 660px) 90vw, (max-width: 1180px) 48vw, 640px' : '108px'"
              />
              <span class="major-feature-rank ds-tabular">{{ String(item.rank).padStart(2,'0') }}</span>
            </div>
            <div class="major-feature-copy">
              <span class="major-feature-discipline">{{ item.discipline }}</span>
              <h3>{{ item.name }}</h3>
              <p>{{ item.category }}<template v-if="item.code"> · {{ item.code }}</template></p>
              <div class="major-feature-foot">
                <strong class="ds-tabular">{{ item.heat.toLocaleString() }} <small>{{ ranking.metric }}</small></strong>
                <span aria-hidden="true">↗</span>
              </div>
            </div>
          </a>
        </div>
      </div>
      <div v-if="items.length && !preview" class="major-section-heading"><h2>专业关注榜</h2><span>{{ appliedQuery ? '按搜索结果展示' : '继续发现更多专业' }}</span></div>
      <div v-if="items.length" class="majors-grid" :class="{ 'is-updating': loading }">
        <a
          v-for="item in listItems"
          :key="item.id"
          class="major-rank-card"
          :href="'#specials?q=' + encodeURIComponent(item.name)"
          @click.prevent="emit('major', item.name)"
        >
          <span class="rank-badge ds-tabular" :class="{ 'is-top': item.rank <= 3 }">
            {{ String(item.rank).padStart(2, '0') }}
          </span>

          <div class="major-main">
            <div class="major-title-row">
              <strong>{{ item.name }}</strong>
              <span v-if="item.code" class="code-tag ds-tabular">{{ item.code }}</span>
            </div>
            <div class="major-meta">
              <span>{{ item.discipline }}<template v-if="item.category"> · {{ item.category }}</template></span>
              <span class="view-schools">查看开设院校 →</span>
            </div>
            <div class="heat-track" aria-hidden="true">
              <i :style="{ width: barWidth(item.heat) }"></i>
            </div>
          </div>

          <div class="major-heat">
            <strong class="ds-tabular">{{ item.heat.toLocaleString() }}</strong>
            <small>{{ ranking.metric }}</small>
          </div>
        </a>
      </div>

      <div v-else class="majors-empty">
        <strong>未找到匹配的专业</strong>
        <p>请尝试其他专业关键词或 6 位本科专业代码。</p>
      </div>

      <div v-if="!preview && total > size" class="majors-pagination">
        <span class="ds-tabular">第 <b>{{ page + 1 }}</b> / {{ Math.ceil(total / size) }} 页</span>
        <div class="page-btns">
          <button
            type="button"
            class="ds-btn ds-btn-secondary ds-btn-sm"
            :disabled="page === 0 || loading"
            @click="changePage(-1)"
          >上一页</button>
          <button
            type="button"
            class="ds-btn ds-btn-secondary ds-btn-sm"
            :disabled="(page + 1) * size >= total || loading"
            @click="changePage(1)"
          >下一页</button>
        </div>
      </div>

      <p v-if="!preview" class="ds-notice ds-notice-info">
        口径提示：热度指标仅反映第三方平台的页面浏览关注度，不代表全国实际报考人数、录取分数高低或未来就业质量。点击任意专业卡片可直接跳转「专业库」检索本站收录的开设高校。
      </p>
    </template>
  </section>
</template>

<style scoped>
.major-section-heading { display:flex; align-items:baseline; justify-content:space-between; flex-wrap:wrap; gap:8px 20px; margin:3px 0 0; }
.major-section-heading h2 { margin:0; color:var(--rw-ink,var(--ds-ink)); font-size:19px; font-weight:650; }.major-section-heading>span { font-size:11px; color:var(--rw-muted,var(--ds-ink-3)); }
.major-spotlight { display:grid; gap:18px; }
.major-spotlight-grid { display:grid; grid-template-columns:minmax(0, 1.24fr) minmax(0, 1fr); gap:12px; }
.major-feature {
  display:grid;
  grid-template-columns:104px minmax(0, 1fr);
  align-items:stretch;
  min-width:0;
  text-decoration:none;
  border:1px solid var(--rw-border);
  border-radius:17px;
  overflow:hidden;
  background:var(--rw-surface);
  color:var(--rw-ink);
  transition:border-color .18s ease, box-shadow .18s ease;
}
.major-feature:is(:hover, :focus-visible) { border-color:var(--rw-accent); box-shadow:0 10px 22px #31566b15; }
.major-feature.is-lead { grid-row:span 2; grid-template-columns:1fr; grid-template-rows:minmax(145px, 1fr) auto; }
.major-feature-image { position:relative; min-height:100%; overflow:hidden; }
.major-feature-image :deep(.major-cover) { position:absolute; inset:0; --major-cover-height:100%; --major-cover-radius:0; }
.major-feature-image::after { content:''; position:absolute; inset:0; background:linear-gradient(140deg,#0a233b65,transparent 65%); pointer-events:none; }
.major-feature-rank { position:absolute; top:11px; left:12px; padding:4px 8px; background:#122945ca; border-radius:8px; color:#fff; z-index:1; font-weight:650; }
.is-lead .major-feature-rank { top:14px; left:16px; font-size:20px; }
.major-feature-copy { display:grid; align-content:center; gap:4px; min-width:0; padding:12px 15px; }
.is-lead .major-feature-copy { padding:15px 20px; }
.major-feature-discipline { color:var(--rw-accent); font-size:11px; }
.major-feature-copy h3 { margin:0; font-size:clamp(15px, 1.45vw, 20px); line-height:1.35; overflow-wrap:anywhere; }
.is-lead .major-feature-copy h3 { font-size:clamp(20px, 2.4vw, 30px); }
.major-feature-copy p { margin:0; color:var(--rw-muted); font-size:11px; }
.major-feature-foot { display:flex; justify-content:space-between; align-items:center; gap:8px; margin-top:4px; }
.major-feature-foot strong { font-size:17px; }
.major-feature-foot small { color:var(--rw-muted); font-size:11px; font-weight:450; white-space:nowrap; }
.major-feature-foot > span { color:var(--rw-accent); }
@media (max-width:660px) {
  .major-spotlight-grid { grid-template-columns:minmax(0, 1fr); }
  .major-feature.is-lead { grid-row:auto; }
}
@media (prefers-reduced-motion:reduce) { .major-feature { transition:none; } }
.majors-leaderboard {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.majors-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px;
  padding: 16px 20px;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-sm);
}

.toolbar-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.major-search-form {
  display: flex;
  gap: 8px;
}
.major-search-form .ds-input {
  width: 260px;
}

.source-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 20px;
  padding: 0 4px;
  font-size: 12.5px;
  color: var(--ds-ink-3);
}
.source-items {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 20px;
}
.source-items a {
  color: var(--ds-brand);
  font-weight: 600;
  text-decoration: none;
}
.source-items a:hover {
  text-decoration: underline;
}
.is-stale {
  color: var(--ds-warn);
  font-weight: 600;
}

.majors-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  transition: opacity 160ms ease;
}
.majors-grid.is-updating {
  opacity: 0.6;
}

.major-rank-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 20px 22px;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-xs);
  text-decoration: none;
  color: var(--ds-ink);
  min-width: 0;
  transition: border-color 180ms var(--ds-ease), box-shadow 180ms var(--ds-ease), transform 180ms var(--ds-ease);
}
.major-rank-card:hover {
  border-color: var(--ds-brand-border);
  box-shadow: var(--ds-shadow-md);
  transform: translateY(-1px);
}

.rank-badge {
  width: 40px;
  height: 40px;
  flex-shrink: 0;
  border-radius: 11px;
  background: var(--ds-surface-muted);
  color: var(--ds-ink-3);
  font-size: 15px;
  font-weight: 800;
  display: grid;
  place-items: center;
}
.rank-badge.is-top {
  background: var(--ds-brand);
  color: #FFFFFF;
  box-shadow: 0 4px 12px rgba(37, 99, 235, 0.25);
}

.major-main {
  flex: 1;
  min-width: 0;
  display: grid;
  gap: 6px;
}

.major-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.major-title-row strong {
  font-size: 16px;
  font-weight: 700;
  color: var(--ds-ink);
}
.code-tag {
  padding: 2px 7px;
  border-radius: 6px;
  background: var(--ds-surface-subtle);
  border: 1px solid var(--ds-border);
  font-size: 11px;
  color: var(--ds-ink-3);
}

.major-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 12.5px;
  color: var(--ds-ink-3);
}
.view-schools {
  color: var(--ds-brand);
  font-size: 12px;
  font-weight: 600;
  opacity: 0.78;
  transition: opacity 150ms ease;
}
.major-rank-card:hover .view-schools {
  opacity: 1;
}

.heat-track {
  width: 100%;
  height: 5px;
  border-radius: 999px;
  background: var(--ds-surface-muted);
  overflow: hidden;
  margin-top: 2px;
}
.heat-track > i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #2563EB, #60A5FA);
}

.major-heat {
  text-align: right;
  flex-shrink: 0;
}
.major-heat strong {
  display: block;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--ds-brand);
}
.major-heat small {
  font-size: 11px;
  color: var(--ds-ink-muted);
}

.majors-loading,
.majors-empty {
  padding: 56px 24px;
  text-align: center;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
}
.spinner {
  display: inline-block;
  width: 28px;
  height: 28px;
  margin-bottom: 12px;
  border-radius: 50%;
  border: 2.5px solid var(--ds-border);
  border-top-color: var(--ds-brand);
  animation: mj-spin 0.75s linear infinite;
}
@keyframes mj-spin {
  to { transform: rotate(360deg); }
}
.majors-loading strong,
.majors-empty strong {
  display: block;
  font-size: 15.5px;
  color: var(--ds-ink);
  margin-bottom: 6px;
}
.majors-loading p,
.majors-empty p {
  margin: 0;
  font-size: 13px;
  color: var(--ds-ink-3);
}

.majors-pagination {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 20px;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  font-size: 13px;
  color: var(--ds-ink-3);
}
.majors-pagination b {
  color: var(--ds-ink);
}
.page-btns {
  display: flex;
  gap: 8px;
}

@media (max-width: 900px) {
  .majors-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .major-search-form {
    width: 100%;
  }
  .major-search-form .ds-input {
    flex: 1;
    width: auto;
  }
}
</style>
