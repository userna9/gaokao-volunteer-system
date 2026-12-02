<script setup lang="ts">
import ChatAvatar from './ChatAvatar.vue'
withDefaults(defineProps<{ role: 'user' | 'assistant'; avatarSrc?: string; fallback?: string; label: string; streaming?: boolean }>(), { avatarSrc: '', fallback: '你', streaming: false })
</script>
<template>
  <article class="chat-bubble-row" :class="`from-${role}`" :aria-label="label">
    <ChatAvatar :src="role === 'user' ? avatarSrc : ''" :fallback="fallback" :assistant="role === 'assistant'" />
    <div class="chat-bubble-column">
      <span class="chat-bubble-label">{{ label }}</span>
      <div class="chat-bubble-body"><slot /></div>
      <div v-if="$slots.actions" class="chat-bubble-actions"><slot name="actions" /></div>
      <span v-if="streaming" class="chat-bubble-stream" role="status"><i aria-hidden="true"></i>正在回答</span>
    </div>
  </article>
</template>
<style scoped>
.chat-bubble-row { display: flex; align-items: flex-start; gap: 10px; width: 100%; animation: bubble-arrive .2s cubic-bezier(.23,1,.32,1) both; }
.chat-bubble-row.from-user { flex-direction: row-reverse; }
.chat-bubble-column { min-width: 0; max-width: min(85%, 720px); display: flex; flex-direction: column; align-items: flex-start; gap: 6px; }
.from-user .chat-bubble-column { align-items: flex-end; }
.chat-bubble-label { color: #7a8da1; font-size: 11px; line-height: 1.4; padding-inline: 2px; }
.from-assistant .chat-bubble-body { max-width: 100%; }
.chat-bubble-body { min-width: 0; padding: 12px 15px; border-radius: 6px 16px 16px 16px; background: #f0f3f7; color: #21354c; overflow-wrap: anywhere; }
.from-user .chat-bubble-body { border-radius: 16px 6px 16px 16px; background: linear-gradient(180deg, #4c8cde, #3475d2); color: #fff; }
.chat-bubble-stream { display: flex; align-items: center; gap: 5px; color: #6b8298; font-size: 11px; }
.chat-bubble-stream i { width: 5px; height: 5px; border-radius: 50%; background: #67a8d8; }
.chat-bubble-actions { display: flex; gap: 4px; }
@keyframes bubble-arrive { from { opacity: 0; transform: translateY(4px) scale(.97); } to { opacity: 1; transform: none; } }
@media (max-width: 680px) { .chat-bubble-row { gap: 7px; } .chat-bubble-column { max-width: calc(100% - 39px); } .chat-bubble-body { padding: 10px 12px; } }
@media (prefers-reduced-motion: reduce) { .chat-bubble-row { animation: none; } }
</style>

<style>
html[data-user-theme="dark"] .chat-bubble-body { background: #23374c; color: #e8f1fa; }
html[data-user-theme="dark"] .from-user .chat-bubble-body { background: #3268b1; color: #fff; }
html[data-user-theme="dark"] .chat-bubble-label, html[data-user-theme="dark"] .chat-bubble-stream { color: #a5bbd0; }
</style>
