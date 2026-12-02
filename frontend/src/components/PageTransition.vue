<script setup lang="ts">
defineProps<{
  routeKey: string
  animate: boolean
  motion: string
}>()

function deactivate(element: Element) {
  if (element instanceof HTMLElement) element.inert = true
}
</script>

<template>
  <div class="ds-page-viewport" :data-route-motion="motion">
    <Transition name="ds-page-fade" :css="animate" @before-leave="deactivate">
      <div :key="routeKey" class="ds-page-stage">
        <slot />
      </div>
    </Transition>
  </div>
</template>

<style>
.ds-page-viewport,
.ds-page-stage {
  flex: 1 0 auto;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.ds-page-viewport {
  position: relative;
}

.ds-page-viewport:has(.ds-page-fade-enter-active, .ds-page-fade-leave-active) {
  overflow: clip;
}

:where(html[data-page-transition], .ds-page-viewport) {
  --page-enter-duration: 260ms;
  --page-exit-duration: 150ms;
  --page-enter-x: 0px;
  --page-enter-y: 10px;
  --page-enter-scale: 1;
  --page-ease: cubic-bezier(.22, .75, .24, 1);
}

:where(html[data-page-transition="editorial"], .ds-page-viewport[data-route-motion="editorial"]) {
  --page-enter-duration: 360ms;
  --page-exit-duration: 200ms;
  --page-enter-y: 20px;
  --page-enter-scale: 1.015;
}

:where(
  html:is([data-page-transition="detail"], [data-page-transition="detail-back"]),
  .ds-page-viewport:is([data-route-motion="detail"], [data-route-motion="detail-back"])
) {
  --page-enter-duration: 300ms;
  --page-exit-duration: 170ms;
  --page-enter-x: 16px;
  --page-enter-y: 0px;
}

:where(html[data-page-transition="detail-back"], .ds-page-viewport[data-route-motion="detail-back"]) {
  --page-enter-x: -16px;
}

@media (max-width: 700px) {
  :where(html[data-page-transition], .ds-page-viewport) {
    --page-distance: .65;
  }
}

.ds-page-fade-enter-active {
  position: relative;
  z-index: 1;
  animation: portal-page-enter var(--page-enter-duration) var(--page-ease) both;
}

.ds-page-fade-leave-active {
  position: absolute;
  inset: 0 0 auto;
  pointer-events: none;
  animation: portal-page-exit var(--page-exit-duration) ease-in both;
}

@keyframes portal-page-enter {
  from {
    opacity: 0;
    transform: translate3d(
      calc(var(--page-enter-x) * var(--page-distance, 1)),
      calc(var(--page-enter-y) * var(--page-distance, 1)), 0
    ) scale(var(--page-enter-scale));
  }
}

@keyframes portal-page-exit {
  to {
    opacity: 0;
    transform: translate3d(
      calc(var(--page-enter-x) * var(--page-distance, 1) * -.35),
      calc(var(--page-enter-y) * var(--page-distance, 1) * -.35), 0
    );
  }
}

html[data-page-transition] .portal-header {
  view-transition-name: portal-navigation;
}

html[data-page-transition]::view-transition {
  pointer-events: none;
}

html[data-page-transition]::view-transition-group(root),
html[data-page-transition]::view-transition-group(portal-navigation),
html[data-page-transition]::view-transition-new(portal-navigation) {
  animation: none;
}

html[data-page-transition]::view-transition-old(portal-navigation) {
  display: none;
}

html[data-page-transition]::view-transition-old(root),
html[data-page-transition]::view-transition-new(root) {
  mix-blend-mode: normal;
}

html[data-page-transition]::view-transition-old(root) {
  animation: portal-page-exit var(--page-exit-duration) ease-in both;
}

html[data-page-transition]::view-transition-new(root) {
  animation: portal-page-enter var(--page-enter-duration) var(--page-ease) both;
}

@media (prefers-reduced-motion: reduce) {
  html[data-page-transition]::view-transition-old(root),
  html[data-page-transition]::view-transition-new(root),
  .ds-page-fade-enter-active,
  .ds-page-fade-leave-active {
    animation: none;
  }
}
</style>
