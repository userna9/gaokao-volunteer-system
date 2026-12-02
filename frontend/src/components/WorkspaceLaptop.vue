<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { LaptopScene } from './laptopScene'
import type { ScreenTransition } from './laptopDisplay'

const emit = defineEmits<{ navigate: [route: string] }>()
const slides = [
  { label: '院校库', route: 'schools', image: '/images/cinematic/workspace/schools.webp', effect: 'slide' },
  { label: '专业库', route: 'specials', image: '/images/cinematic/workspace/majors.webp', effect: 'scale' },
  { label: '一分一段', route: 'score-rank', image: '/images/cinematic/workspace/score-rank.webp', effect: 'wipe' },
  { label: '历年录取', route: 'admissions', image: '/images/cinematic/workspace/admissions.webp', effect: 'rise' },
] satisfies { label: string; route: string; image: string; effect: ScreenTransition }[]

const stage = ref<HTMLElement | null>(null)
const canvas = ref<HTMLCanvasElement | null>(null)
const current = ref(0)
const slide = computed(() => slides[current.value]!)
const started = ref(false)
const rendered = ref(false)
const fallback = ref(false)
const fallbackSlide = ref(slides[0]!)
const fallbackSizes = '(max-width: 860px) 76vw, 42vw'
const visible = ref(false)
const paused = ref(false)
const hovering = ref(false)
const selecting = ref(false)
const documentVisible = ref(true)
const reducedMotion = ref(false)
const rotates = computed(() => (rendered.value || fallback.value) && visible.value && documentVisible.value && !paused.value
  && !hovering.value && !selecting.value && !reducedMotion.value)

let observer: IntersectionObserver | undefined
let motion: MediaQueryList | undefined
let timer: ReturnType<typeof setTimeout> | undefined
let scene: LaptopScene | undefined
let paint = 0
let retired = false
let inRevealZone = false
let textureReady = false
let entered = false
let screenRequest = ''
let shownRoute = ''

function onMotionChange() {
  reducedMotion.value = Boolean(motion?.matches)
  if (reducedMotion.value && rendered.value) scene?.present(false)
}

function onVisibilityChange() {
  documentVisible.value = !document.hidden
  if (document.hidden && rendered.value) scene?.present(false)
}

function hiResImage(image: string) {
  return image.replace('.webp', '-2x.webp')
}

function fallbackSources(image: string) {
  return image + ' 1152w, ' + hiResImage(image) + ' 2304w'
}

function revealScene() {
  if (!scene || !inRevealZone || !textureReady) return
  if (!entered) {
    entered = true
    scene.present(!reducedMotion.value && documentVisible.value)
  }
  fallback.value = false
  rendered.value = true
}

async function drawScreen() {
  if (!scene || !canvas.value?.clientWidth) return
  const { route, image: base, effect } = slide.value
  const displayPixels = canvas.value.clientWidth * Math.min(window.devicePixelRatio, 2)
  const url = displayPixels >= 650 ? hiResImage(base) : base
  if (screenRequest === url) return
  screenRequest = url
  const request = ++paint
  if (!entered) textureReady = false
  const transition = rendered.value && visible.value && documentVisible.value && !reducedMotion.value
    && shownRoute !== route ? effect : undefined
  let ready = await scene.show(url, transition)
  if (request !== paint || retired) return
  if (!ready && url !== base && scene) ready = await scene.show(base, transition)
  if (request !== paint || retired) return
  textureReady = ready
  if (ready) {
    if (transition && (reducedMotion.value || !documentVisible.value || !visible.value)) scene?.present(false)
    shownRoute = route
    revealScene()
  } else {
    screenRequest = ''
    rendered.value = false
    fallback.value = true
  }
}

async function initialize() {
  if (started.value) return
  started.value = true
  try {
    const { createLaptopScene } = await import('./laptopScene')
    if (retired || !canvas.value) return
    scene = createLaptopScene(canvas.value, () => {
      paint++
      rendered.value = false
      fallback.value = true
      scene?.dispose()
      scene = undefined
    })
    await drawScreen()
  } catch {
    if (!retired) fallback.value = true
  }
}

function select(index: number) {
  current.value = index
  paused.value = true
}

function onSelectionFocusOut(event: FocusEvent) {
  const { currentTarget, relatedTarget } = event
  selecting.value = currentTarget instanceof HTMLElement && relatedTarget instanceof Node
    && currentTarget.contains(relatedTarget)
}

watch(current, drawScreen)
watch([fallback, current], async ([showing], [wasShowing], onCleanup) => {
  if (!showing) return
  const selected = slide.value
  if (!wasShowing) {
    fallbackSlide.value = selected
    return
  }
  if (fallbackSlide.value.route === selected.route) return

  let cancelled = false
  onCleanup(() => { cancelled = true })
  const image = new Image()
  image.sizes = fallbackSizes
  image.srcset = fallbackSources(selected.image)
  image.src = selected.image
  try {
    await image.decode()
    if (!cancelled) fallbackSlide.value = selected
  } catch {
    // Keep the last available image if the next one cannot be loaded.
  }
})
watch([rotates, current], ([playing]) => {
  clearTimeout(timer)
  if (playing) {
    timer = setTimeout(() => { current.value = (current.value + 1) % slides.length }, 4000)
  }
})

onMounted(() => {
  motion = matchMedia('(prefers-reduced-motion: reduce)')
  onMotionChange()
  motion.addEventListener('change', onMotionChange)
  onVisibilityChange()
  document.addEventListener('visibilitychange', onVisibilityChange)
  window.addEventListener('resize', drawScreen, { passive: true })

  if (!stage.value) return
  if (!('IntersectionObserver' in window)) {
    inRevealZone = true
    visible.value = true
    void initialize()
    return
  }
  observer = new IntersectionObserver(([entry]) => {
    if (!entry) return
    visible.value = entry.intersectionRatio >= 0.25
    inRevealZone = entry.intersectionRatio >= 0.56
    if (!entry.isIntersecting && entered) {
      scene?.present(false)
      if (entry.boundingClientRect.top > 0 && !reducedMotion.value) {
        entered = false
        rendered.value = false
      }
    }
    if (inRevealZone) revealScene()
    if (entry.isIntersecting && entry.intersectionRatio >= 0.05) void initialize()
  }, { threshold: [0, 0.05, 0.25, 0.56] })
  observer.observe(stage.value)
})

onBeforeUnmount(() => {
  retired = true
  clearTimeout(timer)
  observer?.disconnect()
  motion?.removeEventListener('change', onMotionChange)
  document.removeEventListener('visibilitychange', onVisibilityChange)
  window.removeEventListener('resize', drawScreen)
  scene?.dispose()
})
</script>

<template>
  <div class="workspace-demo" aria-label="海峡志愿界面预览">
    <div
      ref="stage"
      class="workspace-stage"
      @pointerenter="hovering = $event.pointerType === 'mouse'"
      @pointerleave="hovering = false"
    >
      <div v-if="fallback" class="workspace-placeholder" aria-hidden="true">
        <div class="workspace-placeholder-lid">
          <Transition :name="'screen-' + fallbackSlide.effect" :css="visible && documentVisible && !reducedMotion">
            <img
              :key="fallbackSlide.route"
              :src="fallbackSlide.image"
              :srcset="fallbackSources(fallbackSlide.image)"
              :sizes="fallbackSizes"
              width="1152"
              height="680"
              alt=""
              decoding="async"
            >
          </Transition>
        </div>
        <div class="workspace-placeholder-deck"></div>
      </div>
      <canvas
        ref="canvas"
        class="workspace-canvas"
        :class="{ 'is-rendered': rendered }"
        role="img"
        :aria-label="'笔记本电脑屏幕正在显示' + slide.label"
      ></canvas>
    </div>

    <div class="workspace-controls">
      <div
        class="workspace-selector"
        role="group"
        aria-label="切换电脑屏幕"
        @focusin="selecting = true"
        @focusout="onSelectionFocusOut"
      >
        <button
          v-for="(item, index) in slides"
          :key="item.route"
          type="button"
          class="workspace-tab"
          :aria-pressed="index === current"
          @click="select(index)"
        >{{ item.label }}</button>
      </div>
      <div class="workspace-actions">
        <button
          v-if="!reducedMotion"
          type="button"
          class="workspace-play"
          :aria-label="paused ? '播放界面轮播' : '暂停界面轮播'"
          :title="paused ? '播放界面轮播' : '暂停界面轮播'"
          @click="paused = !paused"
        >
          <span v-if="paused" class="workspace-play-triangle" aria-hidden="true"></span>
          <span v-else class="workspace-pause-bars" aria-hidden="true"></span>
        </button>
        <a
          class="workspace-open button-arrow"
          :href="'#' + slide.route"
          :aria-label="'打开' + slide.label"
          @click.prevent="emit('navigate', slide.route)"
        >打开页面<span class="button-glyph" aria-hidden="true">↗</span></a>
      </div>
    </div>
  </div>
</template>

<style scoped>
.workspace-demo {
  --preview-ink: #314c68;
  --preview-active: #144a7d;
  --preview-line: #cbdce9;
  --preview-panel: rgba(255,255,255,.68);
  --preview-selected: #e1effa;
  min-width: 0;
}

.workspace-stage {
  position: relative;
  width: 100%;
  aspect-ratio: 1.51;
  isolation: isolate;
}

.workspace-stage::before {
  content: "";
  position: absolute;
  z-index: -1;
  inset: 3% 5% 6%;
  background: radial-gradient(ellipse at 51% 46%, rgba(139,188,230,.26), transparent 70%);
  pointer-events: none;
}

.workspace-canvas {
  width: 100%;
  height: 100%;
  position: absolute;
  inset: 0;
  display: block;
  opacity: 0;
  transition: opacity 240ms ease;
}
.workspace-canvas.is-rendered { opacity: 1; }

.workspace-placeholder {
  position: absolute;
  inset: 7% 8% 8%;
  filter: drop-shadow(0 17px 17px #3a536d32);
  animation: laptop-fallback-arrival 660ms cubic-bezier(.22, 1, .36, 1) both;
}

.workspace-placeholder-lid {
  position: absolute;
  inset: 0 6% 21%;
  display: grid;
  place-items: center;
  overflow: hidden;
  border: clamp(4px, .65vw, 9px) solid #1a2330;
  border-radius: 3% / 5%;
  background: #e5eef6;
  box-shadow: 0 0 0 1px #8798aa;
}
.workspace-placeholder-lid img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.workspace-placeholder-lid :is(
  .screen-slide-enter-active, .screen-slide-leave-active, .screen-scale-enter-active,
  .screen-scale-leave-active, .screen-wipe-enter-active, .screen-wipe-leave-active,
  .screen-rise-enter-active, .screen-rise-leave-active
) { transition: transform 520ms ease, opacity 520ms ease, clip-path 520ms ease; }

.workspace-placeholder-lid :is(
  .screen-slide-enter-active, .screen-scale-enter-active, .screen-wipe-enter-active, .screen-rise-enter-active
) { z-index: 1; }

.screen-slide-enter-from { transform: translateX(7%); opacity: 0; }
.screen-slide-leave-to { transform: translateX(-6%); opacity: 0; }
.screen-scale-enter-from { transform: scale(1.06); opacity: 0; }
.screen-scale-leave-to { transform: scale(1.025); opacity: 0; }
.screen-wipe-enter-from { clip-path: inset(0 100% 0 0); }
.screen-wipe-enter-to { clip-path: inset(0); }
.screen-rise-enter-from { transform: translateY(9%); opacity: 0; }
.screen-rise-leave-to { transform: translateY(-6%); opacity: 0; }
.workspace-placeholder-deck {
  position: absolute;
  inset: 79% 0 2%;
  border-radius: 3px 3px 26% 26% / 3px 3px 60% 60%;
  background: linear-gradient(180deg, #a9b7c6, #dbe2e9 48%, #aab7c4 84%, #6a7c8c 85%, #b9c4cf 95%);
  clip-path: polygon(6% 0, 94% 0, 100% 83%, 99% 93%, 1% 93%, 0 83%);
}
.workspace-placeholder-deck::before {
  content: "";
  position: absolute;
  inset: 6% 10% 42%;
  border-radius: 2px;
  background:
    repeating-linear-gradient(90deg, transparent 0 6.3%, #a9b7c6 6.3% 7.1%),
    repeating-linear-gradient(180deg, #28313b 0 14%, #a9b7c6 14% 18%);
  transform: perspective(180px) rotateX(27deg);
}
.workspace-placeholder-deck::after {
  content: "";
  position: absolute;
  inset: 63% 34% 21%;
  border: 1px solid #8898a9;
  border-radius: 2px;
}

.workspace-controls {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 6px 14px;
  margin-top: -3px;
}

.workspace-selector {
  display: flex;
  gap: 2px;
  max-width: 100%;
  padding: 3px;
  border: 1px solid var(--preview-line);
  border-radius: 18px;
  background: var(--preview-panel);
}

.workspace-tab, .workspace-play, .workspace-open {
  min-height: 44px;
  border: 0;
  background: transparent;
  color: var(--preview-ink);
  font-size: 13px;
  white-space: nowrap;
}

.workspace-tab {
  padding: 0 clamp(8px, 1vw, 14px);
  border-radius: 13px;
  cursor: pointer;
}

.workspace-tab[aria-pressed="true"] {
  background: var(--preview-selected);
  color: var(--preview-active);
  font-weight: 750;
}

.workspace-tab:hover, .workspace-play:hover, .workspace-open:hover { color: var(--preview-active); }
.workspace-actions { display: flex; align-items: center; gap: 4px; }

.workspace-play {
  display: grid;
  place-items: center;
  width: 44px;
  border-radius: 13px;
  cursor: pointer;
}

.workspace-play-triangle {
  width: 0;
  height: 0;
  border-block: 5px solid transparent;
  border-left: 8px solid currentColor;
}

.workspace-pause-bars {
  width: 9px;
  height: 11px;
  border-inline: 2px solid currentColor;
}

.workspace-open {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding-inline: 8px;
  border-radius: 10px;
  font-weight: 650;
  text-decoration: none;
}

:global(html[data-user-theme="dark"]) .workspace-demo {
  --preview-ink: #c0d3e8;
  --preview-active: #ebf6ff;
  --preview-line: #405b75;
  --preview-panel: rgba(18,37,57,.72);
  --preview-selected: #294c70;
}

@media (max-width: 460px) {
  .workspace-stage { aspect-ratio: 1.48; }
  .workspace-controls { gap: 0 4px; }
  .workspace-selector { justify-content: center; padding: 2px; }
  .workspace-tab { font-size: 12px; padding-inline: 7px; }
  .workspace-open { font-size: 12px; }
}

@keyframes laptop-fallback-arrival {
  from { opacity: 0; transform: perspective(850px) translateY(18px) rotateY(-14deg) scale(.94); }
  to { opacity: 1; transform: none; }
}

@media (prefers-reduced-motion: reduce) {
  .workspace-canvas { transition: none; }
  .workspace-placeholder { animation: none; }
}
</style>
