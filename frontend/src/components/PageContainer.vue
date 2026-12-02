<script setup lang="ts">
withDefaults(defineProps<{
  tag?: string
  size?: 'default' | 'wide' | 'narrow'
  padded?: boolean
}>(), {
  tag: 'div',
  size: 'default',
  padded: true,
})
</script>

<template>
  <component :is="tag" class="ds-page-container" :class="[`size-${size}`, { 'is-padded': padded }]">
    <slot />
  </component>
</template>

<style scoped>
.ds-page-container {
  width: var(--ds-container);
  margin-inline: auto;
  min-width: 0;
}

.ds-page-container.size-wide {
  width: var(--ds-container-wide);
}

.ds-page-container.size-narrow {
  width: min(1080px, calc(100% - 64px));
}

.ds-page-container.is-padded {
  padding-block: 36px 64px;
}

@media (max-width: 768px) {
  .ds-page-container.size-narrow {
    width: calc(100% - 32px);
  }
  .ds-page-container.is-padded {
    padding-block: 24px 48px;
  }
}
</style>
