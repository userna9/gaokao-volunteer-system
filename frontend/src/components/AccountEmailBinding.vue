<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { ApiError, authRequest } from '../auth'

interface EmailStatus {
  verified: boolean
  masked_email: string | null
}

const emailStatus = ref<EmailStatus | null>(null)
const loading = ref(true)
const loadError = ref('')
const editing = ref(false)
const email = ref('')
const code = ref('')
const password = ref('')
const emailInput = ref<HTMLInputElement | null>(null)
const codeInput = ref<HTMLInputElement | null>(null)
const passwordInput = ref<HTMLInputElement | null>(null)
const sending = ref(false)
const saving = ref(false)
const mailNote = ref('')
const mailError = ref('')
const bindError = ref('')
const success = ref('')
const currentTime = ref(Date.now())
const retryAt = ref(0)
const remaining = computed(() => Math.max(0, Math.ceil((retryAt.value - currentTime.value) / 1000)))
const request = new AbortController()
let countdown: ReturnType<typeof setInterval> | undefined

onMounted(load)
onUnmounted(() => {
  request.abort()
  clearInterval(countdown)
})

watch(() => email.value.trim().toLowerCase(), () => {
  code.value = ''
  mailNote.value = ''
  mailError.value = ''
  bindError.value = ''
})

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    emailStatus.value = await authRequest('email', 'GET', undefined, false, request.signal)
  } catch (error) {
    if (!request.signal.aborted) loadError.value = (error as Error).message
  } finally {
    loading.value = false
  }
}

async function startEdit() {
  editing.value = true
  await nextTick()
  emailInput.value?.focus()
}

function beginCountdown(seconds: number) {
  currentTime.value = Date.now()
  retryAt.value = currentTime.value + seconds * 1000
  clearInterval(countdown)
  countdown = setInterval(() => {
    currentTime.value = Date.now()
    if (!remaining.value) clearInterval(countdown)
  }, 250)
}

async function sendCode() {
  if (sending.value || saving.value || remaining.value || !emailInput.value?.reportValidity()) return
  sending.value = true
  mailNote.value = ''
  mailError.value = ''
  bindError.value = ''
  try {
    const result = await authRequest('email/code', 'POST', { email: email.value }, true, request.signal)
    beginCountdown(result.retry_after)
    code.value = ''
    mailNote.value = '验证码已发送，' + result.expires_in / 60 + ' 分钟内有效'
  } catch (error) {
    if (request.signal.aborted) return
    if (error instanceof ApiError && error.retryAfter > 0) beginCountdown(error.retryAfter)
    mailError.value = (error as Error).message
  } finally {
    sending.value = false
  }
  if (mailNote.value) {
    await nextTick()
    codeInput.value?.focus()
  }
}

async function bindEmail() {
  if (saving.value || sending.value) return
  saving.value = true
  bindError.value = ''
  try {
    emailStatus.value = await authRequest('email', 'POST', {
      email: email.value,
      email_code: code.value,
      current_password: password.value,
    }, true, request.signal)
    editing.value = false
    email.value = ''
    code.value = ''
    password.value = ''
    success.value = '邮箱绑定成功，现在可以使用「忘记密码」'
  } catch (error) {
    if (request.signal.aborted) return
    bindError.value = (error as Error).message
    if (error instanceof ApiError && error.code === 'CURRENT_PASSWORD_INVALID') {
      password.value = ''
      saving.value = false
      await nextTick()
      passwordInput.value?.focus()
    }
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <section class="ds-card settings-card email-binding" aria-labelledby="email-binding-title">
    <header class="email-binding-header">
      <h2 id="email-binding-title">找回密码邮箱</h2>
      <p>绑定邮箱后，忘记密码时可通过邮件验证码重置</p>
    </header>
    <p v-if="loading" class="email-muted" role="status">正在读取邮箱状态…</p>
    <div v-else-if="loadError">
      <p class="email-error" role="alert">{{ loadError }}</p>
      <button type="button" class="ds-btn ds-btn-secondary" @click="load">重新加载</button>
    </div>
    <template v-else-if="emailStatus?.verified">
      <p class="email-summary">
        <strong>{{ emailStatus.masked_email }}</strong>
        <span class="ds-badge ds-badge-brand">已验证</span>
      </p>
      <p v-if="success" class="email-success" role="status">{{ success }}</p>
    </template>
    <div v-else-if="!editing" class="email-summary">
      <span class="email-muted">{{ emailStatus?.masked_email ? '邮箱尚未验证' : '尚未绑定邮箱' }}</span>
      <button type="button" class="ds-btn ds-btn-primary" @click="startEdit">绑定邮箱</button>
    </div>
    <form v-else class="email-binding-form" @submit.prevent="bindEmail">
      <div class="ds-field">
        <label class="ds-field-label" for="binding-email">邮箱地址</label>
        <input id="binding-email" ref="emailInput" v-model.trim="email" class="ds-input" type="email"
          autocomplete="email" maxlength="254" placeholder="输入你能接收邮件的邮箱" required
          :readonly="sending || saving" />
      </div>
      <div class="ds-field">
        <label class="ds-field-label" for="binding-code">邮箱验证码</label>
        <div class="email-send-row">
          <input id="binding-code" ref="codeInput" v-model.trim="code" class="ds-input" type="text" inputmode="numeric"
            autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" placeholder="输入 6 位数字" required
            :readonly="saving" />
          <button class="ds-btn ds-btn-secondary" type="button" :disabled="sending || saving || remaining > 0"
            @click="sendCode">
            {{ sending ? '正在发送…' : remaining ? remaining + ' 秒后重发' : '发送验证码' }}
          </button>
        </div>
        <p v-if="mailError" class="email-error" role="alert">{{ mailError }}</p>
        <p v-else class="email-muted" role="status">{{ mailNote }}</p>
      </div>
      <div class="ds-field">
        <label class="ds-field-label" for="binding-password">当前登录密码</label>
        <input id="binding-password" ref="passwordInput" v-model="password" class="ds-input" type="password"
          autocomplete="current-password" maxlength="128" placeholder="确认是你本人在操作" required :readonly="saving" />
      </div>
      <p v-if="bindError" class="email-error" role="alert">{{ bindError }}</p>
      <div class="email-actions">
        <button type="submit" class="ds-btn ds-btn-primary" :disabled="sending || saving">
          {{ saving ? '正在绑定…' : '确认绑定邮箱' }}
        </button>
      </div>
    </form>
  </section>
</template>

<style scoped>
.email-binding-header h2 {
  margin: 0;
  color: var(--ds-ink);
  font-size: 20px;
}

.email-binding-header p {
  margin: 6px 0 0;
  color: var(--ds-ink-2);
  font-size: 14px;
  line-height: 1.55;
}

.email-binding-form {
  display: grid;
  gap: 16px;
}

.email-send-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: 8px;
}

.email-send-row .ds-btn {
  white-space: nowrap;
}

.email-summary {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  overflow-wrap: anywhere;
}

.email-actions {
  display: flex;
  justify-content: flex-start;
}

.email-error, .email-success, .email-muted, .email-summary {
  margin: 0;
}

.email-error {
  color: var(--ds-rush);
  font-size: 14px;
}

.email-success, .email-muted {
  color: var(--ds-ink-2);
  font-size: 14px;
}
</style>
