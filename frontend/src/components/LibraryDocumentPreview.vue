<script setup lang="ts">
import { computed, onBeforeUnmount, ref, useId } from 'vue'
import ResearchAction from './ui/ResearchAction.vue'
import { formatFileSize, type LibraryDocument } from '../library-types'

type CsvPreview = { headers: string[]; rows: string[][]; total: number | null }

const titleId = useId()
const dialog = ref<HTMLDialogElement | null>(null)
const selected = ref<LibraryDocument | null>(null)
const csvPreview = ref<CsvPreview | null>(null)
const error = ref('')
const referencePage = ref<number>()
const page = computed(() => {
  const totalPages = selected.value?.pages
  return referencePage.value && (!totalPages || referencePage.value <= totalPages)
    ? referencePage.value
    : undefined
})
const fileUrl = computed(() => '/api/library/documents/' + selected.value?.id + '/file')
const pdfUrl = computed(() => fileUrl.value + (page.value ? '#page=' + page.value : ''))
let request: AbortController | null = null

async function load<T>(url: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(url, { signal })
  if (!response.ok) {
    throw new Error(response.status === 404 ? '资料文件暂不可用' : '预览加载失败，请重试')
  }
  return response.json()
}

async function open(id: string, citedPage?: number, document?: LibraryDocument) {
  if (!dialog.value) return
  request?.abort()
  const current = new AbortController()
  request = current
  selected.value = document ?? null
  referencePage.value = citedPage
  csvPreview.value = null
  error.value = ''
  if (!dialog.value.open) dialog.value.showModal()

  const api = '/api/library/documents/' + id
  try {
    const item = document ?? await load<LibraryDocument>(api, current.signal)
    if (current.signal.aborted) return
    selected.value = item
    if (item.format === 'CSV') {
      const preview = await load<CsvPreview>(api + '/preview', current.signal)
      if (!current.signal.aborted) csvPreview.value = preview
    }
  } catch (cause) {
    if (!current.signal.aborted) {
      error.value = cause instanceof Error ? cause.message : '预览加载失败，请重试'
    }
  }
}

function reset() {
  if (dialog.value?.open) return
  request?.abort()
  request = null
  selected.value = null
  csvPreview.value = null
}

onBeforeUnmount(() => request?.abort())
defineExpose({ open })
</script>

<template>
  <dialog ref="dialog" class="library-preview-dialog" :aria-labelledby="titleId" @close="reset">
    <div class="dialog-shell">
      <header class="dialog-header">
        <div class="dialog-title-group">
          <strong :id="titleId">{{ selected?.title ?? '资料预览' }}</strong>
          <small v-if="page">引用第 {{ page }} 页</small>
        </div>
        <div class="dialog-actions">
          <template v-if="selected">
            <ResearchAction v-if="selected.format === 'PDF'" variant="external" small
              :href="pdfUrl" target="_blank" rel="noopener noreferrer">在新窗口打开</ResearchAction>
            <ResearchAction variant="download" small :href="fileUrl + '?download=true'">下载原文件</ResearchAction>
            <ResearchAction v-if="selected.source_url" variant="external" small
              :href="selected.source_url" target="_blank" rel="noopener noreferrer">查看来源</ResearchAction>
          </template>
          <button type="button" class="dialog-close-btn" aria-label="关闭预览" autofocus @click="dialog?.close()">×</button>
        </div>
      </header>

      <div v-if="selected" class="viewer-layout">
        <aside class="viewer-info" aria-label="资料信息">
          <div class="viewer-type">{{ selected.format }}</div>
          <h3>{{ selected.title }}</h3>
          <p class="viewer-meta">{{ selected.province }}<template v-if="selected.year"> · {{ selected.year }} 年</template><template v-if="selected.track"> · {{ selected.track }}</template></p>
          <dl>
            <div><dt>资料类型</dt><dd>{{ selected.kind }}</dd></div>
            <div><dt>文件大小</dt><dd>{{ formatFileSize(selected.size) }}</dd></div>
            <div v-if="selected.pages"><dt>页数</dt><dd>{{ selected.pages }} 页</dd></div>
          </dl>
          <p v-if="selected.source_note" class="viewer-source">{{ selected.source_note }}</p>
        </aside>
        <div class="dialog-body">
          <iframe v-if="selected.format === 'PDF'" class="pdf-frame" :src="pdfUrl" title="PDF 文件预览" />
          <div v-else class="csv-preview-pane">
            <p v-if="error" class="ds-notice ds-notice-error" role="alert">{{ error }}</p>
            <p v-else-if="!csvPreview" class="preview-loading" role="status">正在读取表格预览…</p>
            <template v-else>
              <p class="csv-caption">
                展示前 <b class="ds-tabular">{{ csvPreview.rows.length }}</b> 行，
                全表共 <b class="ds-tabular">{{ csvPreview.total?.toLocaleString() ?? '未知' }}</b> 行
              </p>
              <div class="csv-table-scroll" tabindex="0" aria-label="表格预览">
                <table class="csv-table">
                  <thead>
                    <tr><th v-for="(header, index) in csvPreview.headers" :key="index" scope="col">{{ header }}</th></tr>
                  </thead>
                  <tbody>
                    <tr v-for="(row, index) in csvPreview.rows" :key="index">
                      <td v-for="(cell, column) in row" :key="column">{{ cell }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </template>
          </div>
        </div>
      </div>
      <div v-else class="csv-preview-pane">
        <p v-if="error" class="ds-notice ds-notice-error" role="alert">{{ error }}</p>
        <p v-else class="preview-loading" role="status">正在打开资料…</p>
      </div>
    </div>
  </dialog>
</template>

<style scoped>
.library-preview-dialog {
  width: min(1080px, calc(100vw - 32px));
  height: min(86dvh, 860px);
  margin: auto;
  padding: 0;
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-lg);
  background: var(--ds-surface);
  box-shadow: var(--ds-shadow-lg);
  overflow: hidden;
}

.library-preview-dialog::backdrop {
  background: rgba(8, 13, 25, 0.62);
  backdrop-filter: blur(4px);
}

.dialog-shell {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.dialog-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 16px 22px;
  border-bottom: 1px solid var(--ds-border);
  background: var(--ds-surface-subtle);
}

.dialog-title-group {
  display: grid;
  gap: 3px;
  min-width: 0;
}

.dialog-title-group strong {
  font-size: 15px;
  color: var(--ds-ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dialog-title-group small {
  font-size: 12px;
  color: var(--ds-ink-3);
}

.dialog-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: flex-end;
}

.dialog-close-btn {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  border: 1px solid var(--ds-border);
  background: var(--ds-surface);
  color: var(--ds-ink-2);
  font-size: 20px;
  line-height: 1;
  display: grid;
  place-items: center;
}

.dialog-close-btn:focus-visible {
  outline: 2px solid var(--ds-brand);
  outline-offset: 2px;
}

.dialog-close-btn:hover {
  background: var(--ds-surface-muted);
}

.dialog-body {
  flex: 1;
  min-height: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.pdf-frame {
  width: 100%;
  height: 100%;
  border: 0;
}

.csv-preview-pane {
  flex: 1;
  min-height: 0;
  padding: 18px 22px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  overflow: hidden;
}

.csv-caption,
.preview-loading {
  margin: 0;
  font-size: 13px;
  color: var(--ds-ink-3);
}

.csv-table-scroll {
  flex: 1;
  min-height: 0;
  overflow: auto;
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-sm);
}

.csv-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.csv-table th {
  position: sticky;
  top: 0;
  background: var(--ds-surface-subtle);
  padding: 10px 14px;
  border-bottom: 1px solid var(--ds-border);
  text-align: left;
  font-weight: 600;
  color: var(--ds-ink-2);
  white-space: nowrap;
}

.csv-table td {
  padding: 9px 14px;
  border-bottom: 1px solid var(--ds-border-soft);
  color: var(--ds-ink-2);
  white-space: nowrap;
}

.viewer-layout { display:grid; grid-template-columns:280px minmax(0,1fr); flex:1; min-height:0; }
.viewer-info { padding:24px; overflow:auto; border-right:1px solid var(--ds-border); color:var(--ds-ink); background:var(--ds-surface); }
.viewer-type { display:grid; place-items:center; width:52px; height:58px; border-radius:12px; background:var(--ds-brand-soft); color:var(--ds-brand); font-size:12px; font-weight:800; }
.viewer-info h3 { font-size:17px; line-height:1.5; margin:17px 0 8px; overflow-wrap:anywhere; }
.viewer-meta,.viewer-source { font-size:12px; color:var(--ds-ink-3); line-height:1.7; }.viewer-info dl { margin:24px 0; display:grid; gap:12px; }.viewer-info dl div { display:flex; justify-content:space-between; gap:8px; font-size:12px; }.viewer-info dt { color:var(--ds-ink-3); }.viewer-info dd { margin:0; }.viewer-info a { color:var(--ds-brand); font-size:13px; }
.viewer-layout .dialog-body { min-width:0; min-height:0; }
@media(max-width:700px) { .viewer-layout { grid-template-columns:1fr; grid-template-rows:auto minmax(0,1fr); }.viewer-info { padding:12px 16px; border-right:0; border-bottom:1px solid var(--ds-border); max-height:155px; }.viewer-info h3 { font-size:14px; margin:4px 0; }.viewer-type,.viewer-info dl,.viewer-source { display:none; }.viewer-meta { margin:3px 0; } }
@media (max-width: 700px) {
  .library-preview-dialog { width: calc(100vw - 20px); height: 90dvh; }
  .dialog-header { align-items: flex-start; flex-direction: column; gap: 8px; padding: 12px 16px; }
  .dialog-title-group { width: 100%; padding-right: 40px; }
  .dialog-actions { justify-content: flex-start; }
  .dialog-close-btn { position: absolute; top: 8px; right: 10px; }
  .csv-preview-pane { padding: 14px; }
}
</style>
