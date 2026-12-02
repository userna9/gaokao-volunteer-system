<script setup lang="ts">
import { computed, ref } from 'vue'
import { DEFAULT_MAJOR_PHOTO, majorPhoto } from '../major-photos'

const props = defineProps<{
  name: unknown
  group: unknown
  priority?: boolean
  sizes?: string
}>()

const theme = computed(() => majorPhoto(props.name, props.group))
const failed = ref<string>()
const photo = computed(() => failed.value === theme.value ? DEFAULT_MAJOR_PHOTO : theme.value)

const assetRoot = '/images/majors/v1/'
const defaultSizes = '(max-width: 420px) calc(100vw - 54px), (max-width: 960px) calc(50vw - 48px), (max-width: 1360px) calc(50vw - 183px), 500px'
</script>

<template>
  <div class="major-cover" aria-hidden="true">
    <img
      :key="photo"
      :class="{ 'focus-top': photo === 'energy' }"
      :src="assetRoot + photo + '-400.webp'"
      :srcset="assetRoot + photo + '-400.webp 400w, ' + assetRoot + photo + '-800.webp 800w'"
      :sizes="sizes || defaultSizes"
      width="400"
      height="140"
      alt=""
      :loading="priority ? 'eager' : 'lazy'"
      :fetchpriority="priority ? 'high' : 'auto'"
      decoding="async"
      @error="failed = theme"
    >
  </div>
</template>

<style scoped>
.major-cover {
  height: var(--major-cover-height, clamp(102px, 8vw, 128px));
  overflow: hidden;
  border-radius: var(--major-cover-radius, 11px);
  background: var(--ds-surface-subtle);
}
.major-cover img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
  color: transparent;
}
.major-cover img.focus-top { object-position: center top; }
</style>
