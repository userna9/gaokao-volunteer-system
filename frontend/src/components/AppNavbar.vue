<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AccountMenu from './AccountMenu.vue'
import LiquidThemeToggle from './LiquidThemeToggle.vue'
import { useLiquidNav } from './useLiquidNav'

export interface NavSubItem {
  key: string
  label: string
  desc: string
  badge?: string
}

export interface NavGroup {
  id: 'explore' | 'tools' | 'services'
  label: string
  items: NavSubItem[]
}

const props = defineProps<{
  view: string
  initialSearch?: string
}>()

const emit = defineEmits<{
  navigate: [view: string]
  search: [keyword: string]
  accountNavigate: [view: 'login' | 'register' | 'account', tab?: string]
}>()

const searchText = ref(props.initialSearch || '')
watch(() => props.initialSearch, val => {
  if (typeof val === 'string') searchText.value = val
})

const openGroup = ref<NavGroup['id'] | null>(null)
const mobileOpen = ref(false)
const headerEl = ref<HTMLElement | null>(null)
const navEl = ref<HTMLElement | null>(null)
const waterCanvas = ref<HTMLCanvasElement | null>(null)
const waterFallback = ref<HTMLElement | null>(null)
useLiquidNav(navEl, waterCanvas, waterFallback, () => props.view)
let closeTimer: ReturnType<typeof setTimeout> | null = null

const navGroups: NavGroup[] = [
  {
    id: 'explore',
    label: '探索',
    items: [
      { key: 'schools', label: '院校库', desc: '全国高校多维检索、层次与办学属性' },
      { key: 'specials', label: '专业库', desc: '本科专业目录、学科门类与修业年限' },
      { key: 'popular-cities', label: '热门城市', desc: '十大求学城市高校生态与地域分布' },
      { key: 'university-rankings', label: '院校排名', desc: '主流大学排行榜体系与方法导览' },
      { key: 'popular-majors', label: '热门专业', desc: '周期关注度榜单与学科方向解读' },
    ],
  },
  {
    id: 'tools',
    label: '数据工具',
    items: [
      { key: 'admissions', label: '历年录取', desc: '分省分科类历年投档最低分与位次' },
      { key: 'score-rank', label: '一分一段', desc: '官方分数段人数分布与累计位次曲线' },
      { key: 'groups', label: '专业组与选科', desc: '院校专业组招生计划与选考科目要求' },
      { key: 'plan', label: '冲稳保推荐', desc: '基于历史位次区间的三梯度志愿模拟' },
      { key: 'dictionary', label: '数据字典', desc: '省份、科类、批次与属性标准编码' },
    ],
  },
  {
    id: 'services',
    label: '更多服务',
    items: [
      { key: 'mentor', label: '名师一对一', desc: '资深升学规划师背景介绍与咨询方向' },
      { key: 'library', label: '高考资料库', desc: '原始招考文件、投档线与参考资料查阅' },
    ],
  },
]

const activeGroupId = computed<NavGroup['id'] | null>(() => {
  if (['schools', 'specials', 'popular-cities', 'university-rankings', 'popular-majors', 'school-detail', 'school-admin'].includes(props.view)) {
    return 'explore'
  }
  if (['admissions', 'score-rank', 'groups', 'plan', 'dictionary'].includes(props.view)) {
    return 'tools'
  }
  if (['mentor', 'library'].includes(props.view)) {
    return 'services'
  }
  return null
})

function isMobileViewport() {
  return typeof window !== 'undefined' && window.matchMedia('(max-width: 900px)').matches
}

function clearCloseTimer() {
  if (closeTimer) {
    clearTimeout(closeTimer)
    closeTimer = null
  }
}

function onGroupEnter(id: NavGroup['id']) {
  if (isMobileViewport()) return
  clearCloseTimer()
  openGroup.value = id
}

function onGroupLeave() {
  if (isMobileViewport()) return
  clearCloseTimer()
  closeTimer = setTimeout(() => {
    openGroup.value = null
  }, 160)
}

function toggleGroup(id: NavGroup['id']) {
  clearCloseTimer()
  openGroup.value = openGroup.value === id ? null : id
}

function selectView(target: string) {
  clearCloseTimer()
  openGroup.value = null
  mobileOpen.value = false
  document.documentElement.removeAttribute('data-cine-menu')
  emit('navigate', target)
}

function submitSearch() {
  openGroup.value = null
  mobileOpen.value = false
  document.documentElement.removeAttribute('data-cine-menu')
  emit('search', searchText.value.trim())
}

function handleOutside(event: PointerEvent) {
  if (headerEl.value && !headerEl.value.contains(event.target as Node)) {
    openGroup.value = null
    mobileOpen.value = false
  }
}

watch(() => props.view, () => {
  openGroup.value = null
  mobileOpen.value = false
})

onMounted(() => {
  document.addEventListener('pointerdown', handleOutside)
})

onBeforeUnmount(() => {
  clearCloseTimer()
  document.removeEventListener('pointerdown', handleOutside)
})
</script>

<template>
  <header ref="headerEl" class="portal-header" :class="{ 'is-inner': view !== 'home', 'is-mobile-open': mobileOpen }">
    <div class="portal-width header-inner">
      <a href="/" class="portal-brand" aria-label="海峡志愿首页" @click.prevent="selectView('home')">
        <span class="portal-logo-wrap" aria-hidden="true"><img class="portal-logo" src="/images/brand/haixia-strait-mark.svg" alt="" width="40" height="40" /></span>
        <span class="brand-copy">
          <strong>海峡志愿</strong>
          <small>让选择更有方向</small>
        </span>
      </a>

      <nav ref="navEl" class="portal-nav" :class="{ 'is-drawer-open': mobileOpen }" aria-label="主导航" @keydown.esc="openGroup = null; mobileOpen = false">
        <canvas ref="waterCanvas" class="liquid-nav-canvas" aria-hidden="true"></canvas>
        <span ref="waterFallback" class="liquid-nav-fallback" aria-hidden="true"></span>
        <a
          href="/"
          :class="{ selected: view === 'home' }"
          @click.prevent="selectView('home')"
        ><svg class="main-nav-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m3 10 9-7 9 7M5 9v11h14V9M9 20v-7h6v7" /></svg>首页</a>

        <!-- 探索 -->
        <div
          class="column-menu"
          @mouseenter="onGroupEnter('explore')"
          @mouseleave="onGroupLeave"
        >
          <button
            type="button"
            class="column-trigger"
            :class="{ selected: activeGroupId === 'explore' }"
            :aria-expanded="openGroup === 'explore'"
            aria-controls="explore-menu"
            @click="toggleGroup('explore')"
          >
            <svg class="main-nav-icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/></svg>探索
            <svg viewBox="0 0 20 20" aria-hidden="true" :class="{ 'is-rotated': openGroup === 'explore' }"><path d="m5.5 7.5 4.5 4.5 4.5-4.5" /></svg>
          </button>
          <div v-show="openGroup === 'explore'" id="explore-menu" class="nav-popover explore-popover" aria-label="探索栏目">
            <div class="explore-surface">
              <div class="explore-section">
                <p class="explore-label">开始探索</p>
                <a v-for="item in navGroups[0]!.items.slice(0, 3)" :key="item.key"
                   :href="`/${item.key}/`" class="explore-primary"
                   :aria-current="view === item.key ? 'page' : undefined"
                   @click.prevent="selectView(item.key)">{{ item.label }}</a>
              </div>
              <div class="explore-section">
                <p class="explore-label">更多发现</p>
                <a v-for="item in navGroups[0]!.items.slice(3)" :key="item.key"
                   :href="`/${item.key}/`" class="explore-secondary"
                   :aria-current="view === item.key ? 'page' : undefined"
                   @click.prevent="selectView(item.key)">{{ item.label }}</a>
                <p class="explore-hint">了解你的更多选择</p>
              </div>
            </div>
          </div>
        </div>

        <!-- 数据工具 -->
        <div
          class="column-menu"
          @mouseenter="onGroupEnter('tools')"
          @mouseleave="onGroupLeave"
        >
          <button
            type="button"
            class="column-trigger"
            :class="{ selected: activeGroupId === 'tools' }"
            :aria-expanded="openGroup === 'tools'"
            aria-controls="tools-menu"
            @click="toggleGroup('tools')"
          >
            <svg class="main-nav-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20h16M7 17v-5m5 5V5m5 12V9"/></svg>数据工具
            <svg viewBox="0 0 20 20" aria-hidden="true" :class="{ 'is-rotated': openGroup === 'tools' }"><path d="m5.5 7.5 4.5 4.5 4.5-4.5" /></svg>
          </button>
          <div v-show="openGroup === 'tools'" id="tools-menu" class="nav-popover explore-popover" aria-label="数据工具栏目">
            <div class="explore-surface">
              <div class="explore-section">
                <p class="explore-label">数据查询</p>
                <a v-for="item in navGroups[1]!.items.slice(0, 3)" :key="item.key"
                   :href="`/${item.key}/`" class="explore-primary"
                   :aria-current="view === item.key ? 'page' : undefined"
                   @click.prevent="selectView(item.key)">{{ item.label }}</a>
              </div>
              <div class="explore-section">
                <p class="explore-label">志愿参考</p>
                <a v-for="item in navGroups[1]!.items.slice(3)" :key="item.key"
                   :href="`/${item.key}/`" class="explore-secondary"
                   :aria-current="view === item.key ? 'page' : undefined"
                   @click.prevent="selectView(item.key)">{{ item.label }}</a>
                <p class="explore-hint">结合数据，了解更多选择</p>
              </div>
            </div>
          </div>
        </div>

        <!-- AI规划 -->
        <a
          href="/ai/"
          class="nav-ai-link"
          :class="{ selected: view === 'ai' }"
          @click.prevent="selectView('ai')"
        >
          <svg class="main-nav-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3c.7 4 2.3 5.7 6 6.5-3.7.8-5.3 2.5-6 6.5-.7-4-2.3-5.7-6-6.5C9.7 8.7 11.3 7 12 3ZM19 15v5m-2.5-2.5h5"/></svg>
          AI规划
        </a>

        <!-- 更多服务 -->
        <div
          class="column-menu"
          @mouseenter="onGroupEnter('services')"
          @mouseleave="onGroupLeave"
        >
          <button
            type="button"
            class="column-trigger"
            :class="{ selected: activeGroupId === 'services' }"
            :aria-expanded="openGroup === 'services'"
            aria-controls="services-menu"
            @click="toggleGroup('services')"
          >
            <svg class="main-nav-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h7v7H4zM13 5h7v7h-7zM4 14h7v6H4zM13 14h7v6h-7z"/></svg>更多服务
            <svg viewBox="0 0 20 20" aria-hidden="true" :class="{ 'is-rotated': openGroup === 'services' }"><path d="m5.5 7.5 4.5 4.5 4.5-4.5" /></svg>
          </button>
          <div v-show="openGroup === 'services'" id="services-menu" class="nav-popover explore-popover" aria-label="更多服务栏目">
            <div class="explore-surface">
              <div class="explore-section">
                <p class="explore-label">升学咨询</p>
                <a v-for="item in navGroups[2]!.items.slice(0, 1)" :key="item.key"
                   :href="`/${item.key}/`" class="explore-primary"
                   :aria-current="view === item.key ? 'page' : undefined"
                   @click.prevent="selectView(item.key)">{{ item.label }}</a>
              </div>
              <div class="explore-section">
                <p class="explore-label">资料查询</p>
                <a v-for="item in navGroups[2]!.items.slice(1)" :key="item.key"
                   :href="`/${item.key}/`" class="explore-secondary"
                   :aria-current="view === item.key ? 'page' : undefined"
                   @click.prevent="selectView(item.key)">{{ item.label }}</a>
                <p class="explore-hint">查阅招考与志愿资料</p>
              </div>
            </div>
          </div>
        </div>

        <!-- 移动端抽屉内快捷搜索 -->
        <form class="mobile-drawer-search" role="search" @submit.prevent="submitSearch">
          <input v-model="searchText" type="search" maxlength="100" placeholder="搜索大学名称…" aria-label="搜索大学名称" />
          <button type="submit">搜索</button>
        </form>
      </nav>

      <div class="header-right">
        <LiquidThemeToggle />
        <form class="portal-search" role="search" @submit.prevent="submitSearch">
          <input v-model="searchText" type="search" aria-label="搜索院校" maxlength="100" placeholder="搜索院校…" />
          <button type="submit" aria-label="搜索">
            <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 5 5" /></svg>
          </button>
        </form>

        <AccountMenu @navigate="(v, tab) => { mobileOpen = false; emit('accountNavigate', v, tab) }" />

        <button
          v-if="view !== 'home'"
          type="button"
          class="inner-mobile-burger"
          :aria-expanded="mobileOpen"
          :aria-label="mobileOpen ? '关闭菜单' : '打开菜单'"
          @click="mobileOpen = !mobileOpen"
        >
          <svg v-if="!mobileOpen" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16" /></svg>
          <svg v-else viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" /></svg>
        </button>
      </div>
    </div>
  </header>
</template>

<style>
/* ════════════════════════════════════════════════════════════════════
   全站统一导航样式（内页深色玻璃；首页由 cinematic.css 的 html[data-cine] 接管）
   ════════════════════════════════════════════════════════════════════ */
.portal-app .portal-header {
  position: sticky;
  top: 0;
  z-index: 95;
  height: var(--ds-nav-h);
  background: rgba(31, 58, 89, 0.92);
  backdrop-filter: blur(24px) saturate(170%);
  -webkit-backdrop-filter: blur(24px) saturate(170%);
  border-bottom: 1px solid rgba(255, 255, 255, 0.09);
  box-shadow: 0 8px 28px rgba(3, 8, 20, 0.18);
}

.portal-app .header-inner {
  position: relative;
  height: var(--ds-nav-h);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
}

.portal-app .portal-brand {
  display: inline-flex;
  align-items: center;
  gap: 11px;
  text-decoration: none;
  color: #FFFFFF;
  flex-shrink: 0;
}

.portal-app .portal-logo {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  object-fit: contain;
  flex-shrink: 0;
}

.portal-app .portal-logo-wrap { display: inline-grid; place-items: center; flex: none; border-radius: 10px; transition: filter .3s ease, transform .3s ease; }
.portal-app .portal-brand:hover .portal-logo-wrap { filter: drop-shadow(0 0 9px rgba(82, 147, 255, .45)); transform: translateY(-1px); }
@media (prefers-reduced-motion: reduce) { .portal-app .portal-logo-wrap { transition: none; } .portal-app .portal-brand:hover .portal-logo-wrap { transform: none; } }

.portal-app .brand-copy {
  display: grid;
  gap: 1px;
}

.portal-app .brand-copy strong {
  font-size: 18px;
  font-weight: 700;
  letter-spacing: -0.025em;
  color: #FFFFFF;
  line-height: 1.15;
}

.portal-app .brand-copy small {
  font-size: 10.5px;
  color: rgba(226, 232, 240, 0.56);
  letter-spacing: 0.02em;
}

/* 中央胶囊导航 */
.portal-app .portal-nav {
  position: relative;
  isolation: isolate;
  display: flex;
  align-items: center;
  gap: 2px;
  height: 44px;
  padding: 4px;
  border-radius: 999px;
  background: rgba(71, 108, 137, 0.24);
  border: 1px solid rgba(204, 229, 246, 0.22);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18);
  margin-inline: auto;
  white-space: nowrap;
}

@media (min-width: 901px) {
  .portal-app .portal-nav .liquid-nav-canvas { position: absolute; left: -14px; top: -14px; z-index: 0; pointer-events: none; }
  .portal-app .portal-nav .liquid-nav-fallback { display: none; position: absolute; left: 0; z-index: 0; border-radius: 999px; pointer-events: none; background: linear-gradient(155deg, rgba(255,255,255,.93), rgba(177,220,247,.6)); box-shadow: inset 0 1px 2px #fff, inset 0 -1px 3px rgba(83,152,204,.35), 0 2px 8px rgba(43,101,155,.16); }
  .portal-app .portal-nav > a, .portal-app .portal-nav > .column-menu { z-index: 1; }
  .portal-app .portal-nav .main-nav-icon { width: 15px; height: 15px; flex: 0 0 15px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; opacity: .83; }
  html[data-cine] .portal-app .portal-nav > a.selected, html[data-cine] .portal-app .column-trigger.selected,
  html:not([data-cine]) .portal-app .portal-nav > a.selected, html:not([data-cine]) .portal-app .column-trigger.selected,
  html[data-cine] .portal-app .portal-nav > a:hover, html[data-cine] .portal-app .column-trigger:hover,
  html:not([data-cine]) .portal-app .portal-nav > a:hover, html:not([data-cine]) .portal-app .column-trigger:hover {
    background: transparent !important; box-shadow: none !important;
  }
}
@media (max-width: 900px) { .portal-app .liquid-nav-canvas, .portal-app .liquid-nav-fallback, .portal-app .portal-nav .main-nav-icon { display: none !important; } }

.portal-app .portal-nav > a,
.portal-app .column-trigger {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  height: 36px;
  padding: 0 15px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: rgba(241, 245, 249, 0.78);
  font-size: 14px;
  font-weight: 500;
  text-decoration: none;
  transition: color 180ms var(--ds-ease), background 180ms var(--ds-ease);
}

.portal-app .portal-nav > a:hover,
.portal-app .column-trigger:hover {
  color: #FFFFFF;
  background: rgba(255, 255, 255, 0.07);
}

.portal-app .portal-nav > a.selected,
.portal-app .column-trigger.selected {
  color: #FFFFFF;
  font-weight: 600;
  background: rgba(255, 255, 255, 0.13);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.16);
}

/* 首页浅色幕滚动时的激活底色微调 */
html[data-cine][data-cine-tone="light"][data-cine-scrolled] .portal-app .portal-nav > a.selected,
html[data-cine][data-cine-tone="light"][data-cine-scrolled] .portal-app .column-trigger.selected {
  background: rgba(15, 23, 42, 0.08);
  box-shadow: none;
}

.portal-app .nav-ai-link .ai-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: linear-gradient(135deg, #6FA8FF, #A78BFA);
  box-shadow: 0 0 8px rgba(111, 168, 255, 0.8);
}

.portal-app .column-menu {
  position: relative;
  display: flex;
  align-items: center;
}

.portal-app .column-trigger svg {
  width: 14px;
  height: 14px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.75;
  stroke-linecap: round;
  stroke-linejoin: round;
  opacity: 0.72;
  transition: transform 180ms var(--ds-ease);
}

.portal-app .column-trigger svg.is-rotated {
  transform: rotate(180deg);
}

/* Liquid Glass 下拉菜单（仅用于导航浮层） */
.portal-app .nav-popover {
  position: absolute;
  top: calc(100% + 12px);
  left: 50%;
  transform: translateX(-50%);
  z-index: 120;
  padding: 16px;
  border-radius: 18px;
  background: linear-gradient(145deg, rgba(47, 79, 116, 0.96), rgba(23, 47, 78, 0.96));
  border: 1px solid rgba(183, 210, 242, 0.26);
  backdrop-filter: blur(28px) saturate(175%);
  -webkit-backdrop-filter: blur(28px) saturate(175%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.12),
    0 24px 56px rgba(2, 6, 18, 0.45);
  white-space: normal;
  animation: nav-pop-in 180ms var(--ds-ease-out) both;
}

.portal-app .nav-popover::before {
  content: '';
  position: absolute;
  top: -14px;
  left: 0;
  right: 0;
  height: 14px;
}

.portal-app .nav-popover.is-two-col {
  width: 570px;
}

.portal-app .nav-popover.is-one-col {
  width: 300px;
}

/* 探索：外层玻璃与内层曲线保持相同间距。 */
.portal-app .explore-popover {
  width: 570px;
  padding: 8px;
  border-radius: 28px;
  border-color: rgba(255, 255, 255, .9);
  background: linear-gradient(145deg, rgba(255, 255, 255, .96), rgba(234, 243, 250, .94));
  box-shadow: inset 0 1px 0 rgba(255,255,255,.95), inset 0 -1px 0 rgba(120,160,190,.12), 0 24px 56px rgba(5,22,39,.24);
  transform-origin: 50% -12px;
}
.portal-app .explore-surface {
  display: grid;
  grid-template-columns: 1.08fr 1fr;
  gap: 30px;
  padding: 23px 25px 25px;
  border-radius: 20px;
  background: rgba(255, 255, 255, .32);
  border: 1px solid rgba(255, 255, 255, .55);
}
.portal-app .explore-section { display: flex; flex-direction: column; align-items: flex-start; min-width: 0; }
.portal-app .explore-label { margin: 0 0 14px; color: #627c94; font-size: 12px; font-weight: 500; }
.portal-app .explore-primary,
.portal-app .explore-secondary {
  display: block;
  color: #1d354c;
  text-decoration: none;
  transition: color 160ms ease, opacity 160ms ease;
}
.portal-app .explore-primary { padding: 5px 0; font-size: 22px; line-height: 1.32; font-weight: 650; letter-spacing: -.02em; }
.portal-app .explore-secondary { padding: 5px 0; font-size: 14px; line-height: 1.5; font-weight: 500; }
.portal-app .explore-primary:hover,
.portal-app .explore-secondary:hover,
.portal-app .explore-primary[aria-current],
.portal-app .explore-secondary[aria-current] { color: #176bc1; }
.portal-app .explore-primary:focus-visible,
.portal-app .explore-secondary:focus-visible { outline: 2px solid #176bc1; outline-offset: 4px; border-radius: 4px; }
.portal-app .explore-hint { margin: 12px 0 0; color: #627c94; font-size: 12px; line-height: 1.5; }
@media (min-width: 901px) {
  .portal-app .portal-nav,
  html[data-cine] .portal-app .portal-nav {
    background: rgba(245, 250, 254, .92) !important;
    border-color: rgba(255, 255, 255, .84) !important;
    box-shadow: inset 0 1px 0 #fff, 0 8px 25px rgba(10, 32, 55, .14) !important;
  }
  .portal-app .portal-nav > a,
  .portal-app .column-trigger,
  html[data-cine] .portal-app .portal-nav > a,
  html[data-cine] .portal-app .column-trigger { color: #344f68 !important; text-shadow: none !important; }
  .portal-app .portal-nav > a:hover,
  .portal-app .column-trigger:hover,
  .portal-app .portal-nav > a.selected,
  .portal-app .column-trigger.selected,
  html[data-cine] .portal-app .portal-nav > a:hover,
  html[data-cine] .portal-app .column-trigger:hover,
  html[data-cine] .portal-app .portal-nav .selected,
  html[data-cine] .portal-app .column-trigger.selected { color: #135a9b !important; background: rgba(123, 176, 220, .18); }
}
@media (prefers-reduced-motion: reduce) {
  .portal-app .explore-popover { animation: none; }
  .portal-app .explore-primary, .portal-app .explore-secondary { transition: none; }
}

@keyframes nav-pop-in {
  from {
    opacity: 0;
    translate: 0 -6px;
  }
  to {
    opacity: 1;
    translate: 0 0;
  }
}

.portal-app .popover-caption {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 3px 10px 13px;
  margin-bottom: 10px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: rgba(218, 231, 248, 0.88);
}

.portal-app .popover-caption::before {
  content: '';
  width: 6px;
  height: 6px;
  flex: none;
  transform: rotate(45deg);
  background: #e9c985;
  box-shadow: 0 0 12px rgba(236, 195, 112, .65);
}

.portal-app .nav-popover.is-two-col .popover-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px;
}

.portal-app .nav-popover.is-one-col .popover-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 6px;
}

.portal-app .popover-link {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 11px;
  padding: 12px 10px;
  border-radius: 12px;
  text-decoration: none;
  color: #F1F5F9;
  border: 1px solid transparent;
  transition: background 160ms var(--ds-ease), border-color 160ms var(--ds-ease);
}

.portal-app .popover-link:hover,
.portal-app .popover-link.is-active,
.portal-app .popover-link:focus-visible {
  background: rgba(111, 168, 255, 0.11);
  border-color: rgba(158, 194, 255, 0.19);
}

.portal-app .popover-icon {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  flex: 0 0 38px;
  border: 1px solid rgba(152, 187, 240, .22);
  border-radius: 12px;
  color: #bbd7ff;
  background: linear-gradient(145deg, rgba(91, 141, 207, .22), rgba(28, 51, 92, .22));
  box-shadow: inset 0 1px rgba(255, 255, 255, .08);
}

.portal-app .popover-icon svg {
  width: 20px;
  height: 20px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.5;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.portal-app .popover-link:hover .popover-icon,
.portal-app .popover-link.is-active .popover-icon {
  color: #f5d99e;
  border-color: rgba(237, 199, 126, .36);
}

.portal-app .popover-copy {
  display: grid;
  gap: 3px;
  flex: 1;
  min-width: 0;
}

.portal-app .popover-copy strong {
  font-size: 13.5px;
  font-weight: 600;
  color: #FFFFFF;
}

.portal-app .popover-copy small {
  font-size: 11.5px;
  line-height: 1.45;
  color: rgba(226, 232, 240, 0.62);
}

.portal-app .popover-arrow {
  font-size: 13px;
  color: rgba(111, 168, 255, 0.85);
  opacity: 0;
  transform: translateX(-3px);
  transition: opacity 160ms ease, transform 160ms ease;
}

.portal-app .popover-link:hover .popover-arrow,
.portal-app .popover-link.is-active .popover-arrow {
  opacity: 1;
  transform: translateX(0);
}

/* 右侧搜索与账户区 */
.portal-app .header-right {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.portal-app .portal-search {
  display: flex;
  align-items: center;
  width: 196px;
  height: 38px;
  padding: 0 4px 0 14px;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  background: rgba(255, 255, 255, 0.06);
  transition: border-color 180ms ease, background 180ms ease, width 220ms var(--ds-ease);
}

.portal-app .portal-search:focus-within {
  width: 224px;
  border-color: rgba(111, 168, 255, 0.62);
  background: rgba(255, 255, 255, 0.10);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.16);
}

.portal-app .portal-search input {
  width: 100%;
  min-width: 0;
  border: 0;
  background: transparent;
  color: #FFFFFF;
  font-size: 13px;
  outline: none;
}

.portal-app .portal-search input::placeholder {
  color: rgba(226, 232, 240, 0.50);
}

.portal-app .portal-search button {
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: rgba(226, 232, 240, 0.72);
  display: grid;
  place-items: center;
}

.portal-app .portal-search button:hover {
  color: #FFFFFF;
  background: rgba(255, 255, 255, 0.10);
}

.portal-app .portal-search svg {
  width: 15px;
  height: 15px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
}

/* AccountMenu 统一风格 */
.portal-app .account-header {
  position: relative;
  display: flex;
  align-items: center;
}

.portal-app .account-loading {
  font-size: 12px;
  color: rgba(226, 232, 240, 0.56);
}

.portal-app .account-entry {
  display: flex;
  align-items: center;
  gap: 8px;
}

.portal-app .account-entry > span {
  display: none;
}

.portal-app .account-entry a {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 36px;
  padding: 0 15px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 600;
  text-decoration: none;
  transition: all 180ms var(--ds-ease);
}

.portal-app .account-entry a:first-of-type {
  border: 1px solid rgba(255, 255, 255, 0.18);
  background: rgba(255, 255, 255, 0.06);
  color: #FFFFFF;
}

.portal-app .account-entry a:first-of-type:hover {
  border-color: rgba(255, 255, 255, 0.36);
  background: rgba(255, 255, 255, 0.12);
}

.portal-app .account-entry a:last-of-type {
  border: 1px solid transparent;
  background: linear-gradient(135deg, #3B82F6 0%, #6366F1 100%);
  color: #FFFFFF;
  box-shadow: 0 4px 14px rgba(59, 130, 246, 0.30);
}

.portal-app .account-entry a:last-of-type:hover {
  filter: brightness(1.08);
}

.portal-app .account-trigger {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 38px;
  padding: 0 13px 0 4px;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.16);
  background: rgba(255, 255, 255, 0.07);
  color: #FFFFFF;
  font-size: 13px;
  font-weight: 500;
}

.portal-app .account-trigger img {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  object-fit: cover;
}

.portal-app .account-dropdown {
  position: absolute;
  top: calc(100% + 10px);
  right: 0;
  width: 256px;
  padding: 12px;
  border-radius: 16px;
  background: rgba(11, 18, 32, 0.95);
  border: 1px solid rgba(255, 255, 255, 0.13);
  backdrop-filter: blur(24px) saturate(170%);
  -webkit-backdrop-filter: blur(24px) saturate(170%);
  box-shadow: 0 22px 48px rgba(2, 6, 18, 0.42);
  color: #F1F5F9;
  z-index: 130;
}

.portal-app .account-dropdown::before {
  content: '';
  position: absolute;
  top: -12px;
  left: 0;
  right: 0;
  height: 12px;
}

.portal-app .account-preview {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 6px 6px 12px;
  margin-bottom: 8px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.09);
}

.portal-app .account-preview img {
  width: 42px;
  height: 42px;
  border-radius: 50%;
  object-fit: cover;
}

.portal-app .account-preview div {
  display: grid;
  gap: 2px;
  min-width: 0;
}

.portal-app .account-preview strong {
  font-size: 14px;
  color: #FFFFFF;
  overflow: hidden;
  text-overflow: ellipsis;
}

.portal-app .account-preview small {
  font-size: 11.5px;
  color: rgba(226, 232, 240, 0.56);
}

.portal-app .account-preview div > span {
  display: inline-block;
  width: fit-content;
  margin-top: 2px;
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 10.5px;
  background: rgba(59, 130, 246, 0.22);
  color: #93C5FD;
}

.portal-app .account-dropdown > a {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 9px 10px;
  border-radius: 10px;
  color: #F1F5F9;
  font-size: 13px;
  text-decoration: none;
}

.portal-app .account-dropdown > a:hover {
  background: rgba(255, 255, 255, 0.08);
}

.portal-app .account-dropdown > a > span {
  font-size: 11.5px;
  color: rgba(226, 232, 240, 0.5);
}

.portal-app .account-logout {
  width: 100%;
  margin-top: 8px;
  padding: 9px 10px;
  border-radius: 10px;
  border: 1px solid rgba(244, 63, 94, 0.28);
  background: rgba(244, 63, 94, 0.10);
  color: #FDA4AF;
  font-size: 13px;
  font-weight: 500;
}

.portal-app .account-logout:hover:not(:disabled) {
  background: rgba(244, 63, 94, 0.20);
}

.portal-app .mobile-drawer-search,
.portal-app .inner-mobile-burger {
  display: none;
}

@media (max-width: 1140px) {
  .portal-app .portal-search {
    width: 156px;
  }
  .portal-app .portal-search:focus-within {
    width: 180px;
  }
  .portal-app .portal-nav > a,
  .portal-app .column-trigger {
    padding: 0 11px;
    font-size: 13.5px;
  }
}

/* 移动端响应式抽屉（<= 900px） */
@media (max-width: 900px) {
  .portal-app .portal-search {
    display: none;
  }
  .portal-app .brand-copy small {
    display: none;
  }
  .portal-app .inner-mobile-burger {
    display: grid;
    place-items: center;
    width: 40px;
    height: 40px;
    border-radius: 11px;
    border: 1px solid rgba(255, 255, 255, 0.16);
    background: rgba(255, 255, 255, 0.07);
    color: #FFFFFF;
  }
  .portal-app .inner-mobile-burger svg {
    width: 20px;
    height: 20px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.8;
    stroke-linecap: round;
  }

  /* 内页移动端抽屉；首页移动端由 cinematic.css 的 html[data-cine][data-cine-menu] 控制显示 */
  html:not([data-cine]) .portal-app .portal-nav {
    position: fixed;
    top: calc(var(--ds-nav-h) + 8px);
    left: 12px;
    right: 12px;
    z-index: 125;
    display: none;
    flex-direction: column;
    align-items: stretch;
    height: auto;
    max-height: calc(100svh - var(--ds-nav-h) - 24px);
    overflow-y: auto;
    padding: 12px;
    border-radius: 18px;
    background: rgba(9, 15, 28, 0.96);
    border: 1px solid rgba(255, 255, 255, 0.14);
    box-shadow: 0 24px 60px rgba(0, 0, 0, 0.48);
    backdrop-filter: blur(26px) saturate(170%);
    -webkit-backdrop-filter: blur(26px) saturate(170%);
  }

  html:not([data-cine]) .portal-app .portal-nav.is-drawer-open {
    display: flex;
  }

  .portal-app .column-menu {
    flex-direction: column;
    align-items: stretch;
    width: 100%;
  }

  html:not([data-cine]) .portal-app .portal-nav > a,
  html:not([data-cine]) .portal-app .column-trigger {
    width: 100%;
    justify-content: space-between;
    height: 44px;
    padding: 0 14px;
    border-radius: 12px;
    font-size: 15px;
  }

  .portal-app .nav-popover,
  .portal-app .nav-popover.is-two-col,
  .portal-app .nav-popover.is-one-col {
    position: static;
    transform: none;
    width: 100%;
    margin-top: 4px;
    margin-bottom: 6px;
    padding: 10px;
    border-radius: 12px;
    background: rgba(255, 255, 255, 0.04);
    box-shadow: none;
  }

  .portal-app .nav-popover::before {
    display: none;
  }

  .portal-app .explore-popover { padding: 6px; border-radius: 18px; background: rgba(243, 249, 253, .98); }
  .portal-app .explore-surface { gap: 16px; padding: 16px; border-radius: 12px; }
  .portal-app .explore-primary { font-size: 18px; }

  .portal-app .nav-popover.is-two-col .popover-grid {
    grid-template-columns: 1fr;
  }

  .portal-app .mobile-drawer-search {
    display: flex;
    gap: 8px;
    margin-top: 10px;
    padding-top: 10px;
    border-top: 1px solid rgba(255, 255, 255, 0.10);
  }
  .portal-app .mobile-drawer-search input {
    flex: 1;
    height: 40px;
    padding: 0 12px;
    border-radius: 10px;
    border: 1px solid rgba(255, 255, 255, 0.16);
    background: rgba(255, 255, 255, 0.07);
    color: #FFFFFF;
    font-size: 14px;
  }
  .portal-app .mobile-drawer-search button {
    height: 40px;
    padding: 0 16px;
    border: 0;
    border-radius: 10px;
    background: var(--ds-brand);
    color: #FFFFFF;
    font-size: 13.5px;
    font-weight: 600;
  }
}
</style>
