<script setup lang="ts">
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { ApiError, authRequest, loginUser, authNotice } from '../auth'
import AuthSmoke from './AuthSmoke.vue'

const props = defineProps<{ mode: 'login' | 'register' }>()
const emit = defineEmits<{ navigate: [view: 'home' | 'login' | 'register'] }>()

const register = computed(() => props.mode === 'register')
const resetting = ref(false)
const needsEmail = computed(() => register.value || resetting.value)
const mailPurpose = computed(() => resetting.value ? 'password-reset' : 'register')
const accountInput = ref<HTMLInputElement | null>(null)
const forgotButton = ref<HTMLButtonElement | null>(null)
const username = ref('')
const nickname = ref('')
const email = ref('')
const emailCode = ref('')
const emailInput = ref<HTMLInputElement | null>(null)
const codeInput = ref<HTMLInputElement | null>(null)
const sendingEmail = ref(false)
const emailFeedback = ref('')
const emailFailed = ref(false)
const resendUntil = ref({ register: 0, 'password-reset': 0 })
const clock = ref(Date.now())
const resendIn = computed(() => Math.max(0, Math.ceil((resendUntil.value[mailPurpose.value] - clock.value) / 1000)))
const sendLabel = computed(() => {
  if (sendingEmail.value) return '正在发送…'
  const seconds = resendIn.value
  return seconds ? seconds + ' 秒后重发' : '发送验证码'
})
let countdown: ReturnType<typeof setInterval> | undefined
let mailRequest: AbortController | undefined
const password = ref('')
const confirm = ref('')
const shown = ref(false)
const busy = ref(false)
const error = ref('')

function clearForm() {
  password.value = ''
  confirm.value = ''
  emailCode.value = ''
  emailFeedback.value = ''
  emailFailed.value = false
  mailRequest?.abort()
  error.value = ''
  shown.value = false
}

watch(() => props.mode, () => {
  resetting.value = false
  clearForm()
})

async function switchRecovery(open: boolean, afterReset = false) {
  if (busy.value && !afterReset) return
  resetting.value = open
  clearForm()
  email.value = ''
  await nextTick()
  if (open) emailInput.value?.focus()
  else if (afterReset) accountInput.value?.focus()
  else forgotButton.value?.focus()
}

watch(() => email.value.trim().toLowerCase(), () => {
  emailCode.value = ''
  emailFeedback.value = ''
  emailFailed.value = false
})

onUnmounted(() => {
  mailRequest?.abort()
  clearInterval(countdown)
})

function startCountdown(purpose: 'register' | 'password-reset', seconds: number) {
  clock.value = Date.now()
  resendUntil.value[purpose] = clock.value + seconds * 1000
  clearInterval(countdown)
  countdown = setInterval(() => {
    clock.value = Date.now()
    if (Math.max(...Object.values(resendUntil.value)) <= clock.value) clearInterval(countdown)
  }, 250)
}

async function sendEmailCode() {
  if (sendingEmail.value || resendIn.value || busy.value || !emailInput.value?.reportValidity()) return
  const address = email.value.trim().toLowerCase()
  const purpose = mailPurpose.value
  const request = new AbortController()
  mailRequest = request
  sendingEmail.value = true
  emailFailed.value = false
  emailFeedback.value = ''
  error.value = ''
  try {
    const data = await authRequest(purpose + '/email-code', 'POST', { email: address }, false, request.signal)
    if (request.signal.aborted) return
    startCountdown(purpose, data.retry_after)
    if (email.value.trim().toLowerCase() === address) {
      emailCode.value = ''
      const prefix = purpose === 'password-reset' ? '如果该地址已验证，验证码将发至该邮箱' : '验证码已发送'
      emailFeedback.value = prefix + '，' + data.expires_in / 60 + ' 分钟内有效'
      codeInput.value?.focus()
    }
  } catch (e) {
    if (request.signal.aborted) return
    if (e instanceof ApiError && e.retryAfter > 0) startCountdown(purpose, e.retryAfter)
    if (email.value.trim().toLowerCase() === address) {
      emailFailed.value = true
      emailFeedback.value = (e as Error).message
    }
  } finally {
    sendingEmail.value = false
    mailRequest = undefined
  }
}

async function submit() {
  if (busy.value || sendingEmail.value) return
  error.value = ''
  if (needsEmail.value && password.value !== confirm.value) {
    error.value = '两次输入的密码不一致'
    return
  }
  busy.value = true
  try {
    if (resetting.value) {
      await authRequest('password-reset', 'POST', {
        email: email.value,
        email_code: emailCode.value,
        new_password: password.value,
      })
      authNotice.value = '密码已重置，请使用新密码登录'
      await switchRecovery(false, true)
    } else if (register.value) {
      await authRequest('register', 'POST', {
        username: username.value,
        password: password.value,
        email: email.value,
        email_code: emailCode.value,
        ...(nickname.value.trim() ? { nickname: nickname.value.trim() } : {}),
      })
      email.value = ''
      emailCode.value = ''
      authNotice.value = '注册成功，请使用新账号登录'
      emit('navigate', 'login')
    } else {
      await loginUser(username.value, password.value)
      emit('navigate', 'home')
    }
    password.value = ''
    confirm.value = ''
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <main class="auth-stage auth-smoke-stage">
    <AuthSmoke />
    <div class="portal-width">
      <nav class="auth-crumbs" aria-label="面包屑导航">
        <a href="/" @click.prevent="emit('navigate', 'home')">首页</a>
        <span aria-hidden="true">/</span>
        <span>{{ resetting ? '找回密码' : register ? '注册账号' : '登录账号' }}</span>
      </nav>

      <section class="auth-split-card" aria-label="账号认证">
        <!-- 左侧：电影级校园摄影视觉区 -->
        <div class="auth-visual">
          <img
            src="/images/cinematic/library.jpg"
            alt="校园图书馆光影"
            class="visual-bg"
          />
          <div class="visual-scrim" aria-hidden="true"></div>

          <div class="visual-top">
            <a href="/" class="visual-brand" @click.prevent="emit('navigate', 'home')">
              <span class="brand-dot" aria-hidden="true"></span>
              海峡志愿 · HAIXIA VOLUNTEER
            </a>
          </div>

          <div class="visual-bottom">
            <p class="visual-eyebrow">CINEMATIC CAMPUS · WORKSPACE</p>
            <h1>每一个选择，<br />都值得认真规划。</h1>
            <p class="visual-lead">
              从了解一所大学的学科气质开始，结合历年录取数据与多轮 AI 依据分析，慢慢梳理属于你的升学方向。
            </p>

            <ul class="visual-pillars">
              <li>一分一段与历年录取结构化对照</li>
              <li>AI 志愿探索对话记录云端同步</li>
              <li>多设备安全鉴权与隐私保护</li>
            </ul>
          </div>
        </div>

        <!-- 右侧：极简浅色表单工作区 -->
        <div class="auth-form-pane">
          <div class="auth-form-inner">
            <div v-if="!resetting" class="ds-segmented auth-mode-switch" role="tablist" aria-label="切换登录或注册">
              <button
                type="button"
                role="tab"
                :class="{ active: !register }"
                :aria-selected="!register"
                @click="emit('navigate', 'login')"
              >
                登录账号
              </button>
              <button
                type="button"
                role="tab"
                :class="{ active: register }"
                :aria-selected="register"
                @click="emit('navigate', 'register')"
              >
                创建账号
              </button>
            </div>

            <header class="form-heading">
              <h2>{{ resetting ? '找回密码' : register ? '创建你的海峡志愿账号' : '欢迎回来' }}</h2>
              <p>
                {{
                  resetting
                    ? '使用注册时验证的邮箱接收验证码'
                    : register
                      ? '验证邮箱后创建账号，可保存你的志愿表和 AI 规划记录'
                      : '登录账号以访问 AI 规划历史记录与个人资料设置。'
                }}
              </p>
            </header>

            <div v-if="authNotice && !resetting" class="auth-notice-box is-success" role="status">
              <span>{{ authNotice }}</span>
            </div>

            <form class="minimal-auth-form" @submit.prevent="submit">
              <div v-if="!resetting" class="ds-field">
                <label class="ds-field-label" for="auth-username">登录账号</label>
                <input
                  id="auth-username"
                  ref="accountInput"
                  v-model="username"
                  class="ds-input"
                  autocomplete="username"
                  name="username"
                  required
                  maxlength="32"
                  :minlength="register ? 4 : 1"
                  :pattern="register ? '[A-Za-z][A-Za-z0-9_]{3,31}' : undefined"
                  placeholder="输入你的账号名称"
                  autocapitalize="none"
                  spellcheck="false"
                />
                <small v-if="register" class="field-hint">
                  4～32 位字母、数字或下划线，须以英文字母开头。
                </small>
              </div>

              <div v-if="register" class="ds-field">
                <div class="label-with-tag">
                  <label class="ds-field-label" for="auth-nickname">个人昵称</label>
                  <span class="optional-tag">选填</span>
                </div>
                <input
                  id="auth-nickname"
                  v-model="nickname"
                  class="ds-input"
                  autocomplete="nickname"
                  maxlength="50"
                  placeholder="你希望大家如何称呼你"
                />
              </div>

              <template v-if="needsEmail">
                <div class="ds-field">
                  <label class="ds-field-label" for="auth-email">邮箱地址</label>
                  <input
                    id="auth-email"
                    ref="emailInput"
                    v-model.trim="email"
                    class="ds-input"
                    type="email"
                    name="email"
                    autocomplete="email"
                    autocapitalize="none"
                    spellcheck="false"
                    maxlength="254"
                    :placeholder="resetting ? '输入注册时验证的邮箱' : '输入可接收验证码的邮箱'"
                    required
                  />
                </div>

                <div class="ds-field">
                  <label class="ds-field-label" for="auth-email-code">邮箱验证码</label>
                  <div class="auth-code-row">
                    <input
                      id="auth-email-code"
                      ref="codeInput"
                      v-model.trim="emailCode"
                      class="ds-input auth-code-input"
                      type="text"
                      name="email_code"
                      inputmode="numeric"
                      autocomplete="one-time-code"
                      pattern="[0-9]{6}"
                      maxlength="6"
                      placeholder="输入 6 位数字"
                      aria-describedby="auth-email-feedback"
                      required
                    />
                    <button
                      type="button"
                      class="ds-btn ds-btn-secondary auth-code-button"
                      :disabled="sendingEmail || busy || resendIn > 0"
                      @click="sendEmailCode"
                    >
                      {{ sendLabel }}
                    </button>
                  </div>
                  <small id="auth-email-feedback" class="field-hint" :class="{ 'email-feedback-error': emailFailed }" role="status">
                    {{ emailFeedback }}
                  </small>
                </div>
              </template>

              <div class="ds-field">
                <div class="label-with-tag">
                  <label class="ds-field-label" for="auth-password">{{ resetting ? '新密码' : '登录密码' }}</label>
                  <button v-if="!needsEmail" ref="forgotButton" type="button" class="recovery-link"
                    :disabled="busy" @click="switchRecovery(true)">忘记密码？</button>
                </div>
                <div class="password-input-wrap">
                  <input
                    id="auth-password"
                    v-model="password"
                    class="ds-input"
                    :type="shown ? 'text' : 'password'"
                    :autocomplete="needsEmail ? 'new-password' : 'current-password'"
                    name="password"
                    required
                    :minlength="needsEmail ? 8 : 1"
                    maxlength="128"
                    :placeholder="needsEmail ? '至少 8 个字符，支持使用中文短语' : '输入登录密码'"
                  />
                  <button
                    type="button"
                    class="pwd-toggle-btn"
                    :aria-label="shown ? '隐藏密码' : '显示密码'"
                    :aria-pressed="shown"
                    @click="shown = !shown"
                  >
                    {{ shown ? '隐藏' : '显示' }}
                  </button>
                </div>
              </div>

              <div v-if="needsEmail" class="ds-field">
                <label class="ds-field-label" for="auth-confirm">确认密码</label>
                <input
                  id="auth-confirm"
                  v-model="confirm"
                  class="ds-input"
                  :type="shown ? 'text' : 'password'"
                  autocomplete="new-password"
                  required
                  maxlength="128"
                  placeholder="再次输入上方密码"
                />
              </div>

              <div v-if="error" class="auth-notice-box is-error" role="alert">
                <span>{{ error }}</span>
              </div>

              <button class="ds-btn ds-btn-primary auth-submit-btn" type="submit" :disabled="busy || sendingEmail">
                {{ busy ? '正在处理…' : resetting ? '重置密码' : register ? '立即创建账号' : '登录工作台' }}
              </button>
            </form>

            <p v-if="resetting" class="auth-switch-footer">
              <button type="button" class="recovery-link" :disabled="busy" @click="switchRecovery(false)">返回登录</button>
            </p>
            <p v-else class="auth-switch-footer">
              {{ register ? '已经拥有账号？' : '还没有海峡志愿账号？' }}
              <a
                :href="register ? '/login/' : '/register/'"
                @click.prevent="emit('navigate', register ? 'login' : 'register')"
              >
                {{ register ? '前往登录' : '立即免费注册' }}
              </a>
            </p>
          </div>
        </div>
      </section>
    </div>
  </main>
</template>

<style scoped>
.auth-stage {
  flex: 1;
  padding-block: 28px 64px;
  display: flex;
  align-items: center;
}

.auth-crumbs {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 18px;
  font-size: 13px;
  color: var(--ds-ink-3);
}

.auth-crumbs a {
  color: var(--ds-ink-2);
  text-decoration: none;
  font-weight: 500;
}

.auth-crumbs a:hover {
  color: var(--ds-brand);
}

.auth-split-card {
  display: grid;
  grid-template-columns: 1.05fr 1fr;
  min-height: 620px;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-lg);
  box-shadow: var(--ds-shadow-md);
  overflow: hidden;
}

/* ── 左侧摄影故事区 ── */
.auth-visual {
  position: relative;
  isolation: isolate;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 36px 40px;
  color: #FFFFFF;
  background: #080D19;
}

.visual-bg {
  position: absolute;
  inset: 0;
  z-index: -2;
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center;
}

.visual-scrim {
  position: absolute;
  inset: 0;
  z-index: -1;
  background:
    linear-gradient(180deg, rgba(6, 11, 23, 0.48) 0%, rgba(6, 11, 23, 0.25) 38%, rgba(6, 11, 23, 0.90) 100%),
    radial-gradient(circle at 15% 85%, rgba(37, 99, 235, 0.28), transparent 55%);
}

.visual-brand {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 7px 14px;
  border-radius: 999px;
  background: rgba(11, 18, 32, 0.56);
  border: 1px solid rgba(255, 255, 255, 0.16);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  color: #FFFFFF;
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-decoration: none;
}

.brand-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #6FA8FF;
  box-shadow: 0 0 8px #6FA8FF;
}

.visual-bottom {
  max-width: 440px;
}

.visual-eyebrow {
  margin: 0 0 10px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.14em;
  color: #93C5FD;
}

.visual-bottom h1 {
  margin: 0;
  font-size: clamp(28px, 3vw, 36px);
  font-weight: 700;
  line-height: 1.24;
  letter-spacing: -0.025em;
  color: #FFFFFF;
}

.visual-lead {
  margin: 14px 0 22px;
  font-size: 14px;
  line-height: 1.75;
  color: rgba(241, 245, 249, 0.80);
}

.visual-pillars {
  list-style: none;
  padding: 18px 0 0;
  margin: 0;
  border-top: 1px solid rgba(255, 255, 255, 0.14);
  display: grid;
  gap: 8px;
}

.visual-pillars li {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  color: rgba(226, 232, 240, 0.85);
}

.visual-pillars li::before {
  content: '';
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #6FA8FF;
}

/* ── 右侧极简表单区 ── */
.auth-form-pane {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 44px 48px;
  background: var(--ds-surface);
}

.auth-form-inner {
  width: 100%;
  max-width: 400px;
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.auth-mode-switch {
  width: 100%;
  display: grid;
  grid-template-columns: 1fr 1fr;
}

.form-heading h2 {
  margin: 0;
  font-size: 24px;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--ds-ink);
}

.form-heading p {
  margin: 6px 0 0;
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--ds-ink-3);
}

.auth-notice-box {
  padding: 12px 14px;
  border-radius: var(--ds-r-sm);
  font-size: 13px;
  line-height: 1.55;
}

.auth-notice-box.is-success {
  background: var(--ds-safe-bg);
  border: 1px solid var(--ds-safe-border);
  color: var(--ds-safe);
}

.auth-notice-box.is-error {
  background: var(--ds-rush-bg);
  border: 1px solid var(--ds-rush-border);
  color: #BE123C;
}

.minimal-auth-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.label-with-tag {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.optional-tag {
  font-size: 11.5px;
  color: var(--ds-ink-muted);
}

.field-hint {
  font-size: 12px;
  color: var(--ds-ink-3);
  line-height: 1.5;
}

.auth-code-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: stretch;
  gap: 8px;
}

.auth-code-input {
  min-width: 0;
  font-variant-numeric: tabular-nums;
}

.auth-code-button {
  padding-inline: 12px;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.auth-code-button:disabled {
  opacity: 1;
  color: var(--ds-ink-3);
  background: var(--ds-surface-muted);
}

.email-feedback-error {
  color: var(--ds-rush);
}

.password-input-wrap {
  position: relative;
  display: flex;
  align-items: center;
}

.password-input-wrap .ds-input {
  padding-right: 64px;
}

.pwd-toggle-btn {
  position: absolute;
  right: 8px;
  height: 30px;
  padding: 0 10px;
  border: 0;
  border-radius: 8px;
  background: var(--ds-surface-muted);
  color: var(--ds-ink-2);
  font-size: 12px;
  font-weight: 600;
}

.pwd-toggle-btn:hover {
  background: var(--ds-border);
}

.auth-submit-btn {
  width: 100%;
  margin-top: 4px;
}

.auth-switch-footer {
  margin: 0;
  text-align: center;
  font-size: 13px;
  color: var(--ds-ink-3);
}

.recovery-link {
  border: 0;
  background: transparent;
  color: #b8dcff;
  padding: 2px 0;
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.recovery-link:hover, .recovery-link:focus-visible {
  text-decoration: underline;
  text-underline-offset: 3px;
}

.auth-switch-footer a {
  color: var(--ds-brand);
  font-weight: 600;
  text-decoration: none;
  margin-left: 4px;
}

.auth-switch-footer a:hover {
  text-decoration: underline;
}

@media (max-width: 920px) {
  .auth-split-card {
    grid-template-columns: 1fr;
    min-height: 0;
  }
  .auth-visual {
    min-height: 260px;
    padding: 28px;
  }
  .visual-pillars {
    display: none;
  }
  .auth-form-pane {
    padding: 32px 24px;
  }
}
</style>
