import { computed, onBeforeUnmount, onMounted, ref, watch, type Ref } from 'vue'

export interface BackgroundVideoSources {
  standard: string
  lite: string
}

type NetworkConnection = EventTarget & {
  saveData?: boolean
  effectiveType?: string
  downlink?: number
}

export function useBackgroundVideo(
  active: Readonly<Ref<boolean>>,
  approaching: Readonly<Ref<boolean>>,
  sources: Readonly<Ref<BackgroundVideoSources>>,
) {
  const video = ref<HTMLVideoElement | null>(null)
  const requested = ref(false)
  const allowed = ref(false)
  const pageVisible = ref(true)
  const useLite = ref(false)
  const hasFrame = ref(false)
  const failed = ref(false)
  const pausedByVisitor = ref(false)
  const source = computed(() => useLite.value ? sources.value.lite : sources.value.standard)
  const renderVideo = computed(() => requested.value && allowed.value && !failed.value)
  const showFrame = computed(() => hasFrame.value && renderVideo.value)
  const shouldPlay = computed(() => active.value && allowed.value && pageVisible.value && !failed.value && !pausedByVisitor.value)
  const shouldLoad = computed(() => shouldPlay.value ||
    (approaching.value && allowed.value && pageVisible.value && !useLite.value && !failed.value && !pausedByVisitor.value))
  const preload = computed(() => shouldLoad.value ? 'auto' : 'none')

  let preference: MediaQueryList | undefined
  let connection: NetworkConnection | undefined
  let waitTimer = 0
  let posterTimer = 0
  let startupTimer = 0
  let cancelFrame: (() => void) | undefined

  function syncSettings() {
    const network = connection?.effectiveType
    allowed.value = !preference?.matches && !connection?.saveData && network !== 'slow-2g' && network !== '2g'
    if (!allowed.value) hasFrame.value = false
    if (!requested.value) {
      const downlink = connection?.downlink ?? 0
      useLite.value = network === '3g' || (downlink > 0 && downlink < 2.5)
    }
  }

  function syncVisibility() {
    pageVisible.value = !document.hidden
  }

  function stopWaiting() {
    window.clearTimeout(waitTimer)
    window.clearTimeout(posterTimer)
    waitTimer = 0
    posterTimer = 0
  }

  function stopPendingFrame() {
    cancelFrame?.()
    cancelFrame = undefined
  }

  function hasBuffer(media: HTMLVideoElement) {
    if (media.readyState >= HTMLMediaElement.HAVE_ENOUGH_DATA) return true
    const time = media.currentTime
    const ahead = Number.isFinite(media.duration) ? Math.min(.9, media.duration - time) : .9
    for (let index = 0; index < media.buffered.length; index++) {
      if (media.buffered.start(index) <= time + .05 && media.buffered.end(index) >= time + ahead) return true
    }
    return false
  }

  function recover() {
    stopWaiting()
    stopPendingFrame()
    hasFrame.value = false
    if (useLite.value) failed.value = true
    else useLite.value = true
  }

  function onWaiting() {
    stopPendingFrame()
    if (waitTimer || !shouldPlay.value) return
    if (hasFrame.value) {
      posterTimer = window.setTimeout(() => { hasFrame.value = false }, 220)
    }
    // One downgrade per visit, with the poster available if even the lighter clip stalls.
    waitTimer = window.setTimeout(() => {
      waitTimer = 0
      if (shouldPlay.value && video.value &&
          (video.value.readyState < HTMLMediaElement.HAVE_FUTURE_DATA || !hasBuffer(video.value))) recover()
    }, useLite.value ? 3500 : 1600)
  }

  function showDecodedFrame(media: HTMLVideoElement) {
    if (hasFrame.value || cancelFrame || media.paused || media.seeking ||
        media.readyState < HTMLMediaElement.HAVE_FUTURE_DATA || !hasBuffer(media)) return

    const show = () => {
      cancelFrame = undefined
      if (video.value === media && shouldPlay.value && !media.paused && !media.seeking &&
          media.readyState >= HTMLMediaElement.HAVE_FUTURE_DATA) {
        hasFrame.value = true
      }
    }
    if (typeof media.requestVideoFrameCallback === 'function') {
      const id = media.requestVideoFrameCallback(show)
      cancelFrame = () => media.cancelVideoFrameCallback(id)
    } else {
      const id = requestAnimationFrame(show)
      cancelFrame = () => cancelAnimationFrame(id)
    }
  }

  function playMedia(media: HTMLVideoElement) {
    if (!media.paused) return
    const currentSource = source.value
    media.muted = true
    void media.play().catch(error => {
      if (media !== video.value || currentSource !== source.value || !shouldPlay.value) return
      if (error instanceof DOMException && error.name === 'AbortError') return
      if (error instanceof DOMException && error.name === 'NotAllowedError') pausedByVisitor.value = true
      else recover()
    })
  }

  function onProgress() {
    const media = video.value
    if (!media || !shouldPlay.value) return
    if (media.paused && hasBuffer(media)) playMedia(media)
    showDecodedFrame(media)
  }

  function onPlaying() {
    stopWaiting()
    onProgress()
  }

  function togglePlayback() {
    pausedByVisitor.value = !pausedByVisitor.value
    if (video.value && shouldPlay.value) playMedia(video.value)
  }

  watch(shouldLoad, load => { if (load) requested.value = true })
  watch([video, shouldPlay, source], ([media, play]) => {
    stopWaiting()
    stopPendingFrame()
    window.clearTimeout(startupTimer)
    if (!media) return
    if (!play) {
      media.pause()
      return
    }
    onProgress()
    if (media.paused) {
      // Some mobile browsers ignore preload; begin loading when the section is active.
      onWaiting()
      startupTimer = window.setTimeout(() => playMedia(media), 650)
    }
  }, { flush: 'post' })

  onMounted(() => {
    preference = matchMedia('(prefers-reduced-motion: reduce)')
    connection = (navigator as Navigator & { connection?: NetworkConnection }).connection
    preference.addEventListener('change', syncSettings)
    connection?.addEventListener('change', syncSettings)
    document.addEventListener('visibilitychange', syncVisibility)
    syncVisibility()
    syncSettings()
  })

  onBeforeUnmount(() => {
    stopWaiting()
    stopPendingFrame()
    window.clearTimeout(startupTimer)
    video.value?.pause()
    preference?.removeEventListener('change', syncSettings)
    connection?.removeEventListener('change', syncSettings)
    document.removeEventListener('visibilitychange', syncVisibility)
  })

  return { video, source, preload, renderVideo, showFrame, pausedByVisitor, togglePlayback, onPlaying, onWaiting, onProgress, onError: recover }
}
