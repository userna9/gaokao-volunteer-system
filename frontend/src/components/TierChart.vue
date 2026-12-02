<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import { tierTheme } from '../tierTheme'

const props = defineProps<{ tiers: Record<string, number> }>()
const el = ref<HTMLDivElement>()
let chart: echarts.ECharts | null = null
let observer: ResizeObserver | null = null

function render() {
  if (!el.value) return
  if (!chart) chart = echarts.init(el.value)
  const data = tierTheme.map(t => ({ value: props.tiers[t.key] || 0, itemStyle: { color: t.color, borderRadius: [0, 4, 4, 0] } }))
  const max = Math.max(1, ...data.map(d => d.value))
  chart.setOption(
    {
      animation: !window.matchMedia('(prefers-reduced-motion: reduce)').matches,
      textStyle: {
        fontFamily: '"Source Han Sans SC","Microsoft YaHei UI","Microsoft YaHei",sans-serif'
      },
      grid: { left: 42, right: 100, top: 12, bottom: 12 },
      xAxis: { type: 'value', show: false, max: max * 1.18 },
      yAxis: {
        type: 'category',
        data: ['冲刺', '稳妥', '保底'],
        inverse: true,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: '#18243a', fontSize: 13 }
      },
      series: [
        {
          type: 'bar',
          data,
          barWidth: 20,
          label: {
            show: true,
            position: 'right',
            formatter: '{c} 个专业组',
            fontSize: 12,
            color: '#617087'
          }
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
watch(() => props.tiers, render, { deep: true })
</script>

<template>
  <div ref="el" class="chart" role="img" :aria-label="`方案梯度：冲刺 ${tiers['冲'] || 0} 项，稳妥 ${tiers['稳'] || 0} 项，保底 ${tiers['保'] || 0} 项`"></div>
</template>
