<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import Data2Trial from './Data2Trial.vue'
import Data2ScoreRank from './Data2ScoreRank.vue'
import { fetchData, fetchDataOptions, fetchDataStatus, type DataKind, type DataOptions, type DataResult, type DataScope, type DataStatus } from '../api'

const props = defineProps<{ initialProvince?: string; initialInstitution?: string }>()
const kinds: { key: DataKind; title: string }[] = [
  { key: 'plans', title: '招生计划' }, { key: 'admissions', title: '专业录取' },
  { key: 'score-rank', title: '官方位次' }, { key: 'institutions', title: '本科院校' },
  { key: 'majors', title: '专业目录' }, { key: 'offerings', title: '专业与收费' }
]
const kind = ref<DataKind>('plans')
const trial = ref<'admissions' | 'score-rank' | null>(null)
const options = ref<DataOptions | null>(null)
const status = ref<DataStatus | null>(null)
const result = ref<DataResult | null>(null)
const error = ref('')
const loading = ref(false)
const initializing = ref(true)
const page = ref(0)
const caption = ref('')
const size = 25
const form = reactive({ province: props.initialProvince || '湖北', year: 2026, category: '', q: props.initialInstitution || '', score: 600, institution: '' })
let controller: AbortController | null = null
let sequence = 0
const scoped = computed(() => ['plans', 'admissions', 'score-rank'].includes(kind.value))
const scopeRows = computed<DataScope[]>(() => {
  if (!options.value) return []
  if (kind.value === 'plans') return options.value.scopes.plans
  if (kind.value === 'admissions') return options.value.scopes.admissions
  if (kind.value === 'score-rank') return options.value.scopes.score_rank
  return []
})
const years = computed(() => {
  const list = kind.value === 'offerings' ? options.value?.scopes.offerings.map(r => r.year) || [] : scopeRows.value.filter(r => r.province === form.province).map(r => r.year)
  return [...new Set(list)].sort((a, b) => b - a)
})
const categories = computed(() => [...new Set(scopeRows.value.filter(r => r.province === form.province && r.year === form.year).map(r => r.category))])
const total = computed(() => result.value?.total ?? result.value?.items.length ?? 0)
const columns = computed<[string, string][]>(() => {
  if (kind.value === 'institutions') return [['name', '院校'], ['ministry_code', '学校标识码'], ['province', '所在地'], ['supervising_body', '主管部门'], ['remarks', '备注']]
  if (kind.value === 'majors') return [['name', '专业'], ['major_code', '专业代码'], ['discipline_name', '门类'], ['class_name', '专业类'], ['degree_category', '学位门类'], ['duration', '学制']]
  if (kind.value === 'plans') return [['institution_name', '院校'], ['major_name', '专业 / 专业类'], ['category', '科类'], ['group_code', '专业组'], ['batch', '批次'], ['plan_type', '招生类型'], ['plan_count', '计划人数'], ['subject_requirements_raw', '选科原文'], ['tuition_raw', '学费'], ['duration_raw', '学制']]
  if (kind.value === 'admissions') return [['institution_name', '院校'], ['major_name', '专业 / 专业类'], ['category', '科类'], ['admission_type', '招生类型'], ['batch', '批次'], ['min_score', '最低分'], ['average_score', '平均分'], ['max_score', '最高分'], ['min_score_rank', '最低分位次']]
  if (kind.value === 'offerings') return [['institution_name', '院校'], ['major_name', '专业'], ['department_raw', '学院'], ['legacy_category_raw', '原科类'], ['university_total_plan', '全校计划'], ['tuition_raw', '学费'], ['duration_raw', '学制'], ['subject_requirements_raw', '选科原文']]
  return [['score_low', '分数下界'], ['score_high', '分数上界'], ['rank_low', '同分位次起点'], ['rank_high', '同分位次终点'], ['segment_count', '本档人数'], ['score_basis', '统计口径']]
})
function display(value: unknown) { return value === null || value === undefined || value === '' ? '未公开' : String(value) }
function source(row: Record<string, unknown>) {
  const value = String(row.source_page_url || row.source_url || '')
  return /^https?:\/\//i.test(value) ? value : ''
}
function align() {
  if (!years.value.includes(form.year)) form.year = years.value[0] || 2026
  if (!categories.value.includes(form.category)) form.category = kind.value === 'score-rank' ? categories.value[0] || '综合' : ''
}
async function search(reset = true) {
  if (!options.value) return
  if (reset) page.value = 0
  controller?.abort()
  controller = new AbortController()
  const id = ++sequence
  loading.value = true
  error.value = ''
  result.value = null
  const params: Record<string, string | number> = {}
  if (scoped.value) {
    params.province = form.province
    params.year = form.year
    if (form.category) params.category = form.category
  }
  if (kind.value === 'score-rank') params.score = form.score
  else if (kind.value === 'offerings') {
    params.institution = form.institution
    params.year = form.year
  } else {
    params.q = form.q.trim()
    params.limit = size
    params.offset = page.value * size
  }
  caption.value = scoped.value ? `${form.province} · ${form.year}年${form.category ? ' · ' + form.category : ''}` : kind.value === 'offerings' ? `${form.institution} · ${form.year}年` : '教育部本科目录'
  try {
    const data = await fetchData(kind.value, params, controller.signal)
    if (id === sequence) result.value = data
  } catch (e: unknown) {
    if (id === sequence && !(e instanceof DOMException && e.name === 'AbortError')) error.value = e instanceof Error ? e.message : '查询失败，请重试。'
  } finally {
    if (id === sequence) loading.value = false
  }
}
async function choose(next: DataKind) {
  trial.value = null
  kind.value = next
  form.q = ''
  align()
  await search()
}
async function scopeChanged() { align(); await search() }
async function nextPage(delta: number) { page.value += delta; await search(false) }
async function initialize() {
  initializing.value = true
  error.value = ''
  try {
    const [available, counts] = await Promise.all([fetchDataOptions(), fetchDataStatus()])
    options.value = available
    if (!available.provinces.includes(form.province)) form.province = '湖北'
    status.value = counts
    form.institution = available.scopes.offerings[0]?.institution_name || ''
    align()
    await search()
  } catch (e: unknown) { error.value = e instanceof Error ? e.message : '暂时无法读取数据，请重试。' }
  finally { initializing.value = false }
}
onMounted(initialize)
onBeforeUnmount(() => { sequence++; controller?.abort() })
</script>

<template>
  <section class="data-explorer" aria-label="院校与招生数据">
    <div class="section-head"><div><h2>院校与招生数据</h2><p class="cap">按生源省、年份与科类查询，保留原始来源和未公开字段。</p></div></div>
    <div v-if="status" class="data-counts">
      <div><span>本科院校</span><strong>{{ status.undergraduate_institutions.toLocaleString() }}<small>所</small></strong></div>
      <div><span>高校分省计划</span><strong>{{ status.official_plan_rows.toLocaleString() }}<small>条</small></strong></div>
      <div><span>专业录取</span><strong>{{ status.professional_admission_rows.toLocaleString() }}<small>条</small></strong></div>
      <div><span>官方分数段</span><strong>{{ status.official_segment_rows.toLocaleString() }}<small>行</small></strong></div>
    </div>
    <p class="notice">招生计划、专业录取和位次表为已接入的局部数据。缺失不代表没有招生；填报须核对考生所在省当年正式计划及招生章程。</p>
    <nav class="data-tabs" aria-label="数据类型"><button v-for="item in kinds" :key="item.key" :class="{ active: !trial && kind === item.key }" :aria-pressed="!trial && kind === item.key" :disabled="!options" @click="choose(item.key)">{{ item.title }}</button><button :class="{ active: trial === 'admissions' }" :aria-pressed="trial === 'admissions'" :disabled="!options" @click="trial = 'admissions'">新库专业录取（试用）</button><button :class="{ active: trial === 'score-rank' }" :aria-pressed="trial === 'score-rank'" :disabled="!options" @click="trial = 'score-rank'">一分一段表</button></nav>
    <Data2Trial v-if="trial === 'admissions' && options" :provinces="options.provinces" :initial-province="initialProvince" />
    <Data2ScoreRank v-else-if="trial === 'score-rank'" />
    <template v-else>
    <form v-if="options" class="data-filters" @submit.prevent="search()">
      <label v-if="scoped">生源省<select v-model="form.province" @change="scopeChanged"><option v-for="p in options.provinces" :key="p">{{ p }}</option></select></label>
      <label v-if="scoped || kind === 'offerings'">年份<select v-model.number="form.year" @change="scopeChanged"><option v-for="y in years.length ? years : [form.year]" :key="y" :value="y">{{ y }}</option></select></label>
      <label v-if="scoped">科类<select v-model="form.category" @change="search()"><option v-if="kind !== 'score-rank'" value="">全部科类</option><option v-for="c in categories" :key="c">{{ c }}</option><option v-if="kind === 'score-rank' && !categories.length" :value="form.category">{{ form.category }}（尚未接入）</option></select></label>
      <label v-if="kind === 'score-rank'">高考分数<input v-model.number="form.score" type="number" min="0" max="900" required /></label>
      <label v-else-if="kind === 'offerings'">院校<select v-model="form.institution" @change="search()"><option v-for="r in options.scopes.offerings" :key="r.institution_name" :value="r.institution_name">{{ r.institution_name }}</option></select></label>
      <label v-else class="data-keyword">{{ kind === 'majors' ? '专业名称或代码' : kind === 'institutions' ? '院校名称' : '院校或专业' }}<input v-model="form.q" type="search" :placeholder="kind === 'majors' ? '例如：计算机' : '输入关键词'" /></label>
      <button class="primary" :disabled="loading" type="submit">{{ loading ? '查询中…' : '查询' }}</button>
    </form>
    <div v-if="error" role="alert" class="error">{{ error }} <button v-if="!options" class="ghost" @click="initialize">重新加载</button></div>
    <p v-if="initializing && !options" role="status">正在读取可查询范围…</p>
    <template v-if="result">
      <p class="result-caption">{{ caption }} · 共 {{ total.toLocaleString() }} {{ kind === 'institutions' ? '所' : '条' }}<span v-if="kind !== 'score-rank' && kind !== 'offerings' && total">，显示 {{ page * size + 1 }}—{{ Math.min((page + 1) * size, total) }}</span></p>
      <p v-if="result.note" class="cap">{{ result.note }}</p>
      <p v-if="kind === 'offerings'" class="notice">这里的计划数为全校总额，不能作为某一个生源省的招生人数。</p>
      <div class="data-table-wrap"><table class="data-table"><thead><tr><th v-for="[key, title] in columns" :key="key" scope="col">{{ title }}</th><th v-if="scoped || kind === 'offerings'" scope="col">来源</th></tr></thead><tbody>
        <tr v-for="(row, index) in result.items" :key="index"><td v-for="[key] in columns" :key="key" :class="{ 'unknown-value': row[key] == null || row[key] === '来源未分科' }">{{ display(row[key]) }}</td><td v-if="scoped || kind === 'offerings'"><a v-if="source(row)" :href="source(row)" target="_blank" rel="noopener noreferrer">查看原文</a><span v-else>未公开</span></td></tr>
        <tr v-if="!result.items.length"><td :colspan="columns.length + 1" class="empty">该范围尚无已接入数据。可更换条件，或查阅省级考试院及院校官网。</td></tr>
      </tbody></table></div>
      <div v-if="total > size && kind !== 'score-rank' && kind !== 'offerings'" class="pagination"><button class="ghost" :disabled="loading || page === 0" @click="nextPage(-1)">上一页</button><span>第 {{ page + 1 }} / {{ Math.ceil(total / size) }} 页</span><button class="ghost" :disabled="loading || (page + 1) * size >= total" @click="nextPage(1)">下一页</button></div>
    </template>
    <p v-if="loading" role="status" class="cap">正在查询所选范围…</p>
    </template>
  </section>
</template>
