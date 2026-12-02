<script setup lang="ts">
import { computed } from 'vue'
import ResearchIcon from './ResearchIcon.vue'

type Variant = 'query' | 'locate' | 'next' | 'back' | 'generate' | 'preview' | 'download' | 'external' | 'refresh' | 'quiet' | 'browse' | 'outline'

const props = withDefaults(defineProps<{
  variant?: Variant
  icon?: string
  href?: string
  type?: 'button' | 'submit' | 'reset'
  busy?: boolean
  disabled?: boolean
  small?: boolean
}>(), { variant: 'query', type: 'button', busy: false, disabled: false, small: false })

const icons: Record<Variant, string> = {
  query: 'search', locate: 'target', next: 'next', back: 'back', generate: 'spark',
  preview: 'eye', download: 'download', external: 'external', refresh: 'refresh',
  quiet: 'close', browse: 'folder', outline: 'layers',
}
const actionIcon = computed(() => props.icon || icons[props.variant])
const inactive = computed(() => props.busy || props.disabled)

function preventInactiveLink(event: MouseEvent) {
  if (props.href && inactive.value) {
    event.preventDefault()
    event.stopImmediatePropagation()
  }
}
</script>

<template>
  <component
    :is="href ? 'a' : 'button'"
    :href="href"
    :type="href ? undefined : type"
    :disabled="href ? undefined : inactive"
    :aria-disabled="href && inactive ? true : undefined"
    :aria-busy="busy || undefined"
    class="research-action"
    :class="[`action-${variant}`, { 'is-busy': busy, 'is-small': small, 'button-press': ['query', 'locate', 'generate'].includes(variant) }]"
    @click="preventInactiveLink"
  >
    <span class="action-icon" aria-hidden="true"><i v-if="busy" class="action-spinner"></i><ResearchIcon v-else :name="actionIcon" /></span>
    <span class="action-label"><slot /></span>
  </component>
</template>

<style scoped>
.research-action {
  position: relative;
  isolation: isolate;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  gap: 9px;
  min-height: 44px;
  padding: 11px 18px;
  border: 1px solid transparent;
  border-radius: 11px;
  background: var(--rw-surface, #fff);
  color: var(--rw-ink, #183347);
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.3;
  text-decoration: none;
  white-space: nowrap;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition: background .2s, border-color .2s, box-shadow .2s, transform .18s;
}
.research-action::after { content: none; }
.research-action.is-small { min-height: 36px; padding: 8px 12px; font-size: 12px; }
.action-icon { display: inline-grid; place-items: center; width: 18px; height: 18px; flex: none; transition: transform .25s cubic-bezier(.22,1,.36,1); }
.action-icon svg { display: block; width: 100%; height: 100%; }
.action-label { position: relative; }
.research-action:focus-visible { outline: 2px solid var(--rw-accent, #2869b7); outline-offset: 4px; }
.research-action:active:not(:disabled):not([aria-disabled='true']) { transform: translateY(1px); }
.research-action:is(:disabled, [aria-disabled='true']) { opacity: .48; cursor: not-allowed; }
.research-action.is-busy { opacity: .78; cursor: progress; }
.action-spinner { width: 15px; height: 15px; border: 1.5px solid currentColor; border-right-color: transparent; border-radius: 50%; animation: research-action-spin .75s linear infinite; }

/* Data queries: one quiet, solid action with an immediate working state. */
.action-query { min-width: 142px; background: var(--rw-accent, #2869b7); color: #fff; }
.action-query.is-small { min-width: 126px; }
.action-locate { min-width: 144px; background: var(--rw-wash, #eaf2f9); border-color: var(--rw-accent, #2869b7); color: var(--rw-accent, #2869b7); border-radius: 999px; }

/* Documents stay light: previews underline, downloads have a separate icon. */
.action-preview,.action-quiet { min-height: 36px; padding: 8px 4px; border: 0; border-radius: 4px; background: transparent; color: var(--rw-accent, #2869b7); font-size: 12px; }
.action-preview .action-label::after,.action-quiet .action-label::after { content: ''; position: absolute; left: 0; bottom: -4px; width: 100%; height: 1px; background: currentColor; transform: scaleX(0); transform-origin: left; transition: transform .22s; }
.action-download { border-radius: 8px; background: var(--rw-wash, #eaf2f9); color: var(--rw-accent, #2869b7); }
.action-download .action-icon { overflow: hidden; }
.action-external,.action-outline { border-color: var(--rw-border, #dee7ed); border-radius: 8px; background: transparent; }
.action-external .action-icon { order: 2; width: 15px; height: 15px; }
.action-refresh { background: var(--rw-bg, #f4f7fa); border-radius: 9px; color: var(--rw-muted, #647d8e); }

/* Stepped decisions: direction is carried by the inset arrow. */
.action-next { min-width: 128px; justify-content: space-between; gap: 25px; padding: 7px 8px 7px 17px; border-color: var(--rw-border, #dee7ed); border-radius: 13px; }
.action-next .action-icon { order: 2; width: 30px; height: 30px; padding: 7px; box-sizing: border-box; border-radius: 8px; background: var(--rw-wash, #eaf2f9); color: var(--rw-accent, #2869b7); }
.action-back { background: transparent; padding-left: 4px; color: var(--rw-muted, #647d8e); }
.action-browse { border-radius: 999px; background: var(--rw-ink, #183347); color: var(--rw-surface, #fff); padding-inline: 20px; }
.action-generate { min-width: 214px; background: #223f61; color: #fff; border-radius: 14px; font-size: 14px; font-weight: 500; letter-spacing: .02em; box-shadow: 0 4px 10px #12345112; }

@media (hover: hover) {
  .action-browse:not(:disabled):not([aria-disabled='true']):hover { box-shadow: 0 5px 13px #244b7625; filter: brightness(1.07); }
  .action-locate:not(:disabled):hover { background: var(--rw-surface, #fff); }
  .research-action:is(.action-preview,.action-quiet):not(:disabled):hover .action-label::after { transform: scaleX(1); }
  .action-download:not([aria-disabled='true']):hover svg { animation: research-download .4s ease both; }
  .action-external:hover .action-icon { transform: translate(2px,-2px); }
  .research-action:is(.action-external,.action-outline):hover { border-color: var(--rw-accent, #2869b7); background: var(--rw-wash, #eaf2f9); }
  .action-refresh:not(:disabled):hover .action-icon { transform: rotate(90deg); }
  .action-refresh:not(:disabled):hover { color: var(--rw-ink, #183347); background: var(--rw-wash, #eaf2f9); }
  .action-next:not(:disabled):hover { border-color: var(--rw-accent, #2869b7); }
  .action-next:not(:disabled):hover .action-icon { transform: translateX(3px); }
  .action-back:not(:disabled):hover .action-icon { transform: translateX(-3px); }
}

html[data-user-theme='dark'] .action-query { color: #112b41; }
html[data-user-theme='dark'] .action-generate { background: #294a70; }
@keyframes research-action-spin { to { transform: rotate(360deg); } }
@keyframes research-download { 45% { transform: translateY(16px); opacity: 0; } 46% { transform: translateY(-14px); opacity: 0; } 100% { transform: none; opacity: 1; } }
@media (prefers-reduced-motion: reduce) {
  .research-action,.action-icon,.action-label::after { transition: none; }
  .research-action .action-icon,.research-action svg,.research-action::before { animation: none !important; transform: none !important; }
  .action-spinner { animation-duration: 1.5s; }
}
@media (forced-colors: active) {
  .research-action { border: 1px solid ButtonText; }
}
</style>
