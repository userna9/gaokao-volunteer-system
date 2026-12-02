<script setup lang="ts">
import ResearchAction from './ui/ResearchAction.vue'
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import FilterPanel from './FilterPanel.vue'
import DataTable, { type DataTableColumn } from './DataTable.vue'

const props = defineProps<{
  provinces: string[]
  initialProvince?: string
  initialInstitution?: string
}>()

const form = reactive({
  province: props.initialProvince && props.provinces.includes(props.initialProvince) ? props.initialProvince : '湖南',
  year: 2025,
  school: props.initialInstitution || '',
  major: '',
  legacy: false,
})

const items = ref<Record<string, unknown>[]>([])
const total = ref(0)
const page = ref(0)
const loading = ref(false)
const searched = ref(false)
const error = ref('')
const caption = ref('')
const resultNote = ref('')
const applied = ref<string[]>([])
const size = 25
let controller: AbortController | null = null
let sequence = 0

const columns: DataTableColumn[] = [
  { key: 'school_name', label: '院校名称', minWidth: '150px', emphasis: true },
  { key: 'special_name', label: '专业名称', minWidth: '170px', emphasis: true },
  { key: 'min_score', label: '最低分', width: '96px', align: 'right', numeric: true, emphasis: true },
  { key: 'min_rank', label: '最低位次', width: '116px', align: 'right', numeric: true, emphasis: true },
  { key: 'dictionary_category', label: '科类参考', width: '104px' },
  { key: 'dictionary_batch', label: '批次参考', minWidth: '120px' },
]

const totalPages = computed(() => Math.min(Math.max(1, Math.ceil(total.value / size)), Math.ceil(100000 / size)))
const hasOfficialScope = computed(() => form.province === '福建' && form.year >= 2024 && form.year <= 2026)

function formatNum(val: unknown): string {
  if (val === null || val === undefined || val === '') return '—'
  const num = Number(val)
  return Number.isFinite(num) ? num.toLocaleString() : String(val)
}

async function search(reset = true) {
  if (reset) page.value = 0
  controller?.abort()
  controller = new AbortController()
  const id = ++sequence
  loading.value = true
  error.value = ''
  const params = new URLSearchParams({
    province: form.province,
    year: String(form.year),
    school: form.school.trim(),
    major: form.major.trim(),
    limit: String(size),
    offset: String(page.value * size),
  })
  try {
    const official = hasOfficialScope.value && !form.legacy
    const endpoint = official ? '/api/data2/fujian/professional-admissions' : '/api/data2/admissions'
    const response = await fetch(endpoint + '?' + params, { signal: controller.signal })
    const data = await response.json()
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '查询条件有误，请检查后重试。')
    if (id === sequence) {
      items.value = data.items
      total.value = data.total
      resultNote.value = data.note || ''
      caption.value = `${params.get('province')} · ${params.get('year')} 年录取明细`
      applied.value = [params.get('province') || '', `${params.get('year')} 年`, official ? '高校官网' : '历史导入记录', params.get('school') || '', params.get('major') || ''].filter(Boolean)
      searched.value = true
    }
  } catch (e: unknown) {
    if (id === sequence && !(e instanceof DOMException && e.name === 'AbortError')) {
      error.value = e instanceof Error ? e.message : '查询失败，请重试。'
      searched.value = false
    }
  } finally {
    if (id === sequence) loading.value = false
  }
}

function resetForm() {
  form.school = ''
  form.major = ''
  form.year = 2025
  void search(true)
}

function goToPage(p1Based: number) {
  page.value = Math.max(0, p1Based - 1)
  void search(false)
}

onMounted(() => {
  void search(true)
})

onBeforeUnmount(() => {
  sequence++
  controller?.abort()
})
</script>

<template>
  <section class="admissions-workspace" aria-label="专业录取查询">
    <div class="workspace-intro">
      <div><h2>查找历年录取记录</h2><p>选择生源省份与年份，再按院校或专业缩小范围</p></div>
    </div>
    <form @submit.prevent="search(true)">
      <FilterPanel
        mode="toolbar"
        :show-reset="Boolean(form.school || form.major)"
        @reset="resetForm"
      >
        <label class="ds-field">
          <span>生源省份</span>
          <select v-model="form.province" class="ds-select">
            <option v-for="p in provinces" :key="p" :value="p">{{ p }}</option>
          </select>
        </label>

        <label class="ds-field">
          <span>录取年份</span>
          <input v-model.number="form.year" class="ds-input" type="number" min="2000" max="2100" required />
        </label>

        <label class="ds-field">
          <span>院校名称</span>
          <input v-model="form.school" class="ds-input" type="search" maxlength="100" placeholder="例如：武汉大学" />
        </label>

        <label class="ds-field">
          <span>专业名称</span>
          <input v-model="form.major" class="ds-input" type="search" maxlength="100" placeholder="例如：法学、计算机" />
        </label>

        <label v-if="hasOfficialScope" class="ds-field">
          <span>录取数据来源</span>
          <select v-model="form.legacy" class="ds-select">
            <option :value="false">高校官网已收录</option>
            <option :value="true">历史导入记录（待核验）</option>
          </select>
        </label>

        <template #actions>
          <ResearchAction variant="query" :busy="loading" type="submit">
            {{ loading ? '查询中…' : '查询录取数据' }}
          </ResearchAction>
        </template>
      </FilterPanel>
    </form>

    <div v-if="error" class="ds-notice ds-notice-error" role="alert">{{ error }}</div>

    <DataTable
      v-if="searched || loading"
      :columns="columns"
      :rows="items"
      :loading="loading"
      :caption="caption || '历年专业录取记录'"
      :total="total"
      :page="page + 1"
      :total-pages="totalPages"
      empty-title="未找到匹配的录取记录"
      empty-description="数据缺失不代表该年度无招生计划，可尝试切换年份或放宽院校/专业关键词。"
      @change-page="goToPage"
    >
      <template v-if="searched && !error" #toolbar>
        <div class="applied-filters" aria-label="本次查询条件">
          <span v-for="item in applied" :key="item">{{ item }}</span>
        </div>
      </template>
      <template #row-detail="{ row }">
        <dl v-if="row.url" class="admission-detail">
          <div><dt>录取人数</dt><dd>{{ row.admitted ?? '原表未列' }}</dd></div>
          <div><dt>最高分</dt><dd>{{ row.max_score ?? '原表未列' }}</dd></div>
          <div><dt>选科或组别</dt><dd>{{ row.subject_req || '原表未列' }}</dd></div>
          <div><dt>发布来源</dt><dd><a :href="String(row.url)" target="_blank" rel="noopener noreferrer">查看高校原表</a></dd></div>
        </dl>
        <dl v-else class="admission-detail">
          <div><dt>批次原码</dt><dd>{{ row.batch || '未提供' }}</dd></div>
          <div><dt>选科要求原文</dt><dd>{{ row.subject_req || '未提供' }}</dd></div>
          <div><dt>备注原文</dt><dd>{{ row.remark || '未提供' }}</dd></div>
        </dl>
      </template>
      <template #cell-min_score="{ value }">
        <span :class="value != null && value !== '' ? 'score-highlight' : 'is-muted'">
          {{ formatNum(value) }}
        </span>
      </template>

      <template #cell-min_rank="{ value }">
        <span :class="value != null && value !== '' ? 'rank-highlight' : 'is-muted'">
          {{ formatNum(value) }}
        </span>
      </template>

      <template #cell-dictionary_category="{ value }">
        <span v-if="value" class="ds-badge">{{ value }}</span>
        <span v-else class="is-muted">—</span>
      </template>
    </DataTable>

    <p v-if="resultNote" class="ds-notice ds-notice-info">{{ resultNote }}</p>
  </section>
</template>

<style scoped>
.admission-detail { display: grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap: 16px; margin: 0; }
.admission-detail dt { color: var(--ds-ink-3); font-size: 12px; margin-bottom: 6px; }
.admission-detail dd { margin: 0; color: var(--ds-ink); line-height: 1.6; overflow-wrap: anywhere; }
@media (max-width: 650px) { .admission-detail { grid-template-columns: 1fr; } }

.admissions-workspace {
  display: flex;
  flex-direction: column;
  gap: 20px;
}
.workspace-intro h2 { margin:0; color:var(--ds-ink); font-size:20px; }
.workspace-intro p { margin:7px 0 0; color:var(--ds-ink-3); font-size:13px; }
.admissions-workspace :deep(.ds-filter-toolbar) { padding:24px; border-radius:18px; }


.score-highlight {
  color: var(--ds-brand);
  font-weight: 700;
}

.rank-highlight {
  color: var(--ds-ink);
  font-weight: 700;
}

.is-muted {
  color: var(--ds-ink-muted);
  font-weight: 400;
}

.applied-filters { display:flex; align-items:center; gap:6px; flex-wrap:wrap; color:var(--ds-ink-3); font-size:11px; }
.applied-filters span { padding:4px 9px; border-radius:6px; background:var(--ds-surface-muted); color:var(--ds-ink-2); }

.admissions-workspace :deep(.ds-filter-toolbar) { padding:14px 16px; box-shadow:none; }
</style>
