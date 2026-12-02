<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import type { Trend } from '../api'

const props = defineProps<{ data: Trend | null }>()
const el = ref<HTMLDivElement>()
let chart: echarts.ECharts | null = null
let observer: ResizeObserver | null = null

const palette = ['#1d4ed8', '#be123c', '#047857', '#7c3aed', '#b45309', '#0e7490', '#64748b', '#a21caf']

function render() {
  if (!el.value) return
  if (!chart) chart = echarts.init(el.value)
  const d = props.data
  if (!d) {
    chart.clear()
    return
  }
  chart.setOption(
    {
      color: palette,
      animation: !window.matchMedia('(prefers-reduced-motion: reduce)').matches,
      textStyle: {
        fontFamily: '"Source Han Sans SC","Microsoft YaHei UI","Microsoft YaHei",sans-serif'
      },
      tooltip: { trigger: 'axis' },
      legend: {
        bottom: 0,
        type: 'scroll',
        itemWidth: 14,
        itemHeight: 8,
        textStyle: { fontSize: 11, color: '#617087' }
      },
      grid: { left: 46, right: 16, top: 18, bottom: 54 },
      xAxis: {
        type: 'category',
        data: d.years.map(String),
        axisLine: { lineStyle: { color: '#e0e6ef' } },
        axisTick: { show: false },
        axisLabel: { color: '#617087', fontSize: 11 }
      },
      yAxis: {
        type: 'value',
        scale: true,
        splitLine: { lineStyle: { color: '#e0e6ef' } },
        axisLabel: { color: '#617087', fontSize: 11 }
      },
      series: d.series.map(s => ({
        name: s.name,
        type: 'line',
        data: s.data,
        connectNulls: true,
        symbol: 'circle',
        symbolSize: 4,
        lineStyle: { width: 1.5 }
      }))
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
watch(() => props.data, render, { deep: true })
</script>

<template>
  <div ref="el" class="chart"></div>
</template>
