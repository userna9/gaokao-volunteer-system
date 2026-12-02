<script setup lang="ts">
import ResearchAction from './ui/ResearchAction.vue'
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import DataTable, { type DataTableColumn } from './DataTable.vue'
import FujianPlanMembers from './FujianPlanMembers.vue'

const props = defineProps<{ initialSchool?: string; initialProvince?: string }>()

interface Province {
  province_id: string
  province_name: string
}

const provinces = ref<Province[]>([])
const form = reactive({
  province: '',
  year: 2026,
  school: props.initialSchool || '',
  track: '',
})

const items = ref<Record<string, unknown>[]>([])
const total = ref(0)
const page = ref(0)
const error = ref('')
const loading = ref(false)
const searched = ref(false)
const caption = ref('')
const resultNote = ref('')
const officialPlan = ref(false)
const fujianPlanFilter = computed(() => String(form.province) === '35' && form.year === 2026)
const applied = ref<string[]>([])
const size = 25
let controller: AbortController | null = null
let sequence = 0

const baseColumns: DataTableColumn[] = [
  { key: 'school_name', label: '院校名称', minWidth: '160px', emphasis: true },
  { key: 'group_name', label: '专业组原文', minWidth: '130px', emphasis: true },
  { key: 'elective_info', label: '选科要求原文', minWidth: '160px' },
  { key: 'dictionary_batch', label: '批次参考', minWidth: '120px' },
]
const columns = computed<DataTableColumn[]>(() => officialPlan.value
  ? [...baseColumns, { key: 'track', label: '首选科目' }, { key: 'plan_count', label: '组内计划', numeric: true }]
  : baseColumns)

const totalPages = computed(() => Math.min(Math.max(1, Math.ceil(total.value / size)), Math.ceil(100000 / size)))

async function search(reset = true) {
  if (reset) page.value = 0
  controller?.abort()
  controller = new AbortController()
  const id = ++sequence
  error.value = ''
  loading.value = true
  const params = new URLSearchParams({
    province_id: form.province,
    year: String(form.year),
    school: form.school.trim(),
    limit: String(size),
    offset: String(page.value * size),
    track: fujianPlanFilter.value ? form.track : '',
  })
  try {
    const response = await fetch('/api/data2/groups?' + params, { signal: controller.signal })
    const data = await response.json()
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '查询条件有误。')
    if (id === sequence) {
      items.value = data.items
      total.value = data.total
      officialPlan.value = Boolean(data.official_plan)
      resultNote.value = data.note || ''
      const provinceName = provinces.value.find(p => p.province_id === params.get('province_id'))?.province_name || ''
      caption.value = `${provinceName} · ${params.get('year')} 年专业组目录`
      applied.value = [provinceName, `${params.get('year')} 年`, params.get('track') || '', params.get('school') || ''].filter(Boolean)
      searched.value = true
    }
  } catch (e: unknown) {
    if (id === sequence && !(e instanceof DOMException && e.name === 'AbortError')) {
      error.value = e instanceof Error ? e.message : '查询失败。'
    }
  } finally {
    if (id === sequence) loading.value = false
  }
}

function resetSchool() {
  form.school = ''
  void search(true)
}

function submitFilters(event: Event) {
  const formElement = event.currentTarget as HTMLFormElement
  formElement.querySelectorAll('details').forEach(item => { item.open = false })
  void search(true)
}

function goToPage(p1Based: number) {
  page.value = Math.max(0, p1Based - 1)
  void search(false)
}

onMounted(async () => {
  loading.value = true
  try {
    const response = await fetch('/api/data2/dictionaries')
    const data = await response.json()
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '无法读取省份字典。')
    provinces.value = data.provinces
    form.province = provinces.value.find(p => p.province_name === (props.initialProvince || '湖南'))?.province_id || provinces.value[0]?.province_id || ''
    if (form.province) await search(true)
  } catch (e: unknown) {
    error.value = e instanceof Error ? e.message : '读取失败。'
  } finally {
    loading.value = false
  }
})

onBeforeUnmount(() => {
  sequence++
  controller?.abort()
})
</script>

<template>
  <section class="groups-workspace" aria-label="专业组与选科">
    <div class="workspace-intro">
      <div><h2>筛选专业组</h2><p>按省份、年份和院校查阅原始选科要求</p></div>
    </div>
    <form v-if="provinces.length" class="group-filter-bar" @submit.prevent="submitFilters">
      <div class="filter-bar-label"><span class="filter-icon" aria-hidden="true">≡</span><span>筛选条件</span></div>
      <div class="filter-token-list">
        <details class="filter-token"><summary>生源省 <strong>{{ provinces.find(p => p.province_id === form.province)?.province_name || '选择省份' }}</strong></summary><div class="token-popover"><label>生源省份<select v-model="form.province" class="ds-select"><option v-for="p in provinces" :key="p.province_id" :value="p.province_id">{{ p.province_name }}</option></select></label></div></details>
        <details class="filter-token"><summary>年份 <strong>{{ form.year }}</strong></summary><div class="token-popover"><label>招生年份<input v-model.number="form.year" class="ds-input" type="number" min="2000" :max="new Date().getFullYear()" required /></label></div></details>
        <details v-if="fujianPlanFilter" class="filter-token"><summary>首选科目 <strong>{{ form.track || '不限' }}</strong></summary><div class="token-popover"><label>首选科目<select v-model="form.track" class="ds-select"><option value="">不限</option><option>物理</option><option>历史</option></select></label></div></details>
        <details class="filter-token"><summary>院校 <strong>{{ form.school || '不限' }}</strong></summary><div class="token-popover"><label>院校名称<input v-model="form.school" class="ds-input" type="search" maxlength="100" placeholder="例如：武汉大学" /></label><button v-if="form.school" type="button" class="token-clear" @click="form.school = ''">清除院校</button></div></details>
      </div>
      <ResearchAction variant="query" icon="filter" small type="submit" :busy="loading">{{ loading ? '查询中…' : '查询专业组' }}</ResearchAction>
      <button v-if="form.school" type="button" class="token-reset" @click="resetSchool">重置院校</button>
    </form>

    <div v-if="error" role="alert" class="ds-notice ds-notice-error">{{ error }}</div>

    <DataTable
      v-if="searched || loading"
      :columns="columns"
      :rows="items"
      row-detail-label="专业组详情"
      :loading="loading"
      :caption="caption || '专业组与选科要求'"
      :total="total"
      :page="page + 1"
      :total-pages="totalPages"
      empty-title="当前条件下未找到专业组记录"
      empty-description="数据缺失不代表该年度无招生，请尝试切换年份或调整院校关键词。"
      @change-page="goToPage"
    >
      <template v-if="searched && !error" #toolbar>
        <div class="applied-filters" aria-label="本次查询条件">
          <span v-for="item in applied" :key="item">{{ item }}</span>
        </div>
      </template>
      <template #row-detail="{ row }">
        <FujianPlanMembers v-if="officialPlan" :track="String(row.track)" :school-code="String(row.school_code)" :group-code="String(row.group_id)" />
        <dl v-else class="group-original-fields"><div v-for="[key,label] in [['province_name','生源省'],['year','招生年份'],['group_id','上游组标识'],['batch','批次原码'],['first_subject','首选科目编码'],['second_subject','再选科目编码']]" :key="key"><dt>{{ label }}</dt><dd>{{ row[key!] ?? '未提供' }}</dd></div></dl>
      </template>
      <template #cell-elective_info="{ value }">
        <span v-if="value" class="ds-badge ds-badge-brand">{{ value }}</span>
        <span v-else class="is-muted">—</span>
      </template>

      <template #cell-dictionary_batch="{ value }">
        <span v-if="value" class="ds-badge">{{ value }}</span>
        <span v-else class="is-muted">—</span>
      </template>
    </DataTable>

    <p v-if="resultNote" class="ds-notice ds-notice-info">{{ resultNote }}</p>
  </section>
</template>

<style scoped>
.group-original-fields { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:18px; margin:0; }
.group-original-fields dt { font-size:11px; color:var(--ds-ink-3); margin-bottom:6px; }.group-original-fields dd { margin:0; font-size:13px; color:var(--ds-ink); overflow-wrap:anywhere; }
@media(max-width:650px) { .group-original-fields { grid-template-columns:repeat(2,minmax(0,1fr)); } }
.group-filter-bar { display:flex; align-items:center; gap:12px; flex-wrap:wrap; padding:18px 20px; background:var(--ds-surface); border:1px solid var(--ds-border); border-radius:18px; box-shadow:var(--ds-shadow-sm); }
.filter-bar-label { display:flex; gap:8px; align-items:center; color:var(--ds-ink-3); font-size:12px; font-weight:600; white-space:nowrap; }
.filter-icon { color:var(--ds-brand); font-size:19px; }
.filter-token-list { flex:1; display:flex; flex-wrap:wrap; align-items:center; gap:8px; min-width:0; }
.filter-token { position:relative; }
.filter-token summary { display:flex; align-items:center; gap:8px; max-width:250px; padding:9px 12px; border:1px solid var(--ds-border); border-radius:10px; background:var(--ds-surface-subtle); color:var(--ds-ink-3); font-size:12px; list-style:none; cursor:pointer; }
.filter-token summary::-webkit-details-marker { display:none; }
.filter-token summary strong { overflow:hidden; white-space:nowrap; text-overflow:ellipsis; color:var(--ds-ink); font-weight:600; }
.filter-token[open] summary { border-color:var(--ds-brand-border); background:var(--ds-brand-soft); }
.filter-token summary:focus-visible { outline:2px solid var(--ds-brand); outline-offset:2px; }
.token-popover { position:absolute; z-index:20; left:0; top:calc(100% + 7px); width:min(260px, 75vw); padding:14px; border:1px solid var(--ds-border); border-radius:14px; background:var(--ds-surface); box-shadow:var(--ds-shadow-md); }
.token-popover label { display:grid; gap:8px; color:var(--ds-ink-3); font-size:12px; }
.token-clear, .token-reset { border:0; background:transparent; color:var(--ds-brand); padding:8px 2px 0; font-size:12px; cursor:pointer; }
.token-reset { padding:6px; }
@media(max-width:640px) { .group-filter-bar { align-items:flex-start; } .filter-token-list { flex:1 1 100%; } .filter-token summary { max-width:200px; } }

.groups-workspace {
  display: flex;
  flex-direction: column;
  gap: 20px;
}
.workspace-intro h2 { margin:0; color:var(--ds-ink); font-size:20px; }
.workspace-intro p { margin:7px 0 0; color:var(--ds-ink-3); font-size:13px; }
.groups-workspace :deep(.ds-filter-toolbar) { padding:24px; border-radius:18px; }


.is-muted {
  color: var(--ds-ink-muted);
}

.applied-filters { display:flex; align-items:center; gap:6px; flex-wrap:wrap; color:var(--ds-ink-3); font-size:11px; }
.applied-filters span { padding:4px 9px; border-radius:6px; background:var(--ds-surface-muted); color:var(--ds-ink-2); }

.groups-workspace .group-filter-bar { padding:13px 16px; box-shadow:none; }
</style>
