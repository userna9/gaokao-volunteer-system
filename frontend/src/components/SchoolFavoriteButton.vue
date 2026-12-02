<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { authReady, authRequest, currentUser } from '../auth'

const props = defineProps<{ schoolId: number }>()
const emit = defineEmits<{ signIn: [id: number] }>()

const saved = ref<boolean | null>(null)
const busy = ref(false)
const error = ref('')
let version = 0

async function refresh() {
  const request = ++version
  saved.value = null
  error.value = ''
  busy.value = Boolean(currentUser.value)
  if (!currentUser.value) return
  try {
    const result = await authRequest('school-favorites/' + props.schoolId)
    if (request === version) saved.value = result.saved
  } catch (e) {
    if (request === version) error.value = (e as Error).message
  } finally {
    if (request === version) busy.value = false
  }
}

async function toggle() {
  if (busy.value || !authReady.value) return
  if (!currentUser.value) {
    emit('signIn', props.schoolId)
    return
  }
  if (saved.value === null) {
    await refresh()
    return
  }

  const request = ++version
  busy.value = true
  error.value = ''
  try {
    const result = await authRequest('school-favorites/' + props.schoolId, 'POST', { saved: !saved.value }, true)
    if (request === version) saved.value = result.saved
  } catch (e) {
    if (request === version) error.value = (e as Error).message
  } finally {
    if (request === version) busy.value = false
  }
}

watch([() => props.schoolId, () => currentUser.value?.id], refresh, { immediate: true })
onBeforeUnmount(() => { version++ })
</script>

<template>
  <div class="favorite-control">
    <button
      type="button"
      class="sp-glass-pill favorite-button"
      :class="{ 'is-saved': saved }"
      :aria-label="!currentUser ? '登录后收藏院校' : saved === null && error ? '重试查询收藏状态' : '收藏院校'"
      :aria-pressed="saved ?? undefined"
      :disabled="busy || !authReady"
      @click="toggle"
    >
      <span aria-hidden="true">{{ saved ? '★' : '☆' }}</span>
      {{ saved ? '已收藏' : saved === null && error ? '重试收藏' : '收藏院校' }}
    </button>
    <small v-if="error" class="favorite-error" role="alert">{{ error }}</small>
  </div>
</template>

<style scoped>
.favorite-control { position: relative; }
.favorite-button {
  min-height: 40px;
  font-weight: 650;
}
.favorite-button span { font-size: 19px; line-height: 1; }
.favorite-button.is-saved {
  border-color: #f3d4a1;
  background: #fff0d4;
  color: #664611;
}
.favorite-button:disabled { opacity: .7; cursor: wait; }
.favorite-button:focus-visible { outline: 2px solid #ddc2ff; outline-offset: 2px; }
.favorite-error {
  display: block;
  max-width: 220px;
  margin-top: 5px;
  padding: 5px 8px;
  border-radius: 5px;
  background: #502624;
  color: #fff3ed;
}
@media (max-width: 680px) { .favorite-button { min-height: 44px; } }
</style>
