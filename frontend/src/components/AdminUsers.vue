<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { authRequest } from '../auth'

interface RegisteredUser {
  id: string
  username: string
  nickname: string
  role: string
  status: string
  created_at: string
  last_login_at: string | null
}

const users = ref<RegisteredUser[]>([])
const total = ref(0)
const page = ref(0)
const loading = ref(false)
const error = ref('')
const size = 20
const pages = computed(() => Math.max(1, Math.ceil(total.value / size)))
let controller: AbortController | null = null
let sequence = 0

function date(value: string | null) {
  if (!value) return '尚未登录'
  const parsed = new Date(value)
  return Number.isNaN(parsed.getTime()) ? '时间未知' : parsed.toLocaleString('zh-CN', {
    year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
  })
}
function status(value: string) {
  return ({ active: '正常', disabled: '已停用', closed: '已关闭' } as Record<string, string>)[value] || '未知'
}
async function load(target = page.value) {
  controller?.abort()
  controller = new AbortController()
  const id = ++sequence
  page.value = target
  loading.value = true
  error.value = ''
  try {
    const data = await authRequest(`admin/users?limit=${size}&offset=${target * size}`, 'GET', undefined, false, controller.signal)
    if (id === sequence) {
      users.value = data.items
      total.value = data.total
    }
  } catch (e) {
    if (id === sequence && !(e instanceof DOMException && e.name === 'AbortError')) {
      users.value = []
      error.value = e instanceof Error ? e.message : '加载失败，请重试'
    }
  } finally {
    if (id === sequence) loading.value = false
  }
}
onMounted(() => load())
onBeforeUnmount(() => { sequence++; controller?.abort() })
</script>

<template>
  <section class="ds-card users-panel" aria-label="注册用户管理">
    <header class="users-header">
      <div>
        <h2>注册用户</h2>
        <p>查看当前网站的注册账号与最近登录时间</p>
      </div>
      <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" :disabled="loading" @click="load()">刷新列表</button>
    </header>
    <p v-if="loading && !users.length" role="status" class="users-state">正在加载用户…</p>
    <div v-else-if="error" role="alert" class="users-state">
      <p>{{ error }}</p>
      <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" @click="load()">重新加载</button>
    </div>
    <p v-else-if="!users.length" class="users-state">暂无注册用户</p>
    <template v-else>
      <p class="users-count">共 {{ total.toLocaleString() }} 个账号</p>
      <div class="users-scroll">
        <table class="users-table">
          <thead><tr><th>账号</th><th>昵称</th><th>权限</th><th>状态</th><th>注册时间</th><th>最近登录</th></tr></thead>
          <tbody>
            <tr v-for="user in users" :key="user.id">
              <td><strong>{{ user.username }}</strong></td>
              <td>{{ user.nickname }}</td>
              <td>{{ user.role === 'admin' ? '管理员' : '普通用户' }}</td>
              <td>{{ status(user.status) }}</td>
              <td>{{ date(user.created_at) }}</td>
              <td>{{ date(user.last_login_at) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="users-pages">
        <span>第 {{ page + 1 }} / {{ pages }} 页</span>
        <div>
          <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" :disabled="loading || page === 0" @click="load(page - 1)">上一页</button>
          <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" :disabled="loading || page + 1 >= pages" @click="load(page + 1)">下一页</button>
        </div>
      </div>
    </template>
  </section>
</template>

<style scoped>
.users-panel { padding: 28px; min-width: 0; }
.users-header { display: flex; justify-content: space-between; gap: 20px; align-items: flex-start; }
.users-header h2 { margin: 0; color: var(--ds-ink); font-size: 20px; }
.users-header p { margin: 8px 0 0; color: var(--ds-ink-3); font-size: 14px; }
.users-count { margin: 28px 0 14px; color: var(--ds-ink-3); font-size: 13px; }
.users-scroll { width: 100%; overflow-x: auto; border: 1px solid var(--ds-border); border-radius: 12px; }
.users-table { border-collapse: collapse; width: 100%; min-width: 740px; text-align: left; font-size: 13px; color: var(--ds-ink-2); }
.users-table th, .users-table td { padding: 14px 16px; border-bottom: 1px solid var(--ds-border-soft); white-space: nowrap; }
.users-table th { background: var(--ds-surface-subtle); color: var(--ds-ink-3); font-weight: 600; }
.users-table tr:last-child td { border-bottom: 0; }
.users-table td strong { color: var(--ds-ink); }
.users-state { padding: 40px 0; text-align: center; color: var(--ds-ink-3); }
.users-pages { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-top: 20px; color: var(--ds-ink-3); font-size: 13px; }
.users-pages > div { display: flex; gap: 8px; }
@media (max-width: 600px) { .users-panel { padding: 20px; } .users-header { flex-wrap: wrap; } }
</style>
