<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { authRequest } from '../auth'
import SchoolBadge from './SchoolBadge.vue'

interface Favorite {
  school_id: number
  school: { name: string; province: string | null; city: string | null; school_type: string | null; school_nature: string | null } | null
}

const emit = defineEmits<{ school: [id: number]; browse: [] }>()
const size = 20
const items = ref<Favorite[]>([])
const page = ref(1)
const total = ref(0)
const pageCount = computed(() => Math.max(1, Math.ceil(total.value / size)))
const loading = ref(true)
const removing = ref<number | null>(null)
const error = ref('')
const notice = ref('')
let active = true

function title(item: Favorite) {
  return item.school?.name || '院校 ' + item.school_id
}

function summary(item: Favorite) {
  const school = item.school
  if (!school) return '该院校暂未收录'
  return [...new Set([school.province, school.city, school.school_type, school.school_nature].filter(Boolean))].join(' · ')
}

function requestPage(target: number): Promise<{ items: Favorite[]; total: number }> {
  return authRequest('school-favorites?limit=' + size + '&offset=' + (target - 1) * size)
}

async function load(target = page.value) {
  loading.value = true
  error.value = ''
  try {
    let result = await requestPage(target)
    const actualPage = Math.min(target, Math.max(1, Math.ceil(result.total / size)))
    if (actualPage !== target && active) result = await requestPage(actualPage)
    if (!active) return
    page.value = actualPage
    total.value = result.total
    items.value = result.items
  } catch (e) {
    if (active) error.value = (e as Error).message
  } finally {
    if (active) loading.value = false
  }
}

async function remove(item: Favorite) {
  if (loading.value || removing.value !== null) return
  removing.value = item.school_id
  error.value = ''
  notice.value = ''
  try {
    await authRequest('school-favorites/' + item.school_id, 'POST', { saved: false }, true)
    if (!active) return
    items.value = items.value.filter(entry => entry.school_id !== item.school_id)
    total.value--
    notice.value = '已取消收藏 ' + title(item)
    await load()
  } catch (e) {
    if (active) error.value = (e as Error).message
  } finally {
    if (active) removing.value = null
  }
}

onMounted(() => { void load() })
onBeforeUnmount(() => { active = false })
</script>

<template>
  <section class="ds-card favorites-panel" aria-labelledby="favorites-heading" :aria-busy="loading">
    <header class="favorites-header">
      <h2 id="favorites-heading">我的收藏</h2>
      <span v-if="!loading || items.length">已收藏 {{ total }} 所院校</span>
    </header>
    <p v-if="error" class="favorites-error" role="alert">
      {{ error }} <button type="button" @click="load()">重试</button>
    </p>
    <p v-if="loading && !items.length" class="favorites-status" role="status">正在加载收藏…</p>
    <div v-else-if="!error && !items.length" class="favorites-empty">
      <p>还没有收藏院校</p>
      <a href="/schools/" @click.prevent="emit('browse')">去院校库看看</a>
    </div>
    <ul v-if="items.length" class="favorites-list">
      <li v-for="item in items" :key="item.school_id" class="favorites-row">
        <SchoolBadge v-if="item.school" :id="item.school_id" :name="item.school.name" />
        <div class="favorites-school">
          <a
            v-if="item.school"
            :href="'/school-detail/?id=' + item.school_id"
            @click.prevent="emit('school', item.school_id)"
          >{{ title(item) }}</a>
          <strong v-else>{{ title(item) }}</strong>
          <small>{{ summary(item) }}</small>
        </div>
        <button
          type="button"
          class="favorites-remove"
          :disabled="loading || removing !== null"
          :aria-label="'取消收藏 ' + title(item)"
          @click="remove(item)"
        >{{ removing === item.school_id ? '处理中…' : '取消收藏' }}</button>
      </li>
    </ul>
    <p v-if="notice" class="favorites-status" role="status">{{ notice }}</p>
    <nav v-if="pageCount > 1" class="favorites-pager" aria-label="收藏分页">
      <button type="button" :disabled="loading || removing !== null || page <= 1" @click="load(page - 1)">上一页</button>
      <span>第 {{ page }} / {{ pageCount }} 页</span>
      <button type="button" :disabled="loading || removing !== null || page >= pageCount" @click="load(page + 1)">下一页</button>
    </nav>
  </section>
</template>

<style scoped>
.favorites-panel { padding: clamp(17px, 2.6vw, 30px); min-width: 0; }
.favorites-header { display: flex; align-items: baseline; flex-wrap: wrap; gap: 6px 14px; }
.favorites-header h2 { margin: 0; font-size: 22px; }
.favorites-header span, .favorites-school small, .favorites-status { color: var(--ds-ink-2); font-size: 14px; }
.favorites-empty { margin-top: 18px; padding: 24px 16px; border: 1px dashed var(--ds-border); border-radius: 14px; text-align: center; }
.favorites-empty p { margin: 0 0 10px; }
.favorites-empty a, .favorites-error button { color: var(--ds-brand); font-weight: 650; }
.favorites-list { list-style: none; padding: 0; margin: 14px 0 0; }
.favorites-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding-block: 14px;
  border-top: 1px solid var(--ds-border);
}
.favorites-row :deep(.school-badge) { width: 44px; height: 44px; border-radius: 8px; overflow: hidden; }
.favorites-school { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.favorites-school a, .favorites-school strong { font-size: 15px; font-weight: 700; color: var(--ds-ink); }
.favorites-school a:hover { color: var(--ds-brand); text-decoration: underline; }
.favorites-school small { display: block; margin-top: 4px; }
.favorites-remove, .favorites-pager button, .favorites-error button {
  padding: 0 10px;
  min-height: 40px;
  border: 1px solid var(--ds-border);
  color: var(--ds-ink-2);
  background: var(--ds-surface);
  border-radius: 9px;
  font: inherit;
  font-size: 13px;
  white-space: nowrap;
}
.favorites-remove:hover:not(:disabled), .favorites-pager button:hover:not(:disabled) { border-color: var(--ds-brand); color: var(--ds-brand); }
.favorites-remove:disabled, .favorites-pager button:disabled { opacity: .55; }
.favorites-pager { display: flex; justify-content: center; align-items: center; gap: 10px; margin-top: 14px; }
.favorites-error { color: var(--ds-ink); }
@media (max-width: 540px) {
  .favorites-row { gap: 8px; }
  .favorites-remove, .favorites-pager button { min-height: 44px; }
}
</style>

