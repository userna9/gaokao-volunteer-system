<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { prepareIntro } from '../schoolIntro'
const props = defineProps<{ source: string | null | undefined }>()
const intro = computed(() => prepareIntro(props.source))
const expanded = ref(false), highlighted = ref(-1), root = ref<HTMLElement | null>(null)
const long = computed(() => intro.value.text.length > 360)
const visible = computed(() => expanded.value || !long.value ? intro.value.paragraphs : intro.value.paragraphs.slice(0, 1))
function excerpt(value: string) { const text = value.trim(); return text.length > 112 ? text.slice(0, 112) + '…' : text }
async function locate(quote: string) {
  const start = intro.value.text.indexOf(quote)
  let offset = 0
  const index = intro.value.paragraphs.findIndex(paragraph => { const end = offset + paragraph.length; const found = start >= offset && start < end; offset = end; return found })
  expanded.value = true; highlighted.value = index
  await nextTick()
  const paragraph = root.value?.querySelector<HTMLElement>(`[data-intro-paragraph="${index}"]`)
  paragraph?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth', block: 'center' })
  paragraph?.focus({ preventScroll: true })
}
function toggle() { expanded.value = !expanded.value; highlighted.value = -1 }
</script>
<template>
  <div class="school-intro" ref="root">
    <section v-if="intro.facts.length" class="intro-scale" aria-label="简介中的规模数据">
      <div class="intro-section-title"><h3>一眼了解学校规模</h3><p>摘自简介原文，统计时间以原文为准，非当年招生计划。</p></div>
      <div class="intro-facts"><button v-for="fact in intro.facts" :key="fact.label" class="intro-fact" type="button" :aria-label="fact.label + ' ' + fact.value + fact.unit + '，查看原文出处'" @click="locate(fact.quote)"><span class="fact-label">{{ fact.label }}</span><strong>{{ fact.value }}<small>{{ fact.unit }}</small></strong><span class="fact-quote">{{ fact.quote }}</span><span class="fact-source">查看出处 <span aria-hidden="true">↗</span></span></button></div>
    </section>

    <section v-if="intro.topics.length" class="intro-topics" aria-labelledby="intro-topics-heading">
      <div class="intro-section-title"><h3 id="intro-topics-heading">院校简介 · 要点速览</h3><p>按主题摘录原文，可点击定位完整段落。</p></div>
      <div class="intro-topic-grid"><button v-for="topic in intro.topics" :key="topic.title" class="intro-topic" type="button" @click="locate(topic.quote)"><span class="topic-heading"><strong>{{ topic.title }}</strong><span aria-hidden="true">↗</span></span><span class="topic-quote">{{ excerpt(topic.quote) }}</span><span class="topic-source">查看原文</span></button></div>
    </section>

    <section class="intro-reader" aria-labelledby="intro-reader-heading">
      <div class="intro-reader-head"><div><h3 id="intro-reader-heading">院校简介全文</h3><p v-if="intro.text">约 {{ intro.text.length.toLocaleString('zh-CN') }} 字<span v-if="long"> · {{ expanded ? '已展开' : '已折叠' }}</span></p></div><button v-if="long" class="intro-toggle" :aria-expanded="expanded" aria-controls="intro-fulltext" @click="toggle">{{ expanded ? '收起全文' : '展开全文' }} <span aria-hidden="true">{{ expanded ? '−' : '+' }}</span></button></div>
      <div id="intro-fulltext" class="intro-reading-column">
        <p v-if="!intro.text" class="intro-empty">该院校暂未提供简介。</p>
        <p v-for="(paragraph,index) in visible" :key="index" :data-intro-paragraph="index" tabindex="-1" :class="{ 'intro-highlight': highlighted === index }">{{ paragraph.trim() }}</p>
      </div>
      <div v-if="long && !expanded" class="intro-read-more"><span>更多办学历史、学科与校园信息</span><button class="intro-toggle" :aria-expanded="expanded" aria-controls="intro-fulltext" @click="toggle">展开阅读完整简介 <span aria-hidden="true">⌄</span></button></div>
      <div v-else-if="long" class="intro-read-more"><button class="intro-toggle" aria-expanded="true" aria-controls="intro-fulltext" @click="toggle(); root?.querySelector('.intro-reader')?.scrollIntoView({ block: 'start' })">收起全文 <span aria-hidden="true">⌃</span></button></div>
      <p class="intro-source-note">来源：导入的院校简介。要点为原文摘录，未改写原文内容。</p>
    </section>
  </div>
</template>
<style scoped>
.school-intro { display: grid; gap: 24px; margin-top: 24px; }
.intro-section-title { display: flex; align-items: baseline; justify-content: space-between; flex-wrap: wrap; gap: 6px 20px; margin-bottom: 15px; }
.intro-section-title h3, .intro-reader h3 { margin: 0; font-size: 19px; font-weight: 650; color: #27374d; }
.intro-section-title p { margin: 0; color: #617087; font-size: 11px; line-height: 1.8; }
.intro-facts { display: grid; grid-template-columns: repeat(auto-fit,minmax(210px,1fr)); gap: 1px; background: #e0e6ef; border: 1px solid #e0e6ef; border-radius: 8px; overflow: hidden; }
.intro-fact { min-width: 0; padding: 22px 24px 18px; border: 0; text-align: left; display: flex; flex-direction: column; align-items: flex-start; background: #fff; }
.intro-fact:hover { background: #f8fbff; }
.intro-fact:only-child { grid-column: 1 / -1; }
.fact-label { font-size: 13px; color: #52647c; }
.intro-fact strong { margin: 8px 0 10px; color: #2464dc; font-size: 32px; line-height: 1.3; font-weight: 650; font-variant-numeric: tabular-nums; }
.intro-fact small { font-size: 13px; margin-left: 5px; font-weight: 400; }
.fact-quote { font-size: 11px; color: #617087; line-height: 1.7; overflow-wrap: anywhere; }
.fact-source { display: flex; gap: 8px; margin-top: auto; padding-top: 13px; color: #2464dc; font-size: 11px; }
.intro-topic-grid { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 14px; }
.intro-topic { min-width: 0; display: flex; flex-direction: column; align-items: stretch; background: #fff; border: 1px solid #e0e6ef; border-radius: 7px; padding: 20px 23px; text-align: left; }
.intro-topic:hover { border-color: #91b4f0; background: #fbfcff; }
.topic-heading { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; color: #2464dc; }
.topic-heading strong { font-size: 15px; font-weight: 600; }
.topic-heading > span { color: #8ea3c2; font-size: 17px; }
.topic-quote { font-size: 13px; line-height: 1.9; color: #52647c; }
.topic-source { color: #2464dc; font-size: 11px; padding-top: 14px; margin-top: auto; }
.intro-reader { background: #fff; border: 1px solid #e0e6ef; border-radius: 8px; padding: 25px 30px 20px; scroll-margin-top: 24px; }
.intro-reader-head { display: flex; align-items: center; justify-content: space-between; gap: 15px; padding-bottom: 19px; margin-bottom: 22px; border-bottom: 1px solid #edf0f5; }
.intro-reader-head p { margin: 5px 0 0; color: #617087; font-size: 11px; }
.intro-toggle { display: inline-flex; align-items: center; gap: 13px; padding: 8px 12px; background: #f1f6ff; color: #2464dc; border: 1px solid #dce8fc; border-radius: 4px; font-size: 12px; white-space: nowrap; }
.intro-toggle:hover { background: #e4edff; }
.intro-reading-column { max-width: 48em; margin: 0 auto; }
.intro-reading-column p { margin: 0 0 20px; color: #34445d; font-size: 15px; line-height: 2; overflow-wrap: anywhere; scroll-margin-block: 40px; }
.intro-reading-column p:last-child { margin-bottom: 0; }
.intro-reading-column p.intro-highlight { background: #edf4ff; box-shadow: -12px 0 0 #edf4ff, 12px 0 0 #edf4ff; outline: 2px solid #acc7f5; outline-offset: 7px; }
.intro-empty { color: #617087; padding-block: 12px; }
.intro-read-more { display: flex; justify-content: center; align-items: center; flex-wrap: wrap; gap: 13px; border-top: 1px dashed #e0e6ef; padding: 20px 0 0; margin-top: 24px; }
.intro-read-more > span { color: #617087; font-size: 12px; }
.intro-source-note { color: #8490a1; font-size: 10px; line-height: 1.8; margin: 22px 0 0; text-align: center; }
@media(max-width:850px) { .intro-facts { grid-template-columns: repeat(2,minmax(0,1fr)); } }
@media(max-width:560px) {
  .school-intro { gap: 22px; margin-top: 20px; }
  .intro-section-title h3, .intro-reader h3 { font-size: 17px; }
  .intro-fact { padding: 17px 15px; }
  .intro-fact strong { font-size: 26px; }
  .intro-topic-grid { grid-template-columns: minmax(0,1fr); gap: 10px; }
  .intro-topic { padding: 17px; }
  .intro-reader { padding: 20px 18px; }
  .intro-reading-column p { font-size: 14px; }
  .intro-reader-head { gap: 10px; }
  .intro-toggle { font-size: 11px; padding: 8px; gap: 7px; }
}
</style>
