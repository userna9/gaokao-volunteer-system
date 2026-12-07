import { createApp } from 'vue'
import App from './App.vue'
import { currentPath, readRoute } from './pageRoute'
import './style.css'
import './design-tokens.css'
// Cinematic Campus 首页：电影海报五幕结构（严禁改动首页视觉）
import './cinematic.css'
import './light-unified.css'
import './dark-theme.css'
import './ai-effects.css'
import './auth-refinement.css'
import './interactive-buttons.css'
import './input-focus.css'
import './research-workspace.css'
import './research-buttons.css'

async function mount() {
  const stylesheet = document.querySelector<HTMLLinkElement>('link[data-app-styles]')
  if (stylesheet) {
    // A failed stylesheet request can still leave an empty CSSStyleSheet on the link.
    const hasStyles = () => Boolean(stylesheet.sheet?.cssRules.length)
    if (!hasStyles()) {
      const loaded = await new Promise<boolean>(resolve => {
        stylesheet.addEventListener('load', () => resolve(hasStyles()), { once: true })
        stylesheet.addEventListener('error', () => resolve(false), { once: true })
      })
      if (!loaded) return
    }
    stylesheet.media = 'all'
  }
  if (document.querySelector('[data-start-page="home"]') && readRoute(currentPath()).view === 'home') {
    document.documentElement.setAttribute('data-home-first-paint', '')
  }
  createApp(App).mount('#app')
}

void mount()
