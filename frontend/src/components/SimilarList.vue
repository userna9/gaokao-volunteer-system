<script setup lang="ts">
import type { Similar } from '../api'

defineProps<{ items: Similar[] }>()
</script>

<template>
  <div>
    <div v-if="!items.length" class="empty">样本不足，暂无相似专业组。</div>
    <div v-for="s in items" :key="s.group_id" class="sim">
      <div>
        <div class="name">{{ s.college }} · {{ s.group_name }}</div>
        <div class="sub">选科 {{ s.subject_req }}</div>
      </div>
      <div>
        <div class="track">
          <div class="fill" :style="{ width: `${Math.max(4, s.similarity * 100)}%` }"></div>
        </div>
        <div class="pct">相似度 {{ Math.round(s.similarity * 100) }}%</div>
      </div>
    </div>
  </div>
</template>
