<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import './historical-plan.css'

type Tier = '冲' | '稳' | '保'

interface HistoryYear {
  year: number
  score: number | null
  rank: number
  ratio: number
}

interface PlanItem {
  school_id: number
  school: string
  major: string
  group_code: string
  school_province: string
  school_city: string
  level: string
  type_name: string
  subject_req: string
  latest_year: number
  latest_score: number | null
  latest_rank: number
  latest_ratio: number
  tier: Tier
  history: HistoryYear[]
  history_count: number
  hit_years: number
  ratio_mean: number
  ratio_std: number
}

interface RiskIssue {
  type: string
  severity: string
  message: string
  detail?: unknown
}

interface Scheme {
  name: string
  items: PlanItem[]
  risk: { issues: RiskIssue[]; concentration: Record<string, number> }
}

interface PlanResult {
  province: string
  year: number
  track: string
  electives: string[]
  source: string
  basis: { rank: number; method: string; band_low: number | null; band_high: number | null; warnings: string[] }
  reference_years: number[]
  tier_rules: Record<Tier, string>
  candidate_pool: { total: number; by_tier: Record<Tier, number>; excluded: Record<string, number> }
  schemes: Scheme[]
  notice: string
}

// 31 省
const ALL_PROVINCES = (
  '北京 天津 河北 山西 内蒙古 辽宁 吉林 黑龙江 上海 江苏 浙江 安徽 福建 江西 ' +
  '山东 河南 湖北 湖南 广东 广西 海南 重庆 四川 贵州 云南 西藏 陕西 甘肃 青海 宁夏 新疆'
).split(' ')

// 3+3 省份（无首选科目，选 3 门）
const PROV33 = new Set(['北京', '天津', '上海', '浙江', '山东', '海南'])

// 官方投档线数据源可用省份
const TOUDANG_PROVINCES = ['广东', '湖南', '江苏']

const PHY_ELECTIVES = ['化学', '生物', '思想政治', '地理']
const ALL_ELECTIVES = ['物理', '化学', '生物', '思想政治', '历史', '地理']

const form = reactive({
  province: '河南',
  year: '2026',
  track: '物理',
  electives: ['化学', '生物'] as string[],
  score: '',
  rank: '',
  rush: 6,
  stable: 12,
  safe: 8,
  history_years: 3,
  max_same_province: 8,
  source: 'admission',
})

const loading = ref(false)
const error = ref('')
const result = ref<PlanResult | null>(null)
const activeScheme = ref(0)
const tiers: Tier[] = ['冲', '稳', '保']
const tierSubtitles: Record<Tier, string> = {
  冲: '往年位次略高于考生，需要运气',
  稳: '往年能录，但仍需核对当年计划',
  保: '往年均能录，位次有余量',
}

const is33 = computed(() => PROV33.has(form.province))
const maxElectives = computed(() => (is33.value ? 3 : 2))
const electivePool = computed(() => (is33.value ? ALL_ELECTIVES : PHY_ELECTIVES))
const needTrack = computed(() => !is33.value)
const toudangAvailable = computed(() => TOUDANG_PROVINCES.includes(form.province))
const picked = computed(() => form.electives.length)

// 省份/模式变化时重置
watch(() => form.province, () => {
  if (is33.value) {
    form.track = '综合'
    form.electives = []
  } else {
    form.track = '物理'
    form.electives = ['化学', '生物']
  }
  if (!toudangAvailable.value) form.source = 'admission'
  clearResult()
})

watch(() => form.track, () => {
  form.electives = []
  clearResult()
})

function clearResult() {
  result.value = null
  error.value = ''
}

function toggleSubject(subject: string) {
  const at = form.electives.indexOf(subject)
  if (at >= 0) form.electives.splice(at, 1)
  else if (form.electives.length < maxElectives.value) form.electives.push(subject)
}

let controller: AbortController | null = null
let sequence = 0

async function submit() {
  controller?.abort()
  sequence++
  loading.value = false
  error.value = ''
  result.value = null
  activeScheme.value = 0

  if (!form.province) { error.value = '请选择生源省份。'; return }
  if (needTrack.value && !form.track) { error.value = '请选择首选科目。'; return }
  if (is33.value && form.electives.length !== 3) { error.value = '3+3 省份需要选择 3 门选考科目。'; return }
  if (!is33.value && form.electives.length !== 2) { error.value = '请选择两门再选科目。'; return }
  if (form.score === '' && form.rank === '') { error.value = '请至少填写分数或官方位次。'; return }

  controller = new AbortController()
  const id = sequence
  loading.value = true
  const body = {
    province: form.province,
    year: Number(form.year),
    track: is33.value ? '综合' : form.track,
    electives: [...form.electives],
    score: form.score === '' ? null : Number(form.score),
    rank: form.rank === '' ? null : Number(form.rank),
    source: form.source,
    rush: form.rush,
    stable: form.stable,
    safe: form.safe,
    history_years: form.history_years,
    max_same_province: form.max_same_province,
  }
  try {
    const response = await fetch('/api/plan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: controller.signal,
    })
    const data = await response.json()
    if (!response.ok) {
      const detail = typeof data.detail === 'string'
        ? data.detail
        : Array.isArray(data.detail)
          ? data.detail.map((x: { msg?: string }) => x.msg || '输入不符合要求').join('；')
          : '生成失败，请检查输入。'
      throw new Error(detail)
    }
    if (id === sequence) result.value = data
  } catch (e: unknown) {
    if (id === sequence && !(e instanceof DOMException && e.name === 'AbortError')) {
      error.value = e instanceof Error ? e.message : '生成失败，请重试。'
    }
  } finally {
    if (id === sequence) loading.value = false
  }
}

function confidenceLabel(item: PlanItem) {
  if (item.history_count <= 1) return '样本不足'
  if (item.hit_years === item.history_count) return '历年可录'
  if (item.hit_years === 0) return '历年未达'
  return `${item.hit_years} 年可录`
}

const currentScheme = computed(() => result.value?.schemes[activeScheme.value] || null)
const groupedItems = computed(() => {
  const out: Record<Tier, PlanItem[]> = { 冲: [], 稳: [], 保: [] }
  for (const it of currentScheme.value?.items || []) out[it.tier].push(it)
  return out
})
const excludedEntries = computed(() =>
  Object.entries(result.value?.candidate_pool.excluded || {}).sort((a, b) => b[1] - a[1]).slice(0, 8))

watch(form, () => {
  controller?.abort()
  sequence++
  loading.value = false
  result.value = null
  error.value = ''
}, { deep: true })

onBeforeUnmount(() => {
  sequence++
  controller?.abort()
})
</script>

<template>
  <section class="historical-plan" aria-label="冲稳保方案">
    <div class="plan-intro">
      <div>
        <span class="plan-tag">全国 30 省</span>
        <h2>按历史位次比例，生成冲稳保方案</h2>
        <p>覆盖 30 个省级地区的专业级录取数据，支持 2021–2025 五年参考，附带历年样本与风险提示。</p>
      </div>
      <div class="plan-scope">
        <strong>30 省 · 5 年</strong>
        <span>专业级 2,276,301 条 + 官方投档线</span>
      </div>
    </div>

    <p class="plan-notice">
      结果基于<strong>历史录取位次的比例比较</strong>，不是录取概率，也没有概率校准。
      招生计划、选科要求、专业组设置每年都可能变化，填报前必须核对当年官方招生计划与院校章程。
      <strong>「保」只表示往年位次有余量，不代表录取保证。</strong>
      西藏暂无带位次的普通类录取数据（该区 2027 年才首次新高考，且不公布位次），暂不支持。
    </p>

    <form class="plan-form" @submit.prevent="submit">
      <div class="plan-form-heading">
        <h3>填写考生信息</h3>
        <p><strong>建议直接填「官方位次」</strong>（最准确）。填分数时系统需要当年一分一段表换算位次，
          目前只有 2026 年和湖南历年数据，其他年份会提示无法换算。</p>
      </div>

      <div class="plan-form-grid">
        <label>生源省
          <select v-model="form.province">
            <option v-for="p in ALL_PROVINCES" :key="p" :value="p">{{ p }}</option>
          </select>
        </label>
        <label>成绩年份
          <select v-model="form.year">
            <option value="2026">2026 年</option>
            <option value="2025">2025 年</option>
          </select>
        </label>
        <label v-if="needTrack">首选科目
          <select v-model="form.track">
            <option value="物理">物理</option>
            <option value="历史">历史</option>
          </select>
        </label>
        <label v-else>选科模式
          <input value="3+3（选 3 门）" disabled />
        </label>
        <label>高考分数
          <input v-model="form.score" type="number" min="0" max="900" step="1" placeholder="知道分数时填写" />
        </label>
        <label>官方位次
          <input v-model="form.rank" type="number" min="1" max="10000000" step="1" placeholder="知道位次时填写" />
        </label>
      </div>

      <fieldset class="plan-subjects">
        <legend>
          选考科目 <span>请选择 {{ maxElectives }} 门（已选 {{ picked }}/{{ maxElectives }}）</span>
        </legend>
        <div>
          <button
            v-for="subject in electivePool"
            :key="subject"
            type="button"
            :class="{ selected: form.electives.includes(subject) }"
            :aria-pressed="form.electives.includes(subject)"
            :disabled="picked === maxElectives && !form.electives.includes(subject)"
            @click="toggleSubject(subject)"
          >{{ subject }}</button>
        </div>
      </fieldset>

      <div class="plan-form-grid">
        <label>数据源
          <select v-model="form.source">
            <option value="admission">全国录取数据（专业级 · 30 省）</option>
            <option v-if="toudangAvailable" value="toudang">官方投档线（专业组级 · 4 省）</option>
          </select>
        </label>
        <label>参考年数
          <select v-model.number="form.history_years">
            <option :value="2">最近 2 年</option>
            <option :value="3">最近 3 年</option>
            <option :value="4">最近 4 年</option>
            <option :value="5">最近 5 年</option>
          </select>
        </label>
        <label>冲刺个数
          <input v-model.number="form.rush" type="number" min="0" max="30" />
        </label>
        <label>稳妥个数
          <input v-model.number="form.stable" type="number" min="0" max="45" />
        </label>
        <label>保底个数
          <input v-model.number="form.safe" type="number" min="0" max="30" />
        </label>
        <label>同省上限
          <input v-model.number="form.max_same_province" type="number" min="1" max="40" />
        </label>
      </div>

      <div class="plan-submit">
        <button type="submit" :disabled="loading">{{ loading ? '正在生成…' : '生成冲稳保方案' }}</button>
        <span>{{ needTrack ? '3+1+2 模式' : '3+3 模式' }}</span>
      </div>
    </form>

    <p v-if="error" class="plan-error" role="alert">{{ error }}</p>

    <div v-if="result" class="plan-results">
      <section class="plan-basis">
        <div>
          <span class="plan-basis-label">本次分析依据</span>
          <h3>{{ result.province }} {{ result.year }} 年 {{ result.track }}类</h3>
          <p>考生参考位次 <strong>{{ result.basis.rank.toLocaleString() }}</strong> 名
            <span v-if="result.basis.method === 'same_score_band_end'">（同分段末位）</span>
          </p>
          <p v-if="result.basis.band_low !== null">
            同分区间 {{ result.basis.band_low.toLocaleString() }}—{{ result.basis.band_high?.toLocaleString() }} 名
          </p>
          <p>数据源：{{ result.source === 'toudang' ? '官方投档线（专业组级）' : '全国录取数据（专业级）' }}</p>
          <p>参考年份：{{ result.reference_years.join(' / ') }}</p>
        </div>
        <div>
          <p v-for="warning in result.basis.warnings" :key="warning">{{ warning }}</p>
        </div>
      </section>

      <section class="plan-basis">
        <div>
          <span class="plan-basis-label">候选池</span>
          <h3>{{ result.candidate_pool.total.toLocaleString() }} 个{{ result.source === 'toudang' ? '专业组' : '院校专业' }}</h3>
          <p>
            冲 {{ result.candidate_pool.by_tier['冲'] }} ·
            稳 {{ result.candidate_pool.by_tier['稳'] }} ·
            保 {{ result.candidate_pool.by_tier['保'] }}
          </p>
        </div>
        <div>
          <p v-for="[reason, count] in excludedEntries" :key="reason">
            排除 {{ reason }}：{{ count.toLocaleString() }}
          </p>
        </div>
      </section>

      <div v-if="result.schemes.length > 1" class="plan-result-heading">
        <div>
          <h3>方案切换</h3>
          <p>同一批候选，按不同侧重排序。</p>
        </div>
        <div>
          <button
            v-for="(sc, i) in result.schemes"
            :key="sc.name"
            type="button"
            :class="{ active: i === activeScheme }"
            @click="activeScheme = i"
          >{{ sc.name }}</button>
        </div>
      </div>

      <div class="plan-result-heading">
        <div>
          <h3>冲稳保方案</h3>
          <p>按档位分组，组内按院校层次与把握程度排序。</p>
        </div>
        <span>{{ currentScheme?.items.length || 0 }} 条 · 跨年分析</span>
      </div>

      <section
        v-for="tier in tiers"
        :key="tier"
        class="plan-tier"
        :class="{ 'tier-reach': tier === '冲', 'tier-match': tier === '稳', 'tier-safer': tier === '保' }"
      >
        <div class="plan-tier-head">
          <div class="plan-tier-mark">{{ tier }}</div>
          <div>
            <h4>{{ tier }} · {{ tier === '冲' ? '冲刺' : tier === '稳' ? '稳妥' : '保底' }}</h4>
            <p>{{ tierSubtitles[tier] }}</p>
          </div>
          <strong>{{ groupedItems[tier].length }} 条</strong>
        </div>

        <div v-if="groupedItems[tier].length" class="plan-card-grid">
          <article v-for="item in groupedItems[tier]" :key="item.school + '-' + item.major + '-' + item.group_code" class="plan-school">
            <div class="plan-school-title">
              <strong>{{ item.school }}</strong>
              <span>{{ item.school_province }}{{ item.school_city ? ' · ' + item.school_city : '' }}</span>
            </div>
            <p v-if="item.major" class="plan-group">{{ item.major }} · {{ item.level }}</p>
            <p v-else class="plan-group">{{ item.latest_year }} 年专业组 {{ item.group_code }} · {{ item.level }}</p>
            <p class="plan-subject-note">选科要求：{{ item.subject_req }}</p>
            <dl>
              <div><dt>最新最低分</dt><dd>{{ item.latest_score ?? '未知' }}</dd></div>
              <div><dt>最新最低位次</dt><dd>{{ item.latest_rank.toLocaleString() }}</dd></div>
              <div><dt>位次比值</dt><dd>{{ item.latest_ratio.toFixed(3) }}</dd></div>
              <div><dt>历年把握</dt><dd>{{ item.hit_years }}/{{ item.history_count }} {{ confidenceLabel(item) }}</dd></div>
            </dl>
            <p v-if="item.history.length" class="plan-difference">
              历年：{{ item.history.map(h => `${h.year}年 ${h.rank.toLocaleString()}名`).join('，') }}
            </p>
            <small>招生计划与专业限制待核实。</small>
          </article>
        </div>
        <p v-if="!groupedItems[tier].length" class="plan-empty">
          当前条件下没有{{ tier }}档候选。可调整冲稳保数量、参考年数或核对分数与选科。
        </p>
      </section>

      <section v-if="currentScheme?.risk.issues.length" class="plan-basis">
        <div>
          <span class="plan-basis-label">风险审查</span>
          <h3>{{ currentScheme.risk.issues.length }} 项提示</h3>
        </div>
        <div>
          <p v-for="issue in currentScheme.risk.issues" :key="issue.type + issue.message">
            [{{ issue.severity }}] {{ issue.type }}：{{ issue.message }}
          </p>
        </div>
      </section>

      <details class="plan-method">
        <summary>查看分档规则与数据限制</summary>
        <p v-for="(rule, tier) in result.tier_rules" :key="tier">{{ tier }}：{{ rule }}</p>
        <p>{{ result.notice }}</p>
        <p>
          已跳过无位次、选科要求缺失、超出冲刺范围等记录；未展示不代表不能报考。
          当前未核验目标年度组内专业、招生人数、体检及专项资格。
        </p>
        <p>
          <strong>样本年数说明：</strong>除西藏外，<strong>30 个省级地区全部可用 5 年历史（2021–2025）</strong>。
          其中 2021–2023 年部分省份为老高考（文理分科），系统按 batch 前缀把理科映射为物理类、文科映射为历史类，
          选科要求以当年政策为准。
          西藏因 2027 年才首次新高考且不公布位次，暂不支持。
        </p>
      </details>
    </div>
  </section>
</template>

