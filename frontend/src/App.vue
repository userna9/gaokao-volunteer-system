<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { currentPath, pageHref, readRoute, updatePageMetadata, type View } from './pageRoute'
import AppNavbar from './components/AppNavbar.vue'
import InnerPageHero, { type Crumb } from './components/InnerPageHero.vue'
import ResearchPageHeader from './components/ResearchPageHeader.vue'
import PageContainer from './components/PageContainer.vue'
import PageTransition from './components/PageTransition.vue'
import CinematicHome from './components/CinematicHome.vue'
import { restoreAuth, authNotice, currentUser } from './auth'

const Data2Catalog = defineAsyncComponent(() => import('./components/Data2Catalog.vue'))
const Data2Trial = defineAsyncComponent(() => import('./components/Data2Trial.vue'))
const Data2ScoreRank = defineAsyncComponent(() => import('./components/Data2ScoreRank.vue'))
const Data2SchoolDetail = defineAsyncComponent(() => import('./components/Data2SchoolDetail.vue'))
const SchoolContentAdmin = defineAsyncComponent(() => import('./components/SchoolContentAdmin.vue'))
const Data2Groups = defineAsyncComponent(() => import('./components/Data2Groups.vue'))
const Data2Dictionary = defineAsyncComponent(() => import('./components/Data2Dictionary.vue'))
const MentorDirectory = defineAsyncComponent(() => import('./components/MentorDirectory.vue'))
const AuthView = defineAsyncComponent(() => import('./components/AuthView.vue'))
const AccountView = defineAsyncComponent(() => import('./components/AccountView.vue'))
const ResourceLibrary = defineAsyncComponent(() => import('./components/ResourceLibrary.vue'))
const HistoricalPlan = defineAsyncComponent(() => import('./components/HistoricalPlan.vue'))
const PopularMajors = defineAsyncComponent(() => import('./components/PopularMajors.vue'))
const UniversityRankings = defineAsyncComponent(() => import('./components/UniversityRankings.vue'))
const PopularCities = defineAsyncComponent(() => import('./components/PopularCities.vue'))
const CityJournalHero = defineAsyncComponent(() => import('./components/CityJournalHero.vue'))
const AiAnalysis = defineAsyncComponent(() => import('./components/AiAnalysis.vue'))
const provinces = '北京 天津 河北 山西 内蒙古 辽宁 吉林 黑龙江 上海 江苏 浙江 安徽 福建 江西 山东 河南 湖北 湖南 广东 广西 海南 重庆 四川 贵州 云南 西藏 陕西 甘肃 青海 宁夏 新疆'.split(' ')

const view = ref<View>('home')
const animatePage = ref(false)
const routeMotion = ref('workspace')
const accountTab = ref('')
const selectedSchool = ref('')
const selectedSchoolId = ref(0)
const routeQuery = ref('')
const routeProvince = ref('')
const routeCity = ref('')
const heroSearch = ref('')
const isResearchPage = computed(() => ['library', 'admissions', 'score-rank', 'groups', 'plan', 'dictionary', 'university-rankings', 'popular-majors'].includes(view.value))

const pageMode = computed<'cinematic' | 'light-workspace' | 'dark-ai'>(() => {
  if (view.value === 'ai') return 'dark-ai'
  if (['home', 'school-detail', 'popular-cities', 'mentor'].includes(view.value)) return 'cinematic'
  return 'light-workspace'
})

interface HeroConfig {
  crumbs: Crumb[]
  eyebrow: string
  title: string
  subtitle: string
  searchable?: boolean
  placeholder?: string
  compact?: boolean
}

const innerHero = computed<HeroConfig | null>(() => {
  switch (view.value) {
    case 'schools':
      return {
        crumbs: [{ label: '首页', view: 'home' }, { label: '探索', view: 'schools' }, { label: '院校库' }],
        eyebrow: 'EXPLORE UNIVERSITIES',
        title: '探索理想大学',
        subtitle: '从所在地区、办学层次到院校标签与录取入口，结构化对比全国高校资料。',
        searchable: true,
        placeholder: '搜索大学名称、关键词（例如：武汉大学、理工大学）…',
      }
    case 'specials':
      return {
        crumbs: [{ label: '首页', view: 'home' }, { label: '探索', view: 'schools' }, { label: '专业库' }],
        eyebrow: 'ACADEMIC MAJORS',
        title: '专业目录与方向检索',
        subtitle: '按专业名称或目标高校检索专业类、修业年限与学科评估原始记录。',
        searchable: true,
        placeholder: '搜索专业名称（例如：计算机科学与技术、法学、临床医学）…',
      }
    case 'popular-cities':
      return {
        crumbs: [{ label: '首页', view: 'home' }, { label: '探索', view: 'schools' }, { label: '热门城市' }],
        eyebrow: 'CITY EDITORIAL',
        title: '去一座城，开启大学四年',
        subtitle: '从高校集聚度、区域产业生态到生活通勤节奏，认识十座代表性求学城市。',
      }
    case 'university-rankings':
      return {
        crumbs: [{ label: '首页', view: 'home' }, { label: '探索', view: 'schools' }, { label: '院校排名' }],
        eyebrow: 'RANKING SYSTEMS',
        title: '主流大学排行榜参考',
        subtitle: '对比软科、QS、THE 与 ARWU 的评价维度与统计口径，理性看待大学排名。',
      }
    case 'popular-majors':
      return {
        crumbs: [{ label: '首页', view: 'home' }, { label: '探索', view: 'schools' }, { label: '热门专业' }],
        eyebrow: 'MAJOR ATTENTION INDEX',
        title: '普通本科专业关注榜',
        subtitle: '按周度、月度与累计周期追踪本科专业浏览热度，一键联动查询开设院校。',
      }
    case 'admissions':
      return {
        crumbs: [{ label: '首页', view: 'home' }, { label: '数据工具', view: 'admissions' }, { label: '历年录取' }],
        eyebrow: 'ADMISSIONS ANALYTICS',
        title: '历年专业录取数据查询',
        subtitle: '按生源省份、年份、院校与专业检索历年最低分、最低位次与选科原文。',
      }
    case 'score-rank':
      return {
        crumbs: [{ label: '首页', view: 'home' }, { label: '数据工具', view: 'admissions' }, { label: '一分一段' }],
        eyebrow: 'SCORE DISTRIBUTION',
        title: '一分一段表与位次分布',
        subtitle: '交互式查看各省各科类分数档人数与累计位次曲线，点击图表即可定位明细。',
      }
    case 'groups':
      return {
        crumbs: [{ label: '首页', view: 'home' }, { label: '数据工具', view: 'admissions' }, { label: '专业组与选科' }],
        eyebrow: 'SUBJECT REQUIREMENTS',
        title: '院校专业组与选科要求',
        subtitle: '核对目标高校在各生源省的专业组编码、批次字典对照及首选/再选科目要求。',
      }
    case 'plan':
      return {
        crumbs: [{ label: '首页', view: 'home' }, { label: '数据工具', view: 'admissions' }, { label: '冲稳保推荐' }],
        eyebrow: 'VOLUNTEER GRADIENT',
        title: '历史位次冲稳保参考',
        subtitle: '基于考生分数或官方位次，对照湖南、广东、江苏普通本科历史专业组投档区间。',
      }
    case 'dictionary':
      return {
        crumbs: [{ label: '首页', view: 'home' }, { label: '数据工具', view: 'admissions' }, { label: '数据字典' }],
        eyebrow: 'DATA DICTIONARY',
        title: '标准编码与数据字典',
        subtitle: '查阅省份编码、科类编码与录取批次编码对照表，辅助核验原始招考数据。',
        compact: true,
      }
    case 'library':
      return {
        crumbs: [{ label: '首页', view: 'home' }, { label: '更多服务', view: 'library' }, { label: '高考资料库' }],
        eyebrow: 'RESOURCE ARCHIVE',
        title: '高考政策与原始资料库',
        subtitle: '集中查阅各省原始招生资料文件、已整理历年投档记录与各批次控制分数线。',
      }
    case 'mentor':
      return {
        crumbs: [{ label: '首页', view: 'home' }, { label: '更多服务', view: 'mentor' }, { label: '名师一对一' }],
        eyebrow: '1-ON-1 ADVISORY',
        title: '名师一对一志愿咨询',
        subtitle: '把分数位次、学科兴趣与长远发展放在一起，与资深规划师深入梳理志愿方向。',
      }
    case 'account':
      if (accountTab.value === 'volunteer-plans') return {
        crumbs: [{ label: '首页', view: 'home' }, { label: '个人账户', view: 'account' }, { label: '志愿表' }],
        eyebrow: 'VOLUNTEER WORKSPACE',
        title: '整理你的备选院校',
        subtitle: '从院校库加入感兴趣的学校，再按自己的填报思路分组',
        compact: true,
      }
      return {
        crumbs: [{ label: '首页', view: 'home' }, { label: '个人账户' }],
        eyebrow: 'ACCOUNT WORKSPACE',
        title: '账户与安全设置',
        subtitle: '管理你的个人昵称、头像偏好、登录密码与在线设备安全。',
        compact: true,
      }
    case 'school-admin':
      return {
        crumbs: [
          { label: '首页', view: 'home' },
          { label: '院校库', view: 'schools' },
          { label: '院校资料维护' },
        ],
        eyebrow: 'CONTENT STUDIO',
        title: '院校资料维护工作台',
        subtitle: '管理院校联系方式、校园影像、校区地址、院系设置与招生章程审计发布。',
        compact: true,
      }
    default:
      return null
  }
})

function applyRoute({ view: next, params, schoolId }: ReturnType<typeof readRoute>) {
  accountTab.value = params.get('tab') || ''
  selectedSchool.value = params.get('school') || ''
  selectedSchoolId.value = schoolId
  routeQuery.value = params.get('q') || ''
  routeProvince.value = params.get('province') || ''
  routeCity.value = params.get('city') || ''
  heroSearch.value = routeQuery.value
  view.value = next
  updatePageMetadata(next)
}

type PortalEntry = { id: string; depth: number }
const scrollPositions = new Map<string, number>()
const previousRestoration = history.scrollRestoration
const documentRoot = document.documentElement
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)')
let entryCount = 0
let navigationCount = 0
let activeTransition: ViewTransition | undefined
let cancelScrollRestore: (() => void) | undefined
let activePath = currentPath()
let activeEntry = readEntry() ?? createEntry(0)
let displayedEntry = activeEntry

function readEntry(): PortalEntry | undefined {
  return history.state?.haixiaEntry
}

function createEntry(depth: number): PortalEntry {
  return { id: performance.timeOrigin + ':' + ++entryCount, depth }
}

function motionFor(previous: View, next: View, backward: boolean) {
  if (next === 'school-detail' || next === 'school-admin'
      || previous === 'school-detail' || previous === 'school-admin') {
    const returning = backward || !['school-detail', 'school-admin'].includes(next)
    return returning ? 'detail-back' : 'detail'
  }
  return ['home', 'popular-cities', 'mentor'].includes(next) ? 'editorial' : 'workspace'
}

function restorePageScroll(top: number) {
  const viewport = document.scrollingElement
  const fits = () => !viewport || viewport.scrollHeight - viewport.clientHeight >= top - 1
  if (fits()) {
    window.scrollTo({ top, behavior: 'instant' })
    return
  }

  window.scrollTo({ top: 0, behavior: 'instant' })
  const stage = document.querySelector('.ds-page-viewport')
  if (!stage || typeof ResizeObserver === 'undefined') return

  // A remounted results page may still be waiting for data when the history entry is restored.
  const input = new AbortController()
  const resize = new ResizeObserver(() => {
    if (!fits()) return
    window.scrollTo({ top, behavior: 'instant' })
    stop()
  })
  const timeout = window.setTimeout(stop, 3000)
  function stop() {
    resize.disconnect()
    window.clearTimeout(timeout)
    input.abort()
    cancelScrollRestore = undefined
  }
  cancelScrollRestore = stop
  resize.observe(stage)
  for (const event of ['wheel', 'touchstart', 'pointerdown', 'keydown']) {
    window.addEventListener(event, stop, { passive: true, signal: input.signal })
  }
}

function changePage(path: string, entry: PortalEntry, restore: boolean, browserHasMotion = false) {
  cancelScrollRestore?.()
  scrollPositions.set(displayedEntry.id, window.scrollY)
  const next = readRoute(path)
  const pageChanged = next.view !== view.value || next.schoolId !== selectedSchoolId.value
  const motion = motionFor(view.value, next.view, entry.depth < activeEntry.depth)
  const scrollTop = restore ? scrollPositions.get(entry.id) ?? 0 : 0
  const navigation = ++navigationCount
  const animate = pageChanged && !reducedMotion.matches && !browserHasMotion && !document.hidden
  activePath = path
  activeEntry = entry
  activeTransition?.skipTransition()

  const update = async (fallback = false) => {
    if (navigation !== navigationCount) return
    animatePage.value = fallback
    routeMotion.value = motion
    applyRoute(next)
    displayedEntry = entry
    await nextTick()
    if (navigation === navigationCount) restorePageScroll(scrollTop)
  }

  if (!animate || typeof document.startViewTransition !== 'function') {
    documentRoot.removeAttribute('data-page-transition')
    void update(animate)
    return
  }

  documentRoot.dataset.pageTransition = motion
  const transition = document.startViewTransition(() => update())
  activeTransition = transition
  // Interrupting a transition rejects ready, but the route update still runs.
  void transition.ready.catch(() => {})
  const cleanup = () => {
    if (activeTransition === transition) {
      activeTransition = undefined
      documentRoot.removeAttribute('data-page-transition')
    }
  }
  void transition.finished.then(cleanup, cleanup)
}

function historyRoute(browserHasMotion = false) {
  const path = currentPath()
  const existing = readEntry()
  if (path === activePath && existing?.id === activeEntry.id) return
  const entry = existing ?? createEntry(activeEntry.depth + 1)
  if (!existing || window.location.pathname + window.location.search !== path) {
    history.replaceState({ ...history.state, haixiaEntry: entry }, '', path)
  }
  changePage(path, entry, true, browserHasMotion)
}

function onHashChange() {
  historyRoute()
}

function onPopState(event: PopStateEvent) {
  historyRoute(event.hasUAVisualTransition)
}

function pushRoute(next: View, params = new URLSearchParams()) {
  const path = pageHref(next, params)
  if (path === activePath) {
    if (displayedEntry.id === activeEntry.id) window.scrollTo({ top: 0, behavior: 'instant' })
    return
  }
  const entry = createEntry(activeEntry.depth + 1)
  history.pushState({ ...history.state, haixiaEntry: entry }, '', path)
  changePage(path, entry, false)
}

function go(next: View, school = '', id = 0, q = '') {
  const params = new URLSearchParams()
  if (school) params.set('school', school)
  if (id) params.set('id', String(id))
  if (q) params.set('q', q)
  pushRoute(next, params)
}

function onHeroSearch(keyword: string) {
  if (view.value === 'specials') {
    go('specials', selectedSchool.value, 0, keyword)
  } else {
    go('schools', '', 0, keyword)
  }
}

function citySchools(province: string, city: string) {
  const params = new URLSearchParams({ province, city })
  pushRoute('schools', params)
}

function viewSchool(name: string, destination: 'specials' | 'admissions' | 'groups') {
  go(destination, name)
}

function accountGo(next: 'home' | 'login' | 'register' | 'account', tab = '') {
  const currentParams = readRoute(currentPath()).params
  const returnTarget = currentParams.get('next')
  const returnSchool = returnTarget === 'school-detail' ? Number(currentParams.get('school_id')) : 0
  const validSchool = Number.isSafeInteger(returnSchool) && returnSchool > 0
  if (next === 'home' && currentUser.value && returnTarget === 'schools') {
    const filters = new URLSearchParams(currentParams)
    filters.delete('next')
    pushRoute('schools', filters)
    return
  }
  const returnPlans = returnTarget === 'account' && currentParams.get('tab') === 'volunteer-plans'
  if (next === 'home' && currentUser.value && returnPlans) {
    accountGo('account', 'volunteer-plans')
    return
  }
  if (next === 'home' && currentUser.value && validSchool) {
    schoolDetail(returnSchool)
    return
  }
  if (next === 'home' && currentUser.value && (returnTarget === 'ai' || returnTarget === 'assistant')) {
    go('ai')
    return
  }
  const params = new URLSearchParams()
  if (tab) params.set('tab', tab)
  if ((returnTarget === 'ai' || returnTarget === 'assistant') && (next === 'login' || next === 'register')) {
    params.set('next', returnTarget)
  }
  if (validSchool && (next === 'login' || next === 'register')) {
    params.set('next', 'school-detail')
    params.set('school_id', String(returnSchool))
  }
  if (next === 'login' || next === 'register') {
    if (returnTarget === 'schools') {
      pushRoute(next, currentParams)
      return
    }
    if (returnPlans || (view.value === 'account' && accountTab.value === 'volunteer-plans')) {
      params.set('next', 'account')
      params.set('tab', 'volunteer-plans')
    }
  }
  pushRoute(next, params)
}

function favoriteSignIn(id: number) {
  pushRoute('login', new URLSearchParams({ next: 'school-detail', school_id: String(id) }))
}

function volunteerSignIn() {
  const { params } = readRoute(currentPath())
  params.set('next', 'schools')
  pushRoute('login', params)
}

function aiNavigate(next: 'score-rank' | 'plan' | 'library' | 'schools' | 'login' | 'register') {
  if (next === 'login' || next === 'register') {
    pushRoute(next, new URLSearchParams({ next: 'ai' }))
  } else {
    go(next)
  }
}

function schoolDetail(id: number) {
  go('school-detail', '', id)
}

function navbarSearch(keyword: string) {
  go('schools', '', 0, keyword)
}

applyRoute(readRoute(activePath))

onMounted(() => {
  history.scrollRestoration = 'manual'
  if (!readEntry() || window.location.pathname + window.location.search !== activePath || window.location.hash.startsWith('#home')) {
    history.replaceState({ ...history.state, haixiaEntry: activeEntry }, '', activePath)
  }
  void restoreAuth()
  window.addEventListener('hashchange', onHashChange)
  window.addEventListener('popstate', onPopState)
})

onBeforeUnmount(() => {
  navigationCount++
  cancelScrollRestore?.()
  activeTransition?.skipTransition()
  documentRoot.removeAttribute('data-page-transition')
  history.scrollRestoration = previousRestoration
  window.removeEventListener('hashchange', onHashChange)
  window.removeEventListener('popstate', onPopState)
})
</script>

<template>
  <div class="portal-app" :data-page-mode="pageMode" :data-view="view">
    <AppNavbar
      :view="view"
      :initial-search="view === 'schools' ? routeQuery : ''"
      @navigate="key => go(key as View)"
      @search="navbarSearch"
      @account-navigate="accountGo"
    />

    <div
      v-if="authNotice && view === 'home'"
      class="portal-width auth-banner is-home-floating"
      role="status"
    >
      <span>{{ authNotice }}</span>
      <button type="button" aria-label="关闭提示" @click="authNotice = ''">×</button>
    </div>

    <PageTransition :route-key="view + ':' + selectedSchoolId" :animate="animatePage" :motion="routeMotion">
      <CinematicHome v-if="view === 'home'" @navigate="(key: string) => go(key as View)" />
      <div v-else class="portal-main-shell" :class="{ 'research-shell': isResearchPage }" :data-research-view="isResearchPage ? view : undefined">
        <AuthView
          v-if="view === 'login' || view === 'register'"
          :mode="view"
          @navigate="accountGo"
        />

        <AiAnalysis
          v-else-if="view === 'ai'"
          @home="go('home')"
          @navigate="aiNavigate"
        />

        <Data2SchoolDetail
          v-else-if="view === 'school-detail'"
          :school-id="selectedSchoolId"
          @back="go('schools')"
          @view-school="viewSchool"
          @favorite-sign-in="favoriteSignIn"
          @manage="id => go('school-admin', '', id)"
        />

        <template v-else>
          <CityJournalHero v-if="view === 'popular-cities'" @navigate="key => go(key as View)" @schools="citySchools" />
          <ResearchPageHeader v-else-if="isResearchPage" :view="view" @navigate="key => go(key as View)" />
          <InnerPageHero
            v-else-if="innerHero"
            v-model:search-value="heroSearch"
            :crumbs="innerHero.crumbs"
            :eyebrow="innerHero.eyebrow"
            :title="innerHero.title"
            :subtitle="innerHero.subtitle"
            :searchable="innerHero.searchable"
            :search-placeholder="innerHero.placeholder"
            :compact="innerHero.compact"
            :visual="view"
            @navigate="key => go(key as View)"
            @search="onHeroSearch"
          />

          <PageContainer tag="main" :id="isResearchPage ? 'research-results' : undefined" :class="{ 'research-body': isResearchPage }">
            <Data2Catalog
              v-if="view === 'schools' || view === 'specials'"
              :key="view + ':' + selectedSchool + ':' + routeQuery + ':' + routeProvince + ':' + routeCity"
              :kind="view"
              :provinces="provinces"
              :initial-school="selectedSchool"
              :initial-query="routeQuery"
              :initial-province="routeProvince"
              :initial-city="routeCity"
              @view-school="viewSchool"
              @school-detail="schoolDetail"
              @volunteer-sign-in="volunteerSignIn"
              @volunteer-plans="accountGo('account', 'volunteer-plans')"
              @sync-query="val => { heroSearch = val }"
            />
            <PopularCities v-else-if="view === 'popular-cities'" @schools="citySchools" />
            <UniversityRankings v-else-if="view === 'university-rankings'" />
            <PopularMajors v-else-if="view === 'popular-majors'" @major="name => go('specials', '', 0, name)" />
            <Data2Trial v-else-if="view === 'admissions'" :key="selectedSchool + ':' + routeProvince" :provinces="provinces" :initial-institution="selectedSchool" :initial-province="routeProvince" />
            <Data2Groups v-else-if="view === 'groups'" :key="selectedSchool + ':' + routeProvince" :initial-school="selectedSchool" :initial-province="routeProvince" />
            <Data2ScoreRank v-else-if="view === 'score-rank'" />
            <HistoricalPlan v-else-if="view === 'plan'" />
            <Data2Dictionary v-else-if="view === 'dictionary'" />
            <ResourceLibrary v-else-if="view === 'library'" :key="selectedSchool" :initial-school="selectedSchool" />
            <section v-else-if="view === 'about'" class="site-explanation">
              <h1>关于海峡志愿</h1>
              <h2>数据从哪里来</h2>
              <p>院校资料优先采用学校官网和招生网。录取、一分一段和专业组数据按来源、年份和科类分别展示，可在对应工具中查看口径说明。</p>
              <p><a href="/library/" @click.prevent="go('library')">查看高考原始资料</a> · <a href="/dictionary/" @click.prevent="go('dictionary')">查阅数据字典</a></p>
              <h2>冲稳保覆盖范围</h2>
              <p>目前支持湖南、广东和江苏普通本科历史位次参考。正式填报请查阅考生所在省当年正式招生计划与院校招生章程。</p>
            </section>
            <MentorDirectory v-else-if="view === 'mentor'" @home="go('home')" />
            <AccountView v-else-if="view === 'account'" :tab="accountTab" @navigate="accountGo" @school="schoolDetail" @browse="go('schools')" />
            <SchoolContentAdmin v-else-if="view === 'school-admin'" :school-id="selectedSchoolId" @back="schoolDetail(selectedSchoolId)" />
          </PageContainer>
        </template>
      </div>
    </PageTransition>

    <footer v-if="view !== 'ai'" class="portal-footer">
      <div class="portal-width">
        <a href="/" @click.prevent="go('home')">海峡志愿</a>
        <p>志愿填报请结合考生所在省当年正式招生计划及院校招生章程。本站资料用于信息查询与参考。</p>
        <a href="/about/" @click.prevent="go('about')">站点说明与数据来源</a>
      </div>
    </footer>

  </div>
</template>
