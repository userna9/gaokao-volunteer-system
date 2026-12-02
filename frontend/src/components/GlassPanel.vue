<script setup lang="ts">
import { ref } from 'vue'

const props = withDefaults(defineProps<{
  tag?: string
  tone?: 'dark' | 'light'
  padding?: 'none' | 'sm' | 'md' | 'lg'
  interactive?: boolean
}>(), {
  tag: 'div',
  tone: 'dark',
  padding: 'md',
  interactive: false,
})

const rootEl = ref<HTMLElement | null>(null)
let rafId: number | null = null

function onMouseMove(event: MouseEvent) {
  if (!props.interactive || !rootEl.value) return
  const rect = rootEl.value.getBoundingClientRect()
  const x = ((event.clientX - rect.left) / rect.width) * 100
  const y = ((event.clientY - rect.top) / rect.height) * 100
  if (rafId !== null) cancelAnimationFrame(rafId)
  rafId = requestAnimationFrame(() => {
    rafId = null
    rootEl.value?.style.setProperty('--gp-x', `${x.toFixed(1)}%`)
    rootEl.value?.style.setProperty('--gp-y', `${y.toFixed(1)}%`)
  })
}
</script>

<template>
  <component
    :is="tag"
    ref="rootEl"
    class="ds-glass-panel"
    :class="[`is-${tone}`, `pad-${padding}`, { 'is-interactive': interactive }]"
    @mousemove="onMouseMove"
  >
    <slot />
  </component>
</template>

<style scoped>
.ds-glass-panel {
  --gp-x: 30%;
  --gp-y: 0%;
  position: relative;
  border-radius: var(--ds-r-md);
  backdrop-filter: blur(24px) saturate(165%);
  -webkit-backdrop-filter: blur(24px) saturate(165%);
}

.ds-glass-panel.is-dark {
  background:
    radial-gradient(circle 280px at var(--gp-x) var(--gp-y), rgba(111, 168, 255, 0.09), transparent 70%),
    rgba(13, 20, 36, 0.72);
  border: 1px solid rgba(255, 255, 255, 0.12);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.10),
    0 20px 48px rgba(3, 7, 18, 0.36);
  color: var(--ds-text-dark);
}

.ds-glass-panel.is-light {
  background: rgba(255, 255, 255, 0.80);
  border: 1px solid rgba(255, 255, 255, 0.75);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.9),
    0 16px 40px rgba(15, 23, 42, 0.08);
  color: var(--ds-ink);
}

.pad-none { padding: 0; }
.pad-sm { padding: 14px 16px; }
.pad-md { padding: 22px 24px; }
.pad-lg { padding: 28px 32px; }
</style>
