<script setup lang="ts">
defineProps<{ name: string }>()

const paths: Record<string, string> = {
  search: 'm20 20-4.5-4.5 M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 0 1 13 0',
  target: 'M12 2v3 M12 19v3 M2 12h3 M19 12h3 M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0 M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
  next: 'M5 12h14 M13 6l6 6-6 6',
  back: 'M19 12H5 M11 6l-6 6 6 6',
  spark: 'm12 3 2.3 6.7L21 12l-6.7 2.3L12 21l-2.3-6.7L3 12l6.7-2.3L12 3',
  eye: 'M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12 M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
  download: 'M12 3v12 M7 10l5 5 5-5 M4 16v4h16v-4',
  external: 'M14 4h6v6 M20 4l-9 9 M10 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-5',
  refresh: 'M20 7v5h-5 M4 17v-5h5 M5.2 7a7.5 7.5 0 0 1 12.4-2L20 8 M4 16l2.4 3a7.5 7.5 0 0 0 12.4-2',
  close: 'm6 6 12 12 M18 6 6 18',
  folder: 'M3 7h6l2-3h5l2 3h3v13H3V7 M3 10h18',
  layers: 'm12 3 10 5-10 5L2 8l10-5 M2 12l10 5 10-5 M2 16l10 5 10-5',
  grid: 'M3 3h7v7H3V3 M14 3h7v7h-7V3 M3 14h7v7H3v-7 M14 14h7v7h-7v-7',
  list: 'M9 5h12 M9 12h12 M9 19h12 M3 5h1 M3 12h1 M3 19h1',
  check: 'm5 12 4 4L19 6',
  plus: 'M12 5v14 M5 12h14',
  filter: 'M4 7h16 M4 17h16 M8 4v6 M16 14v6',
}
</script>

<template>
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">
    <path :d="paths[name] || paths.next" />
  </svg>
</template>
