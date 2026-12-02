<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { currentUser, authReady, authRequest } from '../auth'
import {
  kindNames,
  policyNames,
  emptyProfile,
  type SchoolProfile,
  type ContentKind,
  type ContentItem,
} from '../schoolPortal'

const props = defineProps<{ schoolId: number }>()
const emit = defineEmits<{ (e: 'back'): void }>()

const schoolName = ref('')
const items = ref<ContentItem[]>([])
const profile = ref<SchoolProfile>(emptyProfile())
const profileRevision = ref(0)

const kind = ref<ContentKind | 'profile'>('profile')
const selectedId = ref('')
const form = ref<Record<string, any>>({})
const published = ref(false)
const revision = ref(0)
const majorsText = ref('')

const loading = ref(false)
const saving = ref(false)
const error = ref('')
const notice = ref('')
const fileInput = ref<HTMLInputElement | null>(null)

const visibleItems = computed(() => items.value.filter(x => x.kind === kind.value))
const selectedKindName = computed(() =>
  kind.value === 'profile' ? '联系方式' : kindNames[kind.value],
)

const fields: Record<
  string,
  { key: string; label: string; long?: boolean; url?: boolean; required?: boolean; max: number }[]
> = {
  profile: [
    { key: 'belong', label: '主管部门', max: 100 },
    { key: 'school_site', label: '学校官网', url: true, max: 2048 },
    { key: 'admission_site', label: '招生官网', url: true, max: 2048 },
    { key: 'department_site', label: '官方院系目录', url: true, max: 2048 },
    { key: 'phone', label: '招生电话', max: 200 },
    { key: 'email', label: '招生邮箱', max: 200 },
    { key: 'department_note', label: '院系资料口径说明', long: true, max: 600 },
  ],
  media: [
    { key: 'url', label: '图片 / 视频链接', url: true, required: true, max: 2048 },
    { key: 'poster_url', label: '视频封面链接（可选）', url: true, max: 2048 },
    { key: 'campus', label: '所属校区（可选）', max: 100 },
  ],
  campus: [{ key: 'address', label: '完整校区地址', required: true, max: 500 }],
  department: [
    { key: 'group', label: '学部 / 机构类别（可选）', max: 100 },
    { key: 'website', label: '院系官网', url: true, max: 2048 },
  ],
  policy: [
    { key: 'scope', label: '适用范围', max: 100 },
    { key: 'summary', label: '阅读摘要', long: true, max: 1200 },
  ],
  facility: [
    { key: 'campus', label: '所属校区（可选）', max: 100 },
    { key: 'description', label: '设施说明', long: true, required: true, max: 1000 },
  ],
}

async function load() {
  if (!authReady.value || currentUser.value?.role !== 'admin') return
  loading.value = true
  error.value = ''
  try {
    const result = await authRequest(`/api/content/admin/schools/${props.schoolId}`)
    schoolName.value = result.school.name
    items.value = result.items
    profile.value = result.profile.data
    profileRevision.value = result.profile.revision
  } catch (e) {
    error.value = e instanceof Error ? e.message : '读取失败'
  } finally {
    loading.value = false
  }
}

function edit(item?: ContentItem) {
  selectedId.value = item?.id || ''
  revision.value = item?.revision || 0
  published.value = item?.published || false
  notice.value = ''
  error.value = ''
  form.value = item
    ? JSON.parse(JSON.stringify(item.data))
    : {
        title: '',
        source_url: '',
        source_note: '',
        ...(kind.value === 'media'
          ? {
              media_type: 'photo',
              playback_mode: 'inline',
              url: '',
              poster_url: '',
              campus: '',
              rights: 'source_link',
            }
          : {}),
        ...(kind.value === 'campus'
          ? { address: '', latitude: null, longitude: null, coordinate_system: '' }
          : {}),
        ...(kind.value === 'department' ? { group: '', website: '', majors: [] } : {}),
        ...(kind.value === 'policy'
          ? {
              year: new Date().getFullYear(),
              policy_type: 'charter',
              scope: '普通本科',
              summary: '',
              sections: [],
            }
          : {}),
        ...(kind.value === 'facility' ? { campus: '', description: '' } : {}),
      }
  majorsText.value = (form.value.majors || []).join('\n')
}

watch(kind, () => edit())

watch(
  [() => props.schoolId, authReady, () => currentUser.value?.id],
  () => {
    schoolName.value = ''
    items.value = []
    void load()
  },
  { immediate: true },
)

async function saveProfile() {
  saving.value = true
  error.value = ''
  notice.value = ''
  try {
    const result = await authRequest(
      `/api/content/admin/schools/${props.schoolId}/profile`,
      'POST',
      { data: profile.value, expected_revision: profileRevision.value },
      true,
    )
    profileRevision.value = result.revision
    notice.value = '联系方式与资料说明已保存，院校详情页即时生效。'
  } catch (e) {
    error.value = e instanceof Error ? e.message : '保存失败'
  } finally {
    saving.value = false
  }
}

async function saveItem() {
  saving.value = true
  error.value = ''
  notice.value = ''
  try {
    if (kind.value === 'department') {
      form.value.majors = majorsText.value
        .split('\n')
        .map(x => x.trim())
        .filter(Boolean)
    }
    const result = await authRequest(
      `/api/content/admin/schools/${props.schoolId}/items` +
        (selectedId.value ? '?item_id=' + selectedId.value : ''),
      'POST',
      {
        kind: kind.value,
        data: form.value,
        published: published.value,
        expected_revision: revision.value,
      },
      true,
    )
    await load()
    const saved = items.value.find(x => x.id === result.id)
    if (saved) edit(saved)
    notice.value = published.value ? '已发布，可返回院校详情页查看。' : '已保存为草稿，访客不可见。'
  } catch (e) {
    error.value = e instanceof Error ? e.message : '保存失败'
  } finally {
    saving.value = false
  }
}

async function upload(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size > 5_000_000) {
    error.value = '请选择 5MB 以内的 JPG、PNG 或 WebP 图片'
    return
  }
  saving.value = true
  error.value = ''
  try {
    const encoded = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(String(reader.result).split(',')[1]!)
      reader.onerror = reject
      reader.readAsDataURL(file)
    })
    const result = await authRequest(
      `/api/content/admin/schools/${props.schoolId}/upload`,
      'POST',
      { image_base64: encoded },
      true,
    )
    form.value.url = result.url
    form.value.rights = 'owned'
    notice.value = '图片已上传；请确认版权标注后保存此条目，图片才会在院校页展示。'
  } catch (e) {
    error.value = e instanceof Error ? e.message : '上传失败'
  } finally {
    saving.value = false
    if (fileInput.value) fileInput.value.value = ''
  }
}
</script>

<template>
  <section class="admin-studio" aria-label="院校资料维护工作台">
    <div v-if="!authReady" class="ds-card admin-state" role="status">
      <p>正在确认管理员身份…</p>
    </div>

    <div v-else-if="currentUser?.role !== 'admin'" class="ds-card admin-state">
      <h2>访问受限</h2>
      <p>院校内容维护工作台仅对系统管理员开放，请先使用管理员账号登录。</p>
      <button type="button" class="ds-btn ds-btn-secondary" @click="emit('back')">
        ← 返回院校详情页
      </button>
    </div>

    <template v-else>
      <!-- 顶部工作台工具条 -->
      <header class="ds-card studio-topbar">
        <div class="topbar-left">
          <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" @click="emit('back')">
            ← 返回院校页
          </button>
          <div class="school-title-block">
            <strong>{{ schoolName || '目标院校' }} · 内容管理</strong>
            <small>支持草稿保存与公开审计发布；取消勾选「公开展示」后保存即可下架。</small>
          </div>
        </div>
        <button
          type="button"
          class="ds-btn ds-btn-secondary ds-btn-sm"
          :disabled="saving || loading"
          @click="load"
        >
          {{ loading ? '同步中…' : '重新同步数据' }}
        </button>
      </header>

      <!-- 模块切换标签 -->
      <nav class="ds-segmented studio-tabs" aria-label="维护资料分类">
        <button
          type="button"
          :class="{ active: kind === 'profile' }"
          @click="kind = 'profile'"
        >
          联系方式
        </button>
        <button
          v-for="(label, key) in kindNames"
          :key="key"
          type="button"
          :class="{ active: kind === key }"
          @click="kind = key"
        >
          {{ label }}
        </button>
      </nav>

      <div v-if="error" class="ds-notice ds-notice-error" role="alert">{{ error }}</div>
      <div v-if="notice" class="ds-notice studio-success" role="status">{{ notice }}</div>
      <p v-if="loading" class="loading-caption" role="status">正在读取院校资料…</p>

      <!-- 模式 A：基础联系方式表单 -->
      <form
        v-if="kind === 'profile' && !loading"
        class="ds-card editor-card is-single"
        @submit.prevent="saveProfile"
      >
        <div class="editor-head">
          <h3>联系方式与口径说明</h3>
          <span class="ds-badge ds-tabular">修订版本 v{{ profileRevision }}</span>
        </div>

        <div class="editor-grid-two">
          <label
            v-for="field in fields.profile"
            :key="field.key"
            class="ds-field"
            :class="{ 'span-two': field.long }"
          >
            <span>{{ field.label }}</span>
            <textarea
              v-if="field.long"
              v-model="profile[field.key as keyof SchoolProfile]"
              class="ds-textarea"
              :maxlength="field.max"
              rows="3"
            />
            <input
              v-else
              v-model="profile[field.key as keyof SchoolProfile]"
              class="ds-input"
              :type="field.url ? 'url' : 'text'"
              :maxlength="field.max"
            />
          </label>

          <label class="ds-field span-two">
            <span>资料来源链接</span>
            <input v-model="profile.source_url" class="ds-input" type="url" maxlength="2048" />
          </label>

          <label class="ds-field span-two">
            <span>来源与核验说明</span>
            <textarea v-model="profile.source_note" class="ds-textarea" maxlength="600" rows="3" />
          </label>
        </div>

        <div class="editor-footer">
          <button class="ds-btn ds-btn-primary" type="submit" :disabled="saving">
            {{ saving ? '正在保存…' : '保存联系方式' }}
          </button>
        </div>
      </form>

      <!-- 模式 B：多条目列表 + 详情编辑器 -->
      <div v-else-if="!loading" class="studio-split">
        <aside class="ds-card item-rail">
          <button type="button" class="ds-btn ds-btn-primary new-item-btn" @click="edit()">
            ＋ 新建{{ selectedKindName }}
          </button>

          <div v-if="visibleItems.length" class="item-list">
            <button
              v-for="item in visibleItems"
              :key="item.id"
              type="button"
              class="item-entry"
              :class="{ 'is-active': selectedId === item.id }"
              @click="edit(item)"
            >
              <strong>{{ item.data.title || '未命名条目' }}</strong>
              <div class="entry-meta">
                <span class="status-dot" :class="item.published ? 'is-live' : 'is-draft'">
                  {{ item.published ? '已发布' : '草稿 / 已下架' }}
                </span>
                <small class="ds-tabular">v{{ item.revision }}</small>
              </div>
            </button>
          </div>
          <p v-else class="rail-empty">当前分类下暂无条目，可点击上方按钮新建草稿。</p>
        </aside>

        <form class="ds-card editor-card" @submit.prevent="saveItem">
          <div class="editor-head">
            <h3>{{ selectedId ? `编辑${selectedKindName}` : `新建${selectedKindName}` }}</h3>
            <span class="ds-badge ds-tabular">
              版本 v{{ revision }} · {{ selectedId ? '已有条目' : '新草稿' }}
            </span>
          </div>

          <label class="ds-field">
            <span>条目标题</span>
            <input v-model="form.title" class="ds-input" required maxlength="160" />
          </label>

          <!-- 媒体专属字段 -->
          <template v-if="kind === 'media'">
            <div class="editor-grid-two">
              <label class="ds-field">
                <span>素材类型</span>
                <select v-model="form.media_type" class="ds-select">
                  <option value="cover">顶部横幅封面图</option>
                  <option value="photo">校园环境照片</option>
                  <option value="video">院校宣传视频</option>
                </select>
              </label>

              <label v-if="form.media_type === 'video'" class="ds-field">
                <span>播放方式</span>
                <select v-model="form.playback_mode" class="ds-select">
                  <option value="inline">站内播放器</option>
                  <option value="external">跳转来源页观看</option>
                </select>
              </label>

              <label class="ds-field">
                <span>素材权属标注</span>
                <select v-model="form.rights" class="ds-select">
                  <option value="source_link">外部公开来源链接</option>
                  <option value="owned">自有素材</option>
                  <option value="licensed">已取得授权</option>
                </select>
              </label>
            </div>

            <div v-if="form.media_type !== 'video'" class="upload-zone">
              <div class="upload-zone-head">
                <strong>上传本地校园图片</strong>
                <small>支持 5MB 以内的 JPG、PNG、WebP；仅上传自有或获授权图片，上传后请保存条目。</small>
              </div>
              <input
                ref="fileInput"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                :disabled="saving"
                @change="upload"
              />
              <img
                v-if="form.url && form.media_type !== 'video'"
                class="media-preview-img"
                :src="form.url"
                alt="素材预览"
                referrerpolicy="no-referrer"
              />
            </div>
          </template>

          <!-- 政策专属字段 -->
          <div v-if="kind === 'policy'" class="editor-grid-two">
            <label class="ds-field">
              <span>政策年份</span>
              <input
                v-model.number="form.year"
                class="ds-input"
                type="number"
                min="2000"
                max="2100"
                required
              />
            </label>
            <label class="ds-field">
              <span>政策类型</span>
              <select v-model="form.policy_type" class="ds-select">
                <option v-for="(label, key) in policyNames" :key="key" :value="key">
                  {{ label }}
                </option>
              </select>
            </label>
          </div>

          <!-- 分类动态字段 -->
          <label v-for="field in fields[kind]" :key="field.key" class="ds-field">
            <span>{{ field.label }}</span>
            <textarea
              v-if="field.long"
              v-model="form[field.key]"
              class="ds-textarea"
              :maxlength="field.max"
              :required="field.required"
              rows="4"
            />
            <input
              v-else
              v-model="form[field.key]"
              class="ds-input"
              :type="
                field.url && !String(form[field.key] || '').startsWith('/media/') ? 'url' : 'text'
              "
              :maxlength="field.max"
              :required="field.required"
            />
          </label>

          <!-- 院系专业列表 -->
          <label v-if="kind === 'department'" class="ds-field">
            <span>对应本科专业（每行一个，仅在官方来源明确时填写）</span>
            <textarea v-model="majorsText" class="ds-textarea" rows="6" maxlength="22000" />
          </label>

          <!-- 政策条款要点列表 -->
          <div v-if="kind === 'policy'" class="policy-clauses-block">
            <div class="clauses-head">
              <h4>条款阅读要点</h4>
              <button
                type="button"
                class="ds-btn ds-btn-secondary ds-btn-sm"
                :disabled="form.sections?.length >= 15"
                @click="form.sections.push({ title: '', text: '' })"
              >
                ＋ 添加条款要点
              </button>
            </div>

            <div
              v-for="(section, index) in form.sections"
              :key="index"
              class="clause-item-card"
            >
              <div class="clause-top">
                <span>要点 #{{ Number(index) + 1 }}</span>
                <button
                  type="button"
                  class="clause-remove-btn"
                  @click="form.sections.splice(index, 1)"
                >
                  移除
                </button>
              </div>
              <label class="ds-field">
                <span>要点标题</span>
                <input v-model="section.title" class="ds-input" maxlength="80" required />
              </label>
              <label class="ds-field">
                <span>要点内容说明</span>
                <textarea
                  v-model="section.text"
                  class="ds-textarea"
                  maxlength="1500"
                  rows="3"
                  required
                />
              </label>
            </div>
          </div>

          <label class="ds-field">
            <span>官方来源链接</span>
            <input v-model="form.source_url" class="ds-input" type="url" maxlength="2048" />
          </label>

          <label class="ds-field">
            <span>来源与统计口径说明</span>
            <textarea v-model="form.source_note" class="ds-textarea" maxlength="600" rows="3" />
          </label>

          <label class="publish-toggle-card">
            <input v-model="published" type="checkbox" />
            <div>
              <strong>公开展示此条目</strong>
              <small>勾选后保存将立即在院校详情页对外展示；取消勾选则保存为内部草稿。</small>
            </div>
          </label>

          <div class="editor-footer">
            <button type="submit" class="ds-btn ds-btn-primary" :disabled="saving">
              {{ saving ? '正在保存…' : published ? '保存并公开展示' : '保存为草稿' }}
            </button>
          </div>
        </form>
      </div>
    </template>
  </section>
</template>

<style scoped>
.admin-studio {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.admin-state {
  padding: 52px 28px;
  text-align: center;
  max-width: 520px;
  margin-inline: auto;
}

.admin-state h2 {
  margin: 0 0 8px;
  font-size: 20px;
  color: var(--ds-ink);
}

.admin-state p {
  margin: 0 0 20px;
  font-size: 14px;
  color: var(--ds-ink-3);
}

.studio-topbar {
  padding: 16px 22px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px;
}

.topbar-left {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}

.school-title-block {
  display: grid;
  gap: 2px;
}

.school-title-block strong {
  font-size: 16px;
  font-weight: 700;
  color: var(--ds-ink);
}

.school-title-block small {
  font-size: 12px;
  color: var(--ds-ink-3);
}

.studio-tabs {
  align-self: flex-start;
}

.studio-success {
  background: var(--ds-safe-bg);
  border-color: var(--ds-safe-border);
  color: var(--ds-safe);
}

.loading-caption {
  margin: 0;
  font-size: 13.5px;
  color: var(--ds-ink-3);
}

.studio-split {
  display: grid;
  grid-template-columns: 296px minmax(0, 1fr);
  gap: 22px;
  align-items: start;
}

.item-rail {
  position: sticky;
  top: calc(var(--ds-nav-h) + 24px);
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  max-height: calc(100svh - var(--ds-nav-h) - 48px);
  overflow-y: auto;
}

.new-item-btn {
  width: 100%;
}

.item-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.item-entry {
  display: grid;
  gap: 6px;
  width: 100%;
  padding: 12px 14px;
  text-align: left;
  border-radius: 12px;
  border: 1px solid var(--ds-border);
  background: var(--ds-surface);
  transition: border-color 160ms ease, background 160ms ease;
}

.item-entry:hover:not(.is-active) {
  background: var(--ds-surface-subtle);
}

.item-entry.is-active {
  background: var(--ds-brand-soft);
  border-color: var(--ds-brand-border);
}

.item-entry strong {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ds-ink);
  line-height: 1.45;
}

.entry-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11.5px;
}

.status-dot {
  font-weight: 600;
}

.status-dot.is-live {
  color: var(--ds-safe);
}

.status-dot.is-draft {
  color: var(--ds-ink-muted);
}

.entry-meta small {
  color: var(--ds-ink-3);
}

.rail-empty {
  margin: 4px 0;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--ds-ink-3);
}

.editor-card {
  padding: 26px 30px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.editor-card.is-single {
  max-width: 880px;
}

.editor-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--ds-border-soft);
}

.editor-head h3 {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--ds-ink);
}

.editor-grid-two {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.span-two {
  grid-column: 1 / -1;
}

.upload-zone {
  padding: 16px 18px;
  border-radius: var(--ds-r-sm);
  border: 1px dashed var(--ds-border-strong);
  background: var(--ds-surface-subtle);
  display: grid;
  gap: 12px;
}

.upload-zone-head {
  display: grid;
  gap: 3px;
}

.upload-zone-head strong {
  font-size: 13px;
  color: var(--ds-ink);
}

.upload-zone-head small {
  font-size: 12px;
  color: var(--ds-ink-3);
}

.upload-zone input[type='file'] {
  font-size: 12.5px;
}

.media-preview-img {
  max-height: 190px;
  max-width: 100%;
  border-radius: 10px;
  border: 1px solid var(--ds-border);
  object-fit: contain;
}

.policy-clauses-block {
  display: grid;
  gap: 14px;
  padding: 18px;
  border-radius: var(--ds-r-md);
  background: var(--ds-surface-subtle);
  border: 1px solid var(--ds-border);
}

.clauses-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.clauses-head h4 {
  margin: 0;
  font-size: 14.5px;
  font-weight: 700;
  color: var(--ds-ink);
}

.clause-item-card {
  padding: 16px;
  border-radius: 12px;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  display: grid;
  gap: 12px;
}

.clause-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  font-weight: 700;
  color: var(--ds-ink-2);
}

.clause-remove-btn {
  border: 0;
  background: transparent;
  color: var(--ds-rush);
  font-size: 12px;
  font-weight: 600;
}

.publish-toggle-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 14px 16px;
  border-radius: var(--ds-r-sm);
  border: 1px solid var(--ds-border);
  background: var(--ds-surface-subtle);
  cursor: pointer;
}

.publish-toggle-card input {
  width: 18px;
  height: 18px;
  margin-top: 2px;
  accent-color: var(--ds-brand);
}

.publish-toggle-card strong {
  display: block;
  font-size: 13.5px;
  color: var(--ds-ink);
}

.publish-toggle-card small {
  display: block;
  margin-top: 3px;
  font-size: 12px;
  color: var(--ds-ink-3);
}

.editor-footer {
  display: flex;
  align-items: center;
  gap: 16px;
  padding-top: 6px;
}

@media (max-width: 920px) {
  .studio-split {
    grid-template-columns: 1fr;
  }
  .item-rail {
    position: static;
    max-height: 280px;
  }
  .editor-grid-two {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 600px) {
  .editor-card {
    padding: 20px;
  }
}
</style>
