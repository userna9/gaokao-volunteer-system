<script setup lang="ts">
import { ref, watch } from 'vue'
const props = defineProps<{ id: number; name: string; priority?: boolean }>()
const missing = ref(false)
const loaded = ref(false)
watch(() => props.id, () => { missing.value = false; loaded.value = false })
</script>

<template>
  <div class="school-badge">
    <span v-if="!loaded" class="school-badge-missing" :aria-hidden="!missing" :aria-label="missing ? name + '校徽暂未收录' : undefined">{{ name.slice(0, 2) }}</span>
    <img v-if="!missing" :src="`/media/schools/badges/${id}.jpg`" :alt="`${name}校徽`" width="88" height="88" :loading="priority ? 'eager' : 'lazy'" decoding="async" :class="{ loaded }" @load="loaded = true" @error="missing = true" />
  </div>
</template>

<style scoped>
.school-badge { position:relative; width:88px; height:88px; flex:none; display:grid; place-items:center; background:white; }
.school-badge img { position:absolute; inset:0; opacity:0; display:block; width:100%; height:100%; object-fit:contain; }
.school-badge img.loaded { opacity:1; }
.school-badge-missing { display:grid; place-content:center; width:100%; height:100%; text-align:center; color:#7990a8; background:#f3f7fb; border:1px dashed #cfdeed; border-radius:50%; font-size:12px; line-height:1.6; }
@media(max-width:560px) { .school-badge { position:relative; width:64px; height:64px; }.school-badge-missing { font-size:10px; } }
</style>
