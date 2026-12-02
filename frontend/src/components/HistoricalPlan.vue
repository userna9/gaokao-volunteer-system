<script setup lang="ts">
import ResearchAction from './ui/ResearchAction.vue'
import ResearchIcon from './ui/ResearchIcon.vue'
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'

type Tier = '冲' | '稳' | '保'

interface Item {
  school_id: number
  school_name: string
  school_province: string
  school_city: string
  historical_group: string
  historical_subjects: string
  reference_year: number
  reference_score: number | null
  reference_rank: number
  rank_difference: number
  tier: Tier
  rank_origin: string
}

interface Result {
  province: string
  year: number
  track: string
  electives: string[]
  reference_year: number
  basis: {
    rank: number
    method: string
    band_low: number | null
    band_high: number | null
    warnings: string[]
  }
  items: Record<Tier, Item[]>
  totals: Record<Tier, number>
  excluded: Record<string, number>
  source_url: string
  notice: string
}

interface Scope {
  province: string
  track: string
  year: number
  reference_year: number
  reference_years: number[]
  score_rank_available: boolean
}

const form = reactive({
  province: '',
  year: '',
  reference_year: '',
  track: '',
  electives: [] as string[],
  score: '',
  rank: '',
})

const loading = ref(false)
const error = ref('')
const result = ref<Result | null>(null)
const activeTierFilter = ref<'ALL' | Tier>('ALL')
const tierLabels: Record<Tier, string> = { 冲: '冲刺', 稳: '稳妥', 保: '保底' }
const visibleCount = reactive<Record<Tier, number>>({ 冲: 12, 稳: 12, 保: 12 })

const electives = ['化学', '生物', '思想政治', '地理']
const tiers: Tier[] = ['冲', '稳', '保']
const subtitles: Record<Tier, string> = {
  冲: '历史位次略高于考生位次，存在冲刺空间，需承担退档或调剂风险',
  稳: '历史最低位次与考生位次较为接近，建议重点核验组内专业与招生人数',
  保: '历史最低位次与考生位次有一定余量，仅作梯度垫底参考，并非录取保证',
}

const picked = computed(() => form.electives.length)
const scopes = ref<Scope[]>([])
const optionsLoading = ref(true)
const optionsError = ref('')
const step = ref(0)
const stepError = ref('')
const stepLabels = ['考区与科目', '再选科目', '成绩与位次']

const years = computed(() =>
  [...new Set(scopes.value.filter(s => s.province === form.province && (!form.track || s.track === form.track)).map(s => s.year))].sort((a, b) => b - a)
)
const selectedScope = computed(() =>
  scopes.value.find(s => s.province === form.province && s.track === form.track && s.year === Number(form.year))
)

const displayedTiers = computed<Tier[]>(() =>
  activeTierFilter.value === 'ALL' ? tiers : [activeTierFilter.value]
)

async function loadOptions() {
  optionsLoading.value = true
  optionsError.value = ''
  try {
    const response = await fetch('/api/recommendations/options')
    const data = await response.json()
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '无法读取可用年份')
    scopes.value = data.scopes
  } catch (e: unknown) {
    optionsError.value = e instanceof Error ? e.message : '无法读取可用年份'
  } finally {
    optionsLoading.value = false
  }
}

watch([() => form.province, () => form.track], () => {
  if (form.year && !years.value.includes(Number(form.year))) form.year = ''
})

watch(selectedScope, scope => {
  form.reference_year = scope ? String(scope.reference_year) : ''
})

onMounted(loadOptions)

let controller: AbortController | null = null
let sequence = 0

function toggleSubject(subject: string) {
  const at = form.electives.indexOf(subject)
  if (at >= 0) form.electives.splice(at, 1)
  else if (form.electives.length < 2) form.electives.push(subject)
}

function nextStep() {
  stepError.value = ''
  if (step.value === 0 && (!form.province || !form.year || !form.track || !selectedScope.value)) {
    stepError.value = '请选择有历史数据的生源省、首选科目和成绩年份'
    return
  }
  if (step.value === 1 && form.electives.length !== 2) {
    stepError.value = '请选择两门不同的再选科目'
    return
  }
  if (step.value < 2) step.value++
}

function previousStep() {
  stepError.value = ''
  if (step.value > 0) step.value--
}

async function submit() {
  controller?.abort()
  sequence++
  loading.value = false
  error.value = ''
  result.value = null
  activeTierFilter.value = 'ALL'
  for (const tier of tiers) visibleCount[tier] = 12

  if (!form.province || !form.year || !form.track) {
    error.value = '请选择生源省、成绩年份和首选科目。'
    return
  }
  if (!selectedScope.value) {
    error.value = '该省份、科目与年份暂无可用的历史数据，请重新选择。'
    return
  }
  if (form.electives.length !== 2) {
    error.value = '请选择两门不同的再选科目。'
    return
  }
  if (form.score === '' && form.rank === '') {
    error.value = '请至少填写高考分数或官方位次。'
    return
  }

  controller = new AbortController()
  const id = sequence
  loading.value = true
  const body = {
    province: form.province,
    year: Number(form.year),
    reference_year: Number(form.reference_year),
    track: form.track,
    electives: [...form.electives],
    score: form.score === '' ? null : Number(form.score),
    rank: form.rank === '' ? null : Number(form.rank),
  }
  try {
    const response = await fetch('/api/recommendations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: controller.signal,
    })
    const data = await response.json()
    if (!response.ok) {
      const detail =
        typeof data.detail === 'string'
          ? data.detail
          : Array.isArray(data.detail)
            ? data.detail.map((x: { msg?: string }) => x.msg || '输入不符合要求').join('；')
            : '查询失败，请检查输入。'
      throw new Error(detail)
    }
    if (id === sequence) result.value = data
  } catch (e: unknown) {
    if (id === sequence && !(e instanceof DOMException && e.name === 'AbortError')) {
      error.value = e instanceof Error ? e.message : '查询失败，请重试。'
    }
  } finally {
    if (id === sequence) loading.value = false
  }
}

function diffText(value: number) {
  return value > 0
    ? `考生位次靠后 ${value.toLocaleString()} 名`
    : value < 0
      ? `考生位次靠前 ${(-value).toLocaleString()} 名`
      : '与历史最低位次持平'
}

watch(
  form,
  () => {
    controller?.abort()
    sequence++
    loading.value = false
    result.value = null
    error.value = ''
  },
  { deep: true }
)

onBeforeUnmount(() => {
  sequence++
  controller?.abort()
})
</script>

<template>
  <section class="plan-workspace" aria-label="冲稳保历史参考">
    <!-- 顶部风险与试点范围提示 -->
    <div class="ds-notice ds-notice-info">
      <div>
        <strong>试点范围：湖南 · 广东 · 江苏（普通本科历史位次参考）</strong> — 当前比较规则未经概率校准，仅依据单年度历史投档位次差划分梯度；“保”只代表历史位次余量较大，<strong>不代表录取保证</strong>。填报前请务必核对当年正式招生计划及院校章程。
      </div>
    </div>

    <!-- 分步式输入卡片 -->
    <form class="plan-stepper-card" @submit.prevent="submit">
      <div class="plan-step-progress" aria-label="填写进度">
        <div v-for="(label, index) in stepLabels" :key="label" class="progress-step" :class="{ active: step === index, complete: step > index }" :aria-current="step === index ? 'step' : undefined">
          <span>{{ index + 1 }}</span><strong>{{ label }}</strong>
        </div>
      </div>
      <div class="stepper-grid">
        <!-- Step 1 -->
        <div v-show="step === 0" class="step-block">
          <div class="step-head">
            <span class="step-num">01</span>
            <div>
              <h3>考区与首选科目</h3>
              <p>选择生源省份、成绩年份及物理 / 历史方向</p>
            </div>
          </div>
          <div class="step-fields-3">
            <label class="ds-field">
              <span>生源省份</span>
              <select v-model="form.province" class="ds-select">
                <option value="">请选择省份</option>
                <option value="湖南">湖南</option>
                <option value="广东">广东</option>
                <option value="江苏">江苏</option>
              </select>
            </label>

            <label class="ds-field">
              <span>首选科目</span>
              <select v-model="form.track" class="ds-select">
                <option value="">请选择首选</option>
                <option value="物理">物理</option>
                <option value="历史">历史</option>
              </select>
            </label>

            <label class="ds-field">
              <span>成绩年份</span>
              <select v-model="form.year" class="ds-select">
                <option value="">请选择年份</option>
                <option v-for="y in years" :key="y" :value="String(y)">{{ y }} 年</option>
              </select>
            </label>
          </div>

          <label v-if="selectedScope" class="ds-field" style="margin-top: 12px; max-width: 240px">
            <span>对照历史投档年份</span>
            <select v-model="form.reference_year" class="ds-select">
              <option v-for="y in selectedScope.reference_years" :key="y" :value="String(y)">{{ y }} 年</option>
            </select>
          </label>
        </div>

        <!-- Step 2 -->
        <div v-show="step === 1" class="step-block">
          <div class="step-head">
            <span class="step-num">02</span>
            <div>
              <h3>再选科目组合</h3>
              <p>四选二（当前已选 {{ picked }} / 2 门）</p>
            </div>
          </div>
          <div class="elective-grid" role="group" aria-label="选择两门再选科目">
            <button
              v-for="subject in electives"
              :key="subject"
              type="button"
              class="elective-btn"
              :class="{ selected: form.electives.includes(subject) }"
              :aria-pressed="form.electives.includes(subject)"
              :disabled="picked === 2 && !form.electives.includes(subject)"
              @click="toggleSubject(subject)"
            >
              <span>{{ subject }}</span>
              <span class="elective-choice-mark" aria-hidden="true"><ResearchIcon :name="form.electives.includes(subject) ? 'check' : 'plus'" /></span>
            </button>
          </div>
        </div>

        <!-- Step 3 -->
        <div v-show="step === 2" class="step-block">
          <div class="step-head">
            <span class="step-num">03</span>
            <div>
              <h3>成绩与位次输入</h3>
              <p>分数与位次至少填一项；同时填写将自动校验一致性</p>
            </div>
          </div>
          <div class="step-fields-2">
            <label class="ds-field">
              <span>高考总分</span>
              <input
                v-model="form.score"
                class="ds-input"
                type="number"
                min="0"
                max="900"
                step="1"
                placeholder="例如：615"
              />
            </label>
            <label class="ds-field">
              <span>全省官方位次</span>
              <input
                v-model="form.rank"
                class="ds-input"
                type="number"
                min="1"
                max="10000000"
                step="1"
                placeholder="例如：12500"
              />
            </label>
          </div>
        </div>
      </div>

      <aside class="plan-context" aria-label="已填写的信息">
        <span>你的志愿参考</span><h3>{{ stepLabels[step] }}</h3><p>每一步填写，都会让参考范围更清晰</p>
        <dl><div><dt>考区</dt><dd>{{ form.province || '待选择' }}</dd></div><div><dt>首选科目</dt><dd>{{ form.track || '待选择' }}</dd></div><div><dt>成绩年份</dt><dd>{{ form.year || '待选择' }}</dd></div><div><dt>再选组合</dt><dd>{{ form.electives.length ? form.electives.join(' / ') : '待选择' }}</dd></div><div v-if="form.rank || form.score"><dt>{{ form.rank ? '官方位次' : '高考分数' }}</dt><dd>{{ form.rank || form.score }}</dd></div></dl>
      </aside>
      <p v-if="stepError" class="step-error" role="alert">{{ stepError }}</p>

      <div class="stepper-footer">
        <div class="stepper-status">
          <span v-if="optionsLoading">正在读取可用考区配置…</span>
          <span v-else-if="optionsError" class="status-err">
            配置读取失败：{{ optionsError }}
            <button type="button" class="inline-retry" @click="loadOptions">重试</button>
          </span>
          <span v-else-if="selectedScope && !selectedScope.score_rank_available" class="status-warn">
            该考区年份尚未收录一分一段表，请直接填写官方位次进行比对。
          </span>
          <span v-else-if="selectedScope">
            就绪：将使用 {{ form.reference_year }} 年历史专业组投档线进行位次分档。
          </span>
          <span v-else>请按步骤完成考区、选科与成绩填写。</span>
        </div>

        <div class="step-actions">
          <ResearchAction v-if="step > 0" variant="back" @click="previousStep">上一步</ResearchAction>
          <ResearchAction v-if="step < 2" variant="next" :disabled="optionsLoading || !!optionsError" @click="nextStep">下一步</ResearchAction>
          <ResearchAction v-else type="submit" variant="generate" :busy="loading" :disabled="optionsLoading || !!optionsError">
            {{ loading ? '正在计算梯度参考…' : '生成冲稳保历史参考' }}
          </ResearchAction>
        </div>
      </div>
    </form>

    <div v-if="error" class="ds-notice ds-notice-error" role="alert">{{ error }}</div>

    <!-- 结果工作区 -->
    <div v-if="result" class="plan-results-area">
      <!-- 对照基准卡片 -->
      <section class="basis-banner">
        <div class="basis-main">
          <span class="ds-badge ds-badge-brand">本次比对基准</span>
          <h3>{{ result.province }} · {{ result.year }} 年 · {{ result.track }}类（{{ result.electives.join(' + ') }}）</h3>
          <p>
            考生参考位次：<strong class="ds-tabular">{{ result.basis.rank.toLocaleString() }}</strong> 名
            <span v-if="result.basis.method === 'same_score_band_end'">（按一分一段同分末位换算）</span>
            <span v-if="result.basis.band_low !== null" class="ds-tabular">
              · 同分区间 {{ result.basis.band_low.toLocaleString() }}—{{ result.basis.band_high?.toLocaleString() }} 名
            </span>
          </p>
        </div>
        <div class="basis-meta">
          <span>对照 {{ result.reference_year }} 年普通本科专业组投档记录</span>
          <p v-for="w in result.basis.warnings" :key="w" class="basis-warn">{{ w }}</p>
          <a v-if="result.source_url" :href="result.source_url" target="_blank" rel="noopener noreferrer">
            查阅历史投档原始来源 ↗
          </a>
        </div>
      </section>

      <!-- 梯度概览与筛选切换 -->
      <div class="tier-toolbar">
        <div class="tier-overview" role="group" aria-label="筛选梯度档位">
          <button type="button" class="tier-overview-all" :aria-pressed="activeTierFilter === 'ALL'" @click="activeTierFilter = 'ALL'">
            全部梯度
          </button>
          <button
            v-for="tier in tiers"
            :key="tier"
            type="button"
            class="tier-overview-item"
            :data-tier="tier"
            :aria-pressed="activeTierFilter === tier"
            @click="activeTierFilter = tier"
          >
            <span>{{ tierLabels[tier] }}</span>
            <strong class="ds-tabular">{{ result.totals[tier].toLocaleString() }}</strong>
            <small>个专业组</small>
          </button>
        </div>
        <span class="toolbar-hint">仅基于单年度历史位次比值 · 不代表实时录取概率</span>
      </div>

      <!-- 三类结果区域 -->
      <section
        v-for="tier in displayedTiers"
        :key="tier"
        class="tier-section"
        :class="`is-tier-${tier === '冲' ? 'rush' : tier === '稳' ? 'stable' : 'safe'}`"
      >
        <header class="tier-header">
          <div class="tier-title-group">
            <span class="tier-pill">{{ tier }}</span>
            <div>
              <h4>{{ tier === '冲' ? '冲刺梯度参考' : tier === '稳' ? '稳妥梯度参考' : '保底梯度参考' }}</h4>
              <p>{{ subtitles[tier] }}</p>
            </div>
          </div>
          <strong class="tier-count ds-tabular">共 {{ result.totals[tier] }} 个专业组</strong>
        </header>

        <div v-if="result.items[tier].length" class="tier-cards-grid">
          <article
            v-for="item in result.items[tier].slice(0, visibleCount[tier])"
            :key="`${item.school_id}-${item.historical_group}`"
            class="group-card"
          >
            <div class="group-card-head">
              <div>
                <h5>
                  <a :href="`/school-detail/?id=${item.school_id}`">{{ item.school_name }}</a>
                </h5>
                <span class="group-loc">{{ item.school_province }} · {{ item.school_city }}</span>
              </div>
              <span class="group-code">{{ item.reference_year }} 年 · 组 {{ item.historical_group }}</span>
            </div>

            <div class="group-subjects">历史选科要求：{{ item.historical_subjects }}</div>

            <dl class="group-metrics">
              <div>
                <dt>历史最低分</dt>
                <dd class="ds-tabular">{{ item.reference_score ?? '—' }}</dd>
              </div>
              <div>
                <dt>{{ result.province === '广东' ? '历史最低位次' : '估算对照位次' }}</dt>
                <dd class="ds-tabular">{{ item.reference_rank.toLocaleString() }} 名</dd>
              </div>
            </dl>

            <div class="group-diff-row">
              <span class="diff-badge ds-tabular">{{ diffText(item.rank_difference) }}</span>
              <small>{{ item.rank_origin }}</small>
            </div>
          </article>
        </div>

        <p v-else class="tier-empty">当前成绩与选科下暂无可展示的“{{ tier }}”档历史记录。</p>

        <div v-if="visibleCount[tier] < result.items[tier].length" class="tier-more">
          <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" @click="visibleCount[tier] += 20">
            加载更多（剩余 {{ result.items[tier].length - visibleCount[tier] }} 条）
          </button>
        </div>
      </section>

      <details class="method-disclosure">
        <summary>查看分档计算规则与数据边界说明</summary>
        <div class="disclosure-body">
          <p>1. 比值区间定义：用考生参考位次除以历史最低位次，比值 ∈ (1.00, 1.20] 归为“冲”，∈ (0.90, 1.00] 归为“稳”，≤ 0.90 归为“保”；高于 1.20 的记录不展示。以上属于工程辅助区间，未经统计概率校准。</p>
          <p>2. {{ result.notice }} 系统已自动跳过无位次、选科条件不明或无法唯一匹配的记录；未展示不代表不能报考。</p>
          <p>3. 本页未核验目标年度组内具体专业变更、计划增减、单科成绩、外语语种、体检受限及专项计划资格。</p>
        </div>
      </details>
    </div>
  </section>
</template>

<style scoped>
.plan-workspace {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.plan-stepper-card {
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-lg);
  box-shadow: var(--ds-shadow-sm);
  padding: 28px;
}

.stepper-grid {
  display: block;
  max-width: 760px;
}
.plan-step-progress { display:flex; gap:10px; flex-wrap:wrap; padding-bottom:24px; margin-bottom:26px; border-bottom:1px solid var(--ds-border-soft); }
.progress-step { display:flex; align-items:center; gap:8px; color:var(--ds-ink-3); font-size:13px; }
.progress-step:not(:last-child)::after { content:''; width:34px; height:1px; background:var(--ds-border); margin:0 6px; }
.progress-step span { display:grid; place-items:center; width:28px; height:28px; border-radius:50%; background:var(--ds-surface-muted); }
.progress-step.active { color:var(--ds-brand); }
.progress-step.active span { background:var(--ds-brand); color:white; }
.progress-step.complete span { background:var(--ds-brand-soft); color:var(--ds-brand); }
.step-error { color:var(--ds-rush); font-size:13px; margin:18px 0 0; }
.step-actions { display:flex; flex-wrap:wrap; gap:10px; justify-content:flex-end; }

.step-block {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding-right: 0;
  border-right: 0;
}
.step-block:last-child {
  padding-right: 0;
  border-right: 0;
}

.step-head {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.step-num {
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  border-radius: 9px;
  background: var(--ds-brand-soft);
  border: 1px solid var(--ds-brand-border);
  color: var(--ds-brand);
  font-size: 12.5px;
  font-weight: 700;
  display: grid;
  place-items: center;
  font-variant-numeric: tabular-nums;
}

.step-head h3 {
  margin: 0;
  font-size: 15.5px;
  font-weight: 700;
  color: var(--ds-ink);
}

.step-head p {
  margin: 3px 0 0;
  font-size: 12px;
  color: var(--ds-ink-3);
}

.step-fields-3 {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.step-fields-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.elective-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.elective-btn {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: var(--ds-control-h);
  padding: 0 14px;
  border-radius: var(--ds-r-sm);
  border: 1px solid var(--ds-border);
  background: var(--ds-surface-subtle);
  color: var(--ds-ink-2);
  font-size: 14px;
  font-weight: 600;
  transition: all 160ms ease;
}
.elective-btn:hover:not(:disabled) {
  border-color: var(--ds-brand-border);
  color: var(--ds-brand);
}
.elective-btn.selected {
  background: var(--ds-brand-soft);
  border-color: var(--ds-brand);
  color: var(--ds-brand);
  box-shadow: inset 0 0 0 1px var(--ds-brand);
}
.elective-btn i {
  font-style: normal;
  font-size: 13px;
}

.stepper-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px;
  margin-top: 24px;
  padding-top: 20px;
  border-top: 1px solid var(--ds-border-soft);
}

.stepper-status {
  font-size: 13px;
  color: var(--ds-ink-3);
}
.status-err {
  color: var(--ds-rush);
}
.status-warn {
  color: var(--ds-warn);
}
.inline-retry {
  margin-left: 8px;
  border: 0;
  background: transparent;
  color: var(--ds-brand);
  text-decoration: underline;
}

/* 结果区 */
.plan-results-area {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.basis-banner {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 20px;
  padding: 22px 26px;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-sm);
}
.basis-main h3 {
  margin: 10px 0 6px;
  font-size: 19px;
  font-weight: 700;
  color: var(--ds-ink);
}
.basis-main p {
  margin: 0;
  font-size: 14px;
  color: var(--ds-ink-2);
}
.basis-main strong {
  color: var(--ds-brand);
  font-size: 17px;
}

.basis-meta {
  text-align: right;
  font-size: 12.5px;
  color: var(--ds-ink-3);
  display: grid;
  gap: 4px;
}
.basis-warn {
  margin: 0;
  color: var(--ds-warn);
}
.basis-meta a {
  color: var(--ds-brand);
  font-weight: 600;
  text-decoration: none;
}
.basis-meta a:hover {
  text-decoration: underline;
}

.tier-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}
.toolbar-hint {
  font-size: 12.5px;
  color: var(--ds-ink-muted);
}

.tier-section {
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-xs);
  padding: 22px 24px;
}

.tier-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding-bottom: 16px;
  margin-bottom: 18px;
  border-bottom: 1px solid var(--ds-border-soft);
}

.tier-title-group {
  display: flex;
  align-items: center;
  gap: 14px;
}

.tier-pill {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  display: grid;
  place-items: center;
  font-size: 18px;
  font-weight: 800;
}

.is-tier-rush .tier-pill {
  background: var(--ds-rush-bg);
  color: var(--ds-rush);
  border: 1px solid var(--ds-rush-border);
}
.is-tier-stable .tier-pill {
  background: var(--ds-stable-bg);
  color: var(--ds-stable);
  border: 1px solid var(--ds-stable-border);
}
.is-tier-safe .tier-pill {
  background: var(--ds-safe-bg);
  color: var(--ds-safe);
  border: 1px solid var(--ds-safe-border);
}

.tier-title-group h4 {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
  color: var(--ds-ink);
}
.tier-title-group p {
  margin: 3px 0 0;
  font-size: 12.5px;
  color: var(--ds-ink-3);
}

.tier-count {
  font-size: 13.5px;
  color: var(--ds-ink-2);
}

.tier-cards-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.group-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 18px;
  border-radius: var(--ds-r-sm);
  border: 1px solid var(--ds-border);
  background: var(--ds-surface-subtle);
  transition: border-color 160ms ease, background 160ms ease, transform 160ms ease;
}
.group-card:hover {
  background: var(--ds-surface);
  border-color: var(--ds-brand-border);
  transform: translateY(-1px);
}

.group-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}
.group-card-head h5 {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
}
.group-card-head h5 a {
  color: var(--ds-ink);
  text-decoration: none;
}
.group-card-head h5 a:hover {
  color: var(--ds-brand);
}
.group-loc {
  display: block;
  margin-top: 3px;
  font-size: 12px;
  color: var(--ds-ink-3);
}
.group-code {
  flex-shrink: 0;
  padding: 3px 8px;
  border-radius: 6px;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ds-ink-2);
}

.group-subjects {
  font-size: 12.5px;
  color: var(--ds-ink-2);
}

.group-metrics {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin: 0;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border-soft);
}
.group-metrics dt {
  font-size: 11px;
  color: var(--ds-ink-muted);
}
.group-metrics dd {
  margin: 3px 0 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--ds-ink);
}

.group-diff-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: auto;
  font-size: 12px;
}
.diff-badge {
  font-weight: 600;
  color: var(--ds-brand);
}
.group-diff-row small {
  color: var(--ds-ink-muted);
  font-size: 11px;
}

.tier-empty {
  margin: 0;
  padding: 28px;
  text-align: center;
  color: var(--ds-ink-3);
  font-size: 13.5px;
}

.tier-more {
  margin-top: 16px;
  display: flex;
  justify-content: center;
}

.method-disclosure {
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  padding: 16px 22px;
}
.method-disclosure summary {
  cursor: pointer;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ds-ink-2);
}
.disclosure-body {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--ds-border-soft);
  font-size: 12.5px;
  line-height: 1.8;
  color: var(--ds-ink-3);
}
.disclosure-body p {
  margin: 6px 0;
}

@media (max-width: 1080px) {
  .stepper-grid {
    grid-template-columns: 1fr;
    gap: 22px;
  }
  .step-block {
    padding-right: 0;
    padding-bottom: 20px;
    border-right: 0;
    border-bottom: 1px solid var(--ds-border-soft);
  }
  .step-block:last-child {
    padding-bottom: 0;
    border-bottom: 0;
  }
  .tier-cards-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .plan-stepper-card {
    padding: 20px 16px;
  }
  .step-fields-3 {
    grid-template-columns: 1fr;
  }
  .tier-cards-grid {
    grid-template-columns: 1fr;
  }
  .basis-meta {
    text-align: left;
  }
}

.tier-toolbar { flex-direction: column; align-items: stretch; }
.tier-overview { display:grid; grid-template-columns: auto repeat(3, minmax(0, 1fr)); gap: 8px; }
.tier-overview button {
  min-height: 44px;
  border: 1px solid var(--ds-border);
  border-radius: 12px;
  background: var(--ds-surface);
  color: var(--ds-ink-2);
  cursor: pointer;
  font: inherit;
}
.tier-overview button[aria-pressed="true"] { border-color: var(--ds-brand); box-shadow: inset 0 0 0 1px var(--ds-brand); }
.tier-overview-all { padding: 8px 14px; font-size: 13px !important; }
.tier-overview .tier-overview-item {
  display: grid;
  grid-template-columns: auto auto 1fr;
  align-items: baseline;
  justify-content: start;
  gap: 6px 9px;
  border-top: 3px solid var(--band-accent);
  padding: 12px 13px 10px;
  text-align: left;
}
.tier-overview-item[data-tier="冲"] { --band-accent: #df8368; }
.tier-overview-item[data-tier="稳"] { --band-accent: #699bd5; }
.tier-overview-item[data-tier="保"] { --band-accent: #61a78d; }
.tier-overview-item span { font-size: 13px; font-weight: 650; }
.tier-overview-item strong { font-size: clamp(16px, 2vw, 22px); color: var(--ds-ink); }
.tier-overview-item small { font-size: 11px; color: var(--ds-ink-3); }
.tier-section .tier-cards-grid { grid-template-columns: minmax(0, 1fr); gap: 0; border: 1px solid var(--ds-border); border-radius: 12px; overflow: hidden; }
.group-card {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(174px, .57fr) minmax(134px, .42fr);
  align-items: center;
  gap: 3px 16px;
  padding: 13px 16px;
  border: 0;
  border-radius: 0;
  background: var(--ds-surface);
}
.group-card + .group-card { border-top: 1px solid var(--ds-border-soft); }
.group-card:hover { transform: none; background: var(--ds-surface-subtle); }
.group-card-head { align-items: flex-start; justify-content: flex-start; grid-column: 1; grid-row: 1; flex-wrap: wrap; }
.group-subjects { grid-column: 1; grid-row: 2; font-size: 11px; color: var(--ds-ink-3); }
.group-metrics { grid-column: 2; grid-row: 1 / span 2; padding: 0; background: transparent; border: 0; }
.group-diff-row { grid-column: 3; grid-row: 1 / span 2; margin-top: 0; justify-content: flex-start; }
@media (max-width: 720px) {
  .tier-overview { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .tier-overview-all { grid-column: 1 / -1; }
  .tier-overview .tier-overview-item { display: flex; flex-wrap: wrap; padding: 9px 8px; gap: 4px; }
  .group-card { grid-template-columns: minmax(0, 1fr); row-gap: 7px; padding: 12px; }
  .group-metrics, .group-diff-row { grid-column: 1; grid-row: auto; }
}
</style>
