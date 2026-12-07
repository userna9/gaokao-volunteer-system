<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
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
type Action = 'disable' | 'enable' | 'delete'
const actionText = {
  disable: { label: '停用账号', description: '该用户会退出所有设备。恢复账号后，用户可以重新登录。', success: '账号已停用' },
  enable: { label: '恢复账号', description: '用户将可以重新登录并继续使用原有资料。', success: '账号已恢复' },
  delete: { label: '永久删除账号', description: '此操作会永久删除账号、个人资料、收藏、志愿表和 AI 对话记录，无法撤销。', success: '账号已删除' },
}
const dialog = ref<HTMLDialogElement | null>(null)
const usersHeading = ref<HTMLHeadingElement | null>(null)
const pending = ref<{ user: RegisteredUser; action: Action } | null>(null)
const working = ref(false)
const actionError = ref('')
const notice = ref('')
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
async function ask(user: RegisteredUser, action: Action) {
  pending.value = { user, action }
  actionError.value = ''
  await nextTick()
  dialog.value?.showModal()
}

async function confirmAction() {
  if (!pending.value || working.value) return
  const { user, action } = pending.value
  working.value = true
  actionError.value = ''
  notice.value = ''
  try {
    const path = 'admin/users/' + user.id
    if (action === 'delete') {
      await authRequest(path, 'DELETE', undefined, true)
    } else {
      await authRequest(path, 'PATCH', { status: action === 'enable' ? 'active' : 'disabled' }, true)
    }
    notice.value = actionText[action].success
    dialog.value?.close()
    await load(action === 'delete' && users.value.length === 1 ? Math.max(0, page.value - 1) : page.value)
    if (action === 'delete') usersHeading.value?.focus()
  } catch (e) {
    actionError.value = (e as Error).message
  } finally {
    working.value = false
  }
}

function cancelAction(event: Event) {
  if (working.value) event.preventDefault()
}

onMounted(() => load())
onBeforeUnmount(() => { sequence++; controller?.abort() })
</script>

<template>
  <section class="ds-card users-panel" aria-label="注册用户管理">
    <header class="users-header">
      <div>
        <h2 ref="usersHeading" tabindex="-1">注册用户</h2>
        <p>查看注册账号与最近登录时间，管理普通用户状态</p>
      </div>
      <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" :disabled="loading" @click="load()">刷新列表</button>
    </header>
    <p v-if="notice" class="users-notice" role="status">{{ notice }}</p>
    <p v-if="loading && !users.length" role="status" class="users-state">正在加载用户…</p>
    <div v-else-if="error" role="alert" class="users-state">
      <p>{{ error }}</p>
      <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" @click="load()">重新加载</button>
    </div>
    <p v-else-if="!users.length" class="users-state">暂无注册用户</p>
    <template v-else>
      <p class="users-count">共 {{ total.toLocaleString() }} 个账号</p>
      <div class="users-scroll" tabindex="0" role="region" aria-label="注册用户列表">
        <table class="users-table">
          <thead><tr><th>账号</th><th>昵称</th><th>权限</th><th>状态</th><th>注册时间</th><th>最近登录</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="user in users" :key="user.id">
              <td><strong>{{ user.username }}</strong></td>
              <td>{{ user.nickname }}</td>
              <td>{{ user.role === 'admin' ? '管理员' : '普通用户' }}</td>
              <td>{{ status(user.status) }}</td>
              <td>{{ date(user.created_at) }}</td>
              <td>{{ date(user.last_login_at) }}</td>
              <td>
                <div v-if="user.role === 'user'" class="user-actions">
                  <button v-if="user.status === 'active' || user.status === 'disabled'" type="button"
                    class="ds-btn ds-btn-secondary ds-btn-sm" :disabled="loading || working"
                    @click="ask(user, user.status === 'active' ? 'disable' : 'enable')">
                    {{ user.status === 'active' ? '停用' : '恢复' }}
                  </button>
                  <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm user-delete"
                    :disabled="loading || working" @click="ask(user, 'delete')">删除</button>
                </div>
                <span v-else class="protected-label">受保护</span>
              </td>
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

    <dialog ref="dialog" class="users-dialog" aria-labelledby="users-action-title"
      aria-describedby="users-action-description" @cancel="cancelAction">
      <form v-if="pending" @submit.prevent="confirmAction" :aria-busy="working">
        <h3 id="users-action-title">{{ actionText[pending.action].label }}</h3>
        <p class="users-dialog-target">{{ pending.user.username }}</p>
        <p id="users-action-description">{{ actionText[pending.action].description }}</p>
        <p v-if="actionError" class="users-action-error" role="alert">{{ actionError }}</p>
        <div class="users-dialog-actions">
          <button type="button" class="ds-btn ds-btn-secondary" autofocus :disabled="working"
            @click="dialog?.close()">取消</button>
          <button type="submit" class="ds-btn ds-btn-primary" :class="{ 'users-danger': pending.action === 'delete' }"
            :disabled="working">{{ working ? '处理中…' : actionText[pending.action].label }}</button>
        </div>
      </form>
    </dialog>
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
.user-actions { display: flex; align-items: center; gap: 8px; }
.user-delete, .users-action-error { color: var(--ds-rush); }
.protected-label { color: var(--ds-ink-3); }
.users-notice { color: var(--ds-ink); margin: 20px 0 0; }
.users-dialog {
  position: fixed;
  inset: 0;
  max-width: min(440px, calc(100% - 32px));
  width: 100%;
  max-height: calc(100% - 32px);
  margin: auto;
  padding: 24px;
  border: 1px solid var(--ds-border);
  border-radius: 16px;
  background: var(--ds-surface);
  color: var(--ds-ink);
}
.users-dialog::backdrop { background: rgba(15, 25, 40, .52); }
.users-dialog h3 { margin: 0 0 12px; font-size: 20px; }
.users-dialog p { margin: 8px 0 0; line-height: 1.6; overflow-wrap: anywhere; }
.users-dialog-target { font-weight: 650; }
.users-dialog-actions { margin-top: 22px; display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 10px; }
.users-danger, .users-danger:not(:disabled):hover { background: #b62336; border-color: #b62336; color: white; }
.users-state { padding: 40px 0; text-align: center; color: var(--ds-ink-3); }
.users-pages { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-top: 20px; color: var(--ds-ink-3); font-size: 13px; }
.users-pages > div { display: flex; gap: 8px; }
@media (max-width: 600px) { .users-panel { padding: 20px; } .users-header { flex-wrap: wrap; } }
</style>
