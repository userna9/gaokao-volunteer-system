<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { BarChart, LineChart } from 'echarts/charts'
import { DataZoomComponent, GridComponent, LegendComponent, MarkLineComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([BarChart, LineChart, DataZoomComponent, GridComponent, LegendComponent, MarkLineComponent, TooltipComponent, CanvasRenderer])

interface Point {
  score: number | null
  seg: number | null
  cum: number | null
  highest_band_uncertain: boolean
}

const props = defineProps<{
  items: Point[]
  title: string
  duplicateScores: boolean
  selectedScore: number | null
  summaryOutsideChart?: boolean
}>()

const emit = defineEmits<{ select: [score: number] }>()
const element = ref<HTMLDivElement | null>(null)
const chartView = ref<'both' | 'segment' | 'cumulative'>('both')
let chart: echarts.ECharts | null = null
let observer: ResizeObserver | null = null
let themeObserver: MutationObserver | null = null

const points = computed(() =>
  props.items.filter((x): x is Point & { score: number } => Number.isInteger(x.score) && x.score !== null && x.score >= 0 && x.score <= 900)
)
const available = computed(() => points.value.length > 0 && !props.duplicateScores)
const selectedPoint = computed(() => points.value.find(row => row.score === props.selectedScore))

function draw() {
  if (!element.value || !available.value) return
  if (!chart) {
    chart = echarts.init(element.value)
    chart.on('click', params => {
      const score = Number(params.name)
      if (Number.isInteger(score) && points.value.some(x => x.score === score)) emit('select', score)
    })
    if (typeof ResizeObserver !== 'undefined') {
      observer = new ResizeObserver(() => chart?.resize())
      observer.observe(element.value)
    }
  }
  const byScore = new Map(points.value.map(row => [row.score, row]))
  const max = Math.max(...byScore.keys())
  const min = Math.min(...byScore.keys())
  const scores = Array.from({ length: max - min + 1 }, (_, i) => max - i)
  const selectedIndex = selectedPoint.value ? scores.indexOf(selectedPoint.value.score) : -1
  const zoom = selectedIndex >= 0 && scores.length > 80
    ? { startValue: scores[Math.max(0, selectedIndex - 40)]!.toString(), endValue: scores[Math.min(scores.length - 1, selectedIndex + 40)]!.toString() }
    : {}
  const marker = selectedIndex < 0 ? undefined : {
    silent: true,
    symbol: ['none', 'none'],
    lineStyle: { color: '#d97706', width: 2, type: 'dashed' },
    label: { show: true, formatter: `${props.selectedScore} 分`, position: 'insideEndTop', color: '#704a12', fontSize: 13, fontWeight: 700, backgroundColor: '#fff4d8', padding: [5, 8], borderRadius: 6 },
    data: [{ xAxis: String(props.selectedScore) }],
  }
  const valid = (value: number | null | undefined) => (typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : null)
  const dark = document.documentElement.dataset.userTheme === 'dark'
  const labelColor = dark ? '#b9cbe0' : '#64748B'
  const gridColor = dark ? '#344a61' : '#F1F5F9'
  const axisColor = dark ? '#536b87' : '#E2E8F0'

  chart.setOption(
    {
      color: ['#2563EB', '#0EA5E9'],
      legend: {
        top: 0,
        right: 0,
        selectedMode: false,
        selected: { '本档人数': chartView.value !== 'cumulative', '累计人数': chartView.value !== 'segment' },
        textStyle: { color: dark ? '#d7e5f5' : '#475569', fontSize: 12 },
        itemWidth: 12,
        itemHeight: 8,
      },
      grid: { left: 60, right: 68, top: 48, bottom: 72, containLabel: false },
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(15, 23, 42, 0.94)',
        borderColor: 'rgba(255, 255, 255, 0.12)',
        borderWidth: 1,
        padding: [10, 14],
        textStyle: { color: '#F8FAFC', fontSize: 12.5 },
        axisPointer: { type: 'cross', lineStyle: { color: '#94A3B8', type: 'dashed' } },
        formatter: (raw: unknown) => {
          const params = raw as Array<{ axisValue: string }>
          const score = Number(params[0]?.axisValue)
          const row = byScore.get(score)
          if (!row) return `<strong>${score} 分</strong><br/>该分数档暂无记录`
          const show = (value: number | null) => (valid(value) === null ? '未知' : Number(value).toLocaleString() + ' 人')
          return `<div style="font-variant-numeric:tabular-nums"><strong>${score} 分</strong>${row.highest_band_uncertain ? ' <span style="color:#FBBF24">（最高档可能合并）</span>' : ''}<br/>本档人数：<b>${show(row.seg)}</b><br/>累计人数：<b>${show(row.cum)}</b><br/><span style="color:#94A3B8;font-size:11px">点击定位下方明细行</span></div>`
        },
      },
      xAxis: {
        type: 'category',
        data: scores.map(String),
        boundaryGap: true,
        axisLabel: { color: labelColor, hideOverlap: true, fontSize: 11.5 },
        axisLine: { lineStyle: { color: axisColor } },
        axisTick: { show: false },
      },
      yAxis: [
        {
          type: 'value',
          name: '本档人数',
          nameTextStyle: { color: labelColor, fontSize: 11.5 },
          axisLabel: { color: labelColor, fontSize: 11.5 },
          splitLine: { lineStyle: { color: gridColor } },
        },
        {
          type: 'value',
          name: '累计人数',
          nameTextStyle: { color: labelColor, fontSize: 11.5 },
          axisLabel: {
            color: labelColor,
            fontSize: 11.5,
            formatter: (n: number) => (n >= 10000 ? (n / 10000).toFixed(n % 10000 === 0 ? 0 : 1) + '万' : String(n)),
          },
          splitLine: { show: false },
        },
      ],
      dataZoom: [
        { type: 'inside', xAxisIndex: 0, filterMode: 'none', ...zoom },
        {
          type: 'slider',
          xAxisIndex: 0,
          bottom: 8,
          height: 24,
          borderColor: axisColor,
          backgroundColor: dark ? '#1b3049' : '#F8FAFC',
          fillerColor: 'rgba(37, 99, 235, 0.12)',
          handleStyle: { color: '#2563EB', borderColor: '#2563EB' },
          textStyle: { color: labelColor },
          ...zoom,
        },
      ],
      series: [
        {
          name: '本档人数',
          type: 'bar',
          data: scores.map(x => x === props.selectedScore && selectedIndex >= 0
            ? { value: valid(byScore.get(x)?.seg), itemStyle: { color: '#f59e0b' } }
            : valid(byScore.get(x)?.seg)),
          barMaxWidth: 10,
          itemStyle: { color: '#2563EB', borderRadius: [3, 3, 0, 0] },
          markLine: chartView.value === 'cumulative' ? undefined : marker,
        },
        {
          name: '累计人数',
          type: 'line',
          yAxisIndex: 1,
          data: scores.map(x => valid(byScore.get(x)?.cum)),
          showSymbol: false,
          connectNulls: false,
          itemStyle: { color: '#0EA5E9' },
          lineStyle: { width: 2.2, color: '#0EA5E9' },
          markLine: chartView.value === 'cumulative' ? marker : undefined,
        },
      ],
    },
    { notMerge: true }
  )
}

watch(
  () => [props.items, props.duplicateScores, props.selectedScore],
  () => {
    if (!available.value) {
      chart?.dispose()
      chart = null
      observer?.disconnect()
      observer = null
    } else {
      draw()
    }
  },
  { flush: 'post' }
)
watch(chartView, draw)

onMounted(() => {
  draw()
  if (typeof MutationObserver !== 'undefined') {
    themeObserver = new MutationObserver(draw)
    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-user-theme'] })
  }
})
onBeforeUnmount(() => {
  observer?.disconnect()
  themeObserver?.disconnect()
  chart?.dispose()
  observer = null
  themeObserver = null
  chart = null
})
</script>

<template>
  <section class="rank-chart-card" aria-label="一分一段数据图表">
    <div class="rank-chart-header">
      <div>
        <h2>分数段分布与累计位次趋势</h2>
        <p>{{ title }} · 共 <span class="ds-tabular">{{ items.length.toLocaleString() }}</span> 个分数档</p>
      </div>
      <div class="chart-options" role="group" aria-label="图表视图">
        <button v-for="option in [
          { key: 'both', label: '综合' }, { key: 'segment', label: '本档人数' }, { key: 'cumulative', label: '累计人数' }
        ] as const" :key="option.key" type="button" :class="{ active: chartView === option.key }"
          :aria-pressed="chartView === option.key" @click="chartView = option.key">{{ option.label }}</button>
      </div>
    </div>

    <div v-if="duplicateScores" class="rank-chart-message" role="status">
      <strong>存在重复分数记录</strong>
      <p>当前范围原始数据含重复分数档，暂不渲染趋势图，请直接核对下方明细表。</p>
    </div>
    <div v-else-if="!available" class="rank-chart-message" role="status">
      <strong>暂无可绘制的分数记录</strong>
      <p>请尝试切换其他省份、年份或科类。</p>
    </div>
    <template v-else>
      <div v-if="selectedScore !== null && !summaryOutsideChart" class="selected-score-status" role="status">
        <template v-if="selectedPoint">
          <strong>已定位 {{ selectedScore }} 分</strong>
          <span>本档 {{ selectedPoint.seg != null ? selectedPoint.seg.toLocaleString() + ' 人' : '人数未知' }} · 累计 {{ selectedPoint.cum != null ? selectedPoint.cum.toLocaleString() + ' 人' : '人数未知' }}<template v-if="selectedPoint.highest_band_uncertain"> · 最高档可能合并，单分位次未知</template></span>
        </template>
        <template v-else>
          <strong>未找到 {{ selectedScore }} 分的独立记录</strong>
          <span>该分数可能不在已收录范围或属于合并分数档，请核对省考试院原表</span>
        </template>
      </div>
      <div
        ref="element"
        class="rank-chart-canvas"
        role="img"
        :aria-label="title + '的分数段人数与累计人数图，可使用下方明细表查看具体数字'"
      />
      <div class="rank-chart-footnotes">
        <span>柱状代表本分数档人数，折线代表累计人数；数据缺失处不连接折线。</span>
        <span>最高分档可能合并多个分数，具体口径以省考试院原表为准。</span>
      </div>
    </template>
  </section>
</template>

<style scoped>
.rank-chart-card {
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-sm);
  padding: 24px 26px;
}

.rank-chart-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}

.rank-chart-header h2 {
  margin: 0 0 5px;
  font-size: 17px;
  font-weight: 700;
  color: var(--ds-ink);
}

.rank-chart-header p {
  margin: 0;
  font-size: 13px;
  color: var(--ds-ink-3);
}
.chart-options { display:flex; flex-wrap:wrap; gap:4px; padding:4px; background:var(--ds-surface-muted); border-radius:12px; }
.chart-options button { border:0; border-radius:9px; padding:7px 12px; background:transparent; color:var(--ds-ink-3); cursor:pointer; font-size:12px; }
.chart-options button.active { background:var(--ds-surface); color:var(--ds-brand); box-shadow:var(--ds-shadow-xs); font-weight:700; }
.selected-score-status { display:flex; flex-wrap:wrap; align-items:center; gap:6px 14px; margin-top:18px; padding:10px 14px; border:1px solid #f4d48d; border-radius:12px; background:#fff8e8; color:#704a12; font-size:13px; }
.selected-score-status strong { color:#865000; font-weight:700; }

.rank-chart-canvas {
  width: 100%;
  height: 380px;
  margin-top: 18px;
}

.rank-chart-footnotes {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 6px 20px;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--ds-border-soft);
  font-size: 12px;
  color: var(--ds-ink-muted);
}

.rank-chart-message {
  padding: 48px 20px;
  text-align: center;
  color: var(--ds-ink-3);
}
.rank-chart-message strong {
  display: block;
  font-size: 15px;
  color: var(--ds-ink);
  margin-bottom: 6px;
}
.rank-chart-message p {
  margin: 0;
  font-size: 13px;
}

@media (max-width: 640px) {
  .rank-chart-card {
    padding: 18px 14px;
  }
  .rank-chart-canvas {
    height: 320px;
  }
}
</style>
