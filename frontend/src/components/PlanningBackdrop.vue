<script setup lang="ts">
import { computed, onMounted, ref, toRef } from 'vue'
import { useBackgroundVideo } from '../useBackgroundVideo'

const props = defineProps<{ active: boolean; approaching: boolean }>()
// Footage by Zen Chung via Pexels, edited and graded for this section.
// https://www.pexels.com/video/a-woman-studying-and-writing-while-using-her-smartphone-5535983/
// https://www.pexels.com/video/a-young-woman-reviewing-her-school-notes-5530401/
const base = '/videos/cinematic/planning-film-'
const phoneView = '(max-width: 700px)'
const isMobile = ref(false)
const sources = computed(() => ({
  standard: base + (isMobile.value ? 'mobile.mp4' : 'stream-desktop.mp4'),
  lite: base + (isMobile.value ? 'stream-mobile-lite.mp4' : 'stream-desktop-lite.mp4'),
}))
const { video, source, preload, renderVideo, showFrame, pausedByVisitor, togglePlayback, onPlaying, onWaiting, onProgress, onError } =
  useBackgroundVideo(toRef(props, 'active'), toRef(props, 'approaching'), sources)
onMounted(() => {
  isMobile.value = matchMedia(phoneView).matches
})
</script>

<template>
  <div class="planning-backdrop">
    <div class="planning-media" aria-hidden="true">
      <picture>
        <source :media="phoneView" :srcset="base + 'mobile.webp'">
        <img :src="base + 'desktop.webp'" alt="" width="1600" height="900" loading="lazy" decoding="async">
      </picture>
      <video
        v-if="renderVideo"
        ref="video"
        :preload="preload"
        :src="source"
        :class="{ 'has-frame': showFrame }"
        muted
        loop
        playsinline
        @loadeddata="onProgress"
        @progress="onProgress"
        @canplay="onProgress"
        @playing="onPlaying"
        @waiting="onWaiting"
        @timeupdate="onProgress"
        @error="onError"
      ></video>
    </div>
    <button
      v-if="renderVideo"
      class="planning-video-toggle"
      type="button"
      @click="togglePlayback"
    >
      <span :class="pausedByVisitor ? 'play-mark' : 'pause-mark'" aria-hidden="true"></span>
      {{ pausedByVisitor ? '播放背景' : '暂停背景' }}
    </button>
  </div>
</template>

<style scoped>
.planning-backdrop,
.planning-media,
.planning-media :is(img, video) {
  position: absolute;
  inset: 0;
}

.planning-backdrop { pointer-events: none; }
.planning-media {
  overflow: hidden;
  background: #101614 url('./assets/planning-placeholder-desktop.webp') center 30% / cover no-repeat;
}
.planning-media :is(img, video) { width: 100%; height: 100%; object-fit: cover; object-position: center 30%; }
.planning-media video { opacity: 0; transition: opacity 180ms ease-out; }
.planning-media video.has-frame { opacity: 1; transition-duration: 440ms; }
.planning-media::after {
  content: '';
  position: absolute;
  inset: 0;
  background:
    linear-gradient(180deg, transparent 23%, #10161421 36%, #1016149c 62%, #101614fa 100%),
    linear-gradient(85deg, #10161462 0%, transparent 65%);
}

.planning-video-toggle {
  position: absolute;
  z-index: 2;
  top: max(82px, 9svh);
  right: max(16px, calc((100% - 1480px) / 2), 3vw);
  min-height: 42px;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 0 12px;
  border: 1px solid #f1f5e775;
  border-radius: 999px;
  background: #17241bc9;
  color: #f5faf2;
  font: inherit;
  font-size: 12px;
  pointer-events: auto;
  cursor: pointer;
}
.planning-video-toggle:hover { background: #283b30; }
.planning-video-toggle:focus-visible { outline: 2px solid #ecfff2; outline-offset: 3px; }
.pause-mark { width: 8px; height: 10px; border-inline: 2px solid currentColor; }
.play-mark { border-block: 5px solid transparent; border-left: 8px solid currentColor; }

@media (max-width: 700px) {
  .planning-media { background-image: url('./assets/planning-placeholder-mobile.webp'); background-position: center top; }
  .planning-media :is(img, video) { object-position: center top; }
  .planning-media::after {
    background: linear-gradient(180deg, transparent 15%, #10161416 26%, #1016148f 44%, #101614e8 67%, #101614fd 100%);
  }
  .planning-video-toggle { right: 20px; min-height: 44px; }
}
@media (prefers-reduced-motion: reduce) {
  .planning-media video { transition: none; }
}
</style>
