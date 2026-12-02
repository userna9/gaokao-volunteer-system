<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import ResearchAction from './ui/ResearchAction.vue'

interface ArchiveDocument {
  id: string
  title: string
  province: string
  year: number | null
  track: string
  kind: string
  special: boolean
  format: string
  size: number
  pages: number | null
  rows: number | null
  school: string
  source_note: string
  source_url: string
  copies: number
}

const props = defineProps<{ documents: ArchiveDocument[] }>()
const emit = defineEmits<{ preview: [doc: ArchiveDocument] }>()
const shelf = ref<HTMLElement | null>(null)
const width = ref(900)
const middleIndex = () => Math.min(5, Math.max(0, Math.floor((props.documents.length - 1) / 2)))
const selectedIndex = ref(middleIndex())
const active = computed(() => props.documents[selectedIndex.value])
const palettes = ['#274c66', '#476b64', '#8b5748', '#4c5f83', '#806a48', '#765b70', '#315f70']
let observer: ResizeObserver | undefined
let startX = 0
let lastStep = 0
let dragging = false

watch(() => props.documents.map(doc => doc.id).join('\u0000'), () => { selectedIndex.value = middleIndex() })
onMounted(() => {
  if (shelf.value) {
    width.value = shelf.value.clientWidth
    observer = new ResizeObserver(entries => { width.value = entries[0]?.contentRect.width || width.value })
    observer.observe(shelf.value)
  }
})
onBeforeUnmount(() => observer?.disconnect())

function step(delta: number) {
  selectedIndex.value = Math.max(0, Math.min(props.documents.length - 1, selectedIndex.value + delta))
}
function selectBook(index: number) {
  if (dragging) { dragging = false; return }
  const doc = props.documents[index]
  if (index === selectedIndex.value && doc) emit('preview', doc)
  else selectedIndex.value = index
}
function position(index: number) {
  const relative = index - selectedIndex.value
  const distance = Math.abs(relative)
  const mobile = width.value < 520
  const coverWidth = mobile ? 146 : 182
  const spineWidth = mobile ? 35 : 43
  const spacing = mobile ? 30 : 44
  const x = relative === 0 ? 0 : Math.sign(relative) * (coverWidth / 2 + spineWidth / 2 + 7 + (distance - 1) * spacing)
  const scale = Math.max(.48, 1 - distance * .09)
  const color = palettes[props.documents[index]!.id.split('').reduce((sum, char) => sum + char.charCodeAt(0), 0) % palettes.length]
  return {
    width: `${relative === 0 ? coverWidth : spineWidth}px`,
    transform: `translateX(-50%) translate3d(${x}px, ${distance * 7}px, ${-distance * 32}px) rotateY(${relative === 0 ? 0 : Math.sign(relative) * -24}deg) scale(${relative === 0 ? 1 : scale})`,
    zIndex: String(20 - distance),
    opacity: distance > 6 ? '0' : '1',
    pointerEvents: distance > 6 ? 'none' as const : 'auto' as const,
    '--book-color': color,
    '--book-shadow': String(Math.min(.46, distance * .065)),
  }
}
function pointerStart(event: PointerEvent) {
  if (event.pointerType === 'mouse' && event.button !== 0) return
  startX = event.clientX
  lastStep = 0
  dragging = false
}
function pointerMove(event: PointerEvent) {
  if (!event.buttons && event.pointerType === 'mouse') return
  const delta = event.clientX - startX
  if (Math.abs(delta) > 12) dragging = true
  const nextStep = Math.trunc(delta / 50)
  if (nextStep !== lastStep) {
    step(lastStep - nextStep)
    lastStep = nextStep
  }
}
function onKey(event: KeyboardEvent) {
  if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
    event.preventDefault()
    step(event.key === 'ArrowLeft' ? -1 : 1)
  }
}
function fileSize(bytes: number) {
  return bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`
}
</script>

<template>
  <section v-if="active" class="archive-shelf" aria-label="资料书架" @keydown="onKey">
    <div class="shelf-topline"><span>海峡资料档案</span><span>本页 {{ documents.length }} 本</span></div>
    <div class="shelf-stage" ref="shelf" @pointerdown="pointerStart" @pointermove="pointerMove">
      <div class="shelf-watermark shelf-watermark-left" aria-hidden="true">志<br>愿</div>
      <div class="shelf-watermark shelf-watermark-right" aria-hidden="true">档<br>案</div>
      <div class="shelf-shadow" aria-hidden="true"></div>
      <button v-for="(doc, index) in documents" :key="doc.id" type="button" class="archive-book"
        :class="{ 'is-active': index === selectedIndex }" :style="position(index)"
        :aria-label="`${index === selectedIndex ? '预览' : '选择'}${doc.title}`"
        :aria-pressed="index === selectedIndex" :tabindex="Math.abs(index - selectedIndex) > 6 ? -1 : 0"
        @click="selectBook(index)">
        <template v-if="index === selectedIndex">
          <span class="book-cover-top"><span>海峡志愿 · 资料档案</span><span>{{ doc.format }}</span></span>
          <span class="book-cover-title">{{ doc.title }}</span>
          <span class="book-cover-sub">{{ doc.province }}<template v-if="doc.year"> · {{ doc.year }}</template><template v-if="doc.track"> · {{ doc.track }}</template></span>
          <span class="book-cover-art" aria-hidden="true"><i></i><i></i><i></i><b></b></span>
          <span class="book-cover-bottom"><span>{{ doc.kind }}</span><span>打开预览 ↗</span></span>
        </template>
        <template v-else>
          <span class="book-spine-mark" aria-hidden="true">✦</span>
          <span class="book-spine-title">{{ doc.title }}</span>
          <span class="book-spine-year">{{ doc.year || doc.format }}</span>
        </template>
      </button>
    </div>
    <div class="shelf-caption" aria-live="polite">
      <div class="shelf-counter">{{ String(selectedIndex + 1).padStart(2, '0') }} <span>/</span> {{ String(documents.length).padStart(2, '0') }}</div>
      <div class="shelf-title-row"><button type="button" class="shelf-arrow" aria-label="上一本" :disabled="selectedIndex === 0" @click="step(-1)">‹</button><h3>{{ active.title }}</h3><button type="button" class="shelf-arrow" aria-label="下一本" :disabled="selectedIndex === documents.length - 1" @click="step(1)">›</button></div>
      <p>{{ active.province }}<template v-if="active.year"> · {{ active.year }} 年</template><template v-if="active.track"> · {{ active.track }}</template> · {{ active.kind }} · {{ fileSize(active.size) }}</p>
      <p v-if="active.source_note" class="shelf-source">{{ active.source_note }}</p>
      <div class="shelf-actions"><ResearchAction variant="preview" @click="emit('preview', active)">预览资料</ResearchAction><ResearchAction variant="download" :href="'/api/library/documents/' + active.id + '/file?download=true'">下载原文件</ResearchAction></div>
      <div class="shelf-position" aria-hidden="true"><span :style="{ width: `${((selectedIndex + 1) / documents.length) * 100}%` }"></span></div>
      <p class="shelf-hint">点击书脊或使用方向键切换 · 点击封面预览</p>
    </div>
  </section>
</template>

<style scoped>
.archive-shelf { --shelf-ink:#243e56; position:relative; overflow:hidden; background:#e9eef0; border:1px solid #d7e2e6; border-radius:20px; color:var(--shelf-ink); }
.shelf-topline { position:relative; z-index:2; display:flex; justify-content:space-between; padding:24px 28px 0; color:#627f8d; font-size:11px; letter-spacing:.12em; }
.shelf-stage { position:relative; height:300px; overflow:hidden; perspective:1200px; perspective-origin:50% 45%; touch-action:pan-y; user-select:none; }
.shelf-watermark { position:absolute; top:20px; font-size:clamp(66px,10vw,118px); line-height:.95; font-weight:800; color:#a5b9c1; opacity:.17; pointer-events:none; }
.shelf-watermark-left { left:3%; }.shelf-watermark-right { right:3%; }
.shelf-shadow { position:absolute; left:5%; right:5%; bottom:7px; height:38px; background:radial-gradient(ellipse,rgba(26,44,51,.28),transparent 72%); filter:blur(8px); }
.archive-book { position:absolute; left:50%; top:18px; height:245px; display:flex; flex-direction:column; align-items:stretch; border:0; border-radius:3px 6px 6px 3px; padding:0; background:var(--book-color); color:#f7f3e9; text-align:left; overflow:hidden; cursor:pointer; box-shadow:inset 4px 0 4px #ffffff25,inset -3px 0 5px #00121c35,0 16px 22px -12px #152a37a8; transform-style:preserve-3d; transition:transform .55s cubic-bezier(.2,.8,.2,1),width .55s cubic-bezier(.2,.8,.2,1),opacity .3s; }
.archive-book::after { content:''; position:absolute; inset:0; background:rgba(7,21,30,var(--book-shadow)); pointer-events:none; }
.archive-book:focus-visible,.shelf-arrow:focus-visible { outline:3px solid #2f79bf; outline-offset:4px; }
.archive-book:not(.is-active):hover { filter:brightness(1.18); }
.book-cover-top,.book-cover-bottom { display:flex; justify-content:space-between; gap:5px; font-size:8px; letter-spacing:.04em; }
.book-cover-top { padding:14px 13px 9px; border-bottom:1px solid #ffffff50; }.book-cover-bottom { margin:auto 13px 0; padding:9px 0 12px; border-top:1px solid #ffffff50; }
.book-cover-title { padding:14px 14px 0; font-family:'Noto Serif SC','Songti SC',serif; font-size:17px; font-weight:700; line-height:1.36; display:-webkit-box; -webkit-line-clamp:4; -webkit-box-orient:vertical; overflow:hidden; }
.book-cover-sub { padding:7px 14px 0; font-size:9px; color:#e5e9df; }
.book-cover-art { position:relative; width:65px; height:52px; margin:12px auto 0; border:1px solid #ffffff70; border-radius:50%; }
.book-cover-art i { position:absolute; left:50%; top:50%; width:1px; height:48px; background:#ffffff55; transform:translate(-50%,-50%) rotate(48deg); }.book-cover-art i:nth-child(2) { transform:translate(-50%,-50%) rotate(-48deg); }.book-cover-art i:nth-child(3) { width:52px; height:1px; transform:translate(-50%,-50%); }.book-cover-art b { position:absolute; left:50%; top:50%; width:8px; height:8px; border:1px solid #fff; transform:translate(-50%,-50%) rotate(45deg); background:var(--book-color); }
.book-spine-mark { text-align:center; padding-top:13px; font-size:12px; color:#e6cf9f; }.book-spine-title { writing-mode:vertical-rl; margin:14px auto auto; max-height:168px; overflow:hidden; font-family:'Noto Serif SC','Songti SC',serif; font-size:11px; line-height:1.3; letter-spacing:.05em; }.book-spine-year { text-align:center; padding:8px 0 12px; font-size:9px; }
.shelf-caption { position:relative; z-index:2; padding:0 30px 26px; text-align:center; }.shelf-counter { font-size:11px; letter-spacing:.12em; color:#567b91; }.shelf-counter span { color:#a5b9c1; padding:0 4px; }.shelf-title-row { display:grid; grid-template-columns:40px minmax(0,1fr) 40px; align-items:center; gap:12px; max-width:700px; margin:11px auto 0; }.shelf-title-row h3 { margin:0; color:#183d62; font-size:clamp(18px,2vw,25px); line-height:1.4; }.shelf-arrow { display:grid; place-items:center; width:38px; height:38px; border:1px solid #b8cbd3; border-radius:50%; background:transparent; color:#315e7f; font:inherit; font-size:27px; line-height:1; cursor:pointer; }.shelf-arrow:hover:not(:disabled) { background:#d9e8ed; }.shelf-arrow:disabled { opacity:.3; cursor:not-allowed; }
.shelf-caption>p { margin:10px auto 0; color:#627d8b; font-size:12px; line-height:1.7; }.shelf-source { max-width:600px; }.shelf-actions { display:flex; justify-content:center; align-items:center; gap:18px; margin-top:14px; }.shelf-position { max-width:390px; height:2px; background:#c6d6dc; margin:24px auto 0; }.shelf-position span { display:block; height:100%; background:#3980ad; transition:width .45s ease; }.shelf-caption .shelf-hint { font-size:11px; color:#708d99; }
html[data-user-theme='dark'] .archive-shelf { background:#1c3445; border-color:#385364; }.shelf-caption :deep(.action-preview),.shelf-caption :deep(.action-download) { font-size:12px; }
html[data-user-theme='dark'] .shelf-title-row h3 { color:#edf5fb; } html[data-user-theme='dark'] .shelf-caption>p,html[data-user-theme='dark'] .shelf-topline,html[data-user-theme='dark'] .shelf-counter { color:#abc2d0; } html[data-user-theme='dark'] .shelf-arrow { color:#d9edf8; border-color:#668497; } html[data-user-theme='dark'] .shelf-arrow:hover:not(:disabled) { background:#304f62; }
@media(max-width:600px) { .shelf-topline { padding:20px 18px 0; }.shelf-stage { height:254px; }.archive-book { height:205px; top:17px; }.book-cover-title { font-size:14px; padding-top:10px; }.book-cover-top { padding:10px 10px 7px; font-size:7px; }.book-cover-bottom { margin-left:10px; margin-right:10px; padding:6px 0 9px; font-size:7px; }.book-cover-art { width:50px; height:40px; margin-top:8px; }.book-cover-art i { height:35px; }.book-cover-art i:nth-child(3) { width:39px; }.book-spine-title { max-height:135px; font-size:10px; }.shelf-caption { padding:0 15px 22px; }.shelf-title-row { grid-template-columns:34px minmax(0,1fr) 34px; gap:8px; }.shelf-arrow { width:34px; height:34px; }.shelf-title-row h3 { font-size:17px; }.shelf-actions { gap:12px; } }
@media(prefers-reduced-motion:reduce) { .archive-book,.shelf-position span { transition:none; } }
</style>
