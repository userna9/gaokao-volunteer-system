<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import DataTable, { type DataTableColumn } from './DataTable.vue'
import ResearchAction from './ui/ResearchAction.vue'
import ResearchIcon from './ui/ResearchIcon.vue'
import ArchiveBookshelf from './ArchiveBookshelf.vue'
import LibraryDocumentPreview from './LibraryDocumentPreview.vue'
import { formatFileSize, type LibraryDocument } from '../library-types'

interface Scope {
  province: string
  year: number
  track: string
  count: number
}

interface Filing {
  id: number | string
  province: string
  year: number
  track: string
  school: string
  detail: string
  min_score: number | null
  min_rank: number | null
  plan_count: number | null
  filing_count: number | null
  remark: string | null
  url?: string
  page?: number
}

interface Control {
  province: string
  year: number
  track: string
  batch: string
  score: number | null
}

const props = defineProps<{ initialSchool?: string }>()

type SectionKey = 'documents' | 'filings' | 'controls'
const active = ref<SectionKey>('documents')

const docs = ref<LibraryDocument[]>([])
const docsLoading = ref(true)
const scopes = ref<Scope[]>([])
const filings = ref<Filing[]>([])
const controls = ref<Control[]>([])

const controlProvince = ref('')
const q = ref(props.initialSchool || '')
const province = ref('')
const year = ref('')
const kind = ref('')
const track = ref('')
const documentPage = ref(0)
const documentPageSize = 12
const documentView = ref<'cards' | 'list'>('cards')
const directoryGrouping = ref<'province' | 'year'>('province')

const filingProvince = ref('')
const filingYear = ref(0)
const filingTrack = ref('')
const school = ref('')
const page = ref(0)
const total = ref(0)
const level = ref('')
const filingNote = ref('')

const busy = ref(false)
const error = ref('')
const filingLoaded = ref(false)
const controlLoaded = ref(false)

const documentPreview = ref<InstanceType<typeof LibraryDocumentPreview> | null>(null)
const size = 25

const navSections = computed(() => [
  {
    id: 'documents' as SectionKey,
    label: '资料文件',
    desc: '原始招生文件与表格预览下载',
    badge: docs.value.length ? String(docs.value.length) : undefined,
  },
  {
    id: 'filings' as SectionKey,
    label: '历年投档',
    desc: '已整理分省历史投档记录查询',
    badge: undefined,
  },
  {
    id: 'controls' as SectionKey,
    label: '批次线',
    desc: '各省历年各批次录取控制分数线',
    badge: controls.value.length ? String(controls.value.length) : undefined,
  },
])

const provinces = computed(() =>
  [...new Set(docs.value.map(x => x.province))].sort((a, b) => a.localeCompare(b, 'zh-CN')),
)
const years = computed(() =>
  [...new Set(docs.value.map(x => x.year).filter((x): x is number => !!x))].sort((a, b) => b - a),
)
const kinds = computed(() => [...new Set(docs.value.map(x => x.kind))])
const tracks = computed(() => [...new Set(docs.value.map(x => x.track).filter(Boolean))])

const filtered = computed(() =>
  docs.value.filter(
    x =>
      (!province.value || x.province === province.value) &&
      (!year.value || x.year === Number(year.value)) &&
      (!kind.value || x.kind === kind.value) &&
      (!track.value || x.track === track.value) &&
      (!q.value.trim() || (x.title + ' ' + x.school + ' ' + x.province).includes(q.value.trim())),
  ),
)

const orderedDocuments = computed(() => {
  if (documentView.value === 'cards') return filtered.value
  return [...filtered.value].sort((a, b) => {
    const provinces = a.province.localeCompare(b.province, 'zh-CN')
    const years = (b.year ?? 0) - (a.year ?? 0)
    return directoryGrouping.value === 'province' ? provinces || years : years || provinces
  })
})
const totalDocPages = computed(() => Math.max(1, Math.ceil(orderedDocuments.value.length / documentPageSize)))
const visibleDocuments = computed(() =>
  orderedDocuments.value.slice(documentPage.value * documentPageSize, (documentPage.value + 1) * documentPageSize),
)
const directorySections = computed(() => {
  const sections = new Map<string, LibraryDocument[]>()
  for (const doc of visibleDocuments.value) {
    const label = directoryGrouping.value === 'province'
      ? doc.province || '地区未标注'
      : doc.year ? doc.year + ' 年' : '年份未标注'
    const entries = sections.get(label)
    if (entries) entries.push(doc)
    else sections.set(label, [doc])
  }
  return [...sections]
})

watch([q, province, year, kind, track, documentView, directoryGrouping], () => {
  documentPage.value = 0
})

const filingProvinces = computed(() => [...new Set(scopes.value.map(x => x.province))])
const filingYears = computed(() =>
  [...new Set(scopes.value.filter(x => x.province === filingProvince.value).map(x => x.year))].sort(
    (a, b) => b - a,
  ),
)
const filingTracks = computed(() => [
  ...new Set(
    scopes.value
      .filter(x => x.province === filingProvince.value && x.year === filingYear.value)
      .map(x => x.track),
  ),
])

const controlProvinces = computed(() => [...new Set(controls.value.map(x => x.province))])
const visibleControls = computed(() =>
  controls.value.filter(x => !controlProvince.value || x.province === controlProvince.value),
)

const filingColumns = computed<DataTableColumn[]>(() => [
  { key: 'school', label: '院校 / 原始名称', minWidth: '180px', emphasis: true },
  { key: 'detail', label: level.value || '投档单元', minWidth: '160px' },
  { key: 'min_score', label: '最低分', numeric: true, emphasis: true, width: '100px' },
  { key: 'min_rank', label: '最低位次', numeric: true, width: '120px' },
  { key: 'plan_count', label: '计划数', numeric: true, width: '96px' },
  { key: 'filing_count', label: '投档人数', numeric: true, width: '100px' },
  { key: 'remark', label: '备注', minWidth: '150px' },
])

const controlColumns: DataTableColumn[] = [
  { key: 'province', label: '省份', width: '110px', emphasis: true },
  { key: 'year', label: '年份', numeric: true, width: '100px' },
  { key: 'track', label: '科类', width: '130px' },
  { key: 'batch', label: '批次', minWidth: '180px' },
  { key: 'score', label: '控制分数线', numeric: true, emphasis: true, width: '130px' },
]

function alignScope() {
  if (!filingYears.value.includes(filingYear.value)) filingYear.value = filingYears.value[0] || 0
  if (!filingTracks.value.includes(filingTrack.value)) filingTrack.value = filingTracks.value[0] || ''
}

async function get(url: string) {
  const r = await fetch(url)
  const data = await r.json()
  if (!r.ok) throw new Error(data.detail || '读取失败，请重试。')
  return data
}

async function init() {
  docsLoading.value = true
  try {
    const r = await get('/api/library/documents')
    docs.value = r.items
  } catch (e) {
    error.value = e instanceof Error ? e.message : '资料加载失败。'
  } finally {
    docsLoading.value = false
  }
}

async function loadFilings(reset = true) {
  if (reset) page.value = 0
  busy.value = true
  error.value = ''
  try {
    if (!scopes.value.length) {
      scopes.value = (await get('/api/library/filings/options')).items
      filingProvince.value = filingProvinces.value.includes('湖南')
        ? '湖南'
        : filingProvinces.value[0] || ''
      alignScope()
    }
    if (!filingProvince.value) return
    const p = new URLSearchParams({
      province: filingProvince.value,
      year: String(filingYear.value),
      track: filingTrack.value,
      school: school.value,
      limit: String(size),
      offset: String(page.value * size),
    })
    const r = await get('/api/library/filings?' + p)
    filings.value = r.items
    total.value = r.total
    level.value = r.level
    filingNote.value = r.note
    filingLoaded.value = true
  } catch (e) {
    error.value = e instanceof Error ? e.message : '投档记录加载失败。'
  } finally {
    busy.value = false
  }
}

async function loadControls() {
  busy.value = true
  error.value = ''
  try {
    controls.value = (await get('/api/library/control-lines')).items
    controlLoaded.value = true
  } catch (e) {
    error.value = e instanceof Error ? e.message : '批次线加载失败。'
  } finally {
    busy.value = false
  }
}

function changeScope() {
  alignScope()
  void loadFilings()
}

function onFilingPageChange(nextOneBased: number) {
  page.value = Math.max(0, nextOneBased - 1)
  void loadFilings(false)
}

function resetDocFilters() {
  q.value = ''
  province.value = ''
  year.value = ''
  kind.value = ''
  track.value = ''
}

function openDoc(doc: LibraryDocument) {
  void documentPreview.value?.open(doc.id, undefined, doc)
}

watch(active, value => {
  error.value = ''
  if (value === 'filings' && !filingLoaded.value) void loadFilings()
  if (value === 'controls' && !controlLoaded.value) void loadControls()
})

onMounted(init)
</script>

<template>
  <section class="library-doc-layout" aria-label="高考资料库">
    <!-- 左侧文档式分类侧栏 -->
    <aside class="library-sidebar" aria-label="资料库目录">
      <div class="sidebar-card">
        <div class="sidebar-eyebrow">资料目录</div>
        <nav class="sidebar-nav" role="tablist" aria-label="资料类型">
          <button
            v-for="item in navSections"
            :key="item.id"
            type="button"
            role="tab"
            class="sidebar-nav-btn"
            :class="{ 'is-active': active === item.id }"
            :aria-selected="active === item.id"
            @click="active = item.id"
          >
            <div class="nav-btn-main">
              <strong>{{ item.label }}</strong>
              <span v-if="item.badge" class="nav-count">{{ item.badge }}</span>
            </div>
            <small>{{ item.desc }}</small>
          </button>
        </nav>
      </div>

      <div class="sidebar-stat-card">
        <div class="stat-row">
          <span>已收录原始文件</span>
          <strong class="ds-tabular">{{ docs.length }} 份</strong>
        </div>
        <div class="stat-row">
          <span>覆盖生源省份</span>
          <strong class="ds-tabular">{{ provinces.length }} 个</strong>
        </div>
        <p class="sidebar-note">
          本站资料由用户提供或公开渠道整理，仅供信息检索参考；报考前请逐项核对所在省教育考试院官方文件。
        </p>
      </div>
    </aside>

    <!-- 右侧内容阅读与查询区 -->
    <div class="library-content">
      <div v-if="error" class="ds-notice ds-notice-error" role="alert">{{ error }}</div>

      <!-- 01 · 资料文件 -->
      <template v-if="active === 'documents'">
        <div class="ds-card filter-card">
          <div class="doc-filter-grid">
            <label class="ds-field is-wide">
              <span>关键词</span>
              <input v-model="q" class="ds-input" type="search" placeholder="搜索资料名称、省份或院校…" />
            </label>
            <label class="ds-field">
              <span>省份</span>
              <select v-model="province" class="ds-select">
                <option value="">全部省份</option>
                <option v-for="p in provinces" :key="p" :value="p">{{ p }}</option>
              </select>
            </label>
            <label class="ds-field">
              <span>年份</span>
              <select v-model="year" class="ds-select">
                <option value="">全部年份</option>
                <option v-for="y in years" :key="y" :value="String(y)">{{ y }} 年</option>
              </select>
            </label>
            <label class="ds-field">
              <span>类别</span>
              <select v-model="kind" class="ds-select">
                <option value="">全部类别</option>
                <option v-for="k in kinds" :key="k" :value="k">{{ k }}</option>
              </select>
            </label>
            <label class="ds-field">
              <span>科类</span>
              <select v-model="track" class="ds-select">
                <option value="">全部科类</option>
                <option v-for="t in tracks" :key="t" :value="t">{{ t }}</option>
              </select>
            </label>
          </div>
          <div class="doc-filter-bar">
            <span class="doc-summary">
              共找到 <b class="ds-tabular">{{ filtered.length }}</b> 份资料文件
            </span>
            <ResearchAction variant="quiet" small
              v-if="q || province || year || kind || track"
              @click="resetDocFilters"
            >
              清除筛选条件
            </ResearchAction>
          </div>
        </div>

        <div v-if="docsLoading" class="research-loading-shelf" role="status"><span>正在整理资料目录</span><div aria-hidden="true"><i></i><i></i><i></i></div></div>
        <div v-else-if="visibleDocuments.length" class="doc-manager">
          <div class="doc-manager-heading"><div><strong>资料文件 <span class="library-result-count">{{ filtered.length }} 份</span></strong><small>按省份、年份和类型查找原始资料</small></div><div class="library-view-switch" role="group" aria-label="资料显示方式"><button type="button" :aria-pressed="documentView === 'cards'" @click="documentView = 'cards'"><ResearchIcon name="grid" />书架</button><button type="button" :aria-pressed="documentView === 'list'" @click="documentView = 'list'"><ResearchIcon name="list" />目录</button></div></div>
          <ArchiveBookshelf v-if="documentView === 'cards'" :documents="visibleDocuments" @preview="openDoc" />
          <div v-else class="archive-directory">
            <div class="directory-controls" role="group" aria-label="档案分组方式">
              <span>分组方式</span>
              <button type="button" :aria-pressed="directoryGrouping === 'province'" @click="directoryGrouping = 'province'">按省份</button>
              <button type="button" :aria-pressed="directoryGrouping === 'year'" @click="directoryGrouping = 'year'">按年份</button>
            </div>
            <section v-for="[label, entries] in directorySections" :key="label" class="directory-section">
              <h4><ResearchIcon name="list" />{{ label }}</h4>
              <ul>
                <li v-for="doc in entries" :key="doc.id" class="directory-entry">
                  <span class="doc-file-icon" :class="'fmt-' + doc.format.toLowerCase()">{{ doc.format }}</span>
                  <div class="directory-file">
                    <strong>{{ doc.title }}</strong>
                    <small>{{ [doc.kind, directoryGrouping === 'province' && doc.year ? doc.year + ' 年' : directoryGrouping === 'year' ? doc.province : '', doc.track, formatFileSize(doc.size)].filter(Boolean).join(' · ') }}</small>
                    <small v-if="doc.source_note">{{ doc.source_note }}</small>
                  </div>
                  <div class="doc-actions">
                    <ResearchAction variant="preview" small :aria-label="'预览' + doc.title" @click="openDoc(doc)">预览</ResearchAction>
                    <ResearchAction variant="download" small :href="'/api/library/documents/' + doc.id + '/file?download=true'" :aria-label="'下载' + doc.title">下载</ResearchAction>
                  </div>
                </li>
              </ul>
            </section>
          </div>
        </div>

        <div v-else class="ds-card empty-state-card">
          <strong>没有找到匹配的资料文件</strong>
          <p>请尝试放宽省份、年份或关键词筛选条件。</p>
        </div>

        <div v-if="totalDocPages > 1" class="doc-pagination">
          <span class="ds-tabular">第 <b>{{ documentPage + 1 }}</b> / {{ totalDocPages }} 页</span>
          <div class="page-btn-group">
            <button
              type="button"
              class="ds-btn ds-btn-secondary ds-btn-sm"
              :disabled="documentPage === 0"
              @click="documentPage--"
            >
              上一页
            </button>
            <button
              type="button"
              class="ds-btn ds-btn-secondary ds-btn-sm"
              :disabled="documentPage + 1 >= totalDocPages"
              @click="documentPage++"
            >
              下一页
            </button>
          </div>
        </div>
      </template>

      <!-- 02 · 历年投档 -->
      <template v-else-if="active === 'filings'">
        <div class="ds-notice ds-notice-info">
          <span>这里显示已整理的历史投档记录。各省记录粒度不同，部分位次经过换算，湖北部分记录来自 OCR；请对照官方原文，不能作为录取概率预测。</span>
        </div>

        <form v-if="scopes.length" class="ds-card filter-card" @submit.prevent="loadFilings()">
          <div class="filing-filter-grid">
            <label class="ds-field">
              <span>生源省</span>
              <select v-model="filingProvince" class="ds-select" @change="changeScope">
                <option v-for="p in filingProvinces" :key="p" :value="p">{{ p }}</option>
              </select>
            </label>
            <label class="ds-field">
              <span>年份</span>
              <select v-model.number="filingYear" class="ds-select" @change="changeScope">
                <option v-for="y in filingYears" :key="y" :value="y">{{ y }} 年</option>
              </select>
            </label>
            <label class="ds-field">
              <span>科类</span>
              <select v-model="filingTrack" class="ds-select" @change="loadFilings()">
                <option v-for="t in filingTracks" :key="t" :value="t">{{ t }}</option>
              </select>
            </label>
            <label class="ds-field">
              <span>院校名称</span>
              <input v-model="school" class="ds-input" placeholder="输入院校名称筛选…" />
            </label>
            <div class="filter-submit-cell">
              <ResearchAction type="submit" variant="query" :busy="busy">
                {{ busy ? '查询中…' : '查询记录' }}
              </ResearchAction>
            </div>
          </div>
        </form>

        <div v-if="filingNote" class="ds-notice">{{ filingNote }}</div>

        <DataTable
          :columns="filingColumns"
          :rows="filings"
          row-key="id"
          :loading="busy"
          :caption="filingLoaded ? `${filingProvince} · ${filingYear} 年 · ${filingTrack}（${level}级）` : '历年投档记录'"
          :total="filingLoaded ? total : undefined"
          :page="page + 1"
          :total-pages="Math.max(1, Math.ceil(total / size))"
          empty-title="没有匹配的投档记录"
          empty-description="请尝试更换年份、科类或清空院校关键词。"
          @change-page="onFilingPageChange"
        >
          <template #cell-min_rank="{ value }">
            <span>{{ value !== null && value !== undefined ? Number(value).toLocaleString() : '—' }}</span>
          </template>
          <template #cell-school="{ row, value }">
            <span>{{ value }}</span>
            <a v-if="row.url" class="filing-source" :href="String(row.url)" target="_blank" rel="noopener noreferrer">
              {{ row.page ? `原表第 ${row.page} 页` : '官方来源' }}
            </a>
          </template>
        </DataTable>
      </template>

      <!-- 03 · 批次线 -->
      <template v-else>
        <div class="ds-notice ds-notice-info">
          <span>批次线来自已导入的数据集，年份和科类以原始记录为准，填报前请核对所在省教育考试院官方公布原文。</span>
        </div>

        <div v-if="controlLoaded" class="ds-card filter-card">
          <div class="control-filter-row">
            <label class="ds-field" style="max-width: 280px;">
              <span>按生源省份筛选</span>
              <select v-model="controlProvince" class="ds-select">
                <option value="">全部省份（{{ controls.length }} 条）</option>
                <option v-for="p in controlProvinces" :key="p" :value="p">{{ p }}</option>
              </select>
            </label>
          </div>
        </div>

        <DataTable
          :columns="controlColumns"
          :rows="visibleControls"
          :row-key="(_, idx) => idx"
          :loading="busy"
          caption="各省历年批次控制分数线"
          :total="visibleControls.length"
          empty-title="暂无批次线数据"
        />
      </template>
    </div>

    <!-- 在线预览弹窗 -->
    <LibraryDocumentPreview ref="documentPreview" />
  </section>
</template>

<style scoped>
.filing-source { display: block; width: fit-content; margin-top: 4px; font-size: .8em; }
.doc-manager:has(.archive-shelf) { border:0; background:transparent; box-shadow:none; overflow:visible; }
.doc-manager:has(.archive-shelf) .doc-manager-heading { padding:4px 0 18px; background:transparent; }
.library-result-count { font-size:11px; color:var(--rw-muted); margin-left:9px; font-weight:400; }
.library-view-switch { display:flex; gap:3px; padding:4px; border:1px solid var(--rw-border); border-radius:11px; background:var(--rw-surface); }
.library-view-switch button { font:inherit; font-size:11px; padding:7px 12px; border:0; border-radius:7px; color:var(--rw-muted); background:transparent; cursor:pointer; transition:background .2s,color .2s; }
.library-view-switch button[aria-pressed='true'] { background:var(--rw-wash); color:var(--rw-accent); font-weight:650; }
.library-file-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:18px; }
.library-file-card { min-width:0; overflow:hidden; border:1px solid var(--rw-border); border-radius:17px; background:var(--rw-surface); transition:transform .25s,box-shadow .25s,border-color .25s; }
.library-file-card:hover { transform:translateY(-4px); border-color:#9bbfcb; box-shadow:0 10px 24px #31566b0d; }
.library-file-cover { position:relative; height:111px; overflow:hidden; background:#e9f0f3; padding:18px; }
.library-file-cover.format-csv { background:#e5f0ed; }.library-file-cover.format-pdf { background:#e9eef6; }
.library-file-format { color:#527081; border:1px solid #98b3c055; border-radius:6px; padding:4px 6px; font-size:10px; font-weight:650; }
.library-cover-kind { position:absolute; bottom:16px; left:18px; font-size:12px; color:#587583; }
.library-paper { position:absolute; right:20px; top:20px; width:67px; height:97px; background:#ffffffbc; border:1px solid #fff; border-radius:7px; transform:rotate(11deg); padding:17px 11px; box-shadow:-8px 7px 0 #ffffff49; }
.library-paper i { height:3px; display:block; margin-bottom:8px; border-radius:3px; background:#a8bfd0; }.library-paper i:first-child { width:60%; background:#5989ac; height:5px; }.library-paper i:last-child { width:75%; }
.library-file-copy { padding:18px; }
.library-file-region { color:var(--rw-muted); font-size:10px; }
.library-file-copy h3 { color:var(--rw-ink); font-size:14px; font-weight:650; line-height:1.7; margin:9px 0; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; min-height:47px; }
.library-file-copy p { font-size:11px; line-height:1.7; color:var(--rw-muted); margin:0 0 18px; height:37px; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.library-file-bottom { display:flex; align-items:center; justify-content:space-between; gap:8px; border-top:1px solid var(--rw-border); padding-top:13px; font-size:10px; color:var(--rw-muted); }
.library-file-bottom>div { display:flex; align-items:center; gap:13px; }
.library-file-bottom :is(button,a):not(.research-action) { background:none; border:0; padding:3px 0; color:var(--rw-accent); font:inherit; font-size:11px; text-decoration:none; cursor:pointer; }
.library-file-bottom :is(button,a):focus-visible { outline:2px solid var(--rw-accent); outline-offset:3px; }
@media(max-width:1100px) { .library-file-grid { grid-template-columns:repeat(2,minmax(0,1fr)); } }
@media(max-width:550px) { .library-file-grid { grid-template-columns:1fr; }.library-file-card { display:grid; grid-template-columns:88px minmax(0,1fr); }.library-file-cover { height:100%; padding:14px 9px; }.library-paper { right:8px; top:56px; width:49px; height:76px; padding:15px 8px; }.library-cover-kind { display:none; }.library-file-copy { padding:15px; }.library-file-copy p { margin-bottom:13px; }.library-file-copy h3 { min-height:0; } }
@media(prefers-reduced-motion:reduce) { .library-file-card { transition:none; }.library-file-card:hover { transform:none; } }
.doc-manager { overflow:hidden; border:1px solid var(--ds-border); border-radius:18px; background:var(--ds-surface); box-shadow:var(--ds-shadow-sm); }
.doc-manager-heading { display:flex; align-items:center; justify-content:space-between; padding:20px 22px; gap:12px; }
.doc-manager-heading strong { display:block; font-size:15px; color:var(--ds-ink); }
.doc-manager-heading small { display:block; margin-top:5px; color:var(--ds-ink-3); font-size:12px; }
.doc-manager-heading > span { color:var(--ds-ink-3); font-size:12px; white-space:nowrap; }
.archive-directory { border-top:1px solid var(--ds-border-soft); }
.directory-controls { display:flex; align-items:center; flex-wrap:wrap; gap:8px; padding:12px 17px; color:var(--ds-ink-3); font-size:12px; }
.directory-controls button {
  min-height:35px; padding:0 11px; border:1px solid var(--ds-border); border-radius:8px;
  background:var(--ds-surface); color:var(--ds-ink-2); font:inherit; cursor:pointer;
}
.directory-controls button[aria-pressed="true"] { background:var(--ds-brand-soft); border-color:var(--ds-brand-border); color:var(--ds-brand); }
.directory-section h4 {
  display:flex; align-items:center; gap:8px; margin:0; padding:8px 16px; background:var(--ds-surface-muted); color:var(--ds-ink); font-size:12px;
}
.directory-section h4 :deep(svg) { width:15px; height:15px; color:var(--ds-brand); }
.directory-section ul { list-style:none; margin:0; padding:0; }
.directory-entry {
  display:grid; grid-template-columns:auto minmax(0,1fr) auto; align-items:center; gap:12px;
  padding:12px 17px; border-bottom:1px solid var(--ds-border-soft);
}
.directory-entry:hover { background:var(--ds-surface-subtle); }
.directory-file { min-width:0; overflow-wrap:anywhere; }
.directory-file strong { display:block; color:var(--ds-ink); font-size:13px; line-height:1.5; }
.directory-file small { display:block; margin-top:3px; color:var(--ds-ink-3); line-height:1.5; font-size:11px; }
@media (max-width:570px) {
  .doc-manager-heading { flex-wrap:wrap; }
  .directory-entry { grid-template-columns:auto minmax(0,1fr); gap:7px 10px; padding:10px 12px; }
  .directory-entry .doc-actions { grid-column:2; }
  .directory-controls { padding-inline:12px; }
}
@media (pointer:coarse) { .directory-controls button { min-height:44px; } }
.doc-file-icon { flex:none; display:grid; place-items:center; width:42px; height:47px; border-radius:9px; background:#edf3fd; color:#366cb4; font-size:10px; font-weight:750; }
.doc-file-icon.fmt-pdf { background:#fff0f2; color:#c84f62; } .doc-file-icon.fmt-csv { background:#e7f7ef; color:#238665; }
.doc-actions { display:flex; gap:10px; align-items:center; white-space:nowrap; }.doc-actions :is(button,a):not(.research-action) { border:0; background:transparent; color:var(--ds-brand); font-size:12px; text-decoration:none; padding:5px; cursor:pointer; }
.doc-actions :is(button,a):focus-visible { outline:2px solid var(--ds-brand); outline-offset:2px; }
.library-doc-layout {
  display: grid;
  grid-template-columns: 264px minmax(0, 1fr);
  gap: 24px;
  align-items: start;
}

.library-sidebar {
  position: sticky;
  top: calc(var(--ds-nav-h) + 24px);
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.sidebar-card,
.sidebar-stat-card {
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-sm);
  padding: 18px;
}

.sidebar-eyebrow {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--ds-ink-muted);
  padding: 0 6px 10px;
}

.sidebar-nav {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.sidebar-nav-btn {
  display: grid;
  gap: 4px;
  width: 100%;
  padding: 12px 14px;
  text-align: left;
  border-radius: 12px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--ds-ink-2);
  transition: background var(--ds-dur-fast) var(--ds-ease), border-color var(--ds-dur-fast) var(--ds-ease);
}

.sidebar-nav-btn:hover:not(.is-active) {
  background: var(--ds-surface-subtle);
}

.sidebar-nav-btn.is-active {
  background: var(--ds-brand-soft);
  border-color: var(--ds-brand-border);
}

.nav-btn-main {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.nav-btn-main strong {
  font-size: 14px;
  font-weight: 700;
  color: var(--ds-ink);
}

.sidebar-nav-btn.is-active .nav-btn-main strong {
  color: var(--ds-brand);
}

.nav-count {
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  color: var(--ds-ink-3);
}

.sidebar-nav-btn small {
  font-size: 12px;
  line-height: 1.45;
  color: var(--ds-ink-3);
}

.sidebar-stat-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.stat-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
  color: var(--ds-ink-3);
}

.stat-row strong {
  color: var(--ds-ink);
  font-weight: 700;
}

.sidebar-note {
  margin: 4px 0 0;
  padding-top: 12px;
  border-top: 1px solid var(--ds-border-soft);
  font-size: 12px;
  line-height: 1.65;
  color: var(--ds-ink-3);
}

.library-content {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.filter-card {
  padding: 20px 22px;
}

.doc-filter-grid {
  display: grid;
  grid-template-columns: 1.6fr repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.doc-filter-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--ds-border-soft);
}

.doc-summary {
  font-size: 13px;
  color: var(--ds-ink-3);
}

.doc-summary b {
  color: var(--ds-ink);
}

.doc-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.doc-item-card {
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 18px 22px;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-xs);
  transition: border-color var(--ds-dur-fast) var(--ds-ease), box-shadow var(--ds-dur-fast) var(--ds-ease);
}

.doc-item-card:hover {
  border-color: var(--ds-brand-border);
  box-shadow: var(--ds-shadow-sm);
}

.doc-format-badge {
  display: grid;
  place-items: center;
  width: 52px;
  height: 52px;
  flex-shrink: 0;
  border-radius: 14px;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.04em;
  background: var(--ds-brand-soft);
  color: var(--ds-brand);
  border: 1px solid var(--ds-brand-border);
}

.doc-format-badge.fmt-pdf {
  background: #FFF1F2;
  color: #E11D48;
  border-color: #FECDD3;
}

.doc-format-badge.fmt-csv {
  background: #ECFDF5;
  color: #059669;
  border-color: #A7F3D0;
}

.doc-item-body {
  flex: 1;
  min-width: 0;
}

.doc-item-body h3 {
  margin: 0;
  font-size: 15.5px;
  font-weight: 700;
  color: var(--ds-ink);
  line-height: 1.45;
}

.doc-meta-tags {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
}

.meta-plain {
  font-size: 12px;
  color: var(--ds-ink-3);
  margin-left: 4px;
  font-variant-numeric: tabular-nums;
}

.doc-source-note {
  margin: 8px 0 0;
  font-size: 12px;
  color: var(--ds-ink-3);
  line-height: 1.5;
}

.doc-item-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.empty-state-card {
  padding: 52px 24px;
  text-align: center;
}

.empty-state-card strong {
  display: block;
  font-size: 15px;
  color: var(--ds-ink);
  margin-bottom: 6px;
}

.empty-state-card p {
  margin: 0;
  font-size: 13px;
  color: var(--ds-ink-3);
}

.doc-pagination {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 20px;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-sm);
  font-size: 13px;
  color: var(--ds-ink-3);
}

.page-btn-group {
  display: flex;
  gap: 8px;
}

.filing-filter-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr)) auto;
  gap: 12px;
  align-items: end;
}

.filter-submit-cell {
  display: flex;
}

/* 预览弹窗 */
@media (max-width: 1040px) {
  .library-doc-layout {
    grid-template-columns: 1fr;
  }
  .library-sidebar {
    position: static;
  }
  .sidebar-nav {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .doc-filter-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .doc-filter-grid .is-wide {
    grid-column: 1 / -1;
  }
  .filing-filter-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .sidebar-nav {
    grid-template-columns: 1fr;
  }
  .doc-filter-grid,
  .filing-filter-grid {
    grid-template-columns: 1fr;
  }
  .doc-item-card {
    flex-direction: column;
    align-items: flex-start;
  }
  .doc-item-actions {
    width: 100%;
  }
  .doc-item-actions > * {
    flex: 1;
  }
}
</style>
