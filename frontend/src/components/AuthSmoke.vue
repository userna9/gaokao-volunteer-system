<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

const canvas = ref<HTMLCanvasElement | null>(null)
let cleanup = () => {}

onMounted(() => {
  const el = canvas.value
  const stage = el?.parentElement
  if (!el || !stage) return
  const gl = el.getContext('webgl', { alpha: false, antialias: false, powerPreference: 'low-power' })
  if (!gl) return
  const vertex = gl.createShader(gl.VERTEX_SHADER)
  const fragment = gl.createShader(gl.FRAGMENT_SHADER)
  const program = gl.createProgram()
  const buffer = gl.createBuffer()
  if (!vertex || !fragment || !program || !buffer) return
  gl.shaderSource(vertex, 'attribute vec2 p; void main(){gl_Position=vec4(p,0.,1.);}')
  gl.shaderSource(fragment, `precision mediump float;
    uniform vec2 resolution; uniform float time; uniform vec2 mouse;
    void main() {
      vec2 uv=(2.0*gl_FragCoord.xy-resolution)/min(resolution.x,resolution.y);
      vec2 m=2.0*mouse-1.0; float t=time*.32;
      for(float i=1.0;i<8.0;i++){
        uv.x+=.5/i*cos(i*2.0*uv.y+t+m.x*3.1415);
        uv.y+=.5/i*cos(i*2.0*uv.x+t+m.y*3.1415);
      }
      float wave=abs(sin(uv.x+uv.y+t));
      float glow=1.0-smoothstep(.2,.9,wave);
      vec3 color=vec3(.025,.055,.13)+vec3(.12,.25,.58)*glow;
      gl_FragColor=vec4(color,1.0);
    }`)
  gl.compileShader(vertex); gl.compileShader(fragment)
  if (!gl.getShaderParameter(vertex, gl.COMPILE_STATUS) || !gl.getShaderParameter(fragment, gl.COMPILE_STATUS)) {
    gl.deleteShader(vertex); gl.deleteShader(fragment); gl.deleteProgram(program); gl.deleteBuffer(buffer); return
  }
  gl.attachShader(program, vertex); gl.attachShader(program, fragment); gl.linkProgram(program)
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    gl.deleteShader(vertex); gl.deleteShader(fragment); gl.deleteProgram(program); gl.deleteBuffer(buffer); return
  }
  gl.useProgram(program); gl.bindBuffer(gl.ARRAY_BUFFER, buffer)
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1,1,-1,-1,1,-1,1,1,-1,1,1]), gl.STATIC_DRAW)
  const pos = gl.getAttribLocation(program, 'p')
  gl.enableVertexAttribArray(pos); gl.vertexAttribPointer(pos, 2, gl.FLOAT, false, 0, 0)
  const resolution = gl.getUniformLocation(program, 'resolution')
  const time = gl.getUniformLocation(program, 'time')
  const mouse = gl.getUniformLocation(program, 'mouse')
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)')
  let x = .5, y = .5, frame = 0, started = performance.now()
  function draw(now: number) {
    if (!el || !gl) return
    const ratio = Math.min(window.devicePixelRatio || 1, 1.25)
    const w = Math.max(1, Math.round(el.clientWidth * ratio)), h = Math.max(1, Math.round(el.clientHeight * ratio))
    if (el.width !== w || el.height !== h) { el.width = w; el.height = h; gl.viewport(0, 0, w, h) }
    gl.uniform2f(resolution, w, h); gl.uniform1f(time, (now - started) / 1000); gl.uniform2f(mouse, x, y)
    gl.drawArrays(gl.TRIANGLES, 0, 6)
    if (!motion.matches && !document.hidden) frame = requestAnimationFrame(draw)
  }
  function updatePointer(event: PointerEvent) {
    if (!stage || motion.matches) return
    const rect = stage.getBoundingClientRect()
    x = Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width))
    y = 1 - Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height))
  }
  function restart() { cancelAnimationFrame(frame); if (!document.hidden) draw(performance.now()) }
  stage.addEventListener('pointermove', updatePointer, { passive: true })
  motion.addEventListener('change', restart); document.addEventListener('visibilitychange', restart)
  window.addEventListener('resize', restart)
  draw(started)
  cleanup = () => {
    cancelAnimationFrame(frame); stage.removeEventListener('pointermove', updatePointer)
    motion.removeEventListener('change', restart); document.removeEventListener('visibilitychange', restart)
    window.removeEventListener('resize', restart)
    gl.deleteBuffer(buffer); gl.deleteProgram(program); gl.deleteShader(vertex); gl.deleteShader(fragment)
  }
})
onBeforeUnmount(() => cleanup())
</script>

<template><canvas ref="canvas" class="auth-smoke" aria-hidden="true"></canvas></template>
