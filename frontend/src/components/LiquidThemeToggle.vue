<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { FRAG, VERT } from './liquidNavShader'

const storageKey = 'haixia-color-theme'
const dark = ref(false)
const canvas = ref<HTMLCanvasElement | null>(null)
const track = ref<HTMLButtonElement | null>(null)
const position = ref(0)
const dragging = ref(false)
let pointerId = -1, downX = 0, moved = false, head = 0, tail = 0, headV = 0, tailV = 0, target = 0, time = 0, last = 0, raf = 0
let ripples: {x:number; age:number}[] = []
let reduced: MediaQueryList
let gl: WebGLRenderingContext | null = null
const uniforms: Record<string, WebGLUniformLocation | null> = {}
const pad = 10, width = 80, height = 40

function applyTheme(value: boolean) {
  document.documentElement.dataset.userTheme = value ? 'dark' : 'light'
  try { localStorage.setItem(storageKey, value ? 'dark' : 'light') } catch { /* private browsing can block storage */ }
}
function initGL(el: HTMLCanvasElement) {
  const g = el.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: false })
  if (!g) return null
  const shader = (type: number, source: string) => {
    const s = g.createShader(type); if (!s) return null
    g.shaderSource(s, source); g.compileShader(s)
    if (!g.getShaderParameter(s, g.COMPILE_STATUS)) { g.deleteShader(s); return null }
    return s
  }
  const vs = shader(g.VERTEX_SHADER, VERT), fs = shader(g.FRAGMENT_SHADER, FRAG), program = g.createProgram()
  if (!vs || !fs || !program) return null
  g.attachShader(program, vs); g.attachShader(program, fs); g.linkProgram(program)
  if (!g.getProgramParameter(program, g.LINK_STATUS)) return null
  g.useProgram(program); g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer())
  g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1,-1,3,-1,-1,3]), g.STATIC_DRAW)
  const loc = g.getAttribLocation(program, 'a'); g.enableVertexAttribArray(loc); g.vertexAttribPointer(loc, 2, g.FLOAT, false, 0, 0)
  for (const key of ['uRes','uDpr','uTime','uPill','uBlob','uSy','uRip','uMouse','uDark','uAmb']) uniforms[key] = g.getUniformLocation(program, key)
  return g
}
function draw() {
  position.value = Math.max(0, Math.min(1, head))
  if (!gl) return
  const dpr = Math.min(devicePixelRatio || 1, 2), blobs = new Float32Array(24), scales = new Float32Array(6).fill(1), waves = new Float32Array(24)
  const x = pad + 20 + head * 40, tx = pad + 20 + tail * 40
  const stretch = Math.min(Math.abs(x - tx) / 36, 1)
  blobs.set([x,pad+20,0,17.3,tx,pad+20,0,17.3 * (1-.35*stretch)])
  ripples.slice(-6).forEach((r,i) => waves.set([r.x,pad+20,r.age,1], i*4))
  gl.viewport(0,0,gl.drawingBufferWidth,gl.drawingBufferHeight)
  gl.uniform2f(uniforms.uRes!,width+pad*2,height+pad*2); gl.uniform1f(uniforms.uDpr!,dpr); gl.uniform1f(uniforms.uTime!,time)
  gl.uniform4f(uniforms.uPill!,pad,pad,width,height); gl.uniform4fv(uniforms.uBlob!,blobs); gl.uniform1fv(uniforms.uSy!,scales); gl.uniform4fv(uniforms.uRip!,waves)
  gl.uniform3f(uniforms.uMouse!,0,0,0); gl.uniform1f(uniforms.uDark!,dark.value ? 1 : 0); gl.uniform1f(uniforms.uAmb!,0)
  gl.clearColor(0,0,0,0); gl.clear(gl.COLOR_BUFFER_BIT); gl.drawArrays(gl.TRIANGLES,0,3)
}
function start() {
  if (raf) return
  if (reduced?.matches) { head = tail = target; headV = tailV = 0; ripples = []; draw(); return }
  last = performance.now()
  const frame = (now: number) => {
    const dt = Math.min((now-last)/1000, 1/30); last = now; time += dt
    headV += (210*(target-head)-25*headV)*dt; head += headV*dt
    tailV += (72*(target-tail)-13*tailV)*dt; tail += tailV*dt
    ripples.forEach(r => r.age += dt); ripples = ripples.filter(r => r.age < 1.8)
    draw()
    if (Math.abs(target-head)>.001 || Math.abs(target-tail)>.001 || Math.abs(headV)>.005 || Math.abs(tailV)>.005 || ripples.length) raf=requestAnimationFrame(frame)
    else { raf=0; head=tail=target; draw() }
  }
  raf=requestAnimationFrame(frame)
}
function setDark(value: boolean) { dark.value=value; target=value?1:0; ripples.push({x:pad+20+target*40,age:0}); start() }
function pointerDown(e: PointerEvent) { if (e.button!==0) return; pointerId=e.pointerId; downX=e.clientX; moved=false; dragging.value=true; track.value?.setPointerCapture(e.pointerId) }
function pointerMove(e: PointerEvent) {
  if (pointerId!==e.pointerId || !track.value) return
  if (Math.abs(e.clientX-downX)>4) moved=true
  if (moved) { const box=track.value.getBoundingClientRect(); const localX=(e.clientX-box.left)*width/box.width; target=Math.max(0,Math.min(1,(localX-20)/40)); start() }
}
function pointerUp(e: PointerEvent) {
  if (pointerId!==e.pointerId) return
  pointerId=-1; dragging.value=false
  setDark(moved ? target>=.5 : !dark.value)
}
function pointerCancel(e: PointerEvent) { if (pointerId!==e.pointerId) return; pointerId=-1; dragging.value=false; target=dark.value?1:0; start() }
function click(e: MouseEvent) { if (e.detail===0) setDark(!dark.value) }
function contextLost(e: Event) { e.preventDefault(); gl=null; if (canvas.value) canvas.value.style.display='none' }
watch(dark, applyTheme)
onMounted(() => {
  try { dark.value=localStorage.getItem(storageKey)==='dark' } catch { dark.value=false }
  applyTheme(dark.value); target=head=tail=dark.value?1:0
  reduced=matchMedia('(prefers-reduced-motion: reduce)')
  if (canvas.value) {
    const dpr=Math.min(devicePixelRatio || 1,2); canvas.value.width=(width+pad*2)*dpr; canvas.value.height=(height+pad*2)*dpr
    gl=initGL(canvas.value); if (!gl) canvas.value.style.display='none'
    canvas.value.addEventListener('webglcontextlost',contextLost)
  }
  draw()
})
onBeforeUnmount(() => { cancelAnimationFrame(raf); canvas.value?.removeEventListener('webglcontextlost',contextLost) })
</script>

<template>
  <button ref="track" type="button" class="liquid-theme-toggle" :class="{ 'is-dark': dark, 'is-dragging': dragging }"
    role="switch" :aria-checked="dark" :aria-label="dark ? '深色模式，切换到浅色模式' : '浅色模式，切换到深色模式'" :title="dark ? '切换到浅色模式' : '切换到深色模式'"
    @pointerdown="pointerDown" @pointermove="pointerMove" @pointerup="pointerUp" @pointercancel="pointerCancel" @click="click">
    <span class="liquid-toggle-fill" aria-hidden="true"></span>
    <span class="liquid-toggle-orb" :style="{ transform: `translateX(${position*40}px)` }" aria-hidden="true"></span>
    <canvas ref="canvas" class="liquid-toggle-canvas" aria-hidden="true"></canvas>
    <span class="liquid-toggle-icon" :style="{ transform: `translateX(${position*40}px)` }" aria-hidden="true">
      <svg v-if="!dark" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4m0-14.2-1.4 1.4M6.3 17.7l-1.4 1.4"/></svg>
      <svg v-else viewBox="0 0 24 24"><path d="M19 15.2A8 8 0 0 1 8.8 5a8.2 8.2 0 1 0 10.2 10.2Z"/></svg>
    </span>
  </button>
</template>

<style scoped>
.liquid-theme-toggle { position:relative; isolation:isolate; display:block; width:80px; height:40px; flex:0 0 80px; padding:0; border:1px solid #b3d3e3; border-radius:999px; overflow:visible; background:linear-gradient(145deg,#e8fafd,#d4ebf3); box-shadow:inset 0 1px 3px #fff,inset 0 -2px 5px #6da2bd45,0 3px 12px #457a9c35; cursor:pointer; touch-action:pan-y; -webkit-tap-highlight-color:transparent; }
.liquid-theme-toggle:focus-visible { outline:3px solid #559cff; outline-offset:3px; }
.liquid-theme-toggle.is-dragging { cursor:grabbing; }
.liquid-toggle-fill { position:absolute; inset:2px; border-radius:inherit; opacity:0; background:linear-gradient(145deg,#46c7ef,#0b78d0 55%,#0658aa); transition:opacity .32s; }
.is-dark .liquid-toggle-fill { opacity:1; }
.liquid-toggle-orb,.liquid-toggle-icon { position:absolute; top:3px; left:3px; width:32px; height:32px; border-radius:50%; }
.liquid-toggle-orb { background:radial-gradient(circle at 34% 22%,#fff 0%,#efffffdb 40%,#b9e7fae0 72%,#6cb7e0ad 100%); box-shadow:inset 0 1px 3px #fff,inset 0 -2px 4px #6dadd185,0 2px 5px #436e9a48; }
.liquid-toggle-canvas { position:absolute; z-index:1; left:-11px; top:-11px; width:100px; height:60px; pointer-events:none; }
.liquid-toggle-icon { z-index:2; display:grid; place-items:center; color:#dd9d08; pointer-events:none; }
.liquid-toggle-icon svg { width:17px; height:17px; fill:none; stroke:currentColor; stroke-width:2; stroke-linecap:round; stroke-linejoin:round; }
.is-dark .liquid-toggle-icon { color:#fff; filter:drop-shadow(0 0 3px #a5ddff); }
@media(max-width:420px) { .liquid-theme-toggle { transform:scale(.82); transform-origin:right center; margin-left:-14px; } }
@media(prefers-reduced-motion:reduce) { .liquid-toggle-fill { transition:none; } }
</style>
