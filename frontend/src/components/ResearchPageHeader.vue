<script setup lang="ts">
import { computed } from 'vue'
import ResearchAction from './ui/ResearchAction.vue'

const props = defineProps<{ view: string }>()
const emit = defineEmits<{ navigate: [view: string] }>()
const pages: Record<string, { category: string; title: string; description: string; image: string; caption: string; action: string; tags: string[] }> = {
  library: { category: '高考资料库', title: '让每一份资料，都有迹可循', description: '把原始文件、历年投档与批次线收进同一个资料夹，查阅时多一份依据', image: 'library', caption: '从一份原始资料开始', action: '浏览资料', tags: ['原文件预览', '按省份检索', '来源核验'] },
  admissions: { category: '历年录取', title: '看清往年的录取坐标', description: '从省份、院校和专业出发，对照分数与位次，读懂每一条历史记录', image: 'admissions', caption: '把不同年份放在一起看', action: '查询录取记录', tags: ['历年分数', '最低位次', '选科原文'] },
  'score-rank': { category: '一分一段', title: '给你的分数，一个清晰的位置', description: '沿着分数分布找到自己，用本档人数和累计位次理解成绩', image: 'score-rank', caption: '从分数走向位次', action: '定位我的分数', tags: ['分布图表', '分数定位', '同分位次'] },
  groups: { category: '专业组与选科', title: '找到与你的选科相合的方向', description: '把专业组、首选与再选要求并排查看，先看清条件，再认真选择', image: 'groups', caption: '每一个方向，都从了解开始', action: '进入专业组查询', tags: ['专业组目录', '选科要求', '批次对照'] },
  plan: { category: '冲稳保推荐', title: '为每一种可能，留好梯度', description: '湖南、广东、江苏普通本科试点。结合选科与位次，对照历史投档区间', image: 'plan', caption: '向理想迈进，也为选择留出余地', action: '开始填写', tags: ['分步填写', '历史位次', '梯度参考'] },
  dictionary: { category: '数据字典', title: '读懂数据里的每一个编码', description: '省份、科类与批次的名称对照，让原始记录更容易理解', image: 'library', caption: '查一个编码，读懂一份记录', action: '检索编码', tags: ['省份编码', '科类编码', '批次编码'] },
  'university-rankings': { category: '院校排名', title: '从不同的尺度，认识大学', description: '了解主流榜单的评价维度与统计口径，为选择建立更完整的视角', image: 'rankings', caption: '排名之外，还有更多值得了解', action: '比较评价体系', tags: ['软科', 'QS', 'THE', 'ARWU'] },
  'popular-majors': { category: '热门专业', title: '看见热度，也看见自己的兴趣', description: '沿着专业关注榜发现方向，再把课程、院校和发展路径放在一起考虑', image: 'groups', caption: '从好奇，走向更深入的了解', action: '探索关注榜', tags: ['周期切换', '本科专业', '开设院校'] },
}
const page = computed(() => pages[props.view]!)
const coverAction = computed(() => ({
  library: { variant: 'browse' as const, icon: 'folder' },
  admissions: { variant: 'query' as const, icon: 'search' },
  'score-rank': { variant: 'locate' as const, icon: 'target' },
  groups: { variant: 'query' as const, icon: 'filter' },
  plan: { variant: 'next' as const, icon: 'next' },
  dictionary: { variant: 'quiet' as const, icon: 'search' },
  'university-rankings': { variant: 'outline' as const, icon: 'layers' },
  'popular-majors': { variant: 'browse' as const, icon: 'next' },
}[props.view]!))
const tools = [ ['admissions','历年录取'], ['score-rank','一分一段'], ['groups','专业组与选科'], ['plan','冲稳保推荐'], ['dictionary','数据字典'] ]
const explore = [['university-rankings','院校排名'],['popular-majors','热门专业'],['schools','院校库'],['specials','专业库']]
const links = computed(() => ['university-rankings','popular-majors'].includes(props.view) ? explore : props.view === 'library' ? [['library','高考资料库'],['admissions','历年录取'],['dictionary','数据字典']] : tools)
function openWorkspace() {
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  document.getElementById('research-results')?.scrollIntoView({behavior: reduced ? 'auto' : 'smooth', block: 'start'})
}
</script>

<template>
  <header class="research-header">
    <div class="research-header-inner">
      <nav class="research-crumb" aria-label="面包屑导航"><a href="/" @click.prevent="emit('navigate','home')">首页</a><span aria-hidden="true">/</span><span>{{ page.category }}</span></nav>
      <div class="research-cover">
        <div class="research-cover-copy">
          <span class="research-section-label">{{ page.category }}</span>
          <h1 v-if="view === 'popular-majors'">看见热度<br />也看见自己的兴趣</h1>
          <h1 v-else>{{ page.title }}</h1>
          <p>{{ page.description }}</p>
          <ResearchAction :variant="coverAction.variant" :icon="coverAction.icon" aria-controls="research-results" @click="openWorkspace">{{ page.action }}</ResearchAction>
          <ul class="research-topics" aria-label="页面内容"><li v-for="tag in page.tags" :key="tag">{{ tag }}</li></ul>
        </div>
        <div class="research-cover-image">
          <img :src="`/images/research/${page.image}.webp`" alt="校园学习空间氛围图" fetchpriority="high" />
          <div class="research-photo-caption"><span>海峡志愿</span><strong>{{ page.caption }}</strong></div>
        </div>
      </div>
      <nav class="research-related" aria-label="相关功能">
        <span>{{ ['university-rankings','popular-majors'].includes(view) ? '继续探索' : view === 'library' ? '查阅与核对' : '数据工具' }}</span>
        <div><a v-for="[key, label] in links" :key="key" :href="`#${key}`" :aria-current="key === view ? 'page' : undefined" @click.prevent="emit('navigate',key)">{{ label }}</a></div>
      </nav>
    </div>
  </header>
</template>

<style scoped>
.research-header { padding:22px 0 0; }
.research-header-inner { width:min(1320px,calc(100% - 64px)); margin:auto; }
.research-crumb { display:flex; gap:12px; font-size:12px; color:var(--rw-muted); margin-bottom:24px; }
.research-crumb a { color:inherit; text-decoration:none; }.research-crumb span:last-child { color:var(--rw-ink); }
.research-cover { display:grid; grid-template-columns:1.1fr 1fr; align-items:center; gap:clamp(28px,5vw,76px); padding:0 0 32px; }
.research-section-label { display:block; color:var(--rw-accent); font-size:13px; font-weight:650; margin-bottom:18px; }
.research-cover h1 { color:var(--rw-ink); font-size:clamp(29px,3.2vw,46px); line-height:1.3; font-weight:650; letter-spacing:-.035em; max-width:12em; margin:0; text-wrap:balance; }
.research-cover p { color:var(--rw-muted); font-size:14px; line-height:1.9; max-width:34em; margin:18px 0 23px; }
.research-topics { list-style:none; display:flex; gap:9px 17px; flex-wrap:wrap; padding:0; margin:26px 0 0; color:var(--rw-muted); font-size:11px; }.research-topics li+li { border-left:1px solid var(--rw-border); padding-left:17px; }
.research-cover-image { position:relative; overflow:hidden; border-radius:24px 24px 66px 24px; height:300px; isolation:isolate; background:var(--rw-wash); }
.research-cover-image::after { content:''; position:absolute; inset:30% 0 0; background:linear-gradient(transparent,rgba(8,27,39,.65)); z-index:0; }
.research-cover-image img { display:block; width:100%; height:100%; object-fit:cover; transition:transform 1s cubic-bezier(.22,1,.36,1); }.research-cover-image:hover img { transform:scale(1.035); }
.research-photo-caption { position:absolute; bottom:25px; left:28px; right:22px; z-index:1; display:grid; gap:8px; color:white; }.research-photo-caption span { font-size:10px; letter-spacing:.12em; opacity:.75; }.research-photo-caption strong { font-size:17px; font-weight:500; }
.research-related { display:flex; align-items:center; gap:35px; border-top:1px solid var(--rw-border); border-bottom:1px solid var(--rw-border); min-height:61px; }.research-related>span { flex:none; font-size:11px; color:var(--rw-muted); }.research-related>div { display:flex; gap:28px; overflow-x:auto; scrollbar-width:thin; }.research-related a { position:relative; flex:none; padding:21px 0 18px; border-bottom:2px solid transparent; color:var(--rw-muted); font-size:13px; text-decoration:none; transition:color .2s,border-color .2s; }.research-related a:hover,.research-related a[aria-current] { color:var(--rw-accent); }.research-related a[aria-current] { border-color:var(--rw-accent); font-weight:650; }
.research-header :is(a,button):focus-visible { outline:2px solid var(--rw-accent); outline-offset:4px; }
@media(max-width:800px) { .research-header-inner { width:calc(100% - 40px); }.research-cover { gap:24px; grid-template-columns:1fr 0.85fr; }.research-cover-image { height:290px; }.research-topics { margin-top:20px; }.research-related { gap:20px; }.research-related>div { gap:20px; } }
@media(max-width:600px) { .research-header { padding-top:16px; }.research-cover { grid-template-columns:1fr; gap:24px; padding-bottom:24px; }.research-cover h1 { font-size:31px; }.research-cover-image { height:180px; border-radius:18px 18px 42px 18px; }.research-photo-caption { bottom:18px; left:20px; }.research-photo-caption strong { font-size:15px; }.research-crumb { margin-bottom:22px; }.research-related>span { display:none; }.research-related { min-height:54px; }.research-related a { padding-block:17px 15px; }.research-cover p { margin-top:13px; }.research-topics { margin-top:21px; } }
@media(prefers-reduced-motion:reduce) { .research-cover-image img { transition:none; }.research-cover-image:hover img { transform:none; } }
</style>
