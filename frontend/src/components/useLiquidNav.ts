import { nextTick, onBeforeUnmount, onMounted, watch, type Ref } from 'vue'
import { VERT, FRAG } from './liquidNavShader'

// Adapts the user-provided Nimbus UI Waterline effect to the existing Vue menu.
export function useLiquidNav(nav: Ref<HTMLElement | null>, canvas: Ref<HTMLCanvasElement | null>, fallback: Ref<HTMLElement | null>, view: () => string) {
  const pad = 14
  const s = { w: 0, h: 0, x: 0, tail: 0, vx: 0, vt: 0, target: 0, cy: 0, radius: 18, q: 0, tq: 0, scale: 1, vs: 0, ready: false, visible: true, reduce: false, raf: 0, last: 0, time: 0, split: false, mouseX: 0, mouseY: 0, mouse: 0, mouseOn: false }
  const drops: {x:number; y:number; vx:number; vy:number; r:number}[] = []
  const ripples: {x:number; y:number; age:number; amp:number}[] = []
  let gl: WebGLRenderingContext | null = null
  let uniforms: Record<string, WebGLUniformLocation | null> = {}
  let observer: ResizeObserver | undefined
  let intersection: IntersectionObserver | undefined
  let motion: MediaQueryList
  let hovered: HTMLElement | null = null

  function initGL(el: HTMLCanvasElement) {
    const g = el.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: false })
    if (!g) return null
    function shader(type: number, source: string) {
      const sh = g!.createShader(type)
      if (!sh) return null
      g!.shaderSource(sh, source); g!.compileShader(sh)
      if (!g!.getShaderParameter(sh, g!.COMPILE_STATUS)) { g!.deleteShader(sh); return null }
      return sh
    }
    const vs = shader(g.VERTEX_SHADER, VERT), fs = shader(g.FRAGMENT_SHADER, FRAG)
    if (!vs || !fs) return null
    const program = g.createProgram()
    if (!program) return null
    g.attachShader(program, vs); g.attachShader(program, fs); g.linkProgram(program)
    if (!g.getProgramParameter(program, g.LINK_STATUS)) return null
    g.useProgram(program)
    g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer())
    g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), g.STATIC_DRAW)
    const loc = g.getAttribLocation(program, 'a')
    g.enableVertexAttribArray(loc); g.vertexAttribPointer(loc, 2, g.FLOAT, false, 0, 0)
    for (const name of ['uRes', 'uDpr', 'uTime', 'uPill', 'uBlob', 'uSy', 'uRip', 'uMouse', 'uDark', 'uAmb']) uniforms[name] = g.getUniformLocation(program, name)
    return g
  }
  function active() { return nav.value?.querySelector<HTMLElement>(':scope > a.selected, :scope > .column-menu > .column-trigger.selected') || nav.value?.querySelector<HTMLElement>(':scope > a') || null }
  function measure(el = hovered || active()) {
    if (!nav.value || !canvas.value || !el || !el.offsetWidth) return
    const nr = nav.value.getBoundingClientRect(), er = el.getBoundingClientRect()
    s.w = nr.width; s.h = nr.height; s.radius = er.height / 2
    s.tq = Math.max(0, er.width / 2 - s.radius)
    s.cy = pad + er.top - nr.top + er.height / 2
    const x = pad + er.left - nr.left + er.width / 2
    if (!s.ready) { s.x = s.tail = x; s.q = s.tq; s.ready = true }
    if (Math.abs(x - s.target) > 1) s.split = false
    s.target = x
    const dpr = Math.min(devicePixelRatio || 1, 2)
    const w = Math.round((s.w + pad * 2) * dpr), h = Math.round((s.h + pad * 2) * dpr)
    if (canvas.value.width !== w || canvas.value.height !== h) { canvas.value.width = w; canvas.value.height = h }
    canvas.value.style.width = `${s.w + pad * 2}px`; canvas.value.style.height = `${s.h + pad * 2}px`
    if (fallback.value) { fallback.value.style.height = `${er.height}px`; fallback.value.style.top = `${er.top - nr.top}px` }
    start()
  }
  function draw() {
    const separation = Math.abs(s.x - s.tail), thin = Math.min(separation / (2 * (s.q + s.radius) || 1), 1)
    if (!gl) {
      if (fallback.value) { fallback.value.style.width = `${separation + 2 * (s.q + s.radius * (1 - .3 * thin))}px`; fallback.value.style.transform = `translateX(${Math.min(s.x, s.tail) - s.q - s.radius * (1 - .3 * thin) - pad}px) scaleY(${s.scale})` }
      return
    }
    const dpr = Math.min(devicePixelRatio || 1, 2), blobs = new Float32Array(24), scales = new Float32Array(6).fill(1), waves = new Float32Array(24)
    blobs.set([s.x, s.cy, s.q * (1 - .25 * thin), s.radius * (1 - .12 * thin), s.tail, s.cy, s.q * (1 - .8 * thin), s.radius * (1 - .5 * thin)])
    scales[0] = scales[1] = s.scale
    drops.slice(0, 4).forEach((d, i) => blobs.set([d.x, d.y, 0, d.r], 8 + i * 4))
    ripples.slice(-6).forEach((r, i) => waves.set([r.x, r.y, r.age, r.amp], i * 4))
    gl.viewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight)
    gl.uniform2f(uniforms.uRes!, s.w + pad * 2, s.h + pad * 2); gl.uniform1f(uniforms.uDpr!, dpr); gl.uniform1f(uniforms.uTime!, s.time)
    gl.uniform4f(uniforms.uPill!, pad, pad, s.w, s.h); gl.uniform4fv(uniforms.uBlob!, blobs); gl.uniform1fv(uniforms.uSy!, scales); gl.uniform4fv(uniforms.uRip!, waves)
    gl.uniform3f(uniforms.uMouse!, s.mouseX, s.mouseY, s.mouse); gl.uniform1f(uniforms.uDark!, 0); gl.uniform1f(uniforms.uAmb!, s.reduce ? 0 : 1)
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.drawArrays(gl.TRIANGLES, 0, 3)
  }
  function start() {
    if (s.raf || !s.visible || document.hidden || !s.ready) return
    s.last = performance.now()
    const tick = (now: number) => {
      s.raf = 0
      if (!s.visible || document.hidden) return
      const dt = Math.min((now - s.last) / 1000, 1 / 30); s.last = now; s.time += dt
      if (s.reduce) { s.x = s.tail = s.target; s.q = s.tq; s.scale = 1; drops.length = 0; ripples.length = 0 }
      else {
        s.q += (s.tq - s.q) * Math.min(1, dt * 12)
        s.vx += (210 * (s.target - s.x) - 25 * s.vx) * dt; s.x += s.vx * dt
        s.vt += (72 * (s.target - s.tail) - 13 * s.vt) * dt; s.tail += s.vt * dt
        const sy = 1 - .2 * Math.min(Math.abs(s.vx) / 1500, 1)
        s.vs += (280 * (sy - s.scale) - 9 * s.vs) * dt; s.scale += s.vs * dt
        if (!s.split && Math.abs(s.x - s.tail) > 2 * (s.q + s.radius) - 6) {
          s.split = true
          for (const t of [.3, .5, .7]) drops.push({ x: s.tail + (s.x - s.tail) * t, y: s.cy, vx: (s.vx + s.vt) * .45, vy: (Math.random() - .5) * 60, r: 5 + Math.random() * 3 })
        }
        for (let i = drops.length - 1; i >= 0; i--) { const d = drops[i]!; d.vx += (90 * (s.target - d.x) - 9 * d.vx) * dt; d.vy += (90 * (s.cy - d.y) - 7 * d.vy) * dt; d.x += d.vx * dt; d.y += d.vy * dt; if (Math.abs(s.target - d.x) < s.q + s.radius * .5) d.r -= dt * 26; if (d.r < .6) drops.splice(i, 1) }
        for (let i = ripples.length - 1; i >= 0; i--) { ripples[i]!.age += dt; if (ripples[i]!.age > 2.4) ripples.splice(i, 1) }
        s.mouse += ((s.mouseOn ? 1 : 0) - s.mouse) * Math.min(1, dt * 7)
      }
      draw()
      if (!s.reduce) s.raf = requestAnimationFrame(tick)
    }
    s.raf = requestAnimationFrame(tick)
  }
  function item(target: EventTarget | null) {
    const el = target instanceof Element ? target.closest<HTMLElement>('.column-trigger, .portal-nav > a') : null
    return el && nav.value?.contains(el) ? el : null
  }
  function over(e: PointerEvent) { const el = item(e.target); if (el && el !== hovered) { hovered = el; measure(el) } }
  function leave() { hovered = null; s.mouseOn = false; measure() }
  function focus(e: FocusEvent) { const el = item(e.target); if (el) measure(el) }
  function move(e: PointerEvent) { const r = nav.value?.getBoundingClientRect(); if (r) { s.mouseX = e.clientX - r.left + pad; s.mouseY = e.clientY - r.top + pad; s.mouseOn = true } }
  function click(e: MouseEvent) { if (s.reduce || !item(e.target)) return; const r = nav.value!.getBoundingClientRect(); ripples.push({ x: e.clientX - r.left + pad, y: e.clientY - r.top + pad, age: 0, amp: 1.2 }); start() }
  function visibility() { if (!document.hidden) start() }
  function motionChanged() { s.reduce = motion.matches; start() }
  function lost(e: Event) { e.preventDefault(); gl = null; if (canvas.value) canvas.value.style.display = 'none'; if (fallback.value) fallback.value.style.display = 'block'; start() }
  watch(view, () => nextTick(() => { hovered = null; measure() }))
  onMounted(() => {
    if (!nav.value || !canvas.value) return
    motion = matchMedia('(prefers-reduced-motion: reduce)'); s.reduce = motion.matches; motion.addEventListener('change', motionChanged)
    gl = initGL(canvas.value)
    if (!gl) { canvas.value.style.display = 'none'; if (fallback.value) fallback.value.style.display = 'block' }
    canvas.value.addEventListener('webglcontextlost', lost)
    nav.value.addEventListener('pointerover', over); nav.value.addEventListener('pointerleave', leave); nav.value.addEventListener('pointermove', move); nav.value.addEventListener('focusin', focus); nav.value.addEventListener('click', click)
    document.addEventListener('visibilitychange', visibility)
    observer = new ResizeObserver(() => { s.ready = false; measure() }); observer.observe(nav.value)
    intersection = new IntersectionObserver(entries => { s.visible = !!entries[0]?.isIntersecting; if (s.visible) measure() }); intersection.observe(nav.value)
    nextTick(() => measure())
    document.fonts?.ready.then(() => measure())
  })
  onBeforeUnmount(() => { cancelAnimationFrame(s.raf); observer?.disconnect(); intersection?.disconnect(); motion?.removeEventListener('change', motionChanged); document.removeEventListener('visibilitychange', visibility); canvas.value?.removeEventListener('webglcontextlost', lost); nav.value?.removeEventListener('pointerover', over); nav.value?.removeEventListener('pointerleave', leave); nav.value?.removeEventListener('pointermove', move); nav.value?.removeEventListener('focusin', focus); nav.value?.removeEventListener('click', click) })
}
