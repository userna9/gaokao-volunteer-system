<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Risk } from '../api'

const props = defineProps<{ risks: Risk[] }>()
const showLow = ref(false)

const major = computed(() => props.risks.filter(r => r.severity !== '低'))
const low = computed(() => props.risks.filter(r => r.severity === '低'))
</script>

<template>
  <div>
    <div v-if="!risks.length" class="risk-empty">未发现明显风险。</div>
    <div v-for="(r, i) in major" :key="'m' + i" class="risk">
      <div class="sev" :class="r.severity"></div>
      <div><span class="kind">{{ r.kind }}</span>{{ r.message }}</div>
    </div>
    <div v-for="(r, i) in (showLow ? low : [])" :key="'l' + i" class="risk">
      <div class="sev" :class="r.severity"></div>
      <div><span class="kind">{{ r.kind }}</span>{{ r.message }}</div>
    </div>
    <button v-if="low.length" class="risk-toggle" @click="showLow = !showLow">
      {{ showLow ? '收起低频提示' : `展开 ${low.length} 条低频提示` }}
    </button>
  </div>
</template>
