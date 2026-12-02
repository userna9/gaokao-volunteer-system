<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps<{ track: string; schoolCode: string; groupCode: string }>()

interface Major {
  major_code: string
  major: string
  duration: string
  plan_count: number
  tuition: string
  remark: string
  page: number
}

interface PlanDetail {
  items: Major[]
  total: number
  group: { plan_count: number; page: number; charter_index: string | null } | null
  references: { title: string; url: string }[]
  charters: { school: string; url: string; rules: string }[]
}

const detail = ref<PlanDetail>()
const busy = ref(false)
const error = ref('')
const controller = new AbortController()

async function load() {
  busy.value = true
  error.value = ''
  const params = new URLSearchParams({
    track: props.track,
    school_code: props.schoolCode,
    group_code: props.groupCode,
    offset: String(detail.value?.items.length ?? 0),
  })
  try {
    const response = await fetch('/api/data2/fujian/plan-members?' + params, { signal: controller.signal })
    if (!response.ok) throw new Error('暂时无法读取组内专业')
    const data: PlanDetail = await response.json()
    if (detail.value) data.items = [...detail.value.items, ...data.items]
    detail.value = data
  } catch {
    if (!controller.signal.aborted) error.value = '暂时无法读取组内专业'
  } finally {
    busy.value = false
  }
}

onMounted(load)
onBeforeUnmount(() => controller.abort())
</script>

<template>
  <p v-if="busy && !detail" role="status">正在读取组内专业</p>
  <div v-if="detail?.group" class="fujian-plan-members">
    <h3>组内计划 {{ detail.total }} 个专业 · {{ detail.group.plan_count }} 人</h3>
    <div class="ds-table-scroll">
      <table class="ds-table">
        <thead><tr><th>专业代码</th><th>招生专业</th><th>计划人数</th><th>学制</th><th>计划备注</th></tr></thead>
        <tbody>
          <tr v-for="major in detail.items" :key="major.major_code">
            <td>{{ major.major_code }}</td>
            <td>{{ major.major }}</td>
            <td>{{ major.plan_count }}</td>
            <td>{{ major.duration }}年</td>
            <td>{{ major.remark || '—' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <button v-if="detail.items.length < detail.total && !error" type="button" class="ds-btn ds-btn-secondary ds-btn-sm" :disabled="busy" @click="load">继续加载组内专业</button>
    <p v-for="charter in detail.charters" :key="charter.school">{{ charter.rules }}</p>
    <div class="fujian-plan-sources">
      <a v-for="entry in detail.references" :key="entry.url" :href="entry.url" target="_blank" rel="noopener noreferrer">{{ entry.title }}</a>
      <a v-if="detail.group.charter_index && !detail.charters.length" :href="detail.group.charter_index" target="_blank" rel="noopener noreferrer">原表列出的章程入口</a>
      <span>组别见{{ track }}科目组本科批 PDF 第 {{ detail.group.page }} 页</span>
    </div>
  </div>
  <p v-else-if="detail">未找到该专业组的官方计划</p>
  <p v-if="error" role="alert">{{ error }} <button class="ds-btn ds-btn-secondary ds-btn-sm" type="button" @click="load">重试</button></p>
</template>

<style scoped>
.fujian-plan-members { display: grid; gap: 12px; }
.fujian-plan-members h3, .fujian-plan-members p { margin: 0; }
.fujian-plan-members td { vertical-align: top; }
.fujian-plan-members th:nth-child(-n+4) { white-space: nowrap; }
.fujian-plan-members td:nth-child(2) { min-width: 12rem; }
.fujian-plan-members td:last-child { min-width: 15rem; }
.fujian-plan-sources { display: flex; flex-wrap: wrap; gap: 8px 16px; font-size: .85em; }
</style>
