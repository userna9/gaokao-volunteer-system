<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { cities } from '../cities'
import imageCredits from '../city-image-credits.json'

const emit = defineEmits<{ navigate: [view: string]; schools: [province: string, city: string] }>()
const credits = Object.fromEntries(Object.entries(imageCredits).map(([key, value]) => [key.toUpperCase(), value]))
const index = ref(0)
const position = ref(0)
const stage = ref<HTMLElement | null>(null)
const stageWidth = ref(700)
const reducedMotion = ref(false)
const inView = ref(true)
const paused = ref(false)
const interacted = ref(false)
const activeCity = computed(() => cities[index.value]!)
const activeCredit = computed(() => credits[activeCity.value.code]!)
const bookWidth = computed(() => Math.max(180, Math.min(stageWidth.value * .72, 570)))
let frame = 0
let timer: ReturnType<typeof setInterval> | undefined
let observer: IntersectionObserver | undefined
let resizeObserver: ResizeObserver | undefined
let media: MediaQueryList | undefined
let dragStart: number | null = null

function pose(i: number) {
  const p = i - position.value
  const d = Math.abs(p)
  const a = Math.min(d, 1)
  const sign = p < 0 ? -1 : 1
  const out = Math.max(d - 1, 0)
  const w = bookWidth.value
  const x = sign * (a * (w * .53) + out * w * .055)
  const z = -(a * w * .42 + out * w * .06)
  const fold = a * a
  return {
    transform: `translate(-50%, -50%) translate3d(${x}px, 0, ${z}px)`,
    opacity: Math.max(0, Math.min(1, 3.2 - d)),
    left: p > 0 ? 5 + 169 * fold : 5 + 75 * a,
    right: -(p < 0 ? 5 + 169 * fold : 5 + 75 * a),
  }
}
function goTo(next: number, manual = true) {
  if (manual) interacted.value = true
  const target = Math.max(0, Math.min(cities.length - 1, next))
  index.value = target
  cancelAnimationFrame(frame)
  if (reducedMotion.value) { position.value = target; return }
  const from = position.value
  const start = performance.now()
  const tick = (now: number) => {
    const t = Math.min((now - start) / 720, 1)
    position.value = from + (target - from) * (1 - Math.pow(1 - t, 3))
    if (t < 1) frame = requestAnimationFrame(tick)
  }
  frame = requestAnimationFrame(tick)
}
function onPointerDown(event: PointerEvent) {
  if (event.button !== 0) return
  interacted.value = true
  cancelAnimationFrame(frame)
  dragStart = event.clientX
  stage.value?.setPointerCapture(event.pointerId)
}
function onPointerMove(event: PointerEvent) {
  if (dragStart === null) return
  position.value = Math.max(0, Math.min(cities.length - 1, index.value - (event.clientX - dragStart) / (bookWidth.value * .7)))
}
function onPointerUp(event: PointerEvent) {
  if (dragStart === null) return
  const diff = event.clientX - dragStart
  dragStart = null
  goTo(index.value + (Math.abs(diff) > 45 ? (diff < 0 ? 1 : -1) : 0))
}
function onKeydown(event: KeyboardEvent) {
  if (event.key === 'ArrowRight') { event.preventDefault(); goTo(index.value + 1) }
  if (event.key === 'ArrowLeft') { event.preventDefault(); goTo(index.value - 1) }
}
function updateMotion() { reducedMotion.value = !!media?.matches }
onMounted(() => {
  media = window.matchMedia('(prefers-reduced-motion: reduce)')
  updateMotion()
  media.addEventListener('change', updateMotion)
  if (stage.value) {
    stageWidth.value = stage.value.clientWidth
    resizeObserver = new ResizeObserver(entries => { if (entries[0]) stageWidth.value = entries[0].contentRect.width })
    resizeObserver.observe(stage.value)
    observer = new IntersectionObserver(entries => { inView.value = !!entries[0]?.isIntersecting }, { threshold: .15 })
    observer.observe(stage.value)
  }
  timer = setInterval(() => {
    if (!document.hidden && inView.value && !paused.value && !interacted.value && !reducedMotion.value) goTo(index.value === cities.length - 1 ? 0 : index.value + 1, false)
  }, 5500)
})
onBeforeUnmount(() => {
  cancelAnimationFrame(frame)
  if (timer) clearInterval(timer)
  observer?.disconnect()
  resizeObserver?.disconnect()
  media?.removeEventListener('change', updateMotion)
})
</script>

<template>
  <section class="city-journal-hero">
    <div class="journal-container">
      <nav class="journal-breadcrumb" aria-label="面包屑导航">
        <a href="/" @click.prevent="emit('navigate', 'home')">首页</a><span>/</span>
        <a href="/schools/" @click.prevent="emit('navigate', 'schools')">探索</a><span>/</span><span>热门城市</span>
      </nav>
      <div class="journal-layout">
        <div class="journal-copy">
          <p class="journal-eyebrow">城市探索</p>
          <h1>去一座城<br>开启大学四年</h1>
          <p class="journal-intro">从高校资源、产业生态到生活节奏，翻开一座城市，寻找属于你的求学方向</p>
          <div class="city-current" :aria-live="interacted ? 'polite' : 'off'">
            <span class="city-current-name">{{ activeCity.name }}</span>
            <span class="city-current-theme">{{ activeCity.theme }}</span>
          </div>
          <button class="city-search" type="button" @click="emit('schools', activeCity.province, activeCity.name)">查看{{ activeCity.name }}高校 <span aria-hidden="true">↗</span></button>
        </div>
        <div class="journal-display">
          <div ref="stage" class="book-stage" tabindex="0" role="region" aria-label="城市手账，左右方向键或拖动可切换城市" @keydown="onKeydown" @pointerdown="onPointerDown" @pointermove="onPointerMove" @pointerup="onPointerUp" @pointercancel="onPointerUp" @mouseenter="paused = true" @mouseleave="paused = false">
            <div class="book-shadow" aria-hidden="true"></div>
            <div v-for="(city, i) in cities" :key="city.code" class="book-spread" :style="{ width: `${bookWidth}px`, height: `${bookWidth * .64}px`, transform: pose(i).transform, opacity: pose(i).opacity, visibility: Math.abs(i - position) > 3.2 ? 'hidden' : 'visible' }" aria-hidden="true">
              <div class="book-page book-left" :style="{ transform: `rotateY(${pose(i).left}deg)` }">
                <div class="book-image" :style="{ backgroundImage: `url('${credits[city.code]?.file}')` }"><span class="book-place">{{ city.name }}<small>{{ city.region }} · {{ city.code }}</small></span></div>
              </div>
              <div class="book-page book-right" :style="{ transform: `rotateY(${pose(i).right}deg)` }">
                <div class="book-image" :style="{ backgroundImage: `url('${credits[city.code]?.file}')` }"><span class="book-place">{{ city.name }}<small>{{ city.region }} · {{ city.code }}</small></span></div>
              </div>
            </div>
          </div>
          <div class="journal-controls">
            <div class="journal-arrows">
              <button type="button" aria-label="上一座城市" :disabled="index === 0" @click="goTo(index - 1)">←</button>
              <span class="journal-page">{{ String(index + 1).padStart(2, '0') }} <span>/</span> {{ String(cities.length).padStart(2, '0') }}</span>
              <button type="button" aria-label="下一座城市" :disabled="index === cities.length - 1" @click="goTo(index + 1)">→</button>
            </div>
            <p class="journal-hint">拖动或使用方向键翻阅</p>
          </div>
          <p class="journal-credit">{{ activeCity.name }}影像：<a :href="activeCredit.source" target="_blank" rel="noopener noreferrer">{{ activeCredit.author }}</a> · <a :href="activeCredit.licenseUrl" target="_blank" rel="noopener noreferrer">{{ activeCredit.license }}</a>（裁切）</p>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.city-journal-hero { background: #edf4f8; color: #18354f; border-bottom: 1px solid #dce7ee; overflow: hidden; }
.journal-container { width: var(--ds-container); margin: auto; padding: 27px 0 28px; }
.journal-breadcrumb { display: flex; align-items: center; gap: 10px; color: #647f95; font-size: 13px; }
.journal-breadcrumb a { color: inherit; text-decoration: none; }
.journal-breadcrumb a:hover { color: #1f6dba; }
.journal-breadcrumb span:last-child { color: #294b66; }
.journal-layout { display: grid; grid-template-columns: minmax(260px, .8fr) minmax(0, 1.2fr); align-items: center; gap: 30px; }
.journal-copy { padding: 22px 0 32px; max-width: 510px; }
.journal-eyebrow { color: #3980bb; font-size: 13px; font-weight: 700; letter-spacing: .12em; margin: 0 0 18px; }
.journal-copy h1 { margin: 0; font-size: clamp(32px, 3.4vw, 52px); line-height: 1.22; letter-spacing: -.04em; color: #173651; }
.journal-intro { margin: 20px 0 27px; max-width: 28em; line-height: 1.8; font-size: 15px; color: #54748b; }
.city-current { padding-left: 15px; border-left: 2px solid #8cbce1; display: flex; flex-direction: column; gap: 5px; }
.city-current-name { font-size: 21px; font-weight: 700; }
.city-current-theme { font-size: 13px; color: #58798e; }
.city-search { margin-top: 21px; border: 1px solid #bfd8e9; background: #fff; color: #226da8; border-radius: 999px; padding: 10px 16px; font-weight: 650; cursor: pointer; }
.city-search span { margin-left: 8px; }
.city-search:hover { background: #e3f1fb; }
.journal-display { min-width: 0; }
.book-stage { position: relative; width: 100%; height: clamp(270px, 29vw, 390px); perspective: 1150px; perspective-origin: 50% 48%; touch-action: pan-y; cursor: grab; user-select: none; }
.book-stage:active { cursor: grabbing; }
.book-stage:focus-visible, .journal-arrows button:focus-visible, .city-search:focus-visible { outline: 3px solid #3889d3; outline-offset: 4px; }
.book-shadow { position: absolute; bottom: 5%; left: 15%; width: 70%; height: 16%; border-radius: 50%; background: rgba(49,83,111,.18); filter: blur(24px); }
.book-spread { position: absolute; top: 50%; left: 50%; transform-style: preserve-3d; }
.book-page { position: absolute; top: 0; height: 100%; width: 50%; overflow: hidden; backface-visibility: hidden; background: #d7e3eb; box-shadow: 0 16px 30px #274a6630; }
.book-left { left: 0; transform-origin: right center; border-radius: 8px 1px 1px 8px; }
.book-right { left: 50%; transform-origin: left center; border-radius: 1px 8px 8px 1px; }
.book-image { position: absolute; top: 0; width: 200%; height: 100%; background-position: center; background-size: cover; }
.book-left .book-image { left: 0; }
.book-right .book-image { left: -100%; }
.book-page:after { content: ''; position: absolute; inset: 0; pointer-events: none; }
.book-left:after { background: linear-gradient(90deg,transparent 75%,#122e4b50 100%); }
.book-right:after { background: linear-gradient(90deg,#102d4b58 0%,transparent 20%); }
.book-place { position: absolute; left: 6%; bottom: 8%; color: white; font-size: clamp(23px, 2.7vw, 37px); line-height: 1; font-weight: 700; text-shadow: 0 2px 12px #000b; }
.book-place small { display: block; font-size: 10px; margin-top: 8px; letter-spacing: .1em; font-weight: 600; }
.journal-controls { display: flex; align-items: center; justify-content: center; gap: 24px; }
.journal-arrows { display: flex; align-items: center; gap: 14px; }
.journal-arrows button { width: 34px; height: 34px; border: 1px solid #c9dce9; border-radius: 50%; background: #fff; color: #2f6b99; cursor: pointer; font-size: 18px; }
.journal-arrows button:disabled { opacity: .4; cursor: default; }
.journal-page { font-size: 12px; font-weight: 700; font-variant-numeric: tabular-nums; color: #395f7d; }
.journal-page span { color: #a2b6c5; padding: 0 4px; }
.journal-hint { font-size: 12px; color: #69869a; margin: 0; }
.journal-credit { text-align: center; color: #748d9e; font-size: 10px; margin: 12px 0 0; }
.journal-credit a { color: inherit; }
@media (max-width: 760px) {
 .journal-container { padding: 20px 0 24px; }
 .journal-layout { display: flex; flex-direction: column; gap: 0; align-items: stretch; }
 .journal-copy { padding: 25px 0 0; }
 .journal-copy h1 { font-size: 32px; }
 .journal-intro { margin: 12px 0 16px; }
 .city-current { display: inline-flex; vertical-align: middle; }
 .city-search { margin: 10px 0 0 20px; }
 .book-stage { height: 245px; }
 .journal-hint { font-size: 11px; }
}
</style>

<style>
html[data-user-theme="dark"] .city-journal-hero { background: #14283b; border-color: #34475d; color: #eff6fc; }
html[data-user-theme="dark"] .journal-copy h1, html[data-user-theme="dark"] .journal-breadcrumb span:last-child { color: #eef6ff; }
html[data-user-theme="dark"] .journal-intro, html[data-user-theme="dark"] .city-current-theme, html[data-user-theme="dark"] .journal-breadcrumb, html[data-user-theme="dark"] .journal-hint, html[data-user-theme="dark"] .journal-credit { color: #bbcfdf; }
html[data-user-theme="dark"] .city-search, html[data-user-theme="dark"] .journal-arrows button { background: #203b52; color: #e2f1ff; border-color: #49647b; }
html[data-user-theme="dark"] .journal-page { color: #d5e7f7; }
</style>
