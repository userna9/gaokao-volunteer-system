<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import type { Prob } from '../api'
import { tierTheme } from '../tierTheme'

const props = defineProps<{ data: Prob | null; tier?: string }>()
const el = ref<HTMLDivElement>()
let chart: echarts.ECharts | null = null
let observer: ResizeObserver | null = null

function render() {
  if (!el.value) return
  if (!chart) chart = echarts.init(el.value)
  const d = props.data
  if (!d || !d.points.length) {
    chart.clear()
    return
  }
  const axis = d.metric === 'score' ? '总分' : '位次'
  const accent = tierTheme.find(t => t.key === props.tier)?.color || '#1d4ed8'
  chart.setOption(
    {
      animation: !window.matchMedia('(prefers-reduced-motion: reduce)').matches,
      textStyle: {
        fontFamily: '"Source Han Sans SC","Microsoft YaHei UI","Microsoft YaHei",sans-serif'
      },
      tooltip: {
        trigger: 'axis',
        formatter: (p: any) => {
          const v = p[0].value
          return `${axis} ${v[0]}<br/>录取概率 ${(v[1] * 100).toFixed(1)}%`
        }
      },
      grid: { left: 48, right: 18, top: 18, bottom: 34 },
      xAxis: {
        type: 'value',
        name: axis,
        nameLocation: 'middle',
        nameGap: 25,
        nameTextStyle: { fontSize: 11, color: '#617087' },
        axisLabel: { color: '#617087', fontSize: 11 },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        min: 0,
        max: 1,
        axisLabel: {
          formatter: (v: number) => `${Math.round(v * 100)}%`,
          color: '#617087',
          fontSize: 11
        },
        splitLine: { lineStyle: { color: '#e0e6ef' } }
      },
      series: [
        {
          type: 'line',
          data: d.points,
          showSymbol: false,
          smooth: false,
          lineStyle: { color: accent, width: 2 },
          areaStyle: { color: accent, opacity: .06 },
          markPoint: d.mark
            ? {
                symbol: 'pin',
                symbolSize: 42,
                itemStyle: { color: accent },
                label: { formatter: '当前', fontSize: 10, color: '#ffffff' },
                data: [{ coord: d.mark }]
              }
            : undefined
        }
      ]
    },
    true
  )
}

function resize() {
  chart?.resize()
}

onMounted(() => {
  chart = echarts.init(el.value!)
  render()
  observer = new ResizeObserver(resize)
  observer.observe(el.value!)
  window.addEventListener('resize', resize)
})
onBeforeUnmount(() => {
  observer?.disconnect()
  window.removeEventListener('resize', resize)
  chart?.dispose()
})
watch(() => [props.data, props.tier], render, { deep: true })
</script>

<template>
  <p v-if="!data?.points.length" class="empty">{{ data?.note || '历史样本不足，暂不展示概率曲线。' }}</p>
  <div ref="el" class="chart"></div>
</template>
