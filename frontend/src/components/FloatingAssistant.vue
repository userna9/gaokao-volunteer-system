<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AiAnalysis from './AiAnalysis.vue'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{
  'update:open': [value: boolean]
  navigate: [view: 'score-rank' | 'plan' | 'library' | 'schools' | 'login' | 'register']
}>()

const everOpened = ref(props.open)
const launcher = ref<HTMLButtonElement | null>(null)
const closeButton = ref<HTMLButtonElement | null>(null)
const panel = ref<HTMLElement | null>(null)
const dockPosition = ref<{ left: number; top: number } | null>(null)
const panelPosition = ref<{ left: number; top: number } | null>(null)
const dragging = ref(false)

let pointer: { id: number; x: number; y: number; left: number; top: number } | null = null
let suppressClick = false

const clamp = (value: number, min: number, max: number) =>
  Math.max(min, Math.min(value, Math.max(min, max)))

function positionPanel() {
  if (!props.open || !panel.value || !launcher.value) return
  const button = launcher.value.getBoundingClientRect()
  const popup = panel.value.getBoundingClientRect()
  const margin = 12
  const left = clamp(button.right - popup.width, margin, window.innerWidth - popup.width - margin)
  const above = button.top - popup.height - 10
  const top =
    above >= margin ? above : clamp(button.bottom + 10, margin, window.innerHeight - popup.height - margin)
  panelPosition.value = { left, top }
}

function resizeDock() {
  if (dockPosition.value && launcher.value) {
    dockPosition.value = {
      left: clamp(dockPosition.value.left, 0, window.innerWidth - launcher.value.offsetWidth),
      top: clamp(dockPosition.value.top, 0, window.innerHeight - launcher.value.offsetHeight),
    }
  }
  void nextTick(positionPanel)
}

function startDrag(event: PointerEvent) {
  if (!event.isPrimary || event.button !== 0 || !launcher.value) return
  event.preventDefault()
  const rect = launcher.value.getBoundingClientRect()
  pointer = {
    id: event.pointerId,
    x: event.clientX,
    y: event.clientY,
    left: rect.left,
    top: rect.top,
  }
  dragging.value = false
  suppressClick = false
  launcher.value.setPointerCapture(event.pointerId)
}

function moveDrag(event: PointerEvent) {
  if (!pointer || pointer.id !== event.pointerId || !launcher.value) return
  const dx = event.clientX - pointer.x
  const dy = event.clientY - pointer.y
  if (!dragging.value && Math.hypot(dx, dy) < 6) return
  dragging.value = true
  suppressClick = true
  dockPosition.value = {
    left: clamp(pointer.left + dx, 0, window.innerWidth - launcher.value.offsetWidth),
    top: clamp(pointer.top + dy, 0, window.innerHeight - launcher.value.offsetHeight),
  }
  void nextTick(positionPanel)
}

function endDrag(event: PointerEvent) {
  if (!pointer || pointer.id !== event.pointerId) return
  pointer = null
  dragging.value = false
}

function toggleAssistant() {
  if (suppressClick) {
    suppressClick = false
    return
  }
  emit('update:open', !props.open)
}

watch(
  () => props.open,
  value => {
    if (value) {
      everOpened.value = true
      void nextTick(() => {
        positionPanel()
        closeButton.value?.focus()
      })
    }
  },
)

function close() {
  emit('update:open', false)
  void nextTick(() => launcher.value?.focus())
}

function navigate(view: 'score-rank' | 'plan' | 'library' | 'schools' | 'login' | 'register') {
  emit('navigate', view)
}

function onEscape(event: KeyboardEvent) {
  if (event.key === 'Escape' && props.open) close()
}

onMounted(() => {
  document.addEventListener('keydown', onEscape)
  window.addEventListener('resize', resizeDock)
})

onBeforeUnmount(() => {
  document.removeEventListener('keydown', onEscape)
  window.removeEventListener('resize', resizeDock)
})
</script>

<template>
  <div
    class="assistant-dock"
    :style="
      dockPosition
        ? { left: dockPosition.left + 'px', top: dockPosition.top + 'px', right: 'auto', bottom: 'auto' }
        : undefined
    "
  >
    <section
      v-if="everOpened"
      v-show="open"
      id="floating-assistant-panel"
      ref="panel"
      class="assistant-panel"
      :style="panelPosition ? { left: panelPosition.left + 'px', top: panelPosition.top + 'px' } : undefined"
      role="dialog"
      aria-labelledby="floating-assistant-title"
    >
      <header class="assistant-panel-heading">
        <span class="assistant-heading-avatar">
          <img src="/images/portal/volunteer-assistant-v1.png" alt="" draggable="false" />
        </span>
        <span class="assistant-heading-copy">
          <strong id="floating-assistant-title">小志 · AI 志愿助手</strong>
          <small>院校 · 专业 · 位次快速咨询</small>
        </span>
        <button
          ref="closeButton"
          class="assistant-close"
          type="button"
          aria-label="关闭志愿助手"
          @click="close"
        >
          ×
        </button>
      </header>
      <AiAnalysis compact @home="close" @navigate="navigate" />
    </section>

    <button
      ref="launcher"
      type="button"
      class="assistant-launcher"
      :class="{ 'is-dragging': dragging, 'is-open': open }"
      :aria-expanded="open"
      aria-controls="floating-assistant-panel"
      :aria-label="open ? '收起志愿助手' : '打开志愿助手'"
      @dragstart.prevent
      @pointerdown="startDrag"
      @pointermove="moveDrag"
      @pointerup="endDrag"
      @pointercancel="endDrag"
      @click="toggleAssistant"
    >
      <span class="assistant-portrait">
        <span class="assistant-sparkle assistant-sparkle-one" aria-hidden="true">✦</span>
        <span class="assistant-sparkle assistant-sparkle-two" aria-hidden="true">✧</span>
        <img src="/images/portal/volunteer-assistant-v1.png" alt="" draggable="false" />
      </span>
      <span class="assistant-launcher-label">
        问小志 <span aria-hidden="true">✦</span>
      </span>
    </button>
  </div>
</template>

<style scoped>
.assistant-dock {
  position: fixed;
  right: 22px;
  bottom: 20px;
  z-index: 88;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 10px;
}

.assistant-launcher {
  position: relative;
  display: grid;
  justify-items: center;
  gap: 0;
  width: 96px;
  padding: 0 0 4px;
  border: 0;
  background: transparent;
  cursor: grab;
  touch-action: none;
  user-select: none;
  filter: drop-shadow(0 8px 18px rgba(8, 15, 32, 0.34));
}

.assistant-launcher:active {
  cursor: grabbing;
}

.assistant-portrait {
  position: relative;
  display: grid;
  place-items: end center;
  width: 90px;
  height: 100px;
  border-radius: 48% 48% 40% 40%;
  background: radial-gradient(ellipse at 50% 72%, rgba(219, 234, 254, 0.92) 0, rgba(147, 197, 253, 0.38) 48%, transparent 72%);
}

.assistant-portrait img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: contain;
  transform-origin: 50% 90%;
  animation: assistant-idle 4.8s ease-in-out infinite;
}

.assistant-launcher:hover .assistant-portrait img {
  animation: assistant-greet 1.1s ease-in-out infinite;
}

.assistant-launcher.is-dragging .assistant-portrait img,
.assistant-launcher.is-open .assistant-portrait img {
  animation-play-state: paused;
}

.assistant-sparkle {
  position: absolute;
  z-index: 1;
  color: #93C5FD;
  text-shadow: 0 0 10px rgba(96, 165, 250, 0.9);
  pointer-events: none;
  animation: assistant-sparkle 3.6s ease-in-out infinite;
}

.assistant-sparkle-one {
  top: 15%;
  right: 0;
  font-size: 13px;
}

.assistant-sparkle-two {
  top: 39%;
  left: 1%;
  font-size: 11px;
  animation-delay: 1.4s;
}

@keyframes assistant-idle {
  0%, 100% { transform: translateY(0) rotate(0); }
  25% { transform: translateY(-4px) rotate(-2deg); }
  50% { transform: translateY(-1px) rotate(1.5deg); }
  75% { transform: translateY(-5px) rotate(2deg); }
}

@keyframes assistant-greet {
  0%, 100% { transform: translateY(-3px) rotate(-3deg); }
  50% { transform: translateY(-6px) rotate(3deg); }
}

@keyframes assistant-sparkle {
  0%, 100% { opacity: 0.35; transform: scale(0.8); }
  50% { opacity: 1; transform: scale(1.12); }
}

.assistant-launcher-label {
  position: relative;
  margin-top: -8px;
  padding: 5px 14px;
  color: #FFFFFF;
  background: rgba(11, 18, 32, 0.90);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border: 1px solid rgba(111, 168, 255, 0.42);
  border-radius: 999px;
  font-size: 12px;
  line-height: 1.25;
  font-weight: 600;
  white-space: nowrap;
  box-shadow: 0 6px 18px rgba(5, 10, 24, 0.36);
}

.assistant-launcher-label span {
  color: #6FA8FF;
}

.assistant-panel {
  position: fixed;
  right: 16px;
  bottom: 148px;
  display: flex;
  flex-direction: column;
  width: min(430px, calc(100vw - 28px));
  height: min(670px, calc(100dvh - 170px));
  min-height: 320px;
  overflow: hidden;
  background: #0B1220;
  border: 1px solid rgba(111, 168, 255, 0.24);
  border-radius: 20px;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.12),
    0 28px 68px rgba(3, 7, 18, 0.56);
}

.assistant-panel-heading {
  display: flex;
  flex: none;
  align-items: center;
  gap: 11px;
  padding: 11px 15px;
  min-height: 60px;
  background: linear-gradient(125deg, #0E172A, #162442 65%, #1E294B);
  border-bottom: 1px solid rgba(255, 255, 255, 0.10);
}

.assistant-heading-avatar {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  overflow: hidden;
  border: 1px solid rgba(111, 168, 255, 0.38);
  border-radius: 50%;
  background: #1E293B;
}

.assistant-heading-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center 17%;
  transform: scale(1.35);
}

.assistant-heading-copy {
  display: grid;
  flex: 1;
  gap: 2px;
  color: #FFFFFF;
}

.assistant-heading-copy strong {
  font-size: 14px;
  font-weight: 700;
}

.assistant-heading-copy small {
  color: rgba(203, 213, 225, 0.78);
  font-size: 11px;
}

.assistant-close {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.06);
  color: #F1F5F9;
  font-size: 20px;
  line-height: 1;
  cursor: pointer;
}

.assistant-close:hover {
  background: rgba(255, 255, 255, 0.14);
}

@media (max-width: 560px) {
  .assistant-dock {
    right: 12px;
    bottom: 12px;
    gap: 7px;
  }
  .assistant-launcher {
    width: 78px;
  }
  .assistant-portrait {
    width: 74px;
    height: 78px;
  }
  .assistant-launcher-label {
    font-size: 11px;
    padding: 4px 10px;
  }
  .assistant-panel {
    height: min(620px, calc(100dvh - 125px));
  }
}

@media (prefers-reduced-motion: reduce) {
  .assistant-portrait img,
  .assistant-launcher:hover .assistant-portrait img,
  .assistant-sparkle {
    animation: none;
    transform: none;
  }
}
</style>
