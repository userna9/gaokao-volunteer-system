<script setup lang="ts">
import { ref, watch } from 'vue'
const props = withDefaults(defineProps<{ src?: string; fallback?: string; assistant?: boolean }>(), { src: '', fallback: '你', assistant: false })
const failed = ref(false)
watch(() => props.src, () => { failed.value = false })
</script>
<template>
  <span class="chat-avatar" :class="{ 'is-ai': assistant }" aria-hidden="true">
    <img v-if="src && !failed" :src="src" alt="" @error="failed = true">
    <svg v-else-if="assistant" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 2.4 6.6L21 12l-6.6 2.4L12 21l-2.4-6.6L3 12l6.6-2.4L12 3Z"/><path d="m19 3 .5 1.5L21 5l-1.5.5L19 7l-.5-1.5L17 5l1.5-.5L19 3Z"/></svg>
    <span v-else>{{ fallback }}</span>
  </span>
</template>
<style scoped>
.chat-avatar { width: 32px; height: 32px; flex: none; border-radius: 50%; display: grid; place-items: center; background: #e6eff9; color: #3c6795; font-size: 12px; font-weight: 650; overflow: hidden; }
.chat-avatar img { width: 100%; height: 100%; object-fit: cover; }
.chat-avatar.is-ai { background: #e9effc; color: #4d70b0; }
.chat-avatar svg { width: 20px; height: 20px; }
</style>

<style>
html[data-user-theme="dark"] .chat-avatar { background: #304a67; color: #dfedff; }
html[data-user-theme="dark"] .chat-avatar.is-ai { background: #2c4167; color: #c4d8ff; }
</style>
