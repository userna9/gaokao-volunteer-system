import { ShaderMaterial, type Texture } from 'three'

export type ScreenTransition = 'slide' | 'scale' | 'wipe' | 'rise'

const modes: Record<ScreenTransition, number> = { slide: 0, scale: 1, wipe: 2, rise: 3 }
const transitionMs = 520

export function createLaptopDisplay() {
  const uniforms = {
    previousImage: { value: null as Texture | null },
    nextImage: { value: null as Texture | null },
    hasImage: { value: false },
    progress: { value: 0 },
    mode: { value: 0 },
    brightness: { value: 1 },
  }

  // Two textures share the same screen geometry, so transitions stay inside the bezel.
  const material = new ShaderMaterial({
    uniforms,
    toneMapped: false,
    vertexShader: [
      'varying vec2 screenUv;',
      'void main() {',
      '  screenUv = uv;',
      '  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);',
      '}',
    ].join('\n'),
    fragmentShader: [
      'uniform sampler2D previousImage;',
      'uniform sampler2D nextImage;',
      'uniform bool hasImage;',
      'uniform float progress;',
      'uniform float mode;',
      'uniform float brightness;',
      'varying vec2 screenUv;',
      'void main() {',
      '  vec3 image = vec3(0.025, 0.037, 0.06);',
      '  if (hasImage && progress <= 0.0) {',
      '    image = texture2D(previousImage, screenUv).rgb;',
      '  } else if (hasImage) {',
      '    vec2 a = screenUv;',
      '    vec2 b = screenUv;',
      '    float blend = progress;',
      '    if (mode < 0.5) {',
      '      a.x += progress * 0.06;',
      '      b.x -= (1.0 - progress) * 0.07;',
      '    } else if (mode < 1.5) {',
      '      a = (a - 0.5) * (1.0 - progress * 0.025) + 0.5;',
      '      b = (b - 0.5) * (0.94 + progress * 0.06) + 0.5;',
      '    } else if (mode < 2.5) {',
      '      float edge = mix(-0.06, 1.06, progress);',
      '      blend = 1.0 - smoothstep(edge - 0.045, edge + 0.045, screenUv.x);',
      '    } else {',
      '      a.y -= progress * 0.065;',
      '      b.y += (1.0 - progress) * 0.09;',
      '    }',
      '    vec3 previous = texture2D(previousImage, clamp(a, 0.0, 1.0)).rgb;',
      '    vec3 next = texture2D(nextImage, clamp(b, 0.0, 1.0)).rgb;',
      '    image = mix(previous, next, blend);',
      '  }',
      '  gl_FragColor = vec4(image * brightness, 1.0);',
      '  #include <colorspace_fragment>',
      '}',
    ].join('\n'),
  })

  let started: number | null = null

  function settle(image: Texture | null) {
    uniforms.previousImage.value = image
    uniforms.nextImage.value = image
    uniforms.hasImage.value = image !== null
    uniforms.progress.value = 0
    started = null
  }

  return {
    material,
    setBrightness(value: number) {
      uniforms.brightness.value = value
    },
    show(texture: Texture, transition?: ScreenTransition) {
      const current = uniforms.progress.value < 0.5 ? uniforms.previousImage.value : uniforms.nextImage.value
      if (!transition || !current || current === texture) {
        settle(texture)
        return false
      }
      uniforms.previousImage.value = current
      uniforms.nextImage.value = texture
      uniforms.mode.value = modes[transition]
      uniforms.progress.value = 0
      started = performance.now()
      return true
    },
    advance(now: number) {
      if (started === null) return false
      const elapsed = Math.min(1, (now - started) / transitionMs)
      if (elapsed >= 1) {
        settle(uniforms.nextImage.value)
        return false
      }
      uniforms.progress.value = elapsed * elapsed * (3 - 2 * elapsed)
      return true
    },
    finish() {
      if (started !== null) settle(uniforms.nextImage.value)
    },
  }
}
