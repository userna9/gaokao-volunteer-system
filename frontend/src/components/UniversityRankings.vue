<script setup lang="ts">
import ResearchAction from './ui/ResearchAction.vue'
import { ref, computed, nextTick } from 'vue'

const rankings = [
  {
    id: 'bcur',
    short: 'BCUR',
    badge: '软科中国',
    name: '软科中国大学排名',
    year: '2026',
    scope: '中国内地普通本科高校',
    description: '面向中国高校的分类评价体系，设有主榜（综合性大学）以及医药、财经、语言、政法、民族、体育及非公办等单科分类榜单。',
    dimensions: ['办学层次', '学科水平', '办学资源', '师资规模与结构', '人才培养', '科学研究'],
    url: 'https://www.shanghairanking.cn/rankings/bcur/2026',
    method: 'https://www.shanghairanking.cn/methodology/bcur/2026',
    note: '综合榜与单科类榜单分开计分与排位，阅读时不宜直接跨类别混同比较。',
  },
  {
    id: 'qs',
    short: 'QS',
    badge: '全球声誉',
    name: 'QS 世界大学排名',
    year: '2027',
    scope: '参评中国内地高校世界名次',
    description: '综合学术同行评议、全球雇主声誉、师生比、篇均论文引用、国际教师与国际学生比例以及就业结果等指标评估全球大学。',
    dimensions: ['学术声誉', '雇主声誉', '篇均引用', '师生比例', '国际研究网络', '就业表现'],
    url: 'https://www.topuniversities.com/qs-top-uni-wur',
    method: 'https://www.topuniversities.com/qs-world-university-rankings/methodology',
    note: '侧重国际化程度与雇主口碑，对规模精简或行业特色鲜明的本土院校覆盖有限。',
  },
  {
    id: 'the',
    short: 'THE',
    badge: '教学科研',
    name: '泰晤士高等教育世界大学排名',
    year: '2027',
    scope: '研究型大学全球表现',
    description: '围绕教学环境、研究环境、研究质量、国际展望与产业收入五大支柱衡量研究密集型大学的综合实力。',
    dimensions: ['教学环境', '研究环境', '研究质量', '产业转化', '国际展望'],
    url: 'https://www.timeshighereducation.com/student/best-universities/best-universities-china',
    method: 'https://www.timeshighereducation.com/world-university-rankings/methodology',
    note: '仅覆盖达到一定论文发表门槛并提交数据的研究型大学，未上榜不代表学校办学水平低。',
  },
  {
    id: 'arwu',
    short: 'ARWU',
    badge: '学术科研',
    name: '软科世界大学学术排名',
    year: '2026',
    scope: '全球学术与基础研究指标',
    description: '全部采用国际可比的客观学术指标与第三方数据（获诺贝尔奖/菲尔兹奖校友与教师、高被引学者、Nature/Science 论文等）。',
    dimensions: ['教育质量', '教师质量', '科研成果', '师均学术表现'],
    url: 'https://www.shanghairanking.cn/rankings/arwu/2026',
    method: 'https://www.shanghairanking.cn/methodology/arwu/2026',
    note: '聚焦自然科学与基础研究产出，适合评估科研平台实力，人文社科特色院校不宜单凭此榜衡量。',
  },
] as const

const selected = ref<(typeof rankings)[number]['id']>('bcur')
const active = computed(() => rankings.find(item => item.id === selected.value)!)
async function moveRanking(direction: number) {
  const index = rankings.findIndex(item => item.id === selected.value)
  selected.value = rankings[(index + direction + rankings.length) % rankings.length]!.id
  await nextTick()
  document.getElementById('ranking-tab-' + selected.value)?.focus()
}
</script>

<template>
  <section class="rankings-workspace" aria-label="院校排名参考">
    <div class="rankings-grid">
      <!-- 左侧编辑式榜单切换栏 -->
      <aside class="ranking-selector" aria-label="选择排行榜体系">
        <div class="selector-head">
          <h2>四大评价体系</h2>
          <p>不同榜单权重差异显著，建议交叉对照</p>
        </div>

        <div class="selector-list" role="tablist" aria-label="评价体系" @keydown.right.prevent="moveRanking(1)" @keydown.left.prevent="moveRanking(-1)">
          <button
            v-for="item in rankings"
            :key="item.id"
            type="button"
            class="selector-item"
            :class="{ active: selected === item.id }"
            role="tab"
            :id="'ranking-tab-' + item.id"
            :aria-selected="selected === item.id"
            :aria-controls="'ranking-panel-' + item.id"
            :tabindex="selected === item.id ? 0 : -1"
            @click="selected = item.id"
          >
            <span class="ranking-tab-code ds-tabular">{{ item.short }}</span>
            <span class="ranking-tab-year">{{ item.year }}</span>
            <span class="ranking-tab-name">{{ item.name }}</span>
          </button>
        </div>
      </aside>

      <!-- 右侧榜单解析与状态面板 -->
      <article :key="active.id" class="ranking-detail-card" role="tabpanel" :id="'ranking-panel-' + active.id" :aria-labelledby="'ranking-tab-' + active.id">
        <header class="detail-header">
          <div>
            <span class="detail-kicker">{{ active.short }} · {{ active.year }} EDITION</span>
            <h2>{{ active.name }}</h2>
            <p class="detail-scope">覆盖范围：{{ active.scope }}</p>
          </div>
          <div class="detail-links">
            <ResearchAction variant="external" :href="active.url" target="_blank" rel="noopener noreferrer" small>访问官方榜单</ResearchAction>
            <ResearchAction variant="external" :href="active.method" target="_blank" rel="noopener noreferrer" small>方法论说明</ResearchAction>
          </div>
        </header>

        <p class="detail-lead">{{ active.description }}</p>

        <div class="dimension-block">
          <span>核心考察维度</span>
          <div class="dimension-pills">
            <span v-for="dim in active.dimensions" :key="dim" class="ds-badge ds-badge-brand">{{ dim }}</span>
          </div>
        </div>

        <section class="ranking-board" aria-label="站内排名数据状态">
          <span class="ranking-status-mark" aria-hidden="true">↗</span>
          <div><strong>站内名次待核验</strong><p>请通过官方榜单查阅完整名次、并列情况与分类范围。</p></div>
        </section>

        <div class="method-note">
          <strong>阅读提示</strong>
          <p>{{ active.note }}</p>
        </div>
      </article>
    </div>

    <p class="ds-notice ds-notice-info">
      选校建议：大学综合排名仅是认识学校的维度之一，不能直接反映具体专业在目标省份的录取分数线、学科实力、保研比例或就业质量。建议搭配「专业库」与「历年录取」综合分析。
    </p>
  </section>
</template>

<style scoped>
.ranking-board {
  display:flex;
  align-items:center;
  gap:14px;
  align-self:start;
  padding:16px;
  border:1px solid var(--rw-border);
  border-radius:14px;
  background:var(--rw-wash);
  color:var(--rw-ink);
}
.ranking-status-mark { flex:none; display:grid; place-items:center; width:34px; height:34px; border-radius:9px; color:var(--rw-accent); background:var(--rw-surface); }
.ranking-board strong { font-size:14px; }
.ranking-board p { margin:4px 0 0; font-size:12px; line-height:1.6; color:var(--rw-muted); }

.rankings-workspace {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.rankings-grid {
  display: grid;
  grid-template-columns: 360px minmax(0, 1fr);
  gap: 24px;
  align-items: start;
}

.ranking-selector {
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-sm);
  padding: 22px;
}

.selector-head {
  padding-bottom: 16px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--ds-border-soft);
}
.selector-head h2 {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
  color: var(--ds-ink);
}
.selector-head p {
  margin: 4px 0 0;
  font-size: 12.5px;
  color: var(--ds-ink-3);
}

.ranking-selector .selector-list {
  display:grid;
  grid-template-columns:repeat(4,minmax(0,1fr));
  gap:4px;
  padding:4px;
  border:1px solid var(--rw-border);
  border-radius:14px;
  background:var(--rw-wash);
}
.ranking-selector .selector-item {
  display:flex;
  align-items:center;
  justify-content:center;
  flex-wrap:wrap;
  gap:4px 7px;
  min-height:45px;
  min-width:0;
  width:100%;
  padding:8px 6px;
  color:var(--rw-muted);
  font:inherit;
  border:1px solid transparent;
  background:transparent;
  border-radius:10px;
  cursor:pointer;
}
.ranking-selector .selector-item::after { content:none; }
.ranking-selector .selector-item:hover { color:var(--rw-ink); }
.ranking-selector .selector-item.active { color:var(--rw-accent); border-color:var(--rw-border); background:var(--rw-surface); box-shadow:0 2px 6px #19334612; }
.ranking-tab-code { font-size:14px; font-weight:750; }
.ranking-tab-year { font-size:11px; }
.ranking-tab-name { position:absolute; width:1px; height:1px; padding:0; margin:-1px; overflow:hidden; clip-path:inset(50%); white-space:nowrap; }
@media (max-width:480px) {
  .ranking-selector .selector-item { flex-direction:column; gap:2px; }
}
.ranking-detail-card {
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-sm);
  padding: 32px 34px;
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.detail-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 16px;
  padding-bottom: 22px;
  border-bottom: 1px solid var(--ds-border-soft);
}

.detail-kicker {
  display: block;
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.14em;
  color: var(--ds-brand);
  margin-bottom: 8px;
}

.detail-header h2 {
  margin: 0;
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.025em;
  color: var(--ds-ink);
}

.detail-scope {
  margin: 6px 0 0;
  font-size: 13px;
  color: var(--ds-ink-3);
}

.detail-links {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.detail-lead {
  margin: 0;
  font-size: 15px;
  line-height: 1.85;
  color: var(--ds-ink-2);
}

.dimension-block {
  display: grid;
  gap: 10px;
}
.dimension-block > span {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ds-ink-3);
}
.dimension-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.status-panel {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  padding: 20px 22px;
  border-radius: var(--ds-r-sm);
  background: var(--ds-surface-subtle);
  border: 1px solid var(--ds-border);
}
.status-copy-col strong {
  display: block;
  font-size: 14.5px;
  color: var(--ds-ink);
  margin-bottom: 6px;
}
.status-copy-col p {
  margin: 0;
  font-size: 13px;
  line-height: 1.75;
  color: var(--ds-ink-3);
}

.method-note {
  padding-left: 16px;
  border-left: 3px solid var(--ds-brand);
}
.method-note strong {
  display: block;
  font-size: 13.5px;
  color: var(--ds-ink);
  margin-bottom: 4px;
}
.method-note p {
  margin: 0;
  font-size: 13px;
  line-height: 1.75;
  color: var(--ds-ink-2);
}

@media (max-width: 920px) {
  .rankings-grid {
    grid-template-columns: 1fr;
  }
  .ranking-detail-card {
    padding: 24px 20px;
  }
}
</style>
