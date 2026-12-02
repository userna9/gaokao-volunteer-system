<script setup lang="ts">
import { computed, ref, watch } from 'vue'
export interface DataTableColumn {
  key: string
  label: string
  align?: 'left' | 'right' | 'center'
  numeric?: boolean
  emphasis?: boolean
  width?: string
  minWidth?: string
  sortable?: boolean
}

const props = withDefaults(defineProps<{
  columns: DataTableColumn[]
  rows: Record<string, any>[]
  rowKey?: string | ((row: Record<string, any>, index: number) => string | number)
  loading?: boolean
  emptyTitle?: string
  emptyDescription?: string
  caption?: string
  page?: number
  totalPages?: number
  total?: number
  localPageSize?: number
  rowDetailLabel?: string
}>(), {
  rowKey: 'id',
  loading: false,
  emptyTitle: '暂无符合条件的数据',
  emptyDescription: '请尝试调整筛选条件或放宽搜索关键词后再试。',
  caption: '',
  page: 1,
  totalPages: 1,
  total: undefined,
  localPageSize: 0,
  rowDetailLabel: '录取详情',
})

const emit = defineEmits<{
  'change-page': [page: number]
  'row-click': [row: Record<string, any>]
}>()

const localPage = ref(1)
const expanded = ref(new Set<string | number>())
const sortKey = ref('')
const sortDirection = ref<'asc' | 'desc'>('asc')
const isLocal = computed(() => props.localPageSize > 0)
const sortedRows = computed(() => {
  if (!isLocal.value || !sortKey.value) return props.rows
  const key = sortKey.value
  const direction = sortDirection.value === 'asc' ? 1 : -1
  return [...props.rows].sort((a, b) =>
    String(a[key] ?? '').localeCompare(String(b[key] ?? ''), 'zh-CN', { numeric: true }) * direction,
  )
})
const effectivePages = computed(() => isLocal.value
  ? Math.max(1, Math.ceil(sortedRows.value.length / props.localPageSize)) : props.totalPages)
const effectivePage = computed(() => isLocal.value ? localPage.value : props.page)
const visibleRows = computed(() => isLocal.value
  ? sortedRows.value.slice((localPage.value - 1) * props.localPageSize, localPage.value * props.localPageSize)
  : props.rows)
watch(() => props.rows, () => { if (isLocal.value) localPage.value = 1; expanded.value = new Set() })
function toggleRow(key: string | number) { const next = new Set(expanded.value); next.has(key) ? next.delete(key) : next.add(key); expanded.value = next }
function sortBy(key: string) {
  if (sortKey.value === key) sortDirection.value = sortDirection.value === 'asc' ? 'desc' : 'asc'
  else { sortKey.value = key; sortDirection.value = 'asc' }
  localPage.value = 1
}
function changePage(target: number) {
  if (isLocal.value) localPage.value = target
  else emit('change-page', target)
}

function resolveKey(row: Record<string, any>, idx: number): string | number {
  if (typeof props.rowKey === 'function') return props.rowKey(row, idx)
  return row[props.rowKey] ?? idx
}

function formatCell(val: unknown): string {
  if (val === null || val === undefined || val === '') return '—'
  return String(val)
}
</script>

<template>
  <div class="ds-table-card">
    <div v-if="caption || total !== undefined || $slots.toolbar" class="ds-table-header">
      <div class="table-meta">
        <strong v-if="caption">{{ caption }}</strong>
        <span v-if="total !== undefined" class="total-pill">共 <b>{{ total.toLocaleString() }}</b> 条记录</span>
      </div>
      <div v-if="$slots.toolbar" class="table-toolbar-slot">
        <slot name="toolbar" />
      </div>
    </div>

    <div v-if="loading && !rows.length" class="ds-table-state">
      <span class="loading-spinner" aria-hidden="true"></span>
      <p>正在加载数据…</p>
    </div>

    <div v-else-if="!rows.length" class="ds-table-state is-empty">
      <div class="empty-glyph" aria-hidden="true">
        <svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="3" /><path d="M3 9h18M8 14h5" /></svg>
      </div>
      <strong>{{ emptyTitle }}</strong>
      <p>{{ emptyDescription }}</p>
    </div>

    <div v-else class="ds-table-scroll" :class="{ 'is-updating': loading }">
      <table class="ds-table">
        <thead>
          <tr>
            <th v-if="$slots['row-detail']" class="expand-column"><span class="sr-only">详情</span></th>
            <th
              v-for="col in columns"
              :key="col.key"
              :class="[`align-${col.align || (col.numeric ? 'right' : 'left')}`]"
              :style="{ width: col.width, minWidth: col.minWidth }"
              :aria-sort="isLocal && col.sortable ? (sortKey === col.key ? (sortDirection === 'asc' ? 'ascending' : 'descending') : 'none') : undefined"
            >
              <button v-if="isLocal && col.sortable" type="button" class="table-sort" @click="sortBy(col.key)">
                {{ col.label }} <span aria-hidden="true">{{ sortKey === col.key ? (sortDirection === 'asc' ? '↑' : '↓') : '↕' }}</span>
              </button>
              <template v-else>{{ col.label }}</template>
            </th>
          </tr>
        </thead>
        <tbody>
          <template v-for="(row, idx) in visibleRows" :key="resolveKey(row, idx)">
          <tr @click="emit('row-click', row)">
            <td v-if="$slots['row-detail']" class="expand-column"><button type="button" class="row-expand" :aria-expanded="expanded.has(resolveKey(row, idx))" :aria-label="(expanded.has(resolveKey(row, idx)) ? '收起' : '展开') + rowDetailLabel" @click.stop="toggleRow(resolveKey(row, idx))">{{ expanded.has(resolveKey(row, idx)) ? '−' : '＋' }}</button></td>
            <td
              v-for="col in columns"
              :key="col.key"
              :class="[
                `align-${col.align || (col.numeric ? 'right' : 'left')}`,
                { 'is-numeric': col.numeric, 'is-emphasis': col.emphasis },
              ]"
            >
              <slot :name="`cell-${col.key}`" :row="row" :value="row[col.key]" :index="idx">
                <span :class="{ 'is-muted': row[col.key] === null || row[col.key] === undefined || row[col.key] === '' }">
                  {{ formatCell(row[col.key]) }}
                </span>
              </slot>
            </td>
          </tr>
          <tr v-if="$slots['row-detail'] && expanded.has(resolveKey(row, idx))" class="row-detail"><td :colspan="columns.length + 1"><slot name="row-detail" :row="row" /></td></tr>
          </template>
        </tbody>
      </table>
    </div>

    <div v-if="effectivePages > 1" class="ds-table-pagination">
      <span class="page-indicator">第 <b>{{ effectivePage }}</b> / {{ effectivePages }} 页</span>
      <div class="page-buttons">
        <button
          type="button"
          class="ds-btn ds-btn-secondary ds-btn-sm"
          :disabled="effectivePage <= 1 || loading"
          @click="changePage(effectivePage - 1)"
        >上一页</button>
        <button
          type="button"
          class="ds-btn ds-btn-secondary ds-btn-sm"
          :disabled="effectivePage >= effectivePages || loading"
          @click="changePage(effectivePage + 1)"
        >下一页</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.expand-column { width: 46px; text-align: center; }
.row-expand { width: 28px; height: 28px; padding: 0; border: 0; border-radius: 8px; background: var(--ds-surface-muted); color: var(--ds-ink-2); font-size: 16px; cursor: pointer; }
.row-expand:focus-visible { outline: 2px solid var(--ds-brand); outline-offset: 2px; }
.row-detail td { background: var(--ds-surface-subtle); padding: 18px 24px; }
.sr-only { position:absolute; width:1px; height:1px; overflow:hidden; clip:rect(0,0,0,0); }

.ds-table-card {
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-sm);
  overflow: hidden;
}

.ds-table-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 16px 22px;
  border-bottom: 1px solid var(--ds-border-soft);
  background: var(--ds-surface);
}

.table-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.table-meta strong {
  font-size: 15px;
  font-weight: 700;
  color: var(--ds-ink);
}

.total-pill {
  font-size: 12.5px;
  color: var(--ds-ink-3);
  font-variant-numeric: tabular-nums;
}
.total-pill b {
  color: var(--ds-ink);
  font-weight: 600;
}

.ds-table-scroll {
  overflow-x: auto;
  transition: opacity 160ms ease;
}
.ds-table-scroll.is-updating {
  opacity: 0.62;
}

.ds-table {
  width: 100%;
  min-width: 660px;
  border-collapse: collapse;
  text-align: left;
}
.table-sort { border: 0; background: transparent; padding: 2px 0; color: inherit; font: inherit; cursor: pointer; }
.table-sort span { margin-left: 5px; color: var(--ds-brand); }

.ds-table thead th {
  padding: 13px 18px;
  background: var(--ds-surface-subtle);
  border-bottom: 1px solid var(--ds-border);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: var(--ds-ink-3);
  white-space: nowrap;
}

.ds-table tbody td {
  padding: 15px 18px;
  border-bottom: 1px solid var(--ds-border-soft);
  font-size: 13.5px;
  color: var(--ds-ink-2);
  vertical-align: middle;
  line-height: 1.55;
}

.ds-table tbody tr:last-child td {
  border-bottom: 0;
}

.ds-table tbody tr {
  transition: background 140ms ease;
}

.ds-table tbody tr:hover {
  background: var(--ds-surface-subtle);
}

.align-left { text-align: left; }
.align-right { text-align: right; }
.align-center { text-align: center; }

.is-numeric {
  font-variant-numeric: tabular-nums;
}

.is-emphasis {
  font-weight: 700;
  color: var(--ds-ink) !important;
}

.is-muted {
  color: var(--ds-ink-muted);
}

.ds-table-state {
  padding: 56px 24px;
  text-align: center;
  color: var(--ds-ink-3);
}

.loading-spinner {
  display: inline-block;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: 2.5px solid var(--ds-border);
  border-top-color: var(--ds-brand);
  animation: ds-spin 0.75s linear infinite;
}

@keyframes ds-spin {
  to { transform: rotate(360deg); }
}

.empty-glyph {
  width: 48px;
  height: 48px;
  margin: 0 auto 14px;
  border-radius: 14px;
  background: var(--ds-surface-muted);
  color: var(--ds-ink-muted);
  display: grid;
  place-items: center;
}
.empty-glyph svg {
  width: 22px;
  height: 22px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.7;
}

.ds-table-state strong {
  display: block;
  font-size: 15px;
  font-weight: 600;
  color: var(--ds-ink);
  margin-bottom: 6px;
}

.ds-table-state p {
  margin: 0 auto;
  max-width: 42ch;
  font-size: 13px;
  color: var(--ds-ink-3);
}

.ds-table-pagination {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 14px 22px;
  border-top: 1px solid var(--ds-border-soft);
  background: var(--ds-surface-subtle);
}

.page-indicator {
  font-size: 13px;
  color: var(--ds-ink-3);
  font-variant-numeric: tabular-nums;
}
.page-indicator b {
  color: var(--ds-ink);
}

.page-buttons {
  display: flex;
  gap: 8px;
}
</style>
