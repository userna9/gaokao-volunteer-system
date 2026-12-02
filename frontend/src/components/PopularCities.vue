<script setup lang="ts">
import { computed, ref } from 'vue'
import imageCredits from '../city-image-credits.json'
import { cities } from '../cities'

const credits = Object.fromEntries(Object.entries(imageCredits).map(([key, value]) => [key.toUpperCase(), value]))
const emit = defineEmits<{ schools: [province: string, city: string] }>()

function citySrcSet(file: string | undefined) {
  if (!file) return undefined
  const base = file.replace(/\.jpg$/, '')
  return base + '-480.webp 480w, ' + base + '-960.webp 960w'
}

const regions = ['全部', '华北', '华东', '华南', '华中', '西南', '西北'] as const
const region = ref<string>('全部')

const visible = computed(() => (region.value === '全部' ? cities : cities.filter(city => city.region === region.value)))
</script>

<template>
  <section class="cities-editorial" aria-label="热门求学城市导览">
    <!-- 顶部筛选栏 -->
    <div class="cities-toolbar">
      <div class="region-pills" role="group" aria-label="按区域筛选城市">
        <button
          v-for="item in regions"
          :key="item"
          type="button"
          class="region-pill"
          :class="{ active: region === item }"
          :aria-pressed="region === item"
          @click="region = item"
        >{{ item }}</button>
      </div>
      <span class="cities-caption">精选 {{ visible.length }} 座代表性高校集聚城市 · 顺序不代表排名</span>
    </div>

    <!-- 大幅城市摄影网格 -->
    <div class="cities-grid">
      <article
        v-for="(city, idx) in visible"
        :key="city.name"
        class="city-editorial-card"
        :class="{ 'is-featured': region === '全部' && idx < 2 }"
      >
        <div class="city-photo-stage" @click="emit('schools', city.province, city.name)">
          <img
            class="city-img"
            :src="credits[city.code]?.file"
            :srcset="citySrcSet(credits[city.code]?.file)"
            sizes="(max-width: 700px) 92vw, (max-width: 1600px) 46vw, 740px"
            :alt="city.name + '城市风光'"
            :loading="idx < 2 ? 'eager' : 'lazy'"
            decoding="async"
            width="960"
            height="540"
          />
          <div class="city-photo-scrim" aria-hidden="true"></div>
          <div class="city-photo-top">
            <span class="city-region-badge">{{ city.region }} · {{ city.province }}</span>
            <span class="city-en-code" aria-hidden="true">{{ city.code }}</span>
          </div>
          <div class="city-photo-bottom">
            <h2>{{ city.name }}</h2>
            <p>{{ city.theme }}</p>
          </div>
        </div>

        <div class="city-body">
          <div class="city-tag-row">
            <span v-for="tag in city.tags" :key="tag" class="ds-badge">{{ tag }}</span>
          </div>

          <dl class="city-meta-list">
            <div>
              <dt>代表高校</dt>
              <dd>{{ city.schools }}</dd>
            </div>
            <div>
              <dt>求学贴士</dt>
              <dd>{{ city.life }}</dd>
            </div>
          </dl>

          <div class="city-card-footer">
            <p class="photo-credit">
              摄影：<a :href="credits[city.code]?.source" target="_blank" rel="noopener noreferrer">{{ credits[city.code]?.author }}</a>
              · <a :href="credits[city.code]?.licenseUrl" target="_blank" rel="noopener noreferrer">{{ credits[city.code]?.license }}</a>
            </p>
            <button type="button" class="ds-btn ds-btn-primary ds-btn-sm button-arrow" @click="emit('schools', city.province, city.name)">
              检索{{ city.name }}高校 <span class="button-glyph" aria-hidden="true">↗</span>
            </button>
          </div>
        </div>
      </article>
    </div>

    <!-- 底部理性参考说明 -->
    <div class="ds-notice ds-notice-info">
      <div>
        <strong>城市选择提醒：</strong>城市产业方向不等同于具体院校的专业实力或毕业去向，且部分高校设有异地校区或新校区。请结合
        <a href="https://hudong.moe.gov.cn/jyb_xxgk/s5743/s5744/202506/t20250627_1195683.html" target="_blank" rel="noopener noreferrer">教育部全国高等学校名单</a>、当年各省正式招生计划、校区实际地理位置与家庭预算综合判断。
      </div>
    </div>
  </section>
</template>

<style scoped>
.cities-editorial {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.cities-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px;
}

.region-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.region-pill {
  height: 38px;
  padding: 0 18px;
  border-radius: 999px;
  border: 1px solid var(--ds-border);
  background: var(--ds-surface);
  color: var(--ds-ink-2);
  font-size: 13.5px;
  font-weight: 600;
  transition: all 160ms var(--ds-ease);
}
.region-pill:hover {
  border-color: var(--ds-brand-border);
  color: var(--ds-brand);
}
.region-pill.active {
  background: var(--ds-navy);
  border-color: var(--ds-navy);
  color: #FFFFFF;
}

.cities-caption {
  font-size: 12.5px;
  color: var(--ds-ink-3);
}

.cities-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 20px;
}

.city-editorial-card {
  grid-column: span 2;
  display: flex;
  flex-direction: column;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-sm);
  overflow: hidden;
  transition: transform 240ms var(--ds-ease), box-shadow 240ms var(--ds-ease), border-color 240ms var(--ds-ease);
}

.city-editorial-card.is-featured {
  grid-column: span 3;
}

.city-editorial-card:hover {
  transform: translateY(-3px);
  border-color: var(--ds-brand-border);
  box-shadow: var(--ds-shadow-md);
}

.city-photo-stage {
  position: relative;
  height: 210px;
  overflow: hidden;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 18px 22px;
  background: #0F172A;
}

.city-editorial-card.is-featured .city-photo-stage {
  height: 256px;
}

.city-img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 600ms var(--ds-ease);
}
.city-editorial-card:hover .city-img {
  transform: scale(1.05);
}

.city-photo-scrim {
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, rgba(6, 10, 20, 0.35) 0%, rgba(6, 10, 20, 0.16) 40%, rgba(6, 10, 20, 0.88) 100%);
}

.city-photo-top,
.city-photo-bottom {
  position: relative;
  z-index: 1;
}

.city-photo-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.city-region-badge {
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  color: #FFFFFF;
  background: rgba(15, 23, 42, 0.55);
  border: 1px solid rgba(255, 255, 255, 0.22);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
}

.city-en-code {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.16em;
  color: rgba(255, 255, 255, 0.52);
}

.city-photo-bottom h2 {
  margin: 0 0 4px;
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: #FFFFFF;
  text-shadow: 0 2px 14px rgba(0, 0, 0, 0.45);
}

.city-photo-bottom p {
  margin: 0;
  font-size: 13.5px;
  color: rgba(241, 245, 249, 0.86);
}

.city-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 20px 22px;
}

.city-tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.city-meta-list {
  margin: 0;
  display: grid;
  gap: 10px;
}
.city-meta-list > div {
  display: grid;
  grid-template-columns: 64px 1fr;
  gap: 10px;
  font-size: 13px;
  line-height: 1.65;
}
.city-meta-list dt {
  font-weight: 600;
  color: var(--ds-ink);
}
.city-meta-list dd {
  margin: 0;
  color: var(--ds-ink-2);
}

.city-card-footer {
  margin-top: auto;
  padding-top: 14px;
  border-top: 1px solid var(--ds-border-soft);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.photo-credit {
  margin: 0;
  font-size: 11px;
  color: var(--ds-ink-muted);
}
.photo-credit a {
  color: var(--ds-ink-3);
  text-decoration: none;
}
.photo-credit a:hover {
  color: var(--ds-brand);
  text-decoration: underline;
}

.ds-notice a {
  color: var(--ds-brand);
  font-weight: 600;
}

@media (max-width: 1080px) {
  .cities-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .city-editorial-card,
  .city-editorial-card.is-featured {
    grid-column: span 1;
  }
}

@media (max-width: 680px) {
  .cities-grid {
    grid-template-columns: 1fr;
  }
}
</style>
