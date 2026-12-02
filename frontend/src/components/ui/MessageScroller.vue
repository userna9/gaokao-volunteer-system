<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'
import type { ChatMessage } from '../../ai-types'
const props = defineProps<{ messages: ChatMessage[]; resetKey: string }>()
const viewport = ref<HTMLElement | null>(null)
const content = ref<HTMLElement | null>(null)
const entries = new Map<number, HTMLElement>()
const active = ref<number | null>(null)
const visible = ref<number[]>([])
const hovered = ref<number | null>(null)
const tooltipTop = ref(20)
const followLatest = ref(true)
const tooltipId = useId()
const userMessages = computed(() => props.messages.map((message, index) => ({ ...message, index })).filter(message => message.role === 'user'))
const hoveredMessage = computed(() => hovered.value === null ? null : userMessages.value[hovered.value])
let observer: ResizeObserver | undefined
let frame = 0
let jumping = false
let jumpTimer: ReturnType<typeof setTimeout> | undefined
function measure() {
  const el = viewport.value
  if (!el) return
  const bounds = el.getBoundingClientRect()
  const center = bounds.top + el.clientHeight / 2
  const ids: number[] = []
  let nearest: number | null = null
  let distance = Infinity
  for (const message of userMessages.value) {
    const rect = entries.get(message.index)?.getBoundingClientRect()
    if (!rect) continue
    if (rect.bottom > bounds.top && rect.top < bounds.bottom) ids.push(message.index)
    const delta = Math.abs(rect.top + rect.height / 2 - center)
    if (delta < distance) { nearest = message.index; distance = delta }
  }
  active.value = nearest
  visible.value = ids
}
function scheduleMeasure() { cancelAnimationFrame(frame); frame = requestAnimationFrame(measure) }
function onScroll() {
  const el = viewport.value
  if (el && !jumping) followLatest.value = el.scrollHeight - el.scrollTop - el.clientHeight < 70
  scheduleMeasure()
}
async function scrollToLatest(force = false) {
  if (force) { jumping = false; clearTimeout(jumpTimer) }
  await nextTick()
  const el = viewport.value
  if (el && (force || followLatest.value)) {
    el.scrollTop = el.scrollHeight
    followLatest.value = true
  }
  scheduleMeasure()
}
function jump(index: number) {
  const el = viewport.value, target = entries.get(index)
  if (!el || !target) return
  followLatest.value = false
  jumping = true
  clearTimeout(jumpTimer)
  jumpTimer = setTimeout(() => { jumping = false }, 800)
  const top = el.scrollTop + target.getBoundingClientRect().top - el.getBoundingClientRect().top - 22
  el.scrollTo({ top, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  active.value = index
}
function preview(order: number, event: Event) {
  hovered.value = order
  const button = event.currentTarget as HTMLElement
  const root = viewport.value?.parentElement
  if (root) tooltipTop.value = Math.max(12, Math.min(root.clientHeight - 135, button.getBoundingClientRect().top - root.getBoundingClientRect().top - 16))
}
function scale(order: number) {
  const distance = hovered.value === null ? -1 : Math.abs(order - hovered.value)
  return `scale(${[2.8, 2.15, 1.55, 1.2][distance] ?? 1}, ${[1.4, 1.22, 1.1, 1.04][distance] ?? 1})`
}
watch(() => props.resetKey, () => { followLatest.value = true; hovered.value = null; active.value = null })
watch(() => props.messages.length, async () => { await scrollToLatest(); scheduleMeasure() })
onMounted(async () => {
  await nextTick()
  observer = new ResizeObserver(() => { if (followLatest.value) void scrollToLatest(); else scheduleMeasure() })
  if (viewport.value) observer.observe(viewport.value)
  if (content.value) observer.observe(content.value)
  void scrollToLatest(true)
})
onBeforeUnmount(() => { observer?.disconnect(); cancelAnimationFrame(frame); clearTimeout(jumpTimer) })
defineExpose({ scrollToLatest })
</script>
<template>
  <section class="message-scroller" aria-label="对话与历史提问定位">
    <nav v-if="userMessages.length" class="message-map" aria-label="历史提问定位" @pointerleave="hovered = null" @keydown.esc="hovered = null">
      <button v-for="(message, order) in userMessages" :key="message.index" type="button" class="message-map-tick" :class="{ 'is-active': active === message.index, 'is-visible': visible.includes(message.index) }" :aria-current="active === message.index ? 'true' : undefined" :aria-label="`跳转到第${order + 1}条提问：${message.content}`" :aria-describedby="hovered === order ? tooltipId : undefined" @click="jump(message.index)" @pointerenter="preview(order, $event)" @focus="preview(order, $event)" @blur="hovered = null">
        <span aria-hidden="true" :style="{ transform: scale(order) }"></span>
      </button>
    </nav>
    <Transition name="map-preview">
      <div v-if="hoveredMessage" :id="tooltipId" class="message-map-preview" :style="{ top: `${tooltipTop}px` }" role="tooltip"><small>第 {{ hovered! + 1 }} 条提问</small><p>{{ hoveredMessage.content }}</p></div>
    </Transition>
    <div ref="viewport" class="message-viewport" role="log" aria-label="对话记录" aria-live="polite" @scroll.passive="onScroll">
      <div ref="content" class="message-content">
        <div v-for="(message, index) in messages" :key="index" :ref="el => { if (el) entries.set(index, el as HTMLElement); else entries.delete(index) }" class="message-entry"><slot :message="message" :index="index" /></div>
        <slot name="footer" />
      </div>
    </div>
    <button v-if="!followLatest && messages.length" type="button" class="message-latest" @click="scrollToLatest(true)">↓ 返回最新</button>
  </section>
</template>
<style scoped>
.message-scroller { position: relative; flex: 1; min-height: 0; min-width: 0; overflow: hidden; }
.message-viewport { height: 100%; overflow-y: auto; overscroll-behavior: contain; scrollbar-width: none; padding: 28px 24px 36px 60px; }
.message-viewport::-webkit-scrollbar { display: none; }
.message-content { display: flex; flex-direction: column; gap: 24px; min-width: 0; }
.message-map { position: absolute; z-index: 5; left: 13px; top: 50%; transform: translateY(-50%); max-height: calc(100% - 64px); width: 38px; display: flex; flex-direction: column; gap: 2px; overflow-y: auto; scrollbar-width: none; padding: 6px 0; }
.message-map-tick { display: flex; align-items: center; flex: none; height: 14px; width: 36px; padding: 0 0 0 3px; border: none; background: transparent; cursor: pointer; overflow: visible; }
.message-map-tick::before, .message-map-tick::after { display: none !important; }
.message-map-tick span { height: 2px; width: 10px; background: #b8c5d1; opacity: .8; border-radius: 99px; transform-origin: left; transition: transform .2s cubic-bezier(.23,1,.32,1), background .2s, opacity .2s; }
.message-map-tick.is-active span, .message-map-tick.is-visible span, .message-map-tick:hover span { background: #346aab; opacity: 1; }
.message-map-tick:focus-visible { outline: 2px solid #679ce7; outline-offset: 1px; border-radius: 3px; }
.message-map-preview { position: absolute; z-index: 6; left: 56px; width: min(260px, calc(100% - 76px)); border-radius: 12px; padding: 10px 13px; background: #3475ce; color: #fff; box-shadow: 0 8px 25px #193d6a2a; pointer-events: none; }
.message-map-preview small { font-size: 10px; opacity: .75; }
.message-map-preview p { margin: 5px 0 0; font-size: 12px; line-height: 1.65; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; overflow-wrap: anywhere; }
.message-latest { position: absolute; z-index: 4; bottom: 10px; right: 20px; border: 1px solid #d4e2ef; background: #fff; border-radius: 99px; padding: 8px 13px; color: #3b6b9b; box-shadow: 0 3px 12px #254f7d12; font-size: 12px; cursor: pointer; }
.map-preview-enter-active, .map-preview-leave-active { transition: opacity .15s, transform .15s; }
.map-preview-enter-from, .map-preview-leave-to { opacity: 0; transform: translateX(-4px); }
@media (max-width: 680px) { .message-viewport { padding: 22px 14px 30px 43px; } .message-map { left: 7px; width: 31px; } .message-map-tick { height: 18px; width: 28px; } .message-map-tick span { width: 8px; } .message-map-preview { left: 42px; } }
@media (prefers-reduced-motion: reduce) { .message-map-tick span, .map-preview-enter-active, .map-preview-leave-active { transition: none; } }
</style>

<style>
html[data-user-theme="dark"] .message-map-tick span { background: #637f9b; }
html[data-user-theme="dark"] .message-map-tick:is(.is-active,.is-visible,:hover) span { background: #c4ddf7; }
html[data-user-theme="dark"] .message-map-preview { background: #3268b1; }
html[data-user-theme="dark"] .message-latest { background: #203950; color: #dcecff; border-color: #405d77; }
</style>
