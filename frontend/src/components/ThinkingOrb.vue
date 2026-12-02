<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

withDefaults(defineProps<{ message?: string }>(), { message: '正在分析问题' })

const canvas = ref<HTMLCanvasElement | null>(null)
let frame = 0
let media: MediaQueryList | undefined
const points: { x: number; y: number; z: number; seed: number }[] = []
for (let ring = 0; ring < 16; ring++) {
  const y = 1 - (ring + .5) / 8
  const radius = Math.sqrt(1 - y * y)
  const count = Math.max(4, Math.round(30 * radius))
  for (let i = 0; i < count; i++) {
    const a = i / count * Math.PI * 2 + ring * .35
    points.push({ x: Math.cos(a) * radius, y, z: Math.sin(a) * radius, seed: i * .47 + ring })
  }
}
let started = 0
function draw(now: number) {
  const el = canvas.value
  const ctx = el?.getContext('2d')
  if (!el || !ctx) return
  if (!started) started = now
  const time = media?.matches ? 0 : (now - started) / 1000
  const dpr = Math.min(window.devicePixelRatio || 1, 2)
  if (el.width !== Math.round(180 * dpr)) {
    el.width = Math.round(180 * dpr)
    el.height = Math.round(180 * dpr)
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, 180, 180)
  const yaw = time * .55, cy = Math.cos(yaw), sy = Math.sin(yaw)
  const projected = points.map(point => {
    const x = point.x * cy + point.z * sy
    const z = -point.x * sy + point.z * cy
    const y = point.y * .94 - z * .34
    const depth = point.y * .34 + z * .94
    const perspective = 2.8 / (2.8 - depth)
    const wave = Math.max(0, Math.sin(point.seed + time * 2.1))
    return { x: 90 + x * 49 * perspective, y: 90 - y * 49 * perspective, depth, wave, perspective }
  }).sort((a, b) => a.depth - b.depth)
  for (const p of projected) {
    const opacity = Math.max(.12, Math.min(.85, .28 + p.depth * .22 + p.wave * .32))
    ctx.beginPath()
    ctx.fillStyle = `rgba(48, 135, 198, ${opacity})`
    ctx.arc(p.x, p.y, (1.1 + p.wave * .6) * p.perspective, 0, Math.PI * 2)
    ctx.fill()
  }
  if (!document.hidden && !media?.matches) frame = requestAnimationFrame(draw)
}
function refresh() {
  cancelAnimationFrame(frame)
  if (!document.hidden) frame = requestAnimationFrame(draw)
}
onMounted(() => {
  media = matchMedia('(prefers-reduced-motion: reduce)')
  media.addEventListener('change', refresh)
  document.addEventListener('visibilitychange', refresh)
  refresh()
})
onBeforeUnmount(() => {
  cancelAnimationFrame(frame)
  media?.removeEventListener('change', refresh)
  document.removeEventListener('visibilitychange', refresh)
})
</script>

<template>
  <div class="thinking-orb" role="status">
    <div class="orb-halo" aria-hidden="true"></div>
    <canvas ref="canvas" class="orb-canvas" aria-hidden="true"></canvas>
    <div class="orb-caption">{{ message }}<span aria-hidden="true"><i></i><i></i><i></i></span></div>
  </div>
</template>

<style scoped>
.thinking-orb { align-self: center; position: relative; width: 180px; display: grid; justify-items: center; margin: 10px auto 14px; color: #48799a; }
.orb-halo { position: absolute; top: 23px; width: 132px; height: 132px; border-radius: 50%; background: radial-gradient(circle, #a8dce52e, #9acbfa20 45%, transparent 72%); filter: blur(8px); }
.orb-canvas { width: 180px; height: 180px; position: relative; }
.orb-caption { display: flex; align-items: center; gap: 7px; margin-top: -13px; font-size: 12px; font-weight: 600; letter-spacing: .03em; }
.orb-caption span { display: inline-flex; gap: 3px; }
.orb-caption i { width: 4px; height: 4px; border-radius: 50%; background: #6ba9d1; animation: orb-dot 1.2s ease-in-out infinite; }
.orb-caption i:nth-child(2) { animation-delay: .16s; }
.orb-caption i:nth-child(3) { animation-delay: .32s; }
@keyframes orb-dot { 0%, 80%, 100% { opacity: .25; } 40% { opacity: 1; } }
@media (prefers-reduced-motion: reduce) { .orb-caption i { animation: none; opacity: .8; } }
</style>

<style>
html[data-user-theme="dark"] .thinking-orb { color: #b8ddf4; }
</style>
