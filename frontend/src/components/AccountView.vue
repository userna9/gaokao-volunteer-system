<script setup lang="ts">
import { ref, watch } from 'vue'
import { authRequest, currentUser, authReady, signedOut, uploadAvatar, deleteAvatar } from '../auth'
import AdminUsers from './AdminUsers.vue'
import AccountEmailBinding from './AccountEmailBinding.vue'
import SchoolFavorites from './SchoolFavorites.vue'
import VolunteerPlans from './VolunteerPlans.vue'

const props = defineProps<{ tab: string }>()
const emit = defineEmits<{ navigate: [view: 'home' | 'login' | 'account', tab?: string]; school: [id: number]; browse: [] }>()

const nickname = ref('')
const avatar = ref('blue')
const current = ref('')
const password = ref('')
const confirm = ref('')
const devicePassword = ref('')

const busy = ref(false)
const success = ref('')
const error = ref('')
const shown = ref(false)
const errorAction = ref('change-password')

const avatarBusy = ref(false)
const avatarError = ref('')
const avatarStage = ref('')
const fileInput = ref<HTMLInputElement | null>(null)

const avatars = [
  { key: 'blue', name: '晴空蓝' },
  { key: 'teal', name: '湖水青' },
  { key: 'violet', name: '鸢尾紫' },
  { key: 'rose', name: '蔷薇粉' },
  { key: 'amber', name: '日光橙' },
  { key: 'slate', name: '岩石灰' },
]

watch(
  currentUser,
  user => {
    if (user) {
      nickname.value = user.nickname
      avatar.value = user.avatar_key
    }
  },
  { immediate: true },
)

watch(
  () => props.tab,
  () => {
    error.value = ''
    success.value = ''
    current.value = ''
    password.value = ''
    confirm.value = ''
    devicePassword.value = ''
    shown.value = false
  },
)

async function save() {
  busy.value = true
  error.value = ''
  success.value = ''
  try {
    currentUser.value = (
      await authRequest('profile', 'PATCH', { nickname: nickname.value, avatar_key: avatar.value }, true)
    ).user
    success.value = '个人资料已保存'
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}

/* 上传真实照片：浏览器会自动压缩，原图放宽到 20MB */
const AVATAR_MAX_INPUT = 20 * 1024 * 1024
const AVATAR_TYPES = ['image/jpeg', 'image/png', 'image/webp']

function pickAvatarFile() {
  avatarError.value = ''
  fileInput.value?.click()
}

async function onAvatarFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  avatarError.value = ''
  if (!AVATAR_TYPES.includes(file.type)) {
    avatarError.value = '请选择 JPG、PNG 或 WebP 格式的图片'
    return
  }
  if (file.size > AVATAR_MAX_INPUT) {
    avatarError.value = '图片超过 20MB，请先缩小后再上传'
    return
  }
  avatarBusy.value = true
  avatarStage.value = file.size > 400 * 1024 ? '正在压缩图片…' : '正在上传…'
  try {
    currentUser.value = await uploadAvatar(file, stage => {
      avatarStage.value = stage
    })
    success.value = '头像已更新'
  } catch (e) {
    avatarError.value = (e as Error).message
  } finally {
    avatarBusy.value = false
    avatarStage.value = ''
  }
}

async function removeCustomAvatar() {
  avatarBusy.value = true
  avatarError.value = ''
  try {
    currentUser.value = await deleteAvatar()
    success.value = '已恢复默认头像'
  } catch (e) {
    avatarError.value = (e as Error).message
  } finally {
    avatarBusy.value = false
  }
}

async function secure(action: 'change-password' | 'logout-all') {
  errorAction.value = action
  error.value = ''
  success.value = ''
  if (action === 'change-password' && password.value !== confirm.value) {
    error.value = '两次输入的新密码不一致'
    return
  }
  busy.value = true
  try {
    await authRequest(
      action,
      'POST',
      action === 'change-password'
        ? { current_password: current.value, new_password: password.value }
        : { current_password: devicePassword.value },
      true,
    )
    current.value = ''
    password.value = ''
    confirm.value = ''
    devicePassword.value = ''
    signedOut(
      action === 'change-password'
        ? '密码已修改，所有设备已退出，请使用新密码登录'
        : '所有设备已退出，请重新登录',
    )
    emit('navigate', 'login')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="account-workspace" aria-label="个人账户工作台">
    <div v-if="!authReady" class="ds-card state-box" role="status">
      <p>正在加载账号信息…</p>
    </div>

    <div v-else-if="!currentUser" class="ds-card state-box">
      <h2>登录后管理你的个人账号</h2>
      <p>修改个人昵称、自定义头像与登录安全设置前，请先验证账号身份。</p>
      <a class="ds-btn ds-btn-primary" href="/login/" @click.prevent="emit('navigate', 'login')">
        前往登录
      </a>
    </div>

    <div v-else class="account-grid" :class="{ 'has-plan': tab === 'volunteer-plans' }">
      <!-- 左侧账户概览与菜单 -->
      <aside class="ds-card account-sidebar">
        <div class="profile-summary">
          <img
            class="profile-avatar"
            :src="currentUser.avatar_url"
            alt="当前头像"
            width="76"
            height="76"
          />
          <strong>{{ currentUser.nickname }}</strong>
          <span class="profile-handle">@{{ currentUser.username }}</span>
          <span class="ds-badge" :class="currentUser.role === 'admin' ? 'ds-badge-brand' : ''">
            {{ currentUser.role === 'admin' ? '管理员账号' : '普通用户' }}
          </span>
        </div>

        <nav class="account-nav" aria-label="账号设置分类">
          <a
            href="/account/"
            class="account-nav-link"
            :class="{ 'is-active': !['security', 'users', 'favorites', 'volunteer-plans'].includes(tab) }"
            @click.prevent="emit('navigate', 'account')"
          >
            <strong>个人资料</strong>
            <small>头像上传、预设色板与昵称</small>
          </a>
          <a
            href="/account/?tab=favorites"
            class="account-nav-link"
            :class="{ 'is-active': tab === 'favorites' }"
            :aria-current="tab === 'favorites' ? 'page' : undefined"
            @click.prevent="emit('navigate', 'account', 'favorites')"
          >
            <strong>我的收藏</strong>
            <small>查看收藏的院校</small>
          </a>
          <a
            href="/account/?tab=volunteer-plans"
            class="account-nav-link"
            :class="{ 'is-active': tab === 'volunteer-plans' }"
            :aria-current="tab === 'volunteer-plans' ? 'page' : undefined"
            @click.prevent="emit('navigate', 'account', 'volunteer-plans')"
          >
            <strong>我的志愿表</strong>
            <small>按文件夹整理备选院校</small>
          </a>
          <a
            v-if="currentUser.role === 'admin'"
            href="/account/?tab=users"
            class="account-nav-link"
            :class="{ 'is-active': tab === 'users' }"
            @click.prevent="emit('navigate', 'account', 'users')"
          >
            <strong>用户管理</strong>
            <small>查看注册账号</small>
          </a>
          <a
            href="/account/?tab=security"
            class="account-nav-link"
            :class="{ 'is-active': tab === 'security' }"
            @click.prevent="emit('navigate', 'account', 'security')"
          >
            <strong>账号安全</strong>
            <small>绑定邮箱、修改密码和管理登录设备</small>
          </a>
        </nav>
      </aside>

      <!-- 右侧设置面板 -->
      <div class="account-panels">
        <SchoolFavorites v-if="tab === 'favorites'" :key="currentUser.id" @school="id => emit('school', id)" @browse="emit('browse')" />
        <VolunteerPlans v-else-if="tab === 'volunteer-plans'" :key="currentUser.id" @school="id => emit('school', id)" @browse="emit('browse')" />
        <AdminUsers v-else-if="tab === 'users' && currentUser.role === 'admin'" />
        <template v-else-if="tab !== 'security'">
          <form class="ds-card settings-card" @submit.prevent="save">
            <header class="card-head">
              <h2>个人资料设置</h2>
              <p>管理你的公开展示昵称与头像风格。</p>
            </header>

            <fieldset class="avatar-studio">
              <legend>头像设置</legend>

              <div class="avatar-upload-box">
                <img
                  class="upload-preview-img"
                  :src="currentUser.avatar_url"
                  alt="当前头像预览"
                  width="76"
                  height="76"
                />
                <div class="upload-copy">
                  <strong>
                    {{ currentUser.avatar_custom ? '正在使用你上传的自定义照片' : '正在使用系统预设色块头像' }}
                  </strong>
                  <small>
                    支持 JPG、PNG、WebP，原图最大 20MB。上传前浏览器会自动压缩至 1280 像素以内并居中裁切为正方形。
                  </small>
                  <div class="upload-btn-row">
                    <button
                      type="button"
                      class="ds-btn ds-btn-secondary ds-btn-sm"
                      :disabled="avatarBusy"
                      @click="pickAvatarFile"
                    >
                      {{
                        avatarBusy
                          ? avatarStage || '正在处理…'
                          : currentUser.avatar_custom
                            ? '更换自定义照片'
                            : '上传自定义照片'
                      }}
                    </button>
                    <button
                      v-if="currentUser.avatar_custom"
                      type="button"
                      class="ds-btn ds-btn-ghost ds-btn-sm"
                      :disabled="avatarBusy"
                      @click="removeCustomAvatar"
                    >
                      恢复默认头像
                    </button>
                    <input
                      ref="fileInput"
                      type="file"
                      accept="image/jpeg,image/png,image/webp"
                      hidden
                      @change="onAvatarFileChange"
                    />
                  </div>
                  <p v-if="avatarError" class="inline-feedback is-error" role="alert">
                    {{ avatarError }}
                  </p>
                </div>
              </div>

              <div class="preset-label">或选择预设色彩头像</div>
              <div class="avatar-preset-grid">
                <button
                  v-for="item in avatars"
                  :key="item.key"
                  type="button"
                  class="preset-tile"
                  :class="{ 'is-chosen': avatar === item.key }"
                  :aria-label="item.name + '头像'"
                  :aria-pressed="avatar === item.key"
                  @click="avatar = item.key"
                >
                  <img :src="'/images/avatars/' + item.key + '.svg'" alt="" width="48" height="48" />
                  <span>{{ item.name }}</span>
                  <i v-if="avatar === item.key" class="chosen-check" aria-hidden="true">✓</i>
                </button>
              </div>
            </fieldset>

            <div class="ds-field">
              <label class="ds-field-label" for="profile-nickname">显示昵称</label>
              <input
                id="profile-nickname"
                v-model="nickname"
                class="ds-input"
                required
                maxlength="50"
                autocomplete="nickname"
              />
            </div>

            <div class="meta-info-grid">
              <div class="meta-cell">
                <span>登录账号（不可修改）</span>
                <strong>{{ currentUser.username }}</strong>
              </div>
              <div class="meta-cell">
                <span>账号权限</span>
                <strong>{{ currentUser.role === 'admin' ? '管理员' : '普通用户' }}</strong>
              </div>
              <div class="meta-cell">
                <span>注册日期</span>
                <strong class="ds-tabular">
                  {{ new Date(currentUser.created_at).toLocaleDateString('zh-CN') }}
                </strong>
              </div>
            </div>

            <p v-if="success" class="inline-feedback is-success" role="status">{{ success }}</p>
            <p v-if="error" class="inline-feedback is-error" role="alert">{{ error }}</p>

            <div class="card-actions">
              <button type="submit" class="ds-btn ds-btn-primary" :disabled="busy">
                {{ busy ? '正在保存…' : '保存个人资料' }}
              </button>
            </div>
          </form>
        </template>

        <template v-else>
          <AccountEmailBinding />

          <form class="ds-card settings-card" @submit.prevent="secure('change-password')">
            <header class="card-head">
              <h2>修改登录密码</h2>
              <p>密码需为 8～128 个字符，建议使用较长且不易猜测的密码；修改成功后所有在线设备将重新登录。</p>
            </header>

            <div class="ds-field">
              <label class="ds-field-label" for="current-password">当前密码</label>
              <input
                id="current-password"
                v-model="current"
                class="ds-input"
                :type="shown ? 'text' : 'password'"
                required
                maxlength="128"
                autocomplete="current-password"
              />
            </div>

            <div class="ds-field">
              <label class="ds-field-label" for="new-password">新密码</label>
              <div class="pwd-row">
                <input
                  id="new-password"
                  v-model="password"
                  class="ds-input"
                  :type="shown ? 'text' : 'password'"
                  required
                  minlength="8"
                  maxlength="128"
                  autocomplete="new-password"
                  placeholder="至少 8 个字符，可使用中文短语"
                />
                <button
                  type="button"
                  class="pwd-toggle"
                  :aria-pressed="shown"
                  @click="shown = !shown"
                >
                  {{ shown ? '隐藏' : '显示' }}
                </button>
              </div>
            </div>

            <div class="ds-field">
              <label class="ds-field-label" for="confirm-new-password">确认新密码</label>
              <input
                id="confirm-new-password"
                v-model="confirm"
                class="ds-input"
                :type="shown ? 'text' : 'password'"
                required
                maxlength="128"
                autocomplete="new-password"
              />
            </div>

            <p v-if="error && errorAction === 'change-password'" class="inline-feedback is-error" role="alert">
              {{ error }}
            </p>

            <div class="card-actions">
              <button type="submit" class="ds-btn ds-btn-primary" :disabled="busy">
                {{ busy ? '正在处理…' : '确认修改密码' }}
              </button>
            </div>
          </form>

          <form class="ds-card settings-card" @submit.prevent="secure('logout-all')">
            <header class="card-head">
              <h2>登录设备与会话安全</h2>
              <p>如果你曾在学校机房或公共电脑上登录，可在此强制退出包括当前浏览器在内的全部设备会话。</p>
            </header>

            <div class="ds-field">
              <label class="ds-field-label" for="device-password">输入当前密码验证身份</label>
              <input
                id="device-password"
                v-model="devicePassword"
                class="ds-input"
                type="password"
                autocomplete="current-password"
                required
                maxlength="128"
              />
            </div>

            <p v-if="error && errorAction === 'logout-all'" class="inline-feedback is-error" role="alert">
              {{ error }}
            </p>

            <div class="card-actions">
              <button type="submit" class="ds-btn ds-btn-danger-outline" :disabled="busy">
                退出所有已登录设备
              </button>
            </div>
          </form>
        </template>
      </div>
    </div>
  </section>
</template>

<style scoped>
.account-workspace {
  min-width: 0;
}

.state-box {
  padding: 56px 28px;
  text-align: center;
  max-width: 520px;
  margin-inline: auto;
}

.state-box h2 {
  margin: 0 0 8px;
  font-size: 20px;
  color: var(--ds-ink);
}

.state-box p {
  margin: 0 0 22px;
  font-size: 14px;
  color: var(--ds-ink-3);
}

.account-grid {
  display: grid;
  grid-template-columns: 272px minmax(0, 1fr);
  gap: 24px;
  align-items: start;
}

.account-sidebar {
  position: sticky;
  top: calc(var(--ds-nav-h) + 24px);
  padding: 24px 18px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.profile-summary {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 6px;
  padding-bottom: 18px;
  border-bottom: 1px solid var(--ds-border-soft);
}

.profile-avatar {
  width: 76px;
  height: 76px;
  border-radius: 50%;
  object-fit: cover;
  border: 2px solid var(--ds-border);
  margin-bottom: 4px;
}

.profile-summary strong {
  font-size: 16px;
  font-weight: 700;
  color: var(--ds-ink);
}

.profile-handle {
  font-size: 12.5px;
  color: var(--ds-ink-3);
  margin-bottom: 4px;
}

.account-nav {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.account-nav-link {
  display: grid;
  gap: 3px;
  padding: 12px 14px;
  border-radius: 12px;
  border: 1px solid transparent;
  text-decoration: none;
  transition: background var(--ds-dur-fast) var(--ds-ease), border-color var(--ds-dur-fast) var(--ds-ease);
}

.account-nav-link:hover:not(.is-active) {
  background: var(--ds-surface-subtle);
}

.account-nav-link.is-active {
  background: var(--ds-brand-soft);
  border-color: var(--ds-brand-border);
}

.account-nav-link strong {
  font-size: 14px;
  font-weight: 700;
  color: var(--ds-ink);
}

.account-nav-link.is-active strong {
  color: var(--ds-brand);
}

.account-nav-link small {
  font-size: 12px;
  color: var(--ds-ink-3);
}

.account-panels {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.settings-card {
  padding: 28px 32px;
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.card-head {
  padding-bottom: 16px;
  border-bottom: 1px solid var(--ds-border-soft);
}

.card-head h2 {
  margin: 0;
  font-size: 19px;
  font-weight: 700;
  color: var(--ds-ink);
}

.card-head p {
  margin: 6px 0 0;
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--ds-ink-3);
}

.avatar-studio {
  margin: 0;
  padding: 18px 20px;
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  background: var(--ds-surface-subtle);
}

.avatar-studio legend {
  padding: 0 8px;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--ds-ink-2);
}

.avatar-upload-box {
  display: flex;
  align-items: center;
  gap: 18px;
}

.upload-preview-img {
  width: 72px;
  height: 72px;
  border-radius: 50%;
  object-fit: cover;
  flex-shrink: 0;
  border: 2px solid #FFFFFF;
  box-shadow: var(--ds-shadow-xs);
}

.upload-copy {
  display: grid;
  gap: 6px;
}

.upload-copy strong {
  font-size: 14px;
  color: var(--ds-ink);
}

.upload-copy small {
  font-size: 12px;
  line-height: 1.55;
  color: var(--ds-ink-3);
}

.upload-btn-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 4px;
}

.preset-label {
  margin: 18px 0 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ds-ink-3);
}

.avatar-preset-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 10px;
}

.preset-tile {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 12px 8px;
  border-radius: 12px;
  border: 1px solid var(--ds-border);
  background: var(--ds-surface);
  transition: border-color 160ms ease, box-shadow 160ms ease;
}

.preset-tile:hover {
  border-color: var(--ds-brand-border);
}

.preset-tile.is-chosen {
  border-color: var(--ds-brand);
  box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.16);
}

.preset-tile img {
  width: 44px;
  height: 44px;
  border-radius: 50%;
}

.preset-tile span {
  font-size: 11.5px;
  color: var(--ds-ink-2);
  font-weight: 500;
}

.chosen-check {
  position: absolute;
  top: 6px;
  right: 6px;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: var(--ds-brand);
  color: #FFFFFF;
  font-style: normal;
  font-size: 11px;
  display: grid;
  place-items: center;
}

.meta-info-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  padding: 16px;
  border-radius: var(--ds-r-sm);
  background: var(--ds-surface-subtle);
  border: 1px solid var(--ds-border-soft);
}

.meta-cell {
  display: grid;
  gap: 4px;
}

.meta-cell span {
  font-size: 12px;
  color: var(--ds-ink-3);
}

.meta-cell strong {
  font-size: 14px;
  color: var(--ds-ink);
}

.pwd-row {
  position: relative;
  display: flex;
  align-items: center;
}

.pwd-row .ds-input {
  padding-right: 64px;
}

.pwd-toggle {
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

.inline-feedback {
  margin: 0;
  padding: 12px 14px;
  border-radius: var(--ds-r-sm);
  font-size: 13px;
}

.inline-feedback.is-success {
  background: var(--ds-safe-bg);
  border: 1px solid var(--ds-safe-border);
  color: var(--ds-safe);
}

.inline-feedback.is-error {
  background: var(--ds-rush-bg);
  border: 1px solid var(--ds-rush-border);
  color: #BE123C;
}

.card-actions {
  display: flex;
  justify-content: flex-start;
}

.ds-btn-danger-outline {
  background: var(--ds-surface);
  border-color: var(--ds-rush-border);
  color: var(--ds-rush);
}

.ds-btn-danger-outline:hover:not(:disabled) {
  background: var(--ds-rush-bg);
  border-color: var(--ds-rush);
}

@media (max-width: 920px) {
  .account-grid {
    grid-template-columns: 1fr;
  }
  .account-sidebar {
    position: static;
  }
  .account-grid.has-plan .account-panels {
    grid-row: 1;
  }
  .account-nav {
    display: grid;
    grid-template-columns: 1fr 1fr;
  }
  .avatar-preset-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 600px) {
  .settings-card {
    padding: 20px;
  }
  .account-nav,
  .meta-info-grid {
    grid-template-columns: 1fr;
  }
  .avatar-upload-box {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
