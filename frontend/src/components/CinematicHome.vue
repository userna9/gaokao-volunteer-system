<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import CoastOcean from './CoastOcean.vue'
import WorkspaceLaptop from './WorkspaceLaptop.vue'
import PlanningBackdrop from './PlanningBackdrop.vue'
import pages from '../pageMetadata.json'

const emit = defineEmits<{
  (e: 'navigate', key: string): void
}>()

let revealObserver: IntersectionObserver | null = null
let chapterObserver: IntersectionObserver | undefined
let scrollFrame = 0
let motionPreference: MediaQueryList | undefined
const heroSection = ref<HTMLElement | null>(null)
const storySection = ref<HTMLElement | null>(null)
const exploreSection = ref<HTMLElement | null>(null)
const exploreIntro = ref<HTMLElement | null>(null)
const exploreIntroEntered = ref(false)
const aiSection = ref<HTMLElement | null>(null)
const planningInView = ref(false)
const planningApproaching = ref(false)
const planningCopy = ref<HTMLElement | null>(null)
const planningSnapshot = ref<HTMLElement | null>(null)
const chapterMotionReady = ref(false)
const planningCopyEntered = ref(false)
const planningDataEntered = ref(false)
const coastSection = ref<HTMLElement | null>(null)
const coastImage = ref<HTMLImageElement | null>(null)
const coastTitle = ref<HTMLElement | null>(null)
const coastLinks = ref<HTMLElement | null>(null)
const coastIntroEntered = ref(false)
const coastLinksEntered = ref(false)
const storyCopy = ref<HTMLElement | null>(null)
const storyDevice = ref<HTMLElement | null>(null)
const storyStats = ref<HTMLElement | null>(null)
const storyCopyEntered = ref(false)
const storyDeviceEntered = ref(false)
const statsEntered = ref(false)

/* 移动端抽屉菜单 */
const menuOpen = ref(false)
function toggleMenu() {
  menuOpen.value = !menuOpen.value
  document.documentElement.toggleAttribute('data-cine-menu', menuOpen.value)
}

function scrollProgress(top: number, start: number, end: number, height: number) {
  const progress = Math.max(0, Math.min(1, (start * height - top) / ((start - end) * height)))
  return progress * progress * (3 - 2 * progress)
}

function updateScroll() {
  scrollFrame = 0
  const story = storySection.value
  const explore = exploreSection.value
  const ai = aiSection.value
  const coast = coastSection.value
  if (!story || !explore || !ai || !coast) return

  // Read all section positions before changing styles for this frame.
  const storyBounds = story.getBoundingClientRect()
  const exploreBounds = explore.getBoundingClientRect()
  const aiBounds = ai.getBoundingClientRect()
  const aiTop = aiBounds.top
  const coastBounds = coast.getBoundingClientRect()
  const height = window.innerHeight
  const center = height / 2
  planningInView.value = aiTop <= center && aiBounds.bottom > center
  const scrolledPastHero = window.scrollY > 72
  planningApproaching.value = scrolledPastHero && aiTop <= height * 1.12 && aiBounds.bottom > 0
  const tone = [storyBounds, exploreBounds, coastBounds].some(bounds => bounds.top <= 90 && bounds.bottom >= 90)
    ? 'light' : 'dark'
  const root = document.documentElement
  root.toggleAttribute('data-cine-scrolled', scrolledPastHero)
  if (root.dataset.cineTone !== tone) root.dataset.cineTone = tone

  if (motionPreference?.matches) return

  heroSection.value?.style.setProperty('--film-handoff', String(scrollProgress(aiTop, .86, .27, height)))
  ai.style.setProperty('--chapter-scene', String(scrollProgress(aiTop, .99, .37, height)))
  ai.style.setProperty('--chapter-exit', String(scrollProgress(storyBounds.top, .77, .06, height)))

  story.style.setProperty('--story-handoff', String(scrollProgress(storyBounds.top, .86, .27, height)))
  if (chapterMotionReady.value) {
    const lift = Math.max(0, Math.min(1, (height - storyBounds.top) / (height * .8)))
    story.style.setProperty('--story-offset', (1 - lift) * 70 + 'px')
  }

  story.style.setProperty('--chapter-exit', String(scrollProgress(exploreBounds.top, .77, .06, height)))
  explore.style.setProperty('--chapter-entry', String(scrollProgress(exploreBounds.top, .82, .28, height)))
  explore.style.setProperty('--chapter-exit', String(scrollProgress(coastBounds.top, .77, .06, height)))
}

function onScroll() {
  if (scrollFrame === 0) scrollFrame = requestAnimationFrame(updateScroll)
}

function setupChapterMotion() {
  if (!('IntersectionObserver' in window)) return
  const targets = [
    [planningCopy, planningCopyEntered],
    [planningSnapshot, planningDataEntered],
    [storyCopy, storyCopyEntered],
    [storyDevice, storyDeviceEntered],
    [storyStats, statsEntered],
    [exploreIntro, exploreIntroEntered],
    [coastTitle, coastIntroEntered],
    [coastLinks, coastLinksEntered],
  ] as const

  // Observe the content itself so it can enter after the background is already visible.
  const visibleRatio = .16
  const coastTitleRatio = .55
  chapterObserver = new IntersectionObserver(entries => {
    for (const entry of entries) {
      const [, entered] = targets.find(([target]) => target.value === entry.target) ?? []
      const threshold = entry.target === coastTitle.value ? coastTitleRatio : visibleRatio
      if (entered && (!entry.isIntersecting || entry.intersectionRatio >= threshold)) {
        entered.value = entry.isIntersecting
      }
    }
  }, { threshold: [0, visibleRatio, coastTitleRatio] })
  chapterMotionReady.value = true
  for (const [target] of targets) {
    if (target.value) chapterObserver.observe(target.value)
  }
}

function setupReveal() {
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const targets = document.querySelectorAll<HTMLElement>('.cine-reveal:not(.cine-in)')
  if (!targets.length) return
  if (reduced || !('IntersectionObserver' in window)) {
    targets.forEach(el => el.classList.add('cine-in'))
    return
  }
  revealObserver = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue
      entry.target.classList.add('cine-in')
      revealObserver?.unobserve(entry.target)
    }
  }, { threshold: 0.12, rootMargin: '0px 0px -6% 0px' })
  targets.forEach(el => revealObserver!.observe(el))
}

function go(key: string) {
  emit('navigate', key)
}

onMounted(() => {
  document.documentElement.setAttribute('data-cine', '1')
  window.addEventListener('scroll', onScroll, { passive: true })
  motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)')
  motionPreference.addEventListener('change', onScroll)
  window.addEventListener('resize', onScroll, { passive: true })
  onScroll()
  // 首页布局与旧首页不同，通知导航重算位置（否则滑块会停在旧坐标）
  requestAnimationFrame(() => window.dispatchEvent(new Event('resize')))
  // 等布局稳定后再观察，避免首屏元素被判为「不可见」
  requestAnimationFrame(() => setupReveal())
  setupChapterMotion()
})

onBeforeUnmount(() => {
  document.documentElement.removeAttribute('data-home-first-paint')
  document.documentElement.removeAttribute('data-cine')
  document.documentElement.removeAttribute('data-cine-scrolled')
  document.documentElement.removeAttribute('data-cine-tone')
  document.documentElement.removeAttribute('data-cine-menu')
  window.removeEventListener('scroll', onScroll)
  window.removeEventListener('resize', onScroll)
  motionPreference?.removeEventListener('change', onScroll)
  chapterObserver?.disconnect()
  revealObserver?.disconnect()
  revealObserver = null
  cancelAnimationFrame(scrollFrame)
})
</script>

<template>
  <div class="cine-root">
    <!-- 汉堡按钮用 Teleport 挂到 body，避免被 cine-root 的层叠上下文困住 -->
    <Teleport to="body">
      <button
        class="cine-burger"
        type="button"
        :aria-expanded="menuOpen"
        :aria-label="menuOpen ? '关闭导航菜单' : '打开导航菜单'"
        @click="toggleMenu"
      >
        <svg v-if="!menuOpen" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16" /></svg>
        <svg v-else viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
      </button>
    </Teleport>

    <!-- ═════════ 第一幕 · 全屏电影海报 ═════════ -->
    <section ref="heroSection" class="cine-hero" aria-labelledby="cine-title">
      <div class="cine-hero-media" aria-hidden="true">
        <img src="/images/cinematic/hero-campus.jpg" alt="" width="1424" height="752" fetchpriority="high" />
      </div>
      <div class="cine-hero-scrim" aria-hidden="true"></div>

      <div class="cine-hero-inner">
        <p class="cine-eyebrow">{{ pages.home.heroTagline }}</p>
        <h1 id="cine-title" class="cine-title">{{ pages.home.headline }}</h1>
        <p class="cine-sub">{{ pages.home.heroSubtitle }}</p>
        <div class="cine-actions">
          <button type="button" class="cine-btn cine-btn-primary button-sweep" @click="go('schools')">
            探索院校 <span aria-hidden="true">→</span>
          </button>
          <button type="button" class="cine-btn cine-btn-ghost button-sweep" @click="go('ai')">
            AI 志愿规划
          </button>
        </div>
      </div>

      <div class="cine-hero-foot">
        <span>01 / 05 · Campus Exploration</span>
        <span class="cine-scroll-hint">向下探索</span>
      </div>
    </section>

    <!-- ═════════ 第二幕 · 志愿规划 ═════════ -->
    <section ref="aiSection" class="cine-ai cine-data-chapter" :class="{ 'chapter-motion-ready': chapterMotionReady }" aria-labelledby="cine-ai-title">
      <PlanningBackdrop :active="planningInView" :approaching="planningApproaching" />
      <div class="cine-wrap planning-grid">
        <header ref="planningCopy" class="chapter-entry-group planning-copy" :class="{ 'chapter-entered': planningCopyEntered }">
          <h2 id="cine-ai-title">
            <span class="chapter-title-line"><span class="chapter-entry-item">从一个分数</span></span>
            <span class="chapter-title-line"><span class="chapter-entry-item">看见更多选择</span></span>
          </h2>
          <p class="planning-description chapter-entry-item">查位次，对照历年录取，再规划冲、稳、保志愿。冲稳保目前支持湖南、广东、江苏普通本科历史位次参考</p>
          <div class="planning-actions chapter-entry-item">
            <a class="planning-primary button-sweep" href="/ai/" @click.prevent="go('ai')">开始 AI 规划 <span aria-hidden="true">↗</span></a>
            <a class="planning-secondary" href="/plan/" @click.prevent="go('plan')">查看冲稳保 <span aria-hidden="true">→</span></a>
          </div>
        </header>

        <aside ref="planningSnapshot" class="chapter-entry-group planning-snapshot" :class="{ 'chapter-entered': planningDataEntered }" aria-labelledby="planning-example-title">
          <div class="planning-sample-head chapter-entry-item">
            <h3 id="planning-example-title">一分一段 · 查询示例</h3>
            <p>湖南 · 2026 年 · 历史类</p>
          </div>
          <dl class="planning-metrics">
            <div>
              <dt class="chapter-entry-item">高考分数</dt>
              <dd class="chapter-entry-item">500<small> 分</small></dd>
            </div>
            <div>
              <dt class="chapter-entry-item">同分位次区间</dt>
              <dd class="chapter-entry-item">25,905–26,316<small> 名</small></dd>
            </div>
            <div>
              <dt class="chapter-entry-item">本档人数</dt>
              <dd class="chapter-entry-item">412<small> 人</small></dd>
            </div>
          </dl>
          <a class="planning-data-link chapter-entry-item" href="/score-rank/" @click.prevent="go('score-rank')">打开一分一段 <span aria-hidden="true">↗</span></a>
        </aside>
      </div>
    </section>

    <!-- ═════════ 第三幕 · 品牌叙事 ═════════ -->
    <section ref="storySection" class="cine-story" :class="{ 'chapter-motion-ready': chapterMotionReady }" aria-labelledby="cine-story-title">
      <div class="story-atmosphere" aria-hidden="true"><div class="story-orbit story-orbit-outer"></div><div class="story-orbit story-orbit-inner"></div><span></span></div>
      <div class="cine-wrap">
        <div class="story-layout">
          <div ref="storyCopy" class="chapter-entry-group story-copy" :class="{ 'chapter-entered': storyCopyEntered }">
            <p class="cine-kicker chapter-entry-item story-kicker">03 · 每一种选择</p>
            <h2 id="cine-story-title" class="cine-h2 story-title">
              <span class="chapter-title-line"><span class="chapter-entry-item">每一种选择，</span></span>
              <span class="chapter-title-line"><span class="chapter-entry-item">都值得被认真对待</span></span>
            </h2>
            <p class="cine-lead chapter-entry-item story-lead">
              志愿填报不是一次赌博，而是一次有依据的判断。我们把散落在各省考试院、院校官网的录取数据整理成可追溯的记录，让你先看清位置，再决定方向。
            </p>
          </div>
          <div ref="storyDevice" class="chapter-entry-group story-device" :class="{ 'chapter-entered': storyDeviceEntered }">
            <WorkspaceLaptop class="chapter-entry-item" @navigate="go" />
          </div>
        </div>

        <dl ref="storyStats" class="chapter-entry-group cine-stats" :class="{ 'chapter-entered': statsEntered }">
          <div class="cine-stat chapter-entry-item">
            <dt>专业级录取记录</dt>
            <dd aria-label="2,622,660 条">2,622,660<span aria-hidden="true">条</span></dd>
          </div>
          <div class="cine-stat chapter-entry-item">
            <dt>录取数据覆盖院校（含本科及其他层次）</dt>
            <dd aria-label="2,929 所">2,929<span aria-hidden="true">所</span></dd>
          </div>
          <div class="cine-stat chapter-entry-item">
            <dt>专业组</dt>
            <dd aria-label="437,840 个">437,840<span aria-hidden="true">个</span></dd>
          </div>
          <div class="cine-stat chapter-entry-item">
            <dt>历史年份</dt>
            <dd>2021–2025</dd>
          </div>
        </dl>
      </div>
    </section>

    <!-- ═════════ 第四幕 · 探索无限可能 ═════════ -->
    <section ref="exploreSection" class="cine-explore" :class="{ 'chapter-motion-ready': chapterMotionReady }" aria-labelledby="cine-explore-title">
      <div class="cine-wrap">
        <div ref="exploreIntro" class="cine-explore-head chapter-entry-group" :class="{ 'chapter-entered': exploreIntroEntered }">
          <div>
            <p class="cine-kicker chapter-entry-item">04 · 探索</p>
            <h2 id="cine-explore-title" class="cine-h2">
              <span class="chapter-title-line"><span class="chapter-entry-item">从一所学校，</span></span>
              <span class="chapter-title-line"><span class="chapter-entry-item">到一座城市的选择</span></span>
            </h2>
          </div>
          <p class="cine-lead chapter-entry-item">
            院校、专业、城市、录取位次，四条线索交叉验证，才能看清一个选择的全貌。
          </p>
        </div>

        <div class="cine-bento">
          <a class="cine-tile cine-tile-a cine-reveal" href="/schools/" @click.prevent="go('schools')">
            <img src="/images/cinematic/campus-classic.jpg" alt="" loading="lazy" />
            <span class="cine-tile-tag">院校库</span>
            <h3>找到适合你的那所大学</h3>
            <p>按本科、专科等办学层次筛选，查看院校排名、保研率和所在地。</p>
          </a>

          <a class="cine-tile cine-tile-b cine-reveal" href="/specials/" @click.prevent="go('specials')">
            <img src="/images/cinematic/library.jpg" alt="" loading="lazy" />
            <h3>专业库</h3>
            <p>按专业反查开设院校</p>
          </a>

          <a class="cine-tile cine-tile-c cine-reveal" href="/admissions/" @click.prevent="go('admissions')">
            <img src="/images/cinematic/admissions.jpg" alt="" loading="lazy" />
            <h3>历年录取</h3>
            <p>2021–2025 五年分数线与最低位次，逐年对照。</p>
          </a>

          <a class="cine-tile cine-tile-d cine-reveal" href="/score-rank/" @click.prevent="go('score-rank')">
            <img src="/images/cinematic/score-rank.jpg" alt="" loading="lazy" />
            <h3>一分一段</h3>
            <p>把分数换算成位次</p>
          </a>

          <a class="cine-tile cine-tile-e cine-reveal" href="/popular-cities/" @click.prevent="go('popular-cities')">
            <img src="/images/cinematic/campus-modern.jpg" alt="" loading="lazy" />
            <h3>去一座城，读四年书</h3>
            <p>从高校、产业与生活出发，看看哪些城市适合你的未来。</p>
          </a>
        </div>
      </div>
    </section>

    <!-- ═════════ 第五幕 · 未来由你定义 ═════════ -->
    <section ref="coastSection" class="coast-ending" :class="{ 'chapter-motion-ready': chapterMotionReady }" aria-labelledby="cine-future-title">
      <div class="coast-scene" aria-hidden="true">
        <img ref="coastImage" class="coast-image" src="/images/cinematic/strait-sunset-v1.webp" alt="" loading="lazy" decoding="async" />
        <CoastOcean :image="coastImage" />
        <div class="coast-birds">
          <svg v-for="bird in 3" :key="bird" :class="`coast-bird bird-${bird}`" viewBox="0 0 100 48" xmlns="http://www.w3.org/2000/svg">
            <path class="bird-wing bird-wing-left" d="M50 27C40 17 26 10 6 9c11 5 18 13 28 19 5 3 10 4 16 4z" />
            <path class="bird-wing bird-wing-right" d="M50 27C60 17 74 10 94 9c-11 5-18 13-28 19-5 3-10 4-16 4z" />
            <path d="M47 26c1-4 5-4 6 0l2 9-5 8-5-8z" />
          </svg>
        </div>
      </div>
      <div class="coast-content">
        <div class="coast-intro chapter-entry-group" :class="{ 'chapter-entered': coastIntroEntered }">
          <span class="coast-kicker chapter-entry-item">海峡志愿 · 让选择更有方向</span>
          <h2 id="cine-future-title" ref="coastTitle">
            <span class="coast-title-part"><span class="chapter-entry-item">你的未来，</span></span>
            <span class="coast-title-part"><span class="chapter-entry-item">由你定义</span></span>
          </h2>
          <p class="chapter-entry-item">从了解自己开始，向更广阔的未来出发</p>
          <div class="coast-actions chapter-entry-item">
            <button type="button" class="cine-btn cine-btn-primary button-sweep" @click="go('schools')">开始探索</button>
            <button type="button" class="cine-btn coast-secondary button-sweep" @click="go('plan')">查看冲稳保</button>
          </div>
        </div>
        <nav ref="coastLinks" class="coast-links chapter-entry-group" :class="{ 'chapter-entered': coastLinksEntered }" aria-label="首页快捷入口">
          <div class="chapter-entry-item"><h3>探索方向</h3><a href="/schools/" @click.prevent="go('schools')">院校库</a><a href="/specials/" @click.prevent="go('specials')">专业库</a><a href="/popular-cities/" @click.prevent="go('popular-cities')">热门城市</a></div>
          <div class="chapter-entry-item"><h3>查阅数据</h3><a href="/admissions/" @click.prevent="go('admissions')">历年录取</a><a href="/score-rank/" @click.prevent="go('score-rank')">一分一段</a><a href="/groups/" @click.prevent="go('groups')">专业组与选科</a></div>
          <div class="chapter-entry-item"><h3>规划志愿</h3><a href="/plan/" @click.prevent="go('plan')">冲稳保推荐</a><a href="/ai/" @click.prevent="go('ai')">AI 志愿规划</a><a href="/library/" @click.prevent="go('library')">高考资料库</a></div>
        </nav>
      </div>
    </section>

  </div>
</template>

<style scoped>
.cine-root { --story-start: #e3edf6; --film-surface: #101614; }
.cine-hero::after {
  content: '';
  position: absolute;
  z-index: 2;
  inset: auto 0 0;
  height: clamp(124px, 21vh, 232px);
  background: linear-gradient(180deg, transparent, var(--film-surface));
  opacity: var(--film-handoff, 0);
  pointer-events: none;
}
.cine-story { overflow:hidden; isolation:isolate; }
.cine-story > .cine-wrap { position:relative; z-index:1; }
.story-layout {
  display: grid;
  grid-template-columns: minmax(0, .94fr) minmax(0, 1.18fr);
  align-items: center;
  gap: clamp(24px, 3vw, 72px);
}
.story-copy .story-title { font-size: clamp(32px, 3.85vw, 56px); }
.story-copy .story-lead { max-width: 44ch; }
.story-device { min-width: 0; }
@media (max-width: 860px) {
  .story-layout { grid-template-columns: 1fr; gap: 18px; }
  .story-copy .story-title { max-width: none; }
  .story-device { width: min(100%, 560px); justify-self: center; }
}
.story-atmosphere { position:absolute; inset:0; z-index:0; overflow:hidden; pointer-events:none; background:linear-gradient(180deg,var(--story-start),transparent 41%); }
.story-orbit { position:absolute; right:-4%; top:3%; border:1px solid rgba(116,164,202,.23); border-radius:50%; transform:translate3d(0,var(--story-offset, 70px),0); }
.story-orbit-outer { width:clamp(330px,42vw,640px); aspect-ratio:1; }
.story-orbit-inner { width:clamp(245px,31vw,480px); aspect-ratio:1; right:1%; top:11%; border-color:rgba(116,164,202,.14); }
.story-atmosphere > span { position:absolute; right:20%; top:18%; width:7px; height:7px; border-radius:50%; background:#9dc8e4; box-shadow:0 0 0 7px rgba(167,204,229,.14); }
:global(html[data-user-theme="dark"] .cine-root) { --story-start: #172c43; }
:global(html[data-user-theme="dark"] .story-orbit) { border-color:rgba(151,194,226,.18); }
@media (max-width:700px) { .story-orbit-outer { right:-46%; top:0; } .story-orbit-inner { right:-34%; top:7%; } .story-atmosphere > span { right:13%; top:13%; } }
@media (prefers-reduced-motion:reduce) { .cine-hero::after { opacity: 0; } .story-orbit { transform:none; } }
/* The section boundaries stay in document flow. Only the visible layers move. */
.cine-explore { position: relative; isolation: isolate; }
.cine-explore > .cine-wrap { position: relative; z-index: 1; }
.cine-explore-head .cine-lead { max-width: 34ch; }

@media (prefers-reduced-motion: no-preference) {
  .cine-ai:not(:has(:focus-visible)) > .cine-wrap,
  .cine-story:not(:has(:focus-visible)) > .cine-wrap,
  .cine-explore:not(:has(:focus-visible)) > .cine-wrap {
    opacity: calc(1 - var(--chapter-exit, 0) * .38);
    translate: 0 calc(var(--chapter-exit, 0) * -24px);
  }

  .story-atmosphere::before {
    content: '';
    position: absolute;
    inset: 0 0 auto;
    height: clamp(55px, 12vh, 115px);
    background: linear-gradient(180deg, var(--film-surface), transparent);
    opacity: calc(1 - var(--story-handoff, 1));
  }

  .cine-explore::before {
    content: '';
    position: absolute;
    inset: 0 0 auto;
    height: clamp(135px, 31vh, 300px);
    background: linear-gradient(175deg, var(--cc-mist), transparent 80%);
    opacity: calc(1 - var(--chapter-entry, 1));
    pointer-events: none;
  }

  .planning-backdrop :deep(.planning-media) {
    opacity: calc(.32 + var(--chapter-scene, 1) * .68);
    scale: calc(1 + (1 - var(--chapter-scene, 1)) * .065);
    transform-origin: 74% 32%;
  }
  .cine-ai::before {
    content: '';
    position: absolute;
    z-index: 1;
    inset: 0 0 auto;
    height: clamp(132px, 30vh, 280px);
    background: linear-gradient(180deg, var(--film-surface), transparent);
    opacity: calc(1 - var(--chapter-scene, 1));
    pointer-events: none;
  }

  .cine-bento > .cine-tile.cine-in { transition-delay: var(--chapter-stagger, 0ms); }
  .cine-bento > .cine-tile:nth-child(2),
  .cine-bento > .cine-tile:nth-child(5) { --chapter-stagger: 65ms; }
  .cine-bento > .cine-tile:nth-child(3) { --chapter-stagger: 125ms; }

  .cine-bento > .cine-tile.cine-in:hover { transform: translateY(-4px); transition-delay: 0ms; }
  .cine-bento .cine-reveal:focus-within {
    opacity: 1;
    transform: none;
    transition: none;
  }
  @media (max-width: 700px) {
    .cine-bento > .cine-tile.cine-in { transition-delay: 0ms; }
  }
}
.cine-ai.cine-data-chapter {
  display: grid;
  align-content: end;
  isolation: isolate;
  min-height: 95svh;
  padding-block: clamp(220px, 39svh, 450px) clamp(30px, 6svh, 70px);
  background: var(--film-surface) !important;
  color: #faf9f4 !important;
}
.planning-grid {
  display: grid;
  row-gap: clamp(26px, 5svh, 56px);
}
.planning-copy h2 {
  margin: 0;
  color: #faf9f4;
  font-size: clamp(44px, 6.7vw, 104px);
  line-height: 1.02;
  font-weight: 750;
  letter-spacing: -.043em;
  text-shadow: 0 2px 28px #1016147d;
}
.chapter-title-line,
.chapter-title-line > span { display: block; }
.planning-description {
  margin: 18px 0 0;
  color: #e7ede6;
  font-size: clamp(14px, 1.3vw, 18px);
  line-height: 1.65;
}
.planning-actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 19px; }
.planning-actions a {
  display: inline-flex;
  min-height: 46px;
  align-items: center;
  gap: 9px;
  padding-inline: 15px;
  border: 1px solid transparent;
  border-radius: 999px;
  color: inherit;
  font-size: 14px;
  font-weight: 650;
  text-decoration: none;
}
.planning-actions .planning-primary { background: #eff5ed; color: #19251e; }
.planning-actions .planning-primary:hover { background: #fff; }
.planning-actions .planning-secondary { border-color: #e6ead878; background: #15201db8; }
.planning-actions .planning-secondary:hover { background: #283b30; }
.planning-snapshot {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px clamp(18px, 3.25vw, 52px);
  padding-top: clamp(16px, 2.5vh, 28px);
  border-top: 1px solid transparent;
}
.planning-snapshot::before {
  content: '';
  position: absolute;
  inset: -1px 0 auto;
  height: 1px;
  background: #e7efe16b;
  transform-origin: left;
  pointer-events: none;
}
.planning-sample-head { flex: none; }
.planning-sample-head h3 { margin: 0; color: #faf9f4; font-size: 15px; font-weight: 650; }
.planning-sample-head p { margin: 6px 0 0; color: #d0dcd4; font-size: 12px; }
.planning-metrics {
  display: flex;
  flex: 1;
  justify-content: space-evenly;
  gap: 12px;
  margin: 0;
  font-variant-numeric: tabular-nums;
}
.planning-metrics dt { color: #d0dcd4; font-size: 12px; }
.planning-metrics dd { margin: 5px 0 0; color: #faf9f4; font-size: clamp(20px, 2.45vw, 40px); line-height: 1.12; font-weight: 650; letter-spacing: -.04em; }
.planning-metrics small { color: #d0dcd4; font-size: 11px; font-weight: 500; letter-spacing: 0; }
.planning-data-link { color: #edf9ef; min-height: 44px; display: inline-flex; flex: none; align-items: center; gap: 6px; text-decoration: underline; text-underline-offset: 4px; font-size: 13px; }
.planning-actions a:focus-visible, .planning-data-link:focus-visible { outline: 2px solid #ecfff2; outline-offset: 4px; }

@media (prefers-reduced-motion: no-preference) {
  .chapter-motion-ready .chapter-title-line { overflow: clip; overflow-clip-margin: .1em; }
  .chapter-motion-ready .chapter-entry-item {
    opacity: 0;
    translate: 0 var(--chapter-rise, 18px);
  }
  .chapter-motion-ready .chapter-entered .chapter-entry-item {
    opacity: 1;
    translate: none;
    transition:
      opacity var(--chapter-fade, 420ms) ease-out var(--chapter-delay, 0ms),
      translate var(--chapter-duration, 620ms) cubic-bezier(.22, 1, .36, 1) var(--chapter-delay, 0ms);
  }
  .chapter-title-line > span {
    --chapter-rise: 100%;
    --chapter-duration: 760ms;
    --chapter-fade: 480ms;
  }
  .chapter-title-line + .chapter-title-line > span { --chapter-delay: 100ms; }
  .story-kicker { --chapter-rise: 12px; }
  .story-title .chapter-title-line > span { --chapter-delay: 95ms; }
  .story-title .chapter-title-line + .chapter-title-line > span { --chapter-delay: 205ms; }
  .story-lead { --chapter-delay: 320ms; }
  .story-device .chapter-entry-item { --chapter-delay: 145ms; --chapter-rise: 22px; }
  .cine-story .cine-stat { --chapter-delay: 100ms; --chapter-rise: 20px; }
  .cine-story .cine-stat:nth-child(2) { --chapter-delay: 190ms; }
  .cine-story .cine-stat:nth-child(3) { --chapter-delay: 280ms; }
  .cine-story .cine-stat:nth-child(4) { --chapter-delay: 370ms; }
  .cine-explore-head .chapter-title-line > span { --chapter-delay: 90ms; --chapter-duration: 650ms; }
  .cine-explore-head .chapter-title-line + .chapter-title-line > span { --chapter-delay: 190ms; }
  .cine-explore-head .cine-lead { --chapter-delay: 275ms; --chapter-rise: 15px; }
  .coast-ending .chapter-entry-item { --chapter-rise: 12px; --chapter-duration: 690ms; }
  .coast-title-part { overflow: clip; overflow-clip-margin: .1em; }
  .coast-title-part > span { --chapter-delay: 100ms; --chapter-rise: 100%; --chapter-duration: 860ms; --chapter-fade: 580ms; }
  .coast-title-part + .coast-title-part > span { --chapter-delay: 250ms; }
  .coast-intro p { --chapter-delay: 400ms; }
  .coast-actions { --chapter-delay: 510ms; }
  .coast-links > div { --chapter-delay: 120ms; }
  .coast-links > div:nth-child(2) { --chapter-delay: 195ms; }
  .coast-links > div:nth-child(3) { --chapter-delay: 270ms; }
  .planning-description { --chapter-delay: 210ms; }
  .planning-actions { --chapter-delay: 310ms; }

  .chapter-motion-ready .planning-snapshot::before { scale: 0 1; }
  .chapter-motion-ready .planning-snapshot.chapter-entered::before {
    scale: 1 1;
    transition: scale 660ms cubic-bezier(.22, 1, .36, 1) 140ms;
  }
  .planning-sample-head { --chapter-delay: 205ms; }
  .planning-metrics > div:nth-child(1) { --metric-delay: 240ms; }
  .planning-metrics > div:nth-child(2) { --metric-delay: 320ms; }
  .planning-metrics > div:nth-child(3) { --metric-delay: 400ms; }
  .planning-metrics dt { --chapter-delay: var(--metric-delay); --chapter-rise: 12px; }
  .planning-metrics dd { --chapter-delay: calc(var(--metric-delay) + 55ms); --chapter-rise: 28px; }
  .planning-data-link { --chapter-delay: 465ms; }

  .chapter-motion-ready .chapter-entry-group:focus-within .chapter-entry-item {
    opacity: 1;
    translate: none;
    transition: none;
  }
  .chapter-motion-ready .planning-snapshot:focus-within::before {
    scale: 1 1;
    transition: none;
  }
}
@media (max-width: 850px) {
  .cine-ai.cine-data-chapter { padding: clamp(230px, 38svh, 380px) 0 26px; }
  .planning-copy h2 { font-size: clamp(36px, 9vw, 60px); }
  .planning-snapshot { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 12px 8px; }
  .planning-metrics { grid-column: 1 / -1; grid-row: 2; justify-content: space-between; }
  .planning-metrics dd { font-size: clamp(16px, 4.65vw, 32px); }
}
@media (max-width: 380px) {
  .planning-metrics small { display: block; margin-top: 3px; }
}

.coast-ending { background:#fff; color:#173550; overflow:hidden; }
.coast-scene { height:clamp(250px, 34vw, 500px); position:relative; isolation:isolate; overflow:hidden; background:#a2cde2; }
.coast-scene img { width:100%; height:100%; display:block; object-fit:cover; object-position:center 56%; }
.coast-scene::after { content:''; position:absolute; inset:0; background:linear-gradient(180deg,transparent 58%,rgba(255,255,255,.2) 72%,#fff 100%); pointer-events:none; }
.coast-birds { position:absolute; inset:0; pointer-events:none; overflow:hidden; }
.coast-bird { position:absolute; left:0; top:var(--bird-height); width:var(--bird-size); height:auto; fill:#254f62; opacity:var(--bird-opacity); filter:drop-shadow(0 1px 1px rgba(255,255,255,.22)); animation:coast-bird-flight var(--flight-time) linear var(--flight-delay) infinite; }
.bird-1 { --bird-height:14%; --bird-size:clamp(50px,5vw,76px); --bird-opacity:.9; --flight-time:18s; --flight-delay:-5s; }
.bird-2 { --bird-height:25%; --bird-size:clamp(36px,3.5vw,54px); --bird-opacity:.78; --flight-time:24s; --flight-delay:-13s; animation-direction:reverse; }
.bird-3 { --bird-height:8%; --bird-size:clamp(28px,2.8vw,42px); --bird-opacity:.68; --flight-time:29s; --flight-delay:-21s; }
.bird-wing { transform-box:view-box; transform-origin:50px 28px; animation:coast-wing-flap 1.15s ease-in-out infinite; }
.bird-2 .bird-wing { animation-duration:1.35s; animation-delay:-.5s; }
.bird-3 .bird-wing { animation-duration:1s; animation-delay:-.25s; }
.coast-content { position:relative; width:min(1320px,calc(100% - 96px)); margin:-1px auto 0; padding:32px 0 78px; display:grid; grid-template-columns:minmax(260px,1fr) minmax(400px,1.05fr); gap:60px; }
.coast-kicker { display:inline-block; color:#4582ae; font-size:12px; font-weight:650; letter-spacing:.08em; margin-bottom:18px; }
.coast-intro h2 { margin:0; color:#173550; font-size:clamp(30px,3.2vw,46px); line-height:1.25; letter-spacing:-.04em; }
.coast-title-part { display:inline-block; vertical-align:top; }
.coast-title-part > span { display:block; }
.coast-intro p { margin:14px 0 26px; color:#627c90; font-size:15px; line-height:1.8; }
.coast-actions { display:flex; flex-wrap:wrap; gap:10px; }
.coast-actions .cine-btn { min-height:46px; padding:0 22px; font-size:14px; }
.coast-secondary { color:#245276; background:#f2f7fb; border:1px solid #d8e6f0; }
.coast-links { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:24px; padding-top:8px; }
.coast-links div { display:flex; flex-direction:column; align-items:flex-start; gap:13px; }
.coast-links h3 { margin:0 0 7px; color:#1c3b55; font-size:14px; }
.coast-links a { color:#627c90; text-decoration:none; font-size:14px; line-height:1.5; }
.coast-links a:hover { color:#1768b6; }
.coast-links a:focus-visible, .coast-actions button:focus-visible { outline:2px solid #367bd0; outline-offset:4px; border-radius:4px; }
@keyframes coast-bird-flight { 0% { transform:translate(-100px,8px); } 33% { transform:translate(35vw,-3px); } 66% { transform:translate(70vw,6px); } 100% { transform:translate(105vw,-5px); } }
@keyframes coast-wing-flap { 0%,100% { transform:scaleY(.36); } 45% { transform:scaleY(1.3); } 65% { transform:scaleY(.8); } }
:global(html[data-user-theme="dark"] .coast-ending) { background:#101d2e; color:#edf5ff; }
:global(html[data-user-theme="dark"] .coast-scene::after) { background:linear-gradient(180deg,rgba(10,25,43,.2),rgba(10,25,43,.2) 55%,#101d2e 100%); }
:global(html[data-user-theme="dark"] .coast-intro h2), :global(html[data-user-theme="dark"] .coast-links h3) { color:#edf5ff; }
:global(html[data-user-theme="dark"] .coast-intro p), :global(html[data-user-theme="dark"] .coast-links a) { color:#bfd0e1; }
:global(html[data-user-theme="dark"] .coast-kicker) { color:#94c8f3; }
:global(html[data-user-theme="dark"] .coast-secondary) { background:#203850; border-color:#496581; color:#f1f7ff; }
@media (max-width:800px) { .coast-content { width:calc(100% - 48px); grid-template-columns:1fr; gap:40px; padding:20px 0 56px; } .coast-scene { height:300px; } }
@media (max-width:480px) { .coast-scene { height:240px; } .coast-content { width:calc(100% - 40px); } .coast-links { gap:12px; } .coast-links a { font-size:13px; } }
@media (prefers-reduced-motion:reduce) { .coast-bird,.bird-wing { animation:none; } .bird-1 { left:30%; } .bird-2 { left:57%; } .bird-3 { left:75%; } }
</style>







