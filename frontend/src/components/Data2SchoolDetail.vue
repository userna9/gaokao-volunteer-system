<script setup lang="ts">
import { watch, ref, computed, nextTick } from 'vue'
import SchoolBadge from './SchoolBadge.vue'
import SchoolFavoriteButton from './SchoolFavoriteButton.vue'
import SchoolIntro from './SchoolIntro.vue'
import CampusMap from './CampusMap.vue'
import { currentUser } from '../auth'
import { type SchoolPortal, type ContentItem, display, policyNames } from '../schoolPortal'
import '../school-portal.css'

const props = defineProps<{ schoolId: number }>()
const emit = defineEmits<{
  (e: 'back'): void
  (e: 'view-school', name: string, destination: 'specials' | 'admissions' | 'groups'): void
  (e: 'manage', id: number): void
  (e: 'favorite-sign-in', id: number): void
}>()

const data = ref<SchoolPortal | null>(null)
const loading = ref(false)
const error = ref('')
const tab = ref('overview')
const campusIndex = ref(0)
const departmentQuery = ref('')
const departmentGroup = ref('')
const departmentLimit = ref(12)
const policyYear = ref('')
const policyType = ref('')
const activePolicyId = ref('')
const playing = ref(false)
const failedMedia = ref(new Set<string>())
const dialog = ref<HTMLDialogElement | null>(null)
const lightboxIndex = ref(0)
let lastFocus: HTMLElement | null = null

const portal = computed(() => data.value?.portal)
const photos = computed(() => portal.value?.media.filter(x => x.data.media_type !== 'video') || [])
const videos = computed(() => portal.value?.media.filter(x => x.data.media_type === 'video') || [])
const hero = computed(() => photos.value.find(x => x.data.media_type === 'cover') || photos.value[0])
const heroImageUrl = computed(() =>
  hero.value && !failedMedia.value.has(hero.value.id)
    ? hero.value.data.url
    : '/images/cinematic/library.jpg'
)
const campus = computed(() => portal.value?.campus[campusIndex.value])
const departmentGroups = computed(() => [...new Set(portal.value?.department.map(x => x.data.group).filter(Boolean) || [])] as string[])
const departments = computed(() =>
  portal.value?.department.filter(
    x =>
      (!departmentGroup.value || x.data.group === departmentGroup.value) &&
      (x.data.title + ' ' + (x.data.majors || []).join(' ')).includes(departmentQuery.value.trim())
  ) || []
)
const policies = computed(() =>
  portal.value?.policy
    .filter(x => (!policyYear.value || String(x.data.year) === policyYear.value) && (!policyType.value || x.data.policy_type === policyType.value))
    .sort((a, b) => b.data.year - a.data.year) || []
)
const years = computed(() => [...new Set(portal.value?.policy.map(x => x.data.year) || [])].sort((a, b) => b - a))
const activePolicy = computed(() => policies.value.find(x => x.id === activePolicyId.value) || policies.value[0])
const tabs = computed(() => [
  ['overview', '学校概况', ''],
  ['departments', '院系设置', portal.value?.department.length || ''],
  ['campus', '校园与位置', portal.value?.campus.length || ''],
  ['policies', '招生政策', portal.value?.policy.length || ''],
  ['jobs', '就业与升学', ''],
])
const jobFields = [
  ['year', '统计年份'],
  ['employment_rate', '就业率原值'],
  ['postgraduate_rate', '读研率原值'],
  ['abroad_rate', '出国率原值'],
  ['salary', '薪资原文'],
  ['company_top', '就业单位原文'],
  ['province_dist', '地区分布原始编码'],
]

function mediaFailed(item: ContentItem) {
  failedMedia.value = new Set([...failedMedia.value, item.id])
}

async function openPhoto(index: number) {
  lightboxIndex.value = Math.max(0, index)
  lastFocus = document.activeElement as HTMLElement
  await nextTick()
  dialog.value?.showModal()
}

function closePhoto() {
  dialog.value?.close()
}

function photoStep(step: number) {
  lightboxIndex.value = (lightboxIndex.value + step + photos.value.length) % photos.value.length
}

watch([departmentQuery, departmentGroup], () => {
  departmentLimit.value = 12
})

watch(
  () => props.schoolId,
  async (id, _old, onCleanup) => {
    const controller = new AbortController()
    onCleanup(() => {
      controller.abort()
      dialog.value?.close()
    })
    data.value = null
    error.value = ''
    loading.value = true
    tab.value = 'overview'
    campusIndex.value = 0
    playing.value = false
    departmentQuery.value = ''
    departmentGroup.value = ''
    policyYear.value = ''
    policyType.value = ''
    activePolicyId.value = ''
    failedMedia.value = new Set()
    try {
      const response = await fetch(`/api/content/schools/${id}`, { signal: controller.signal })
      const result = await response.json()
      if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : '院校资料暂时无法读取，请稍后重试。')
      data.value = result
    } catch (e) {
      if (!controller.signal.aborted) error.value = e instanceof Error ? e.message : '读取失败'
    } finally {
      if (!controller.signal.aborted) loading.value = false
    }
  },
  { immediate: true }
)
</script>

<template>
  <section class="school-portal" aria-label="院校详情">
    <!-- 加载与异常状态 -->
    <div v-if="loading || error" class="sp-body-wrap">
      <div class="sp-back">
        <button type="button" @click="emit('back')">← 返回院校库</button>
      </div>
      <div v-if="loading" class="sp-empty" role="status">正在整理院校资料…</div>
      <div v-if="error" class="ds-notice ds-notice-error" role="alert">{{ error }}</div>
    </div>

    <template v-if="data && portal">
      <!-- 1. Apple 产品页式顶部电影感校园横幅 -->
      <header class="sp-cinematic-banner">
        <div class="sp-banner-media">
          <video
            v-if="playing && videos[0] && videos[0].data.playback_mode !== 'external'"
            :key="videos[0].id"
            :src="videos[0].data.url"
            :poster="videos[0].data.poster_url || heroImageUrl"
            controls
            autoplay
            playsinline
            preload="metadata"
            @error="mediaFailed(videos[0])"
          />
          <img
            v-else
            :src="heroImageUrl"
            :alt="hero ? hero.data.title : `${data.school.name}校园氛围图`"
            fetchpriority="high"
            referrerpolicy="no-referrer"
            @error="hero && mediaFailed(hero)"
          />
        </div>
        <div class="sp-banner-scrim" aria-hidden="true"></div>

        <div class="sp-banner-inner">
          <div class="sp-banner-topbar">
            <button type="button" class="sp-crumb-btn" @click="emit('back')">← 返回院校库</button>

            <div class="sp-banner-media-pills">
              <button
                v-if="photos.length"
                type="button"
                class="sp-glass-pill"
                :class="{ active: !playing }"
                @click="playing = false; openPhoto(hero ? photos.findIndex(x => x.id === hero!.id) : 0)"
              >校园相册 · {{ photos.length }}</button>
              <a
                v-if="videos[0]?.data.playback_mode === 'external'"
                class="sp-glass-pill"
                :href="videos[0].data.source_url"
                target="_blank"
                rel="noopener noreferrer"
              >▷ 观看院校视频 ↗</a>
              <button
                v-else-if="videos.length"
                type="button"
                class="sp-glass-pill"
                :class="{ active: playing }"
                @click="playing = !playing"
              >{{ playing ? '返回封面' : '▷ 播放院校视频' }}</button>
              <button
                v-if="currentUser?.role === 'admin'"
                type="button"
                class="sp-glass-pill"
                @click="emit('manage', schoolId)"
              >维护资料 ↗</button>
            </div>
          </div>

          <div class="sp-banner-bottom">
            <div class="sp-identity">
              <div class="sp-identity-badge">
                <SchoolBadge :id="schoolId" :name="data.school.name" />
              </div>
              <div class="sp-identity-copy">
                <span class="sp-banner-eyebrow">UNIVERSITY PROFILE · 认识一所大学</span>
                <h1>{{ data.school.name }}</h1>
                <p class="sp-banner-sub">
                  {{ [data.school.province, data.school.city, data.school.school_type, data.school.school_nature].filter(Boolean).join(' · ') }}
                  <template v-if="data.school.motto"> · 「{{ data.school.motto }}」</template>
                </p>
                <div class="sp-banner-tags">
                  <span v-if="data.school.is_985">985 工程</span>
                  <span v-if="data.school.is_211">211 工程</span>
                  <span v-if="data.school.dual_class && !['其他', '无', '0'].includes(String(data.school.dual_class))">{{ data.school.dual_class }}</span>
                  <span v-if="data.school.type_name">{{ data.school.type_name }}</span>
                </div>
              </div>
            </div>

            <div class="sp-banner-ctas">
              <SchoolFavoriteButton :school-id="schoolId" @sign-in="id => emit('favorite-sign-in', id)" />
              <button type="button" class="sp-glass-pill" @click="emit('view-school', data.school.name, 'specials')">开设专业</button>
              <button type="button" class="sp-glass-pill" @click="emit('view-school', data.school.name, 'groups')">专业组与选科</button>
              <button type="button" class="ds-btn ds-btn-primary ds-btn-sm" @click="emit('view-school', data.school.name, 'admissions')">
                查看历年录取 ↗
              </button>
            </div>
          </div>
        </div>
      </header>

      <!-- 2. 核心办学参数栏 -->
      <section class="sp-spec-strip" aria-label="学校关键信息">
        <div class="sp-spec-inner">
          <div class="sp-spec-item">
            <span>建校年份</span>
            <strong class="ds-tabular">{{ display(data.school.create_date) }}<template v-if="data.school.create_date"> 年</template></strong>
          </div>
          <div class="sp-spec-item">
            <span>主管部门</span>
            <strong>{{ portal.profile.belong || '待补充' }}</strong>
          </div>
          <div class="sp-spec-item">
            <span>办学性质</span>
            <strong>{{ display(data.school.school_nature) }}</strong>
          </div>
          <div class="sp-spec-item">
            <span>学校官网</span>
            <a v-if="portal.profile.school_site" :href="portal.profile.school_site" target="_blank" rel="noopener noreferrer">访问学校官网 ↗</a>
            <strong v-else>待补充</strong>
          </div>
          <div class="sp-spec-item">
            <span>招生官网</span>
            <a v-if="portal.profile.admission_site" :href="portal.profile.admission_site" target="_blank" rel="noopener noreferrer">招生信息网 ↗</a>
            <strong v-else>待补充</strong>
          </div>
          <div class="sp-spec-item">
            <span>招生咨询电话</span>
            <strong class="ds-tabular">{{ portal.profile.phone || '待补充' }}</strong>
          </div>
        </div>
      </section>

      <!-- 3. 吸顶横向模块切换标签 -->
      <div class="sp-sticky-nav">
        <nav class="sp-tabs" aria-label="院校资料分类">
          <button
            v-for="[key, label, count] in tabs"
            :key="key"
            type="button"
            :aria-current="tab === key ? 'page' : undefined"
            :class="{ active: tab === key }"
            @click="tab = String(key)"
          >
            {{ label }}
            <small v-if="count">{{ count }}</small>
          </button>
        </nav>
      </div>

      <!-- 4. 浅色模块化资料区 -->
      <div class="sp-body-wrap">
        <div class="sp-main-grid">
          <div class="sp-main-content">
            <!-- 学校概况 -->
            <template v-if="tab === 'overview'">
              <SchoolIntro :key="schoolId" :source="data.intro?.intro" />

              <section class="sp-card">
                <div class="sp-section-title">
                  <div>
                    <p class="sp-eyebrow">CAMPUS MOMENTS</p>
                    <h2>校园实景与影像相册</h2>
                  </div>
                  <span>已收录 {{ photos.length }} 张图片</span>
                </div>
                <div v-if="photos.length" class="sp-gallery" :class="{ 'is-single': photos.length === 1 }">
                  <figure v-for="(item, index) in photos" :key="item.id" :class="{ 'is-main-photo': index === 0 }">
                    <button type="button" @click="openPhoto(index)">
                      <img
                        v-if="!failedMedia.has(item.id)"
                        :src="item.data.url"
                        :alt="item.data.title"
                        loading="lazy"
                        referrerpolicy="no-referrer"
                        @error="mediaFailed(item)"
                      />
                      <span v-else class="sp-image-error">图片暂不可用</span>
                      <span>{{ item.data.title }}</span>
                    </button>
                    <figcaption>
                      <span v-if="photos.length === 1" class="sp-photo-place">{{ [data.school.province, data.school.city].filter(Boolean).join(' · ') }}</span>
                      <a :href="item.data.source_url" target="_blank" rel="noopener noreferrer">
                        {{ item.data.provider === 'amap' ? '高德地点照片' : item.data.provider === 'commons' ? 'Wikimedia Commons' : '图片来源' }} ↗
                      </a>
                      <template v-if="item.data.license_name">
                        · {{ item.data.creator }} ·
                        <a :href="item.data.license_url || item.data.source_url" target="_blank" rel="noopener noreferrer">{{ item.data.license_name }}</a>
                      </template>
                    </figcaption>
                  </figure>
                </div>
                <p v-else class="sp-empty">该校实景照片暂未收录，顶部横幅为通用校园图书馆氛围示意。</p>
                <p class="sp-caption">图片逐张标注来源；地点照片由地图或开放图库提供，具体拍摄校区与年份以原始来源为准。</p>
              </section>

              <section class="sp-card sp-explore">
                <div>
                  <h2>结合专业与历年录取，继续深入了解</h2>
                  <p>将学校的整体印象与目标生源省的具体录取位次放在一起比对。</p>
                </div>
                <button type="button" class="sp-primary button-arrow" @click="emit('view-school', data.school.name, 'admissions')">
                  查看历年录取数据 <span class="button-glyph" aria-hidden="true">↗</span>
                </button>
              </section>
            </template>

            <!-- 院系设置 -->
            <section v-else-if="tab === 'departments'" class="sp-card">
              <div class="sp-section-title">
                <div>
                  <p class="sp-eyebrow">SCHOOLS & DEPARTMENTS</p>
                  <h2>院系设置</h2>
                </div>
                <span>已收录 {{ portal.department.length }} 项</span>
              </div>
              <p class="sp-caption">{{ portal.profile.department_note || '按学院与学部整理；也可通过「开设专业」单独检索。' }}</p>
              <p v-if="portal.profile.department_site" class="sp-caption">
                <a class="sp-source" :href="portal.profile.department_site" target="_blank" rel="noopener noreferrer">查看学校官方院系目录 ↗</a>
              </p>
              <div v-if="portal.department.length" class="sp-filters">
                <input v-model="departmentQuery" aria-label="搜索院系或专业" placeholder="搜索学院、院系或下设专业…" maxlength="100" />
                <select v-model="departmentGroup" aria-label="选择学部">
                  <option value="">全部学部 / 类别</option>
                  <option v-for="group in departmentGroups" :key="group" :value="group">{{ group }}</option>
                </select>
              </div>
              <div class="sp-department-list">
                <article v-for="item in departments.slice(0, departmentLimit)" :key="item.id">
                  <div>
                    <small>{{ item.data.group }}</small>
                    <h3>{{ item.data.title }}</h3>
                    <a v-if="item.data.website" :href="item.data.website" target="_blank" rel="noopener noreferrer">院系官网 ↗</a>
                  </div>
                  <div>
                    <div v-if="item.data.majors?.length" class="sp-major-chips">
                      <span v-for="major in item.data.majors" :key="major">{{ major }}</span>
                    </div>
                    <p v-else class="sp-caption">下设本科专业对应关系待补充</p>
                    <a class="sp-source" :href="item.data.source_url" target="_blank" rel="noopener noreferrer">资料来源 ↗</a>
                  </div>
                </article>
              </div>
              <p v-if="!departments.length" class="sp-empty">
                {{ portal.department.length ? '没有匹配的院系，请调整搜索条件。' : portal.profile.department_site ? '可通过官方目录查看该校各院系。' : '该校院系资料尚未收录。' }}
              </p>
              <button v-if="departments.length > departmentLimit" type="button" class="sp-load-more" @click="departmentLimit += 12">
                展开更多（剩余 {{ departments.length - departmentLimit }} 项）
              </button>
            </section>

            <!-- 校园与位置 -->
            <section v-else-if="tab === 'campus'" class="sp-card">
              <div class="sp-section-title">
                <div>
                  <p class="sp-eyebrow">FIND YOUR CAMPUS</p>
                  <h2>校区地址与位置</h2>
                </div>
                <span>{{ portal.campus.length }} 个已收录校区</span>
              </div>
              <div v-if="portal.campus.length" class="sp-campus-tabs">
                <button
                  v-for="(item, index) in portal.campus"
                  :key="item.id"
                  type="button"
                  :class="{ active: campusIndex === index }"
                  :aria-pressed="campusIndex === index"
                  @click="campusIndex = index"
                >{{ item.data.title }}</button>
              </div>
              <div v-if="campus" class="sp-campus-detail">
                <CampusMap :address="campus.data.address" :name="campus.data.title" />
                <div>
                  <p class="sp-eyebrow">校区地址</p>
                  <h3>{{ campus.data.title }}</h3>
                  <p class="sp-address">{{ campus.data.address }}</p>
                  <div class="sp-map-actions">
                    <a class="sp-primary" :href="campus.map_url" target="_blank" rel="noopener noreferrer">在高德地图中查看 ↗</a>
                    <a :href="campus.navigation_url" target="_blank" rel="noopener noreferrer">规划路线 ↗</a>
                  </div>
                  <p class="sp-caption">{{ campus.data.source_note }}</p>
                  <a :href="campus.data.source_url" target="_blank" rel="noopener noreferrer" class="sp-source">地址来源 ↗</a>
                </div>
              </div>
              <div v-else class="sp-campus-detail">
                <CampusMap :address="data.school.name" :name="data.school.name" :city="data.school.city || data.school.province || ''" school-search />
                <div>
                  <p class="sp-eyebrow">学校位置</p>
                  <h3>{{ data.school.name }}</h3>
                  <p class="sp-caption">尚未收录分校区详细地址。地图按学校名称与所在地检索，具体就读校区请结合当年招生章程核对。</p>
                  <a
                    class="sp-primary"
                    :href="'https://uri.amap.com/search?keyword=' + encodeURIComponent((data.school.city || data.school.province || '') + data.school.name)"
                    target="_blank"
                    rel="noopener noreferrer"
                  >在高德地图中查看 ↗</a>
                </div>
              </div>
              <section v-if="portal.facility.length" class="sp-facilities">
                <h3>校园设施</h3>
                <article v-for="item in portal.facility" :key="item.id">
                  <h4>{{ item.data.title }} <small>{{ item.data.campus }}</small></h4>
                  <p>{{ item.data.description }}</p>
                  <a class="sp-source" :href="item.data.source_url" target="_blank" rel="noopener noreferrer">资料来源 ↗</a>
                </article>
              </section>
            </section>

            <!-- 招生政策 -->
            <section v-else-if="tab === 'policies'" class="sp-card">
              <div class="sp-section-title">
                <div>
                  <p class="sp-eyebrow">ADMISSIONS POLICY</p>
                  <h2>招生政策与章程要点</h2>
                </div>
                <span>以学校当年正式发布为准</span>
              </div>
              <div class="sp-filters">
                <select v-model="policyYear" aria-label="政策年份">
                  <option value="">全部年份</option>
                  <option v-for="year in years" :key="year" :value="String(year)">{{ year }} 年</option>
                </select>
                <select v-model="policyType" aria-label="政策类型">
                  <option value="">全部政策类别</option>
                  <option v-for="(label, key) in policyNames" :key="key" :value="key">{{ label }}</option>
                </select>
              </div>
              <div v-if="policies.length" class="sp-policy-picks">
                <button
                  v-for="item in policies"
                  :key="item.id"
                  type="button"
                  :class="{ active: activePolicy?.id === item.id }"
                  @click="activePolicyId = item.id"
                >
                  <span>{{ item.data.year }} · {{ policyNames[item.data.policy_type] }}</span>
                  {{ item.data.title }}
                </button>
              </div>
              <article v-if="activePolicy" class="sp-policy">
                <span class="sp-policy-label">{{ activePolicy.data.scope }} · {{ activePolicy.data.year }}</span>
                <h3>{{ activePolicy.data.title }}</h3>
                <p class="sp-policy-summary">{{ activePolicy.data.summary }}</p>
                <div v-for="(section, index) in activePolicy.data.sections" :key="section.title" class="sp-policy-section">
                  <span>{{ String(Number(index) + 1).padStart(2, '0') }}</span>
                  <div>
                    <h4>{{ section.title }}</h4>
                    <p>{{ section.text }}</p>
                  </div>
                </div>
                <a class="sp-primary" :href="activePolicy.data.source_url" target="_blank" rel="noopener noreferrer">阅读学校官方原文 ↗</a>
                <p class="sp-caption">{{ activePolicy.data.source_note }}</p>
              </article>
              <p v-else class="sp-empty">
                {{ portal.policy.length ? '当前筛选下暂无政策。' : '该校招生章程尚未收录，请通过学校本科招生官网查阅当年正式章程。' }}
              </p>
            </section>

            <!-- 就业与升学 -->
            <section v-else class="sp-card">
              <div class="sp-section-title">
                <div>
                  <p class="sp-eyebrow">AFTER GRADUATION</p>
                  <h2>就业与升学参考</h2>
                </div>
              </div>
              <p class="sp-caption">来源：导入的学校就业质量资料原值。不同统计年份与口径不可直接横向比较；0 值和薪资保留原样。</p>
              <dl class="sp-job-grid">
                <div v-for="[key, label] in jobFields" :key="key">
                  <dt>{{ label }}</dt>
                  <dd>{{ display(data.job?.[key]) }}</dd>
                </div>
              </dl>
            </section>
          </div>

          <!-- 右侧快捷入口侧栏 -->
          <aside class="sp-sidebar">
            <section class="sp-card">
              <p class="sp-eyebrow">QUICK ACCESS</p>
              <h2>报考数据直达</h2>
              <button type="button" @click="emit('view-school', data.school.name, 'admissions')">
                <span>历年专业录取</span>
                <small>分省最低分、位次与选科</small>
                <b>↗</b>
              </button>
              <button type="button" @click="emit('view-school', data.school.name, 'groups')">
                <span>专业组与选科</span>
                <small>核对院校专业组编码要求</small>
                <b>↗</b>
              </button>
              <button type="button" @click="emit('view-school', data.school.name, 'specials')">
                <span>开设本科专业</span>
                <small>专业类、学制与学科评估</small>
                <b>↗</b>
              </button>
              <a class="sp-lib-link" :href="'#library?school=' + encodeURIComponent(data.school.name)">检索资料库相关文件 ↗</a>
            </section>

            <section class="sp-card sp-coverage">
              <h3>资料收录概览</h3>
              <ul>
                <li
                  v-for="[label, count] in [
                    ['校园影像', portal.media.length],
                    ['院系设置', portal.department.length],
                    ['校区地址', portal.campus.length],
                    ['招生政策', portal.policy.length],
                  ]"
                  :key="String(label)"
                >
                  <span>{{ label }}</span>
                  <strong class="ds-tabular">{{ count ? count + ' 项' : '待补充' }}</strong>
                </li>
              </ul>
              <p>收录项仅代表站内整理进度，不代表学校实际院系或校区总数。</p>
            </section>

            <details class="sp-data-note">
              <summary>数据来源与口径说明</summary>
              <p>{{ data.note }}</p>
              <p v-if="portal.profile.source_note">{{ portal.profile.source_note }}</p>
              <p v-for="message in data.conflicts" :key="message">{{ message }}</p>
              <p v-if="portal.profile.source_url">
                <a class="sp-source" :href="portal.profile.source_url" target="_blank" rel="noopener noreferrer">学校资料来源 ↗</a>
              </p>
              <p>基础数据来自 gaokao_data2，拓展资料逐条保留来源链接。正式填报请以所在省当年招生计划为准。</p>
            </details>
          </aside>
        </div>
      </div>

      <!-- 相册预览弹窗 -->
      <dialog
        ref="dialog"
        class="sp-lightbox"
        aria-label="校园图片预览"
        @close="lastFocus?.focus()"
        @click="(event: MouseEvent) => { if (event.target === dialog) closePhoto() }"
        @keydown.left.prevent="photoStep(-1)"
        @keydown.right.prevent="photoStep(1)"
      >
        <div v-if="photos[lightboxIndex]">
          <button type="button" class="sp-lightbox-close" aria-label="关闭图片" @click="closePhoto">×</button>
          <img :src="photos[lightboxIndex]!.data.url" :alt="photos[lightboxIndex]!.data.title" referrerpolicy="no-referrer" />
          <div class="sp-lightbox-footer">
            <button type="button" aria-label="上一张图片" @click="photoStep(-1)">← 上一张</button>
            <span>{{ photos[lightboxIndex]!.data.title }} · {{ lightboxIndex + 1 }} / {{ photos.length }}</span>
            <button type="button" aria-label="下一张图片" @click="photoStep(1)">下一张 →</button>
          </div>
          <p v-if="photos[lightboxIndex]!.data.attribution" class="sp-lightbox-credit">{{ photos[lightboxIndex]!.data.attribution }}</p>
          <p v-if="photos[lightboxIndex]!.data.license_name" class="sp-lightbox-credit">
            <a :href="photos[lightboxIndex]!.data.license_url || photos[lightboxIndex]!.data.source_url" target="_blank" rel="noopener noreferrer">
              {{ photos[lightboxIndex]!.data.license_name }}
            </a>
          </p>
          <a :href="photos[lightboxIndex]!.data.source_url" target="_blank" rel="noopener noreferrer">查看图片原始来源 ↗</a>
        </div>
      </dialog>
    </template>
  </section>
</template>

<style scoped>
.sp-gallery {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}
.sp-gallery .is-main-photo { grid-column: span 2; }
.sp-gallery .is-main-photo :is(img, .sp-image-error) { aspect-ratio: 2 / 1; }
.sp-gallery.is-single { grid-template-columns: minmax(0, 1fr); }
.sp-gallery.is-single .is-main-photo {
  display: grid;
  grid-template-columns: minmax(0, 2.8fr) minmax(130px, 1fr);
  gap: 16px;
  align-items: end;
  grid-column: auto;
}
.sp-gallery.is-single figcaption { padding: 16px 14px; border-left: 2px solid var(--ds-brand-border); }
.sp-photo-place { display: block; margin-bottom: 6px; font-size: 14px; font-weight: 650; color: var(--ds-ink); }
@media (max-width: 700px) {
  .sp-gallery { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .sp-gallery.is-single .is-main-photo { grid-template-columns: minmax(0, 1fr); gap: 4px; }
  .sp-gallery.is-single figcaption { padding: 6px 10px; }
}
</style>
