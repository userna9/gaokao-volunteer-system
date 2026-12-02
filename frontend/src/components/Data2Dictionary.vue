<script setup lang="ts">
import ResearchAction from './ui/ResearchAction.vue'
import { computed, onMounted, ref } from 'vue'
import DataTable, { type DataTableColumn } from './DataTable.vue'

type Kind = 'provinces' | 'types' | 'batches'

interface DictionaryPayload {
  provinces: { province_id: string; province_name: string }[]
  types: { type_id: string; type_name: string }[]
  batches: { batch_id: string; batch_name: string }[]
}

const data = ref<DictionaryPayload | null>(null)
const kind = ref<Kind>('provinces')
const q = ref('')
const error = ref('')
const loading = ref(false)

const kinds = computed(() => [
  {
    id: 'provinces' as Kind,
    label: '省份编码',
    desc: '全国生源省份与行政区划标准代码',
    count: data.value?.provinces.length ?? 0,
  },
  {
    id: 'types' as Kind,
    label: '科类编码',
    desc: '普通高考文理、首选历史/物理及专项科类代码',
    count: data.value?.types.length ?? 0,
  },
  {
    id: 'batches' as Kind,
    label: '批次编码',
    desc: '本科批、提前批、国家专项及各省细分批次代码',
    count: data.value?.batches.length ?? 0,
  },
])

function moveTab(direction: number) {
  const options = kinds.value
  const i = options.findIndex(item => item.id === kind.value)
  const next = options[(i + direction + options.length) % options.length]!
  kind.value = next.id
  document.getElementById('dict-tab-' + next.id)?.focus()
}

const activeSection = computed(() => kinds.value.find(item => item.id === kind.value)!)

const columns: DataTableColumn[] = [
  { key: 'code', label: '原始编码 (Code)', width: '200px', sortable: true },
  { key: 'name', label: '字典标准名称', emphasis: true, sortable: true },
]

const rows = computed(() => {
  if (!data.value) return []
  const raw =
    kind.value === 'provinces'
      ? data.value.provinces.map(x => ({ code: x.province_id, name: x.province_name }))
      : kind.value === 'types'
        ? data.value.types.map(x => ({ code: x.type_id, name: x.type_name }))
        : data.value.batches.map(x => ({ code: x.batch_id, name: x.batch_name }))

  const term = q.value.trim().toLowerCase()
  if (!term) return raw
  return raw.filter(
    item =>
      String(item.code || '').toLowerCase().includes(term) ||
      String(item.name || '').toLowerCase().includes(term),
  )
})

onMounted(async () => {
  loading.value = true
  try {
    const response = await fetch('/api/data2/dictionaries')
    const result = await response.json()
    if (!response.ok) {
      throw new Error(typeof result.detail === 'string' ? result.detail : '读取字典失败。')
    }
    data.value = result
  } catch (e: unknown) {
    error.value = e instanceof Error ? e.message : '读取字典失败。'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <section class="dictionary-doc-layout" aria-label="数据字典">
    <!-- 文档式分类侧栏 -->
    <aside class="dict-sidebar" aria-label="字典目录">
      <div class="dict-nav-card">
        <div class="dict-eyebrow">选择字典类型</div>
        <nav class="dict-nav" role="tablist" aria-orientation="vertical" aria-label="字典类型" @keydown.down.prevent="moveTab(1)" @keydown.up.prevent="moveTab(-1)">
          <button
            v-for="item in kinds"
            :key="item.id"
            type="button"
            class="dict-nav-btn"
            :id="'dict-tab-' + item.id"
            role="tab"
            :aria-selected="kind === item.id"
            :aria-controls="'dict-panel-' + item.id"
            :tabindex="kind === item.id ? 0 : -1"
            :class="{ 'is-active': kind === item.id }"
            @click="kind = item.id"
          >
            <div class="dict-nav-head">
              <strong>{{ item.label }}</strong>
              <span v-if="data" class="dict-count">{{ item.count }}</span>
            </div>
            <small v-if="kind === item.id">{{ item.desc }}</small>
          </button>
        </nav>
      </div>

      <div class="dict-note-card">
        <strong>口径说明</strong>
        <p>
          这些名称来自 <code>gaokao_data2</code> 的省份、科类和批次字典。字典用于核验原始编码参考，不等于当年招生政策，也不保证同一编码在所有来源、年份和省份中含义完全一致。
        </p>
      </div>
    </aside>

    <!-- 右侧内容阅读与检索区 -->
    <div class="dict-content">
      <div v-if="error" class="ds-notice ds-notice-error" role="alert">{{ error }}</div>

      <Transition name="dictionary-panel" mode="out-in"><div :key="kind" :id="'dict-panel-' + kind" role="tabpanel" :aria-labelledby="'dict-tab-' + kind" class="dict-panel">
      <div class="ds-card dict-toolbar">
        <div class="toolbar-copy">
          <h2>{{ activeSection.label }}</h2>
          <p>{{ activeSection.desc }}</p>
        </div>

        <form class="toolbar-search" @submit.prevent>
          <label class="sr-only" for="dict-search-input">筛选编码或名称</label>
          <input
            id="dict-search-input"
            v-model="q"
            class="ds-input"
            type="search"
            placeholder="输入编码或名称快速过滤…"
          />
          <ResearchAction variant="quiet" small
            v-if="q"
            @click="q = ''"
          >
            清除
          </ResearchAction>
        </form>
      </div>

      <DataTable
        :columns="columns"
        :rows="rows"
        :local-page-size="20"
        row-key="code"
        :loading="loading"
        :caption="`${activeSection.label}对照表`"
        :total="data ? rows.length : undefined"
        empty-title="未找到匹配的编码记录"
        empty-description="请检查输入的编码数字或中文关键词。"
      >
        <template #cell-code="{ value }">
          <code class="code-pill">{{ value ?? '未知' }}</code>
        </template>
        <template #cell-name="{ value }">
          <span>{{ value || '未知' }}</span>
        </template>
      </DataTable>
      </div></Transition>
    </div>
  </section>
</template>

<style scoped>
.dict-panel { display:flex; flex-direction:column; gap:18px; min-width:0; }
.dict-sidebar .dict-nav-btn { position:relative; padding:12px 12px 12px 17px !important; border:0; margin-bottom:4px; }
.dict-sidebar .dict-nav-btn::before { content:''; position:absolute; inset:8px auto 8px 0; width:2px; border-radius:10px; background:transparent; }
.dict-sidebar .dict-nav-btn.is-active::before { background:var(--rw-accent); }
.dict-nav-btn:focus-visible { outline:2px solid var(--ds-brand); outline-offset:2px; }
.dictionary-panel-enter-active,.dictionary-panel-leave-active { transition:opacity .18s ease, transform .18s ease; }
.dictionary-panel-enter-from,.dictionary-panel-leave-to { opacity:0; transform:translateY(5px); }
@media (prefers-reduced-motion:reduce) { .dictionary-panel-enter-active,.dictionary-panel-leave-active { transition:none; } }

.dictionary-doc-layout {
  display: grid;
  grid-template-columns: 264px minmax(0, 1fr);
  gap: 24px;
  align-items: start;
}

.dict-sidebar {
  position: sticky;
  top: calc(var(--ds-nav-h) + 24px);
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.dict-nav-card,
.dict-note-card {
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-sm);
  padding: 18px;
}

.dict-eyebrow {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--ds-ink-muted);
  padding: 0 6px 10px;
}

.dict-nav {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.dict-nav-btn {
  display: grid;
  gap: 4px;
  width: 100%;
  padding: 12px 14px;
  text-align: left;
  border-radius: 12px;
  border: 1px solid transparent;
  background: transparent;
  transition: background var(--ds-dur-fast) var(--ds-ease), border-color var(--ds-dur-fast) var(--ds-ease);
}

.dict-nav-btn:hover:not(.is-active) {
  background: var(--ds-surface-subtle);
}

.dict-nav-btn.is-active {
  background: var(--ds-brand-soft);
  border-color: var(--ds-brand-border);
}

.dict-nav-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.dict-nav-head strong {
  font-size: 14px;
  font-weight: 700;
  color: var(--ds-ink);
}

.dict-nav-btn.is-active .dict-nav-head strong {
  color: var(--ds-brand);
}

.dict-count {
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  color: var(--ds-ink-3);
}

.dict-nav-btn small {
  font-size: 12px;
  line-height: 1.45;
  color: var(--ds-ink-3);
}

.dict-note-card strong {
  display: block;
  font-size: 13px;
  font-weight: 700;
  color: var(--ds-ink);
  margin-bottom: 8px;
}

.dict-note-card p {
  margin: 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--ds-ink-3);
}

.dict-note-card code {
  padding: 1px 5px;
  border-radius: 5px;
  background: var(--ds-surface-muted);
  color: var(--ds-ink-2);
  font-size: 11.5px;
}

.dict-content {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.dict-toolbar {
  padding: 20px 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 16px;
}

.toolbar-copy h2 {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--ds-ink);
}

.toolbar-copy p {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--ds-ink-3);
}

.toolbar-search {
  display: flex;
  align-items: center;
  gap: 8px;
  width: min(340px, 100%);
}

.code-pill {
  display: inline-flex;
  align-items: center;
  height: 26px;
  padding: 0 10px;
  border-radius: 7px;
  background: var(--ds-surface-muted);
  border: 1px solid var(--ds-border);
  color: var(--ds-brand-deep);
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 12.5px;
  font-weight: 600;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  border: 0;
}

@media (max-width: 960px) {
  .dictionary-doc-layout {
    grid-template-columns: 1fr;
  }
  .dict-sidebar {
    position: static;
  }
  .dict-nav {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .dict-nav {
    grid-template-columns: 1fr;
  }
  .toolbar-search {
    width: 100%;
  }
}

.dict-sidebar .dict-nav-card { background:transparent; border:0; box-shadow:none; padding:8px 4px; }
.dict-sidebar .dict-note-card { box-shadow:none; }
@media (max-width:700px) {
  .dict-sidebar .dict-nav-btn { padding:9px 8px 10px !important; }
  .dict-sidebar .dict-nav-btn::before { inset:auto 8px 0; width:auto; height:2px; }
}
</style>
