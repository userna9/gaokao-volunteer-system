<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { authReady, authRequest, currentUser } from '../auth'
import FilterPanel from './FilterPanel.vue'
import UniversityCard from './UniversityCard.vue'
import MajorCover from './MajorCover.vue'
import DataTable, { type DataTableColumn } from './DataTable.vue'

const props = defineProps<{
  kind: 'schools' | 'specials'
  provinces: string[]
  initialSchool?: string
  initialQuery?: string
  initialProvince?: string
  initialCity?: string
}>()

const emit = defineEmits<{
  (e: 'view-school', name: string, destination: 'specials' | 'admissions' | 'groups'): void
  (e: 'school-detail', id: number): void
  (e: 'sync-query', value: string): void
  (e: 'volunteer-sign-in'): void
  (e: 'volunteer-plans'): void
}>()

const form = reactive({
  q: props.initialQuery || '',
  school: props.initialSchool || '',
  province: props.initialProvince || '',
  city: props.initialCity || '',
  only985: false,
  only211: false,
  undergraduateOnly: true,
})

const specialViewMode = ref<'cards' | 'table'>('cards')
const items = ref<Record<string, unknown>[]>([])
const total = ref(0)
const page = ref(0)
const loading = ref(false)
const searched = ref(false)
const error = ref('')
const size = 25
const planIds = ref(new Set<number>())
const planPending = reactive(new Set<number>())
const planFeedback = reactive(new Map<number, { text: string; error: boolean }>())
let controller: AbortController | null = null
let sequence = 0

watch(() => currentUser.value?.id, async (user, _, onCleanup) => {
  if (props.kind !== 'schools') return
  planIds.value = new Set()
  planPending.clear()
  planFeedback.clear()
  if (!user) return
  const request = new AbortController()
  onCleanup(() => request.abort())
  try {
    const result: { school_ids: number[] } = await authRequest('volunteer-plans/schools', 'GET', undefined, false, request.signal)
    if (!request.signal.aborted) planIds.value = new Set([...planIds.value, ...result.school_ids])
  } catch {
    // Adding is idempotent even when membership is temporarily unavailable.
  }
}, { immediate: true })

async function toggleVolunteer(id: number) {
  if (!authReady.value || planPending.has(id)) return
  const owner = currentUser.value?.id
  if (!owner) return emit('volunteer-sign-in')
  if (planIds.value.has(id)) return emit('volunteer-plans')
  planPending.add(id)
  planFeedback.delete(id)
  try {
    const result: { name: string; added: boolean } = await authRequest('volunteer-plans/schools/' + id, 'POST', {}, true)
    if (currentUser.value?.id !== owner) return
    planIds.value.add(id)
    planFeedback.set(id, { text: (result.added ? '已加入「' : '已在「') + result.name + '」', error: false })
  } catch (e) {
    if (currentUser.value?.id === owner) planFeedback.set(id, { text: (e as Error).message, error: true })
  } finally {
    if (currentUser.value?.id === owner) planPending.delete(id)
  }
}

const hotProvinces = ['北京', '上海', '江苏', '浙江', '广东', '湖北', '湖南', '四川', '陕西']
const hotMajors = ['计算机', '人工智能', '电子信息', '临床医学', '法学', '电气工程', '金融学', '软件工程']

const specialColumns: DataTableColumn[] = [
  { key: 'school_name', label: '开设院校', minWidth: '150px', emphasis: true },
  { key: 'name', label: '专业名称', minWidth: '160px', emphasis: true },
  { key: 'group_name', label: '专业类', minWidth: '120px' },
  { key: 'type_name', label: '办学层次', width: '96px' },
  { key: 'duration', label: '学制', width: '84px', align: 'center' },
  { key: 'nation_feature', label: '国家特色', width: '96px', align: 'center' },
  { key: 'nation_first', label: '国家一流', width: '96px', align: 'center' },
  { key: 'xueke_score', label: '学科评估', width: '96px', align: 'right', numeric: true },
  { key: 'ruanke_level', label: '软科等级', width: '96px', align: 'right', numeric: true },
  { key: 'actions', label: '关联查询', width: '104px', align: 'right' },
]

const activeFilterCount = computed(() => {
  let count = 0
  if (form.q.trim()) count++
  if (props.kind === 'schools') {
    if (form.province) count++
    if (form.city.trim()) count++
    if (form.only985) count++
    if (form.only211) count++
    if (!form.undergraduateOnly) count++
  } else if (form.school.trim()) {
    count++
  }
  return count
})

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / size)))

function display(value: unknown) {
  if (value === null || value === undefined || value === '') return '—'
  return String(value)
}

function resetFilters() {
  form.q = ''
  form.school = ''
  form.province = ''
  form.city = ''
  form.only985 = false
  form.only211 = false
  form.undergraduateOnly = true
  emit('sync-query', '')
  void search(true)
}

function applyQuickMajor(term: string) {
  form.q = form.q === term ? '' : term
  emit('sync-query', form.q)
  void search(true)
}

function applyQuickProvince(prov: string) {
  form.province = form.province === prov ? '' : prov
  void search(true)
}

async function search(reset = true) {
  if (reset) page.value = 0
  emit('sync-query', form.q.trim())
  controller?.abort()
  controller = new AbortController()
  const id = ++sequence
  loading.value = true
  error.value = ''
  const q = new URLSearchParams({
    q: form.q.trim(),
    limit: String(size),
    offset: String(page.value * size),
  })
  if (props.kind === 'schools') {
    q.set('province', form.province)
    q.set('city', form.city.trim())
    q.set('only_985', String(form.only985))
    q.set('only_211', String(form.only211))
    q.set('undergraduate_only', String(form.undergraduateOnly))
  } else {
    q.set('school', form.school.trim())
  }
  try {
    const response = await fetch(`/api/data2/${props.kind}?${q}`, { signal: controller.signal })
    const data = await response.json()
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '查询失败，请检查条件。')
    if (id === sequence) {
      items.value = data.items
      total.value = data.total
      searched.value = true
    }
  } catch (e: unknown) {
    if (id === sequence && !(e instanceof DOMException && e.name === 'AbortError')) {
      error.value = e instanceof Error ? e.message : '查询失败，请重试。'
    }
  } finally {
    if (id === sequence) loading.value = false
  }
}

function goToPage(targetPage1Based: number) {
  page.value = Math.max(0, targetPage1Based - 1)
  void search(false)
  window.scrollTo({ top: 240, behavior: 'smooth' })
}

onMounted(() => search())
onBeforeUnmount(() => {
  sequence++
  controller?.abort()
})
</script>

<template>
  <section class="catalog-workbench" :class="`catalog-${kind}`" :aria-label="kind === 'schools' ? '院校查询工作台' : '专业查询工作台'">
    <!-- 左侧常驻筛选器（移动端自动折叠为抽屉） -->
    <FilterPanel
      mode="sidebar"
      :title="kind === 'schools' ? '院校筛选' : '专业筛选'"
      :active-count="activeFilterCount"
      :show-reset="activeFilterCount > 0"
      @reset="resetFilters"
    >
      <form class="sidebar-form" @submit.prevent="search(true)">
        <label class="ds-field">
          <span>{{ kind === 'schools' ? '院校名称 / 关键词' : '专业名称 / 关键词' }}</span>
          <input
            v-model="form.q"
            class="ds-input"
            type="search"
            maxlength="100"
            :placeholder="kind === 'schools' ? '例如：武汉大学' : '例如：计算机'"
          />
        </label>

        <template v-if="kind === 'schools'">
          <div class="ds-field">
            <span>所在地区</span>
            <select v-model="form.province" class="ds-select" @change="search(true)">
              <option value="">全部省份 / 直辖市</option>
              <option v-for="p in provinces" :key="p" :value="p">{{ p }}</option>
            </select>
            <div class="quick-pills" aria-label="热门省份快捷选择">
              <button
                v-for="prov in hotProvinces"
                :key="prov"
                type="button"
                class="pill-chip"
                :class="{ active: form.province === prov }"
                @click="applyQuickProvince(prov)"
              >{{ prov }}</button>
            </div>
          </div>

          <label class="ds-field">
            <span>所在城市</span>
            <input
              v-model="form.city"
              class="ds-input"
              type="search"
              maxlength="30"
              placeholder="例如：南京、成都"
            />
          </label>

          <div class="ds-field">
            <span>办学层次与重点建设</span>
            <div class="check-list">
              <label class="check-item">
                <input v-model="form.undergraduateOnly" type="checkbox" @change="search(true)" />
                <span>仅看本科院校</span>
              </label>
              <label class="check-item">
                <input v-model="form.only985" type="checkbox" @change="search(true)" />
                <span>985 工程高校</span>
              </label>
              <label class="check-item">
                <input v-model="form.only211" type="checkbox" @change="search(true)" />
                <span>211 工程高校</span>
              </label>
            </div>
          </div>
        </template>

        <template v-else>
          <div class="ds-field">
            <span>热门专业方向</span>
            <div class="quick-pills">
              <button
                v-for="m in hotMajors"
                :key="m"
                type="button"
                class="pill-chip"
                :class="{ active: form.q === m }"
                @click="applyQuickMajor(m)"
              >{{ m }}</button>
            </div>
          </div>

          <label class="ds-field">
            <span>限定开设院校</span>
            <input
              v-model="form.school"
              class="ds-input"
              type="search"
              maxlength="100"
              placeholder="例如：浙江大学"
            />
          </label>
        </template>

        <button class="ds-btn ds-btn-primary button-press" type="submit" :disabled="loading">
          {{ loading ? '正在检索…' : '应用筛选' }}
        </button>
      </form>
    </FilterPanel>

    <!-- 右侧结果区 -->
    <div class="catalog-results">
      <div class="catalog-topbar">
        <div class="result-summary">
          <strong v-if="searched">
            共找到 <span class="ds-tabular">{{ total.toLocaleString() }}</span>
            {{ kind === 'schools' ? '所院校' : '条开设专业记录' }}
          </strong>
          <strong v-else>正在检索目录…</strong>
          <small v-if="searched && total > 0" class="ds-tabular">
            显示第 {{ page * size + 1 }}—{{ Math.min((page + 1) * size, total) }} 条
          </small>
        </div>

        <div v-if="kind === 'specials'" class="ds-segmented button-underline-group" role="group" aria-label="视图切换">
          <button type="button" :aria-pressed="specialViewMode === 'cards'" :class="{ active: specialViewMode === 'cards' }" @click="specialViewMode = 'cards'">卡片视图</button>
          <button type="button" :aria-pressed="specialViewMode === 'table'" :class="{ active: specialViewMode === 'table' }" @click="specialViewMode = 'table'">表格视图</button>
        </div>
      </div>

      <!-- 激活筛选标签条 -->
      <div v-if="activeFilterCount > 0" class="active-chips">
        <span v-if="form.q" class="active-chip">
          关键词：{{ form.q }}
          <button type="button" aria-label="移除关键词" @click="form.q = ''; search(true)">×</button>
        </span>
        <span v-if="kind === 'schools' && form.province" class="active-chip">
          省份：{{ form.province }}
          <button type="button" aria-label="移除省份" @click="form.province = ''; search(true)">×</button>
        </span>
        <span v-if="kind === 'schools' && form.city" class="active-chip">
          城市：{{ form.city }}
          <button type="button" aria-label="移除城市" @click="form.city = ''; search(true)">×</button>
        </span>
        <span v-if="kind === 'schools' && form.only985" class="active-chip">
          985 工程
          <button type="button" aria-label="移除985筛选" @click="form.only985 = false; search(true)">×</button>
        </span>
        <span v-if="kind === 'schools' && form.only211" class="active-chip">
          211 工程
          <button type="button" aria-label="移除211筛选" @click="form.only211 = false; search(true)">×</button>
        </span>
        <span v-if="kind === 'specials' && form.school" class="active-chip">
          院校：{{ form.school }}
          <button type="button" aria-label="移除院校限定" @click="form.school = ''; search(true)">×</button>
        </span>
      </div>

      <div v-if="error" role="alert" class="ds-notice ds-notice-error">{{ error }}</div>

      <!-- 院校库：SaaS 院校卡片列表 -->
      <template v-if="kind === 'schools'">
        <div v-if="loading && !items.length" class="loading-box" role="status">
          <span class="spinner" aria-hidden="true"></span>
          <p>正在加载院校数据…</p>
        </div>
        <div v-else-if="items.length" class="uni-list" :class="{ 'is-updating': loading }" aria-label="院校查询结果">
          <UniversityCard
            v-for="(row, index) in items"
            :priority="index < 3"
            :key="String(row.id)"
            :row="row"
            :plan-saved="planIds.has(Number(row.id))"
            :plan-busy="planPending.has(Number(row.id))"
            :plan-feedback="planFeedback.get(Number(row.id))"
            @detail="id => emit('school-detail', id)"
            @action="(name, dest) => emit('view-school', name, dest)"
            @volunteer="toggleVolunteer"
          />
        </div>
        <div v-else-if="searched" class="empty-box">
          <strong>未找到符合筛选条件的院校</strong>
          <p>建议放宽省份、城市或 985 / 211 标签限制后重新查询。</p>
          <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" @click="resetFilters">清空全部筛选</button>
        </div>

        <div v-if="total > size" class="catalog-pagination">
          <span class="ds-tabular">第 <b>{{ page + 1 }}</b> / {{ totalPages }} 页</span>
          <div class="page-btns">
            <button
              type="button"
              class="ds-btn ds-btn-secondary ds-btn-sm"
              :disabled="loading || page === 0"
              @click="goToPage(page)"
            >上一页</button>
            <button
              type="button"
              class="ds-btn ds-btn-secondary ds-btn-sm"
              :disabled="loading || (page + 1) * size >= total || (page + 1) * size > 100000"
              @click="goToPage(page + 2)"
            >下一页</button>
          </div>
        </div>
      </template>

      <!-- 专业库：双模式（精致专业卡片 / 高密度表格） -->
      <template v-else>
        <template v-if="specialViewMode === 'cards'">
          <div v-if="loading && !items.length" class="loading-box" role="status">
            <span class="spinner" aria-hidden="true"></span>
            <p>正在检索开设专业…</p>
          </div>
          <div v-else-if="items.length" class="special-grid" :class="{ 'is-updating': loading }">
            <article v-for="(row, index) in items" :key="String(row.id)" class="special-card">
              <MajorCover :name="row.name" :group="row.group_name" :priority="index < 2" />
              <div class="special-card-top">
                <div>
                  <h3>{{ display(row.name) }}</h3>
                  <p class="special-school">{{ display(row.school_name) }}<span v-if="row.duration"> · 学制 {{ row.duration }}</span></p>
                </div>
                <span v-if="row.type_name" class="ds-badge">{{ row.type_name }}</span>
              </div>

              <div class="special-tags">
                <span v-if="row.group_name" class="ds-badge ds-badge-navy">{{ row.group_name }}</span>
                <span v-if="row.nation_first && row.nation_first !== '否'" class="ds-badge ds-badge-brand">国家一流：{{ row.nation_first }}</span>
                <span v-if="row.nation_feature && row.nation_feature !== '否'" class="ds-badge ds-badge-safe">国家特色：{{ row.nation_feature }}</span>
              </div>

              <div class="special-bottom">
                <dl class="special-metrics">
                  <div>
                    <dt>学科评估</dt>
                    <dd class="ds-tabular">{{ display(row.xueke_score) }}</dd>
                  </div>
                  <div>
                    <dt>软科等级</dt>
                    <dd class="ds-tabular">{{ display(row.ruanke_level) }}</dd>
                  </div>
                </dl>
                <div v-if="row.school_name" class="special-actions">
                  <button
                    type="button"
                    class="ds-btn ds-btn-secondary ds-btn-sm button-arrow"
                    @click="emit('view-school', String(row.school_name), 'admissions')"
                  >查历年录取 <span class="button-glyph" aria-hidden="true">↗</span></button>
                </div>
              </div>
            </article>
          </div>
          <div v-else-if="searched" class="empty-box">
            <strong>没有找到匹配的专业记录</strong>
            <p>请更换专业关键词或取消限定院校后再试。</p>
            <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" @click="resetFilters">重置条件</button>
          </div>

          <div v-if="total > size" class="catalog-pagination">
            <span class="ds-tabular">第 <b>{{ page + 1 }}</b> / {{ totalPages }} 页</span>
            <div class="page-btns">
              <button
                type="button"
                class="ds-btn ds-btn-secondary ds-btn-sm"
                :disabled="loading || page === 0"
                @click="goToPage(page)"
              >上一页</button>
              <button
                type="button"
                class="ds-btn ds-btn-secondary ds-btn-sm"
                :disabled="loading || (page + 1) * size >= total || (page + 1) * size > 100000"
                @click="goToPage(page + 2)"
              >下一页</button>
            </div>
          </div>
        </template>

        <DataTable
          v-else
          :columns="specialColumns"
          :rows="items"
          :loading="loading"
          :page="page + 1"
          :total-pages="Math.min(totalPages, Math.ceil(100000 / size))"
          :total="total"
          caption="开设专业明细"
          @change-page="goToPage"
        >
          <template #cell-actions="{ row }">
            <button
              v-if="row.school_name"
              type="button"
              class="ds-btn ds-btn-secondary ds-btn-sm"
              @click="emit('view-school', String(row.school_name), 'admissions')"
            >查录取</button>
          </template>
        </DataTable>
      </template>

      <p class="catalog-disclaimer">
        {{
          kind === 'schools'
            ? '口径说明：院校主档包含不同办学层次，所在地为学校注册所在地；软科排名与保研率保留导入来源原值，具体年份与统计口径请结合官方公报核验。'
            : '口径说明：专业主档反映库中院校与本科专业目录信息，不等同当年各省实际招生计划；专业类不等同新高考院校专业组。'
        }}
      </p>
    </div>
  </section>
</template>

<style scoped>
.catalog-workbench {
  display: grid;
  grid-template-columns: 288px minmax(0, 1fr);
  gap: 28px;
  align-items: start;
}

.sidebar-form {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.quick-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 4px;
}

.pill-chip {
  height: 28px;
  padding: 0 10px;
  border-radius: 999px;
  border: 1px solid var(--ds-border);
  background: var(--ds-surface-subtle);
  color: var(--ds-ink-2);
  font-size: 12px;
  font-weight: 500;
  transition: all 150ms ease;
}
.pill-chip:hover {
  border-color: var(--ds-brand-border);
  color: var(--ds-brand);
}
.pill-chip.active {
  background: var(--ds-brand);
  border-color: var(--ds-brand);
  color: #FFFFFF;
}

.check-list {
  display: grid;
  gap: 10px;
  padding: 12px 14px;
  border-radius: var(--ds-r-sm);
  background: var(--ds-surface-subtle);
  border: 1px solid var(--ds-border-soft);
}

.check-item {
  display: flex;
  align-items: center;
  gap: 9px;
  font-size: 13.5px;
  color: var(--ds-ink-2);
  cursor: pointer;
}
.check-item input[type="checkbox"] {
  width: 16px;
  height: 16px;
  accent-color: var(--ds-brand);
}

.catalog-results {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.catalog-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 14px 20px;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-xs);
}

.result-summary {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 10px;
}
.result-summary strong {
  font-size: 15px;
  color: var(--ds-ink);
}
.result-summary small {
  font-size: 12.5px;
  color: var(--ds-ink-3);
}

.active-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.active-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 8px 0 12px;
  border-radius: 999px;
  background: var(--ds-brand-soft);
  border: 1px solid var(--ds-brand-border);
  color: var(--ds-brand);
  font-size: 12.5px;
  font-weight: 600;
}
.active-chip button {
  width: 18px;
  height: 18px;
  border: 0;
  border-radius: 50%;
  background: rgba(37, 99, 235, 0.14);
  color: var(--ds-brand);
  font-size: 13px;
  line-height: 1;
  display: grid;
  place-items: center;
}

.uni-list {
  display: grid;
  gap: 14px;
  transition: opacity 160ms ease;
}
.uni-list.is-updating,
.special-grid.is-updating {
  opacity: 0.6;
}

.special-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  transition: opacity 160ms ease;
}

.special-card {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 14px;
  padding: 20px 22px;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-xs);
  transition: border-color 180ms var(--ds-ease), box-shadow 180ms var(--ds-ease);
}
.special-card:hover {
  border-color: var(--ds-brand-border);
  box-shadow: var(--ds-shadow-md);
}

.special-card-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.special-school {
  display: block;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ds-brand);
  margin-bottom: 4px;
}
.special-card-top h3 {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
  color: var(--ds-ink);
  letter-spacing: -0.015em;
}

.special-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.special-bottom {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--ds-border-soft);
}
.special-metrics {
  display: flex;
  gap: 20px;
  margin: 0;
}
.special-metrics dt {
  font-size: 11px;
  color: var(--ds-ink-muted);
}
.special-metrics dd {
  margin: 2px 0 0;
  font-size: 14px;
  font-weight: 700;
  color: var(--ds-ink);
}

.loading-box,
.empty-box {
  padding: 56px 24px;
  text-align: center;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
}
.spinner {
  display: inline-block;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: 2.5px solid var(--ds-border);
  border-top-color: var(--ds-brand);
  animation: cat-spin 0.75s linear infinite;
}
@keyframes cat-spin {
  to { transform: rotate(360deg); }
}
.empty-box strong {
  display: block;
  font-size: 16px;
  color: var(--ds-ink);
  margin-bottom: 6px;
}
.empty-box p {
  margin: 0 auto 16px;
  color: var(--ds-ink-3);
  font-size: 13.5px;
}

.catalog-pagination {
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
.catalog-pagination b {
  color: var(--ds-ink);
}
.page-btns {
  display: flex;
  gap: 8px;
}

.catalog-disclaimer {
  margin: 4px 2px 0;
  font-size: 12px;
  line-height: 1.75;
  color: var(--ds-ink-muted);
}

/* 目录式浏览：以留白、细线和真实资料构建层次，保留站内主题变量。 */
.catalog-workbench {
  grid-template-columns: 248px minmax(0, 1fr);
  gap: 36px;
}
.catalog-workbench :deep(.ds-filter-sidebar) {
  padding: 4px 22px 24px 0;
  background: transparent;
  border: 0;
  border-radius: 0;
  box-shadow: none;
}
.catalog-workbench :deep(.sidebar-header) {
  padding: 9px 0 20px;
  margin-bottom: 24px;
}
.sidebar-form { gap: 24px; }
.check-list { padding: 0; background: transparent; border: 0; }
.catalog-topbar {
  padding: 8px 0 18px;
  background: transparent;
  border: 0;
  border-bottom: 1px solid var(--ds-border);
  border-radius: 0;
  box-shadow: none;
}
.result-summary strong { font-size: 16px; }
.catalog-results { gap: 20px; }
.special-grid { gap: 24px; }
.special-card {
  gap: 12px;
  padding: 10px 10px 14px;
  border-radius: 17px;
  --major-cover-height: clamp(86px, 7.8vw, 120px);
}
.special-card-top, .special-tags, .special-bottom { margin-inline: 6px; }
.special-school { margin: 5px 0 0; color: var(--ds-ink-3); font-weight: 500; }
.special-school span { white-space: nowrap; }
.special-card-top h3 { font-size: clamp(17px, 1.5vw, 21px); line-height: 1.35; overflow-wrap: anywhere; }
.special-bottom { margin-top: auto; }
.catalog-pagination {
  padding: 20px 0;
  background: transparent;
  border: 0;
  border-top: 1px solid var(--ds-border);
  border-radius: 0;
}
@media (prefers-reduced-motion: reduce) {
  .catalog-workbench *, .catalog-workbench *::before, .catalog-workbench *::after {
    transition-duration: 0.01ms !important;
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
  }
}

@media (max-width: 960px) {
  .catalog-workbench {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .catalog-workbench :deep(.ds-filter-sidebar) {
    padding: 20px;
    background: var(--ds-surface);
    border: 1px solid var(--ds-border);
  }
}

@media (max-width: 680px) {
  .uni-list { grid-template-columns: 1fr; gap: 14px; }
  .special-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }
  .special-card-top h3 { font-size: 16px; }
  .special-bottom { flex-wrap: wrap; }
}
@media (max-width: 420px) {
  .special-grid { grid-template-columns: 1fr; }
}
</style>
