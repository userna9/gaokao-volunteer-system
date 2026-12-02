<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { authRequest } from '../auth'
import SchoolBadge from './SchoolBadge.vue'

type School = {
  school_id: number
  school: { name: string; province: string | null; city: string | null; school_type: string | null } | null
}
type Folder = { id: string; name: string; schools: School[] }
type Editor = { kind: 'folder'; folder?: Folder } | { kind: 'move' | 'remove'; school: School }

const emit = defineEmits<{ school: [id: number]; browse: [] }>()
const endpoint = 'volunteer-plans'
const folders = ref<Folder[]>([])
const selected = ref('default')
const loading = ref(true)
const busy = ref(false)
const error = ref('')
const notice = ref('')
const activeFolder = computed(() => folders.value.find(folder => folder.id === selected.value))
const total = computed(() => folders.value.reduce((count, folder) => count + folder.schools.length, 0))
const dragId = ref<number | null>(null)
const dropId = ref('')
const dialog = ref<HTMLDialogElement | null>(null)
const editor = ref<Editor | null>(null)
const editorError = ref('')
const name = ref('')
const destination = ref('')
const request = new AbortController()

function schoolTitle(school: School) {
  return school.school?.name ?? '院校 ' + school.school_id
}

function schoolMeta(item: School) {
  const school = item.school
  if (!school) return '该院校暂未收录'
  return [...new Set([school.province, school.city, school.school_type].filter(Boolean))].join(' · ')
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const result: { folders: Folder[] } = await authRequest(endpoint, 'GET', undefined, false, request.signal)
    folders.value = result.folders
    if (!activeFolder.value) selected.value = 'default'
  } catch (e) {
    if (!request.signal.aborted) error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}

async function openEditor(value: Editor) {
  editorError.value = ''
  name.value = value.kind === 'folder' ? value.folder?.name ?? '' : ''
  destination.value = folders.value.find(folder => folder.id !== selected.value)?.id ?? ''
  editor.value = value
  await nextTick()
  dialog.value?.showModal()
}

function closeEditor() {
  if (!busy.value) dialog.value?.close()
}

async function moveSchool(schoolId: number, folderId: string) {
  const from = folders.value.find(folder => folder.schools.some(item => item.school_id === schoolId))
  const to = folders.value.find(folder => folder.id === folderId)
  const school = from?.schools.find(item => item.school_id === schoolId)
  if (!from || !to || !school || from.id === to.id) return
  await authRequest(endpoint + '/schools/' + schoolId, 'PATCH', { folder_id: folderId }, true, request.signal)
  from.schools = from.schools.filter(item => item.school_id !== schoolId)
  to.schools.unshift(school)
  notice.value = '已将' + schoolTitle(school) + '移到「' + to.name + '」'
}

async function submit() {
  const action = editor.value
  if (!action || busy.value) return
  busy.value = true
  editorError.value = ''
  notice.value = ''
  try {
    if (action.kind === 'folder') {
      const folderName = name.value.trim()
      if (!folderName) {
        editorError.value = '请输入文件夹名称'
        return
      }
      if (action.folder) {
        const updated: { name: string } = await authRequest(
          endpoint + '/folders/' + action.folder.id, 'PATCH', { name: folderName }, true, request.signal,
        )
        action.folder.name = updated.name
        notice.value = '文件夹已重命名为「' + updated.name + '」'
      } else {
        const folder: Folder = await authRequest(endpoint + '/folders', 'POST', { name: folderName }, true, request.signal)
        folders.value.push(folder)
        selected.value = folder.id
        notice.value = '已创建「' + folder.name + '」'
      }
    } else if (action.kind === 'move') {
      await moveSchool(action.school.school_id, destination.value)
    } else {
      await authRequest(endpoint + '/schools/' + action.school.school_id, 'DELETE', undefined, true, request.signal)
      const folder = activeFolder.value
      if (folder) folder.schools = folder.schools.filter(item => item.school_id !== action.school.school_id)
      notice.value = '已移出' + schoolTitle(action.school)
    }
    dialog.value?.close()
  } catch (e) {
    if (!request.signal.aborted) editorError.value = (e as Error).message
  } finally {
    busy.value = false
  }
}

function startDrag(event: DragEvent, school: School) {
  if (!event.dataTransfer || busy.value || folders.value.length < 2) {
    event.preventDefault()
    return
  }
  dragId.value = school.school_id
  event.dataTransfer.effectAllowed = 'move'
  event.dataTransfer.setData('text/plain', schoolTitle(school))
  const row = (event.currentTarget as HTMLElement).closest('.plan-school')
  if (row) event.dataTransfer.setDragImage(row, 22, 22)
}

function endDrag() {
  dragId.value = null
  dropId.value = ''
}

function overFolder(event: DragEvent, folder: Folder) {
  if (dragId.value === null || folder.id === selected.value || busy.value) return
  event.preventDefault()
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'move'
  dropId.value = folder.id
}

function leaveFolder(event: DragEvent, folder: Folder) {
  if (dropId.value === folder.id && !(event.currentTarget as HTMLElement).contains(event.relatedTarget as Node | null)) {
    dropId.value = ''
  }
}

async function dropOnFolder(event: DragEvent, folder: Folder) {
  const id = dragId.value
  if (id === null || folder.id === selected.value || busy.value) return
  event.preventDefault()
  endDrag()
  error.value = ''
  notice.value = ''
  busy.value = true
  try {
    await moveSchool(id, folder.id)
  } catch (e) {
    if (!request.signal.aborted) error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}

onMounted(load)
onBeforeUnmount(() => request.abort())
</script>

<template>
  <section class="ds-card plan-workspace" aria-labelledby="plan-title" :aria-busy="loading">
    <header class="plan-header">
      <div>
        <h2 id="plan-title">我的志愿表</h2>
        <p v-if="folders.length">{{ folders.length }} 个文件夹 · {{ total }} 所院校</p>
      </div>
      <button type="button" class="ds-btn ds-btn-primary plan-create" :disabled="loading || !folders.length || busy" @click="openEditor({ kind: 'folder' })">
        <svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path d="M10 4v12M4 10h12"/></svg>
        新建文件夹
      </button>
    </header>

    <p v-if="error" class="plan-error" role="alert">{{ error }} <button type="button" class="plan-link" :disabled="busy || loading" @click="load">刷新志愿表</button></p>
    <p v-if="loading && !folders.length" class="plan-status" role="status">正在加载志愿表…</p>
    <p v-if="notice" class="plan-status" role="status">{{ notice }}</p>

    <div v-if="folders.length" class="plan-folders" :class="{ 'is-dragging': dragId !== null }" aria-label="志愿表文件夹">
      <button
        v-for="(folder, index) in folders" :key="folder.id"
        type="button" class="plan-folder" :data-tone="index % 4"
        :class="{ 'is-open': folder.id === selected, 'is-drop': folder.id === dropId }"
        :aria-pressed="folder.id === selected" aria-controls="plan-contents"
        :disabled="busy"
        @click="selected = folder.id"
        @dragenter="event => overFolder(event, folder)"
        @dragover="event => overFolder(event, folder)"
        @dragleave="event => leaveFolder(event, folder)"
        @drop="event => dropOnFolder(event, folder)"
      >
        <span class="folder-stage" aria-hidden="true">
          <span class="folder-back"></span>
          <template v-if="folder.schools.length">
            <span v-for="(school, slot) in folder.schools.slice(0, 3)" :key="school.school_id" class="folder-paper" :data-slot="slot">
              <span class="paper-dot"></span>
              <span>{{ schoolTitle(school) }}</span>
            </span>
          </template>
          <span v-else class="folder-paper paper-empty"></span>
          <span class="folder-front">
            <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">
              <path d="m3 9 9-5 9 5-9 5-9-5Zm4 2.5v4.2c3.1 2.7 6.9 2.7 10 0v-4.2M21 9v6"/>
            </svg>
          </span>
        </span>
        <span class="folder-info">
          <strong>{{ folder.name }}</strong>
          <small>{{ folder.id === dropId ? '松开移入' : folder.schools.length + ' 所院校' }}</small>
        </span>
      </button>
    </div>

    <section v-if="activeFolder" id="plan-contents" class="plan-contents" aria-labelledby="plan-folder-title">
      <header class="contents-header">
        <div>
          <h3 id="plan-folder-title">{{ activeFolder.name }}</h3>
          <p v-if="activeFolder.schools.length && folders.length > 1" class="drag-tip">把院校拖到上方文件夹，也可以点击「移动到」</p>
        </div>
        <button type="button" class="plan-action" :disabled="busy" @click="openEditor({ kind: 'folder', folder: activeFolder })">重命名</button>
      </header>
      <div v-if="!activeFolder.schools.length" class="plan-empty">
        <p>文件夹里还没有院校</p>
        <a v-if="activeFolder.id === 'default'" href="/schools/" @click.prevent="emit('browse')">前往院校库添加 <span aria-hidden="true">↗</span></a>
        <p v-else>从其他文件夹移动院校到这里</p>
      </div>
      <ul v-else class="plan-school-list">
        <li v-for="item in activeFolder.schools" :key="item.school_id" class="plan-school" :class="{ 'is-grabbed': item.school_id === dragId }">
          <span v-if="folders.length > 1" class="plan-grip" :draggable="!busy" aria-hidden="true" title="拖动到其他文件夹" @dragstart="event => startDrag(event, item)" @dragend="endDrag">
            <svg viewBox="0 0 16 20" width="16" height="20" fill="currentColor"><circle cx="5" cy="5" r="1.25"/><circle cx="11" cy="5" r="1.25"/><circle cx="5" cy="10" r="1.25"/><circle cx="11" cy="10" r="1.25"/><circle cx="5" cy="15" r="1.25"/><circle cx="11" cy="15" r="1.25"/></svg>
          </span>
          <SchoolBadge v-if="item.school" :id="item.school_id" :name="item.school.name" />
          <div class="plan-school-info">
            <a v-if="item.school" :href="'/school-detail/?id=' + item.school_id" @click.prevent="emit('school', item.school_id)">{{ schoolTitle(item) }}</a>
            <strong v-else>{{ schoolTitle(item) }}</strong>
            <small>{{ schoolMeta(item) }}</small>
          </div>
          <div class="plan-school-actions">
            <button v-if="folders.length > 1" type="button" class="plan-action" :aria-label="'移动到其他文件夹，' + schoolTitle(item)" :disabled="busy" @click="openEditor({ kind: 'move', school: item })">移动到</button>
            <button type="button" class="plan-action" :aria-label="'移出志愿表，' + schoolTitle(item)" :disabled="busy" @click="openEditor({ kind: 'remove', school: item })">移出</button>
          </div>
        </li>
      </ul>
    </section>

    <dialog ref="dialog" class="plan-dialog" aria-labelledby="plan-dialog-title" @close="editor = null" @cancel="event => { if (busy) event.preventDefault() }">
      <form v-if="editor" @submit.prevent="submit">
        <h3 id="plan-dialog-title">{{ editor.kind === 'folder' ? (editor.folder ? '重命名文件夹' : '新建文件夹') : editor.kind === 'move' ? '移动到文件夹' : '移出志愿表' }}</h3>
        <label v-if="editor.kind === 'folder'" class="plan-field">
          <span>文件夹名称</span>
          <input v-model="name" type="text" maxlength="48" autofocus required :disabled="busy" />
        </label>
        <label v-else-if="editor.kind === 'move'" class="plan-field">
          <span>{{ schoolTitle(editor.school) }}移到</span>
          <select v-model="destination" autofocus required :disabled="busy">
            <option v-for="folder in folders.filter(item => item.id !== selected)" :key="folder.id" :value="folder.id">{{ folder.name }}</option>
          </select>
        </label>
        <p v-else>将{{ schoolTitle(editor.school) }}移出志愿表？</p>
        <p v-if="editorError" class="plan-error" role="alert">{{ editorError }}</p>
        <div class="dialog-actions">
          <button type="button" class="ds-btn ds-btn-secondary" :disabled="busy" @click="closeEditor">取消</button>
          <button type="submit" class="ds-btn ds-btn-primary" :disabled="busy">{{ busy ? '正在保存…' : editor.kind === 'remove' ? '确认移出' : '确认' }}</button>
        </div>
      </form>
    </dialog>
  </section>
</template>

<style scoped>
.plan-workspace { min-width: 0; padding: clamp(17px, 3vw, 36px); }
.plan-header, .contents-header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px 16px; }
.plan-header h2 { margin: 0; font-size: clamp(24px, 2.8vw, 34px); line-height: 1.2; }
.plan-header p, .contents-header p { margin: 6px 0 0; color: var(--ds-ink-2); font-size: 14px; }
.plan-create { display: inline-flex; gap: 6px; align-items: center; padding-inline: 14px; min-height: 44px; white-space: nowrap; }
.plan-status, .plan-error { margin: 12px 0 0; font-size: 14px; color: var(--ds-ink-2); }
.plan-error { color: var(--ds-ink); }
.plan-link { border: 0; background: none; color: var(--ds-brand); font: inherit; font-weight: 650; cursor: pointer; }

.plan-folders {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 182px), 1fr));
  align-items: start;
  gap: clamp(8px, 1.5vw, 17px);
  margin: 22px 0;
}
.plan-folder {
  --folder-tone: #62a2ef;
  --folder-shade: #3374c4;
  min-width: 0;
  display: grid;
  width: 100%;
  padding: 5px 9px 11px;
  border: 1px solid var(--ds-border);
  border-radius: 16px;
  background: color-mix(in srgb, var(--folder-tone) 7%, var(--ds-surface));
  color: var(--ds-ink);
  text-align: left;
  font: inherit;
  cursor: pointer;
  transition: background .2s ease, border-color .2s ease, box-shadow .2s ease;
}
.plan-folder[data-tone='1'] { --folder-tone: #b491e8; --folder-shade: #7e59ba; }
.plan-folder[data-tone='2'] { --folder-tone: #eeb879; --folder-shade: #aa7144; }
.plan-folder[data-tone='3'] { --folder-tone: #7ecbb4; --folder-shade: #418d77; }
.plan-folder.is-open { border-color: var(--ds-brand); box-shadow: inset 0 0 0 1px var(--ds-brand-border); }
.is-dragging .plan-folder:not(.is-open) { border-style: dashed; }
.plan-folder.is-drop {
  border-color: var(--ds-brand);
  border-style: solid;
  background: var(--ds-brand-soft);
  box-shadow: 0 0 0 2px var(--ds-brand-border);
}
.plan-folder:disabled { cursor: wait; }
.folder-stage {
  display: block;
  position: relative;
  width: min(100%, 163px);
  height: 120px;
  margin-inline: auto;
  isolation: isolate;
  perspective: 340px;
  pointer-events: none;
}
.folder-back, .folder-front {
  position: absolute;
  inset-inline: 7%;
  bottom: 14px;
  height: 59px;
  border-radius: 9px 11px 12px 12px;
}
.folder-back {
  background: linear-gradient(154deg, var(--folder-tone) 10%, var(--folder-shade));
  box-shadow: 0 8px 13px -9px var(--folder-shade);
}
.folder-back::before {
  content: '';
  position: absolute;
  left: 0;
  top: -9px;
  width: 42%;
  height: 15px;
  background: var(--folder-tone);
  border-radius: 8px 9px 0 0;
}
.folder-front {
  display: grid;
  place-items: center;
  height: 49px;
  border: 1px solid rgb(255 255 255 / .55);
  background: linear-gradient(155deg, color-mix(in srgb, var(--folder-tone) 68%, white) 18%, var(--folder-tone));
  box-shadow: inset 0 1px 4px #fff8, 0 7px 11px -8px var(--folder-shade);
  color: #19334b;
  transform-origin: center bottom;
  transition: transform .38s cubic-bezier(.18,.72,.2,1);
}
.folder-paper {
  position: absolute;
  left: 18%;
  right: 18%;
  bottom: 39px;
  height: 39px;
  display: flex;
  align-items: start;
  gap: 4px;
  padding: 6px 7px;
  overflow: hidden;
  border: 1px solid #dae2ee;
  border-radius: 6px;
  background: #fff;
  color: #27405b;
  font-size: 9px;
  font-weight: 650;
  white-space: nowrap;
  box-shadow: 0 2px 4px #29496a26;
  transform: translateY(var(--rise, 0)) rotate(var(--tilt, 0deg));
  transition: transform .38s cubic-bezier(.18,.72,.2,1);
}
.folder-paper span:last-child { overflow: hidden; text-overflow: ellipsis; }
.paper-dot { flex: none; width: 5px; height: 5px; margin-top: 4px; border-radius: 50%; background: var(--folder-tone); }
.folder-paper[data-slot='1'] { left: 26%; right: 12%; bottom: 37px; --tilt: 6deg; }
.folder-paper[data-slot='2'] { left: 12%; right: 27%; bottom: 35px; --tilt: -6deg; }
.paper-empty { background: repeating-linear-gradient(#fff 0 7px, #eaf0f7 8px 9px); }
.plan-folder:is(:focus-visible, .is-open, .is-drop) .folder-paper { --rise: -18px; }
.plan-folder:is(:focus-visible, .is-open, .is-drop) .folder-paper[data-slot='1'] { --rise: -12px; --tilt: 13deg; }
.plan-folder:is(:focus-visible, .is-open, .is-drop) .folder-paper[data-slot='2'] { --rise: -10px; --tilt: -12deg; }
.plan-folder:is(:focus-visible, .is-open, .is-drop) .folder-front { transform: rotateX(-26deg) translateY(2px); }
@media (hover: hover) {
  .plan-folder:hover .folder-paper { --rise: -23px; }
  .plan-folder:hover .folder-paper[data-slot='1'] { --rise: -15px; --tilt: 15deg; }
  .plan-folder:hover .folder-paper[data-slot='2'] { --rise: -12px; --tilt: -15deg; }
  .plan-folder:hover .folder-front { transform: rotateX(-31deg) translateY(2px); }
}
.folder-info { display: grid; gap: 3px; padding: 0 3px; overflow-wrap: anywhere; }
.folder-info strong { font-size: 15px; line-height: 1.35; }
.folder-info small { color: var(--ds-ink-2); font-size: 13px; }
.plan-folder.is-drop small { font-weight: 700; color: var(--ds-brand); }

.plan-contents { padding-block-start: 17px; border-block-start: 1px solid var(--ds-border); }
.contents-header h3 { margin: 0; font-size: 19px; overflow-wrap: anywhere; }
.plan-empty { margin-top: 13px; padding: 22px 10px; background: var(--ds-brand-soft); border-radius: 12px; text-align: center; }
.plan-empty p { margin: 3px 0; }
.plan-empty p + p { color: var(--ds-ink-2); font-size: 14px; }
.plan-empty a { display: inline-flex; align-items: center; gap: 5px; min-height: 44px; color: var(--ds-brand); font-weight: 650; }
.plan-school-list { display: grid; gap: 7px; padding: 0; margin: 14px 0 0; list-style: none; }
.plan-school {
  display: flex; flex-wrap: wrap; align-items: center; gap: 7px 11px; min-width: 0;
  padding: 8px 11px; border: 1px solid var(--ds-border); border-radius: 12px; background: var(--ds-surface);
}
.plan-school.is-grabbed { opacity: .45; }
.plan-school :deep(.school-badge) { width: 37px; height: 37px; flex: none; }
.plan-grip { display: grid; place-items: center; min-width: 25px; min-height: 44px; cursor: grab; color: var(--ds-ink-2); }
.plan-grip svg { pointer-events: none; }
.plan-school-info { display: grid; flex: 1 1 130px; min-width: 0; gap: 2px; overflow-wrap: anywhere; }
.plan-school-info a { color: var(--ds-ink); font-weight: 700; }
.plan-school-info a:hover { color: var(--ds-brand); text-decoration: underline; }
.plan-school-info small { color: var(--ds-ink-2); font-size: 12px; }
.plan-school-actions { display: flex; gap: 5px; margin-left: auto; }
.plan-action {
  min-height: 44px; padding: 4px 9px; border: 1px solid var(--ds-border); border-radius: 9px;
  background: var(--ds-surface); color: var(--ds-ink-2); font: inherit; font-size: 13px; cursor: pointer;
}
.plan-action:hover:enabled { border-color: var(--ds-brand-border); color: var(--ds-brand); }
.plan-workspace :is(button, input, select, a):focus-visible { outline: 2px solid var(--ds-brand); outline-offset: 2px; }
.plan-action:disabled { opacity: .55; cursor: wait; }
.plan-dialog {
  width: min(420px, calc(100% - 28px)); max-height: calc(100% - 24px); overflow: auto;
  margin: auto; padding: 21px; border: 1px solid var(--ds-border); border-radius: 18px;
  background: var(--ds-surface); color: var(--ds-ink); box-shadow: var(--ds-shadow-md);
}
.plan-dialog::backdrop { background: rgb(14 30 53 / .48); }
.plan-dialog h3 { margin: 0 0 16px; font-size: 20px; }
.plan-dialog p { overflow-wrap: anywhere; }
.plan-field { display: grid; gap: 7px; font-size: 14px; font-weight: 650; }
.plan-field :is(input, select) {
  width: 100%; min-height: 44px; padding-inline: 9px; border: 1px solid var(--ds-border);
  border-radius: 9px; font: inherit; background: var(--ds-surface); color: var(--ds-ink);
}
.dialog-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 15px; }
.dialog-actions button { min-height: 44px; }

@media (max-width: 540px) {
  .plan-folders { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .folder-stage { height: 105px; }
  .plan-grip { display: none; }
}
@media (hover: none) {
  .plan-grip { display: none; }
  .drag-tip { display: none; }
}
@media (prefers-reduced-motion: reduce) {
  .plan-folder, .folder-paper, .folder-front { transition: none; }
}
</style>
