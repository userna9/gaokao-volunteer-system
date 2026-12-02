import {
  AmbientLight,
  CanvasTexture,
  CircleGeometry,
  DirectionalLight,
  Group,
  HemisphereLight,
  InstancedMesh,
  Object3D,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  PerspectiveCamera,
  PlaneGeometry,
  Scene,
  SRGBColorSpace,
  TextureLoader,
  WebGLRenderer,
  type Material,
  type Texture,
} from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { createLaptopDisplay, type ScreenTransition } from './laptopDisplay'

export interface LaptopScene {
  show: (url: string, transition?: ScreenTransition) => Promise<boolean>
  present: (animate: boolean) => void
  dispose: () => void
}

function canvasTexture(width: number, height: number, draw: (context: CanvasRenderingContext2D) => void) {
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  draw(canvas.getContext('2d')!)
  const texture = new CanvasTexture(canvas)
  texture.colorSpace = SRGBColorSpace
  return texture
}

const keyboardRows = [
  ['Esc', 'F1', 'F2', 'F3', 'F4', 'F5', 'F6', 'F7', 'F8', 'F9', 'F10', 'F11', 'F12', '⏻'],
  ['~', '1', '2', '3', '4', '5', '6', '7', '8', '9', '0', '−', '=', '⌫'],
  ['Tab', 'Q', 'W', 'E', 'R', 'T', 'Y', 'U', 'I', 'O', 'P', '[', ']', '|'],
  ['Caps', 'A', 'S', 'D', 'F', 'G', 'H', 'J', 'K', 'L', ';', '’', 'Enter'],
  ['Shift', 'Z', 'X', 'C', 'V', 'B', 'N', 'M', ',', '.', '/', 'Shift'],
  ['Fn', 'Ctrl', 'Alt', 'Space', 'Alt', '←', '↑', '↓', '→'],
]
const keyWeights: Record<string, number> = {
  Space: 5.26, Shift: 1.78, Caps: 1.58, Enter: 1.67, Tab: 1.45, '⌫': 1.46,
}

function addKeyboard(laptop: Group, anisotropy: number) {
  const width = 5.28
  const depth = 1.74
  const centerZ = -0.57
  const rows = keyboardRows.map((labels, row) => {
    const gap = 0.035
    const usable = width - 0.12 - gap * (labels.length - 1)
    const unit = usable / labels.reduce((sum, label) => sum + (keyWeights[label] ?? 1), 0)
    let edge = -width / 2 + 0.06
    return labels.map(label => {
      const keyWidth = unit * (keyWeights[label] ?? 1)
      const x = edge + keyWidth / 2
      edge += keyWidth + gap
      return { label, width: keyWidth, x, z: -1.28 + row * 0.285, depth: row === 0 ? 0.18 : 0.23 }
    })
  })
  const keys = rows.flat()
  const keycaps = new InstancedMesh(
    new RoundedBoxGeometry(0.34, 0.048, 0.23, 2, 0.017),
    new MeshStandardMaterial({ color: 0x242932, roughness: 0.68, metalness: 0.03 }),
    keys.length,
  )
  const transform = new Object3D()
  keys.forEach((key, index) => {
    transform.position.set(key.x, 0.226, key.z)
    transform.scale.set(key.width / 0.34, 1, key.depth / 0.23)
    transform.updateMatrix()
    keycaps.setMatrixAt(index, transform.matrix)
  })
  laptop.add(keycaps)

  const legends = canvasTexture(2048, 704, ctx => {
    ctx.fillStyle = '#f2f5f9'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    for (const key of keys) {
      if (key.label === 'Space') continue
      const x = (key.x / width + 0.5) * ctx.canvas.width
      const y = ((key.z - centerZ) / depth + 0.5) * ctx.canvas.height
      ctx.font = key.label.length > 2 ? '500 25px Arial' : '500 34px Arial'
      ctx.fillText(key.label, x, y)
    }
  })
  legends.anisotropy = anisotropy
  const markings = new Mesh(new PlaneGeometry(width, depth), new MeshBasicMaterial({
    map: legends, transparent: true, depthWrite: false, toneMapped: false,
  }))
  markings.rotation.x = -Math.PI / 2
  markings.position.set(0, 0.251, centerZ)
  laptop.add(markings)
  return legends
}

function addSpeakerGrilles(laptop: Group, material: Material) {
  const geometry = new CircleGeometry(0.013, 9)
  geometry.rotateX(-Math.PI / 2)
  const grille = new InstancedMesh(geometry, material, 2 * 4 * 20)
  const transform = new Object3D()
  let index = 0
  for (const side of [-1, 1]) {
    for (let column = 0; column < 4; column++) {
      for (let row = 0; row < 20; row++) {
        transform.position.set(side * (2.76 + column * 0.066), 0.208, -1.27 + row * 0.077)
        transform.updateMatrix()
        grille.setMatrixAt(index++, transform.matrix)
      }
    }
  }
  laptop.add(grille)
}

export function createLaptopScene(canvas: HTMLCanvasElement, onContextLost: () => void): LaptopScene {
  const options = { alpha: true, antialias: true, powerPreference: 'low-power' } as const
  const context = canvas.getContext('webgl2', options)
  if (!context || !('drawBuffers' in context)) throw new Error('WebGL 2 is unavailable')
  const renderer = new WebGLRenderer({ canvas, context, ...options })
  renderer.setPixelRatio(Math.min(Math.max(window.devicePixelRatio, 1.5), 2.15))
  const scene = new Scene()
  const camera = new PerspectiveCamera(25, 1, 0.1, 50)
  // Keep the lens on the laptop's centerline while looking down onto the keyboard.
  camera.position.set(0, 6.84, 11.45)
  camera.lookAt(0, 1.73, -0.28)
  const cameraDistance = Math.hypot(6.84 - 1.73, 11.45 + 0.28)

  scene.add(new AmbientLight(0xf8fbff, 0.94))
  scene.add(new HemisphereLight(0xf8fbff, 0x798391, 1.24))
  const keyLight = new DirectionalLight(0xfffbf4, 2.42)
  keyLight.position.set(-3.8, 6, 4.1)
  scene.add(keyLight)
  const fill = new DirectionalLight(0xf2f7ff, 1.38)
  fill.position.set(4.1, 4.2, 3.2)
  scene.add(fill)
  const rim = new DirectionalLight(0xd7e8fb, 1.05)
  rim.position.set(0, 4.5, -4)
  scene.add(rim)

  const laptop = new Group()
  scene.add(laptop)
  const aluminum = new MeshStandardMaterial({ color: 0xc0c5ce, metalness: 0.42, roughness: 0.36 })
  const trackpad = new MeshStandardMaterial({ color: 0xadb5bf, metalness: 0.3, roughness: 0.53 })
  const graphite = new MeshStandardMaterial({ color: 0x141922, roughness: 0.76 })
  const seam = new MeshStandardMaterial({ color: 0x657380, roughness: 0.65 })
  const trackpadEdge = new MeshStandardMaterial({ color: 0x87939e, roughness: 0.58 })
  const cameraGlass = new MeshBasicMaterial({ color: 0x344052 })
  const anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy())
  const display = createLaptopDisplay()

  function addShell(group: Group, material: Material, width: number, height: number, depth: number,
    radius: number, x: number, y: number, z: number) {
    const mesh = new Mesh(new RoundedBoxGeometry(width, height, depth, 2, radius), material)
    mesh.position.set(x, y, z)
    group.add(mesh)
  }

  addShell(laptop, seam, 6.15, 0.056, 3.62, 0.026, 0, 0.043, 0)
  addShell(laptop, aluminum, 6.24, 0.163, 3.7, 0.061, 0, 0.123, 0)
  addShell(laptop, graphite, 5.73, 0.13, 0.15, 0.055, 0, 0.186, -1.65)
  addShell(laptop, seam, 0.54, 0.031, 0.018, 0.008, 0, 0.155, 1.847)
  addShell(laptop, graphite, 5.36, 0.016, 1.74, 0.007, 0, 0.204, -0.57)
  addShell(laptop, trackpadEdge, 2.65, 0.012, 1.025, 0.005, 0, 0.205, 0.97)
  addShell(laptop, trackpad, 2.615, 0.013, 0.994, 0.006, 0, 0.211, 0.97)
  const legends = addKeyboard(laptop, anisotropy)
  addSpeakerGrilles(laptop, graphite)

  const lid = new Group()
  lid.position.set(0, 0.19, -1.68)
  lid.rotation.x = -0.11
  laptop.add(lid)
  addShell(lid, aluminum, 6.15, 3.72, 0.12, 0.057, 0, 1.86, 0)
  addShell(lid, graphite, 6.076, 3.646, 0.031, 0.014, 0, 1.86, 0.054)
  addShell(lid, cameraGlass, 0.067, 0.034, 0.018, 0.008, 0, 3.627, 0.066)
  const panel = new Mesh(new PlaneGeometry(5.93, 3.5), display.material)
  panel.position.set(0, 1.825, 0.073)
  lid.add(panel)

  const contact = canvasTexture(256, 256, ctx => {
    const gradient = ctx.createRadialGradient(128, 128, 18, 128, 128, 126)
    gradient.addColorStop(0, 'rgba(21, 41, 71, .34)')
    gradient.addColorStop(0.55, 'rgba(32, 52, 80, .17)')
    gradient.addColorStop(1, 'rgba(32, 52, 80, 0)')
    ctx.fillStyle = gradient
    ctx.fillRect(0, 0, 256, 256)
  })
  const shadow = new Mesh(new PlaneGeometry(7.05, 4.9), new MeshBasicMaterial({
    map: contact,
    transparent: true,
    depthWrite: false,
  }))
  shadow.rotation.x = -Math.PI / 2
  shadow.position.set(0, -0.038, 0.14)
  scene.add(shadow)

  let disposed = false
  let animationFrame = 0
  let arrivalStarted: number | null = null
  let revision = 0
  const textures = new Map<string, Promise<Texture>>()
  const loader = new TextureLoader()

  function draw() {
    if (!disposed) renderer.render(scene, camera)
  }

  function applyArrival(progress: number) {
    const easing = 1 - Math.pow(1 - progress, 2.8)
    const remaining = 1 - easing
    laptop.rotation.set(0.075 * remaining, -0.52 * remaining, 0.035 * remaining)
    laptop.position.set(-0.17 * remaining, -0.24 * remaining, 0)
    laptop.scale.setScalar(0.87 + 0.13 * easing)
    lid.rotation.x = -0.11 - 0.11 * remaining

    const illumination = Math.min(1, Math.max(0, (progress - 0.44) / 0.5))
    const brightness = 0.013 + 0.987 * illumination * illumination * (3 - 2 * illumination)
    display.setBrightness(brightness)
    shadow.material.opacity = 0.42 + 0.58 * easing
  }

  function tick(now: number) {
    animationFrame = 0
    if (arrivalStarted !== null) {
      const progress = Math.min(1, (now - arrivalStarted) / 1260)
      applyArrival(progress)
      if (progress === 1) arrivalStarted = null
    }
    const switching = display.advance(now)
    draw()
    if (arrivalStarted !== null || switching) requestFrame()
  }

  function requestFrame() {
    if (!animationFrame) animationFrame = requestAnimationFrame(tick)
  }

  function present(animate: boolean) {
    if (disposed) return
    if (animate) {
      arrivalStarted = performance.now()
      applyArrival(0)
      requestFrame()
    } else {
      arrivalStarted = null
      cancelAnimationFrame(animationFrame)
      animationFrame = 0
      display.finish()
      applyArrival(1)
    }
    draw()
  }

  function resize() {
    const { clientWidth, clientHeight } = canvas
    if (!clientWidth || !clientHeight) return
    const aspect = clientWidth / clientHeight
    const halfHeight = Math.max(2.9, 3.74 / aspect)
    camera.aspect = aspect
    camera.fov = 2 * Math.atan(halfHeight / cameraDistance) * 180 / Math.PI
    camera.updateProjectionMatrix()
    renderer.setSize(clientWidth, clientHeight, false)
    draw()
  }

  function handleContextLoss(event: Event) {
    event.preventDefault()
    onContextLost()
  }

  const sizeObserver = new ResizeObserver(resize)
  sizeObserver.observe(canvas)
  canvas.addEventListener('webglcontextlost', handleContextLoss)
  resize()

  return {
    present,
    async show(url, transition) {
      const id = ++revision
      let loading = textures.get(url)
      if (!loading) {
        loading = loader.loadAsync(url).then(texture => {
          texture.colorSpace = SRGBColorSpace
          texture.anisotropy = anisotropy
          return texture
        })
        textures.set(url, loading)
      }
      try {
        const texture = await loading
        if (disposed || id !== revision) return false
        if (display.show(texture, transition)) requestFrame()
        draw()
        return true
      } catch {
        textures.delete(url)
        return false
      }
    },
    dispose() {
      if (disposed) return
      disposed = true
      cancelAnimationFrame(animationFrame)
      sizeObserver.disconnect()
      canvas.removeEventListener('webglcontextlost', handleContextLoss)
      const materials = new Set<Material>()
      scene.traverse(object => {
        if (!(object instanceof Mesh)) return
        if (object instanceof InstancedMesh) object.dispose()
        object.geometry.dispose()
        materials.add(object.material as Material)
      })
      for (const material of materials) material.dispose()
      for (const pending of textures.values()) void pending.then(texture => texture.dispose(), () => {})
      contact.dispose()
      legends.dispose()
      renderer.dispose()
    },
  }
}
