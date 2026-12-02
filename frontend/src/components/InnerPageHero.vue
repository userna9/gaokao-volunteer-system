<script setup lang="ts">
import { computed } from 'vue'
import DataToolArtwork from './DataToolArtwork.vue'
export interface Crumb {
  label: string
  view?: string
}

const props = withDefaults(defineProps<{
  crumbs?: Crumb[]
  eyebrow?: string
  title: string
  subtitle?: string
  searchable?: boolean
  searchValue?: string
  searchPlaceholder?: string
  searchButtonText?: string
  compact?: boolean
  visual?: string
}>(), {
  crumbs: () => [],
  eyebrow: '',
  subtitle: '',
  searchable: false,
  searchValue: '',
  searchPlaceholder: '搜索大学名称、地区或关键词…',
  searchButtonText: '搜索',
  compact: false,
  visual: '',
})

const emit = defineEmits<{
  navigate: [view: string]
  'update:searchValue': [value: string]
  search: [value: string]
}>()

const isDataTool = computed(() => ['admissions', 'score-rank', 'groups', 'plan', 'dictionary'].includes(props.visual))

function onSubmit() {
  emit('search', (props.searchValue || '').trim())
}
</script>

<template>
  <section class="inner-page-hero" :class="[{ 'is-compact': compact, 'is-data-tool': isDataTool }, `visual-${visual}`]">
    <div class="hero-ambient" aria-hidden="true"></div>
    <DataToolArtwork v-if="isDataTool" :visual="visual" />
    <div class="inner-hero-container">
      <nav v-if="crumbs.length" class="inner-breadcrumb" aria-label="面包屑导航">
        <template v-for="(crumb, idx) in crumbs" :key="crumb.label + idx">
          <a v-if="crumb.view" :href="`#${crumb.view}`" @click.prevent="emit('navigate', crumb.view)">{{ crumb.label }}</a>
          <span v-else class="is-current">{{ crumb.label }}</span>
          <span v-if="idx < crumbs.length - 1" class="sep" aria-hidden="true">/</span>
        </template>
      </nav>

      <div class="inner-hero-grid">
        <div class="inner-hero-copy">
          <span v-if="eyebrow" class="inner-eyebrow">{{ eyebrow }}</span>
          <h1>{{ title }}</h1>
          <p v-if="subtitle">{{ subtitle }}</p>
        </div>
        <div v-if="$slots.actions" class="inner-hero-actions">
          <slot name="actions" />
        </div>
      </div>

      <form v-if="searchable" class="inner-hero-search" role="search" @submit.prevent="onSubmit">
        <svg class="search-icon" viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="11" cy="11" r="7" />
          <path d="m16.5 16.5 4.5 4.5" />
        </svg>
        <input
          type="search"
          :value="searchValue"
          :placeholder="searchPlaceholder"
          :aria-label="searchPlaceholder"
          maxlength="100"
          @input="emit('update:searchValue', ($event.target as HTMLInputElement).value)"
        />
        <button v-if="searchValue" type="button" class="clear-btn" aria-label="清空搜索词" @click="emit('update:searchValue', ''); emit('search', '')">×</button>
        <button type="submit" class="submit-btn button-press">{{ searchButtonText }}</button>
      </form>

      <div v-if="$slots.extra" class="inner-hero-extra">
        <slot name="extra" />
      </div>
    </div>
    <a v-if="visual === 'popular-cities'" class="hero-photo-credit" href="https://commons.wikimedia.org/wiki/File:Shanghai_skyline_waterfront_pudong_A235423.jpg" target="_blank" rel="noopener noreferrer">上海影像：Ermell · CC BY-SA 4.0（裁切）</a>
  </section>
</template>

<style scoped>
.inner-page-hero {
  position: relative;
  overflow: hidden;
  background:
    radial-gradient(ellipse 64% 80% at 82% -10%, rgba(59, 130, 246, 0.20), transparent 65%),
    radial-gradient(ellipse 46% 65% at 12% 110%, rgba(99, 102, 241, 0.12), transparent 62%),
    linear-gradient(180deg, #070C17 0%, #0D172A 58%, #101D35 100%);
  color: #FFFFFF;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  padding: 34px 0 42px;
}

.inner-page-hero.is-compact {
  padding: 26px 0 32px;
}

.visual-schools,
.visual-specials,
.visual-popular-cities {
  background-color: #193b63;
  background-image: linear-gradient(90deg, rgba(14, 40, 72, .98) 0%, rgba(19, 50, 85, .94) 31%, rgba(23, 54, 88, .66) 58%, rgba(22, 48, 77, .12) 100%), var(--hero-image);
  background-size: cover;
  background-position: center, center 53%;
}
.visual-schools { --hero-image: url('/images/cinematic/campus-modern.jpg'); }
.visual-specials { --hero-image: url('/images/cinematic/library.jpg'); }
.visual-popular-cities { --hero-image: url('/images/cities/shanghai.jpg'); }
.visual-admissions { --data-hero-image: url('/images/cinematic/admissions.jpg'); }
.visual-score-rank { --data-hero-image: url('/images/cinematic/score-rank.jpg'); }
.visual-groups { --data-hero-image: url('/images/cinematic/campus-modern.jpg'); }
.visual-plan { --data-hero-image: url('/images/cinematic/graduation.jpg'); }
.visual-dictionary { --data-hero-image: url('/images/cinematic/library.jpg'); }
:global(.portal-app .inner-page-hero.is-data-tool) {
  background-image: linear-gradient(90deg, #f5faff 0%, #f2f8fdf5 35%, #eaf4fbd9 57%, #dcebf59c 78%, #dcebf57d 100%), var(--data-hero-image) !important;
  background-size: cover !important;
  background-position: center, center 52% !important;
}
:global(html[data-user-theme="dark"] .portal-app .inner-page-hero.is-data-tool) {
  background-image: linear-gradient(90deg, #102238 0%, #102238f7 38%, #112a42df 62%, #102b47ad 100%), var(--data-hero-image) !important;
}
.is-data-tool .inner-hero-copy { max-width: min(56%, 720px); }
.visual-schools .hero-ambient,
.visual-specials .hero-ambient,
.visual-popular-cities .hero-ambient { opacity: .45; }
.hero-photo-credit {
  position: absolute;
  z-index: 2;
  right: 16px;
  bottom: 8px;
  color: rgba(255, 255, 255, .78);
  font-size: 10px;
  text-decoration: none;
  text-shadow: 0 1px 4px #102d4c;
}
.hero-photo-credit:hover { color: white; text-decoration: underline; }

.hero-ambient {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background-image: linear-gradient(rgba(255, 255, 255, 0.025) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.025) 1px, transparent 1px);
  background-size: 56px 56px;
  mask-image: radial-gradient(ellipse 75% 80% at 50% 35%, #000 20%, transparent 80%);
  -webkit-mask-image: radial-gradient(ellipse 75% 80% at 50% 35%, #000 20%, transparent 80%);
}

.inner-hero-container {
  position: relative;
  z-index: 1;
  width: var(--ds-container);
  margin-inline: auto;
}

.inner-breadcrumb {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  color: rgba(226, 232, 240, 0.56);
  margin-bottom: 18px;
}
.inner-breadcrumb a {
  color: rgba(226, 232, 240, 0.72);
  text-decoration: none;
  transition: color 160ms ease;
}
.inner-breadcrumb a:hover {
  color: #FFFFFF;
}
.inner-breadcrumb .is-current {
  color: rgba(255, 255, 255, 0.92);
  font-weight: 500;
}
.inner-breadcrumb .sep {
  opacity: 0.4;
}

.inner-hero-grid {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 24px;
  flex-wrap: wrap;
}

.inner-hero-copy {
  max-width: 720px;
}

.inner-eyebrow {
  display: inline-block;
  margin-bottom: 10px;
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--ds-sky);
}

.inner-hero-copy h1 {
  margin: 0;
  font-size: clamp(28px, 3.1vw, 40px);
  font-weight: 700;
  line-height: 1.18;
  letter-spacing: -0.03em;
  color: #FFFFFF;
}

.inner-hero-copy p {
  margin: 12px 0 0;
  font-size: clamp(14px, 1.1vw, 16px);
  line-height: 1.7;
  color: rgba(226, 232, 240, 0.72);
  max-width: 56ch;
}

.inner-hero-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.inner-hero-search {
  margin-top: 26px;
  max-width: 680px;
  height: 54px;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 8px 0 18px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.16);
  backdrop-filter: blur(18px) saturate(160%);
  -webkit-backdrop-filter: blur(18px) saturate(160%);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.10), 0 12px 32px rgba(2, 6, 18, 0.28);
  transition: border-color 180ms ease, background 180ms ease, box-shadow 180ms ease;
}
.inner-hero-search:focus-within {
  background: rgba(255, 255, 255, 0.12);
  border-color: rgba(111, 168, 255, 0.65);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.22), 0 14px 34px rgba(2, 6, 18, 0.34);
}
.inner-hero-search .search-icon {
  width: 19px;
  height: 19px;
  flex-shrink: 0;
  fill: none;
  stroke: rgba(226, 232, 240, 0.64);
  stroke-width: 1.8;
}
.inner-hero-search input {
  flex: 1;
  min-width: 0;
  height: 100%;
  border: 0;
  background: transparent;
  color: #FFFFFF;
  font-size: 14.5px;
  outline: none;
}
.inner-hero-search input::placeholder {
  color: rgba(226, 232, 240, 0.48);
}
.inner-hero-search .clear-btn {
  width: 28px;
  height: 28px;
  border: 0;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.12);
  color: rgba(255, 255, 255, 0.8);
  font-size: 16px;
  line-height: 1;
  display: grid;
  place-items: center;
}
.inner-hero-search .clear-btn:hover {
  background: rgba(255, 255, 255, 0.22);
}
.inner-hero-search .submit-btn {
  height: 40px;
  padding: 0 22px;
  border: 0;
  border-radius: 10px;
  background: var(--ds-brand);
  color: #FFFFFF;
  font-size: 14px;
  font-weight: 600;
  transition: background 180ms ease;
}
.inner-hero-search .submit-btn:hover {
  background: var(--ds-brand-hover);
}

.inner-hero-extra {
  margin-top: 22px;
}

@media (max-width: 768px) {
  .is-data-tool .inner-hero-copy { max-width: 100%; }
  :global(.portal-app .inner-page-hero.is-data-tool) {
    background-image: linear-gradient(90deg, #f5fafffa 0%, #f1f8fcef 60%, #e8f2f9d9 100%), var(--data-hero-image) !important;
    background-position: center, 68% center !important;
  }
  :global(html[data-user-theme="dark"] .portal-app .inner-page-hero.is-data-tool) {
    background-image: linear-gradient(90deg, #102238fa 0%, #102238eb 65%, #102a43d9 100%), var(--data-hero-image) !important;
  }
  .visual-schools, .visual-specials, .visual-popular-cities {
    background-image: linear-gradient(90deg, rgba(14, 40, 72, .97), rgba(19, 50, 85, .78)), var(--hero-image);
    background-position: center, 65% center;
  }
  .visual-popular-cities { padding-bottom: 46px; }
  .inner-page-hero {
    padding: 24px 0 30px;
  }
  .inner-hero-search {
    height: 48px;
    padding-left: 14px;
  }
  .inner-hero-search .submit-btn {
    height: 36px;
    padding: 0 16px;
  }
}
</style>
