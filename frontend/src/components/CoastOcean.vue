<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps<{ image: HTMLImageElement | null }>()
const canvas = ref<HTMLCanvasElement | null>(null)
const active = ref(false)
let observer: IntersectionObserver | null = null
let resizeObserver: ResizeObserver | null = null
let media: MediaQueryList | null = null
let animationFrame = 0
let visible = false
let lastFrame = 0
let origin = 0
let buffer: HTMLCanvasElement | null = null
let waterPath: Path2D | null = null
let waterTop = 0

// Trace open water on the 1280 × 427 reference, inset from the rocks and plants.
const waterContour = [
  [0, 223], [914, 223], [941, 251], [1034, 259], [1145, 263],
  [1151, 275], [1121, 296], [1071, 293], [1039, 315],
  [990, 329], [940, 342], [904, 368], [876, 382],
  [832, 379], [770, 380], [710, 383], [640, 394], [580, 397],
  [513, 408], [446, 406], [408, 392], [372, 352], [338, 348],
  [309, 351], [267, 343], [213, 330], [181, 313], [146, 290],
  [120, 297], [96, 285], [56, 261], [20, 254], [0, 249],
] as const

function prepareImage() {
  const element = canvas.value
  const image = props.image
  if (!element || !image?.naturalWidth) return
  const bounds = element.getBoundingClientRect()
  if (!bounds.width || !bounds.height) return
  const scale = Math.min(1, 1200 / bounds.width)
  const width = Math.max(1, Math.round(bounds.width * scale))
  const height = Math.max(1, Math.round(bounds.height * scale))
  element.width = width
  element.height = height
  const source = document.createElement('canvas')
  source.width = width
  source.height = height
  const ctx = source.getContext('2d')
  if (!ctx) return
  const cover = Math.max(width / image.naturalWidth, height / image.naturalHeight)
  const drawWidth = image.naturalWidth * cover
  const drawHeight = image.naturalHeight * cover
  const left = (width - drawWidth) / 2
  const top = (height - drawHeight) * .56
  ctx.drawImage(image, left, top, drawWidth, drawHeight)

  const path = new Path2D()
  waterContour.forEach(([x, y], index) => {
    const canvasX = left + x / 1280 * drawWidth
    const canvasY = top + y / 427 * drawHeight
    if (index === 0) path.moveTo(canvasX, canvasY)
    else path.lineTo(canvasX, canvasY)
  })
  path.closePath()
  waterTop = Math.max(0, Math.floor(top + 223 / 427 * drawHeight))
  waterPath = path
  buffer = source
}

function paint(now: number) {
  const element = canvas.value
  const ctx = element?.getContext('2d')
  if (!active.value || !element || !ctx || !buffer || !waterPath) return
  animationFrame = requestAnimationFrame(paint)
  if (now - lastFrame < 33) return
  lastFrame = now
  if (!origin) origin = now
  const time = (now - origin) / 1000
  const width = element.width
  const height = element.height
  const strip = Math.max(3, Math.round(height / 115))
  ctx.clearRect(0, 0, width, height)
  ctx.save()
  ctx.clip(waterPath)
  for (let y = waterTop; y < height; y += strip) {
    const size = Math.min(strip, height - y)
    const depth = y / height
    const horizontal = (Math.sin(y * .055 + time * 1.8) * 6 + Math.sin(y * .025 - time * 1.1) * 4) * depth * width / 1100
    const vertical = Math.sin(y * .045 - time * 1.5) * 2 * depth
    const sourceY = Math.max(0, Math.min(height - size, y + vertical))
    ctx.drawImage(buffer, 0, sourceY, width, size, horizontal, y, width, size + .5)
  }
  // Moving highlights follow the existing wave bands instead of covering the whole image.
  ctx.lineCap = 'round'
  for (let i = 0; i < 8; i++) {
    const depth = .62 + (i % 4) * .065
    const y = height * depth + Math.sin(time * 1.3 + i) * height * .008
    const x = ((time * (14 + i * 2) * width / 1100 + i * width * .31) % (width + 180)) - 90
    const length = width * (.055 + (i % 3) * .025)
    ctx.strokeStyle = `rgba(255, 255, 255, ${.11 + (i % 3) * .025})`
    ctx.lineWidth = Math.max(1, height * .005)
    ctx.beginPath()
    ctx.moveTo(x, y)
    ctx.bezierCurveTo(x + length * .28, y - height * .012, x + length * .64, y + height * .008, x + length, y - height * .004)
    ctx.stroke()
  }
  ctx.restore()
}

function syncAnimation() {
  const image = props.image
  const shouldRun = visible && image?.complete && image.naturalWidth > 0 && !media?.matches && !document.hidden
  if (shouldRun) {
    if (!buffer) prepareImage()
    if (!buffer || active.value) return
    active.value = true
    origin = 0
    lastFrame = 0
    animationFrame = requestAnimationFrame(paint)
  } else if (!shouldRun && active.value) {
    active.value = false
    cancelAnimationFrame(animationFrame)
    animationFrame = 0
  }
}

watch(() => props.image, (image, _, onCleanup) => {
  buffer = null
  image?.addEventListener('load', syncAnimation)
  onCleanup(() => image?.removeEventListener('load', syncAnimation))
  syncAnimation()
})

onMounted(() => {
  const element = canvas.value
  if (!element) return
  media = window.matchMedia('(prefers-reduced-motion: reduce)')
  media.addEventListener('change', syncAnimation)
  document.addEventListener('visibilitychange', syncAnimation)
  if ('ResizeObserver' in window) {
    resizeObserver = new ResizeObserver(() => {
      buffer = null
      syncAnimation()
    })
    resizeObserver.observe(element)
  }
  if ('IntersectionObserver' in window) {
    observer = new IntersectionObserver(entries => {
      visible = entries.some(entry => entry.isIntersecting)
      syncAnimation()
    }, { threshold: .01 })
    observer.observe(element)
  } else {
    visible = true
    syncAnimation()
  }
})

onBeforeUnmount(() => {
  active.value = false
  cancelAnimationFrame(animationFrame)
  observer?.disconnect()
  resizeObserver?.disconnect()
  media?.removeEventListener('change', syncAnimation)
  document.removeEventListener('visibilitychange', syncAnimation)
  buffer = null
  waterPath = null
})
</script>

<template>
  <canvas ref="canvas" class="ocean-motion" :data-active="active" aria-hidden="true"></canvas>
</template>

<style scoped>
.ocean-motion { position:absolute; inset:0; display:block; width:100%; height:100%; pointer-events:none; opacity:.74; }
@media (prefers-reduced-motion:reduce) { .ocean-motion { display:none; } }
</style>
