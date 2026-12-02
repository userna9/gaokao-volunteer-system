<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import GlassPanel from './GlassPanel.vue'
import ThinkingOrb from './ThinkingOrb.vue'
import LibraryDocumentPreview from './LibraryDocumentPreview.vue'
import MessageScroller from './ui/MessageScroller.vue'
import ChatBubble from './ui/ChatBubble.vue'
import AssistantAnswer from './ui/AssistantAnswer.vue'
import AnalysisTrace from './ui/AnalysisTrace.vue'
import { splitAdvisorAnswer, type AiSource, type AiToolActivity, type ChatMessage } from '../ai-types'
import { ApiError, authReady, currentUser, authRequest, authStream } from '../auth'

const props = withDefaults(defineProps<{ compact?: boolean }>(), { compact: false })
const inputId = computed(() => (props.compact ? 'assistant-question' : 'ai-question'))

const emit = defineEmits<{
  home: []
  navigate: [view: 'score-rank' | 'plan' | 'library' | 'schools' | 'login' | 'register']
}>()

type Conversation = { id: string; title: string; updated_at: string }

const question = ref('')
const input = ref<HTMLTextAreaElement | null>(null)
const messages = ref<ChatMessage[]>([])
const available = ref(false)
const checking = ref(true)
const busy = ref(false)
const progressMessage = ref('')
const webSearch = ref(false)
const deepThinking = ref(false)
const documentPreview = ref<InstanceType<typeof LibraryDocumentPreview> | null>(null)
const error = ref('')

const conversations = ref<Conversation[]>([])
const conversationId = ref('')
const historyOpen = ref(false)
const historyLoading = ref(false)
const deletingId = ref('')
const historyNotice = ref('')
const historyError = ref('')
const desktopNewChat = ref<HTMLButtonElement | null>(null)
const mobileNewChat = ref<HTMLButtonElement | null>(null)

let historySequence = 0
let listSequence = 0
let controller: AbortController | null = null
let sequence = 0

const log = ref<InstanceType<typeof MessageScroller> | null>(null)
const copiedMessage = ref(-1)

const awaitingAnswer = computed(() => busy.value && messages.value[messages.value.length - 1]?.role !== 'assistant')
const responses = computed(() => messages.value.map((message, index) =>
  message.role === 'assistant'
    ? splitAdvisorAnswer(message.content, busy.value && index === messages.value.length - 1)
    : undefined,
))

const statusText = computed(() =>
  checking.value ? '正在连接服务' : available.value ? 'DeepSeek V4.1 Flash' : '服务暂不可用',
)

const examples = [
  { label: '对比院校', text: '帮我对比电子科技大学和西安电子科技大学，重点看两校的电子信息类专业和所在城市。' },
  { label: '核查选科', text: '我是广东 2025 年物理类考生，再选化学和地理。请核查华南理工大学的专业组有哪些符合我的选科。' },
  { label: '查阅原始资料', text: '请查找高考资料库里广东 2026 年物理类的一分一段表，给我可以打开的原件。' },
  { label: '回看投档', text: '请对比广东物理类 2025 年和 2026 年华南理工大学的投档记录，注明专业组和数据口径。' },
]

const quickTools: {
  key: 'score-rank' | 'plan' | 'schools' | 'library'
  title: string
  desc: string
}[] = [
  { key: 'score-rank', title: '一分一段分布', desc: '核查分数对应省内累计位次' },
  { key: 'plan', title: '冲稳保位次参考', desc: '对照历史专业组投档区间' },
  { key: 'schools', title: '全国院校库', desc: '检索办学层次、地区与专业' },
  { key: 'library', title: '高考原始资料库', desc: '查阅招生计划、投档表和专业目录' },
]

function archiveLink(url: string) {
  return /^\/api\/library\/documents\/([a-f0-9]{24})\/file(?:#page=([1-9]\d{0,4}))?$/.exec(url)
}

function openSource(event: MouseEvent, source: AiSource) {
  const match = archiveLink(source.url)
  const preview = documentPreview.value
  if (!match || !preview || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return
  event.preventDefault()
  void preview.open(match[1]!, match[2] ? Number(match[2]) : undefined)
}

function sourceHref(source: AiSource) {
  if (source.url.startsWith('#') || archiveLink(source.url)) return source.url
  if (source.kind !== 'web' && source.kind !== 'file') return undefined
  try {
    const url = new URL(source.url)
    if ((url.protocol === 'https:' || url.protocol === 'http:') && !url.username && !url.password) {
      return url.href
    }
  } catch { /* A malformed source remains a text label. */ }
  return undefined
}

function downloadSources(sources: AiSource[]) {
  const lines = sources.flatMap(source => {
    const href = sourceHref(source)
    if (!href) return []
    return [`[${source.id}] ${source.title}`, new URL(href, window.location.href).href, source.note, '']
  })
  const blob = new Blob(['\ufeff', '海峡志愿 · 检索资料清单\r\n\r\n', lines.join('\r\n')], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = '海峡志愿-检索资料清单.txt'
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

async function selectExample(text: string) {
  if (!authReady.value || !currentUser.value) return
  question.value = text
  await nextTick()
  input.value?.focus()
}

async function scrollLog(force = false) {
  await nextTick()
  await log.value?.scrollToLatest(force)
}
async function copyAnswer(event: MouseEvent, index: number) {
  const text = (event.currentTarget as HTMLElement).closest('.chat-bubble-row')?.querySelector<HTMLElement>('.ai-answer')?.innerText.trim()
  if (!text) return
  try { await navigator.clipboard.writeText(text); copiedMessage.value = index }
  catch { error.value = '复制失败，请手动选择回答文字复制' }
}

async function refreshConversations() {
  if (!currentUser.value) return
  const user = currentUser.value.id
  const requestId = ++listSequence
  const result = await authRequest('/api/ai/conversations')
  if (requestId === listSequence && currentUser.value?.id === user) conversations.value = result.items
}

async function removeConversation(item: Conversation, event: MouseEvent) {
  if (busy.value || historyLoading.value || deletingId.value || !currentUser.value) return
  if (!window.confirm(`删除「${item.title}」？此对话中的消息将无法恢复。`)) return
  const user = currentUser.value.id
  const button = event.currentTarget as HTMLButtonElement
  const row = button.parentElement
  const neighbor = row?.nextElementSibling ?? row?.previousElementSibling
  const nextButton = neighbor?.querySelector<HTMLButtonElement>('.history-item')
  const fallback = button.closest('.stage-history-drawer') ? mobileNewChat : desktopNewChat
  deletingId.value = item.id
  historyNotice.value = ''
  historyError.value = ''

  let removed = false
  try {
    await authRequest('/api/ai/conversations/' + item.id, 'DELETE', undefined, true)
    removed = true
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) removed = true
    else if (currentUser.value?.id === user) historyError.value = e instanceof Error ? e.message : '删除失败，请重试'
  } finally {
    if (currentUser.value?.id === user) deletingId.value = ''
  }

  if (!removed || currentUser.value?.id !== user) return
  listSequence++
  conversations.value = conversations.value.filter(entry => entry.id !== item.id)
  if (conversationId.value === item.id) {
    conversationId.value = ''
    messages.value = []
    copiedMessage.value = -1
    error.value = ''
  }
  historyNotice.value = '已删除对话'
  await nextTick()
  if (currentUser.value?.id !== user) return
  if (document.activeElement === document.body) {
    const target = nextButton?.isConnected ? nextButton : fallback.value
    target?.focus({ preventScroll: true })
  }
  void refreshConversations().catch(() => {})
}

async function selectConversation(id: string) {
  if (busy.value || deletingId.value || !currentUser.value) return
  const requestId = ++historySequence
  const user = currentUser.value.id
  historyLoading.value = true
  error.value = ''
  try {
    const result = await authRequest('/api/ai/conversations/' + id)
    if (requestId !== historySequence || currentUser.value?.id !== user) return
    conversationId.value = id
    messages.value = result.messages
    historyOpen.value = false
    copiedMessage.value = -1
    void scrollLog(true)
  } catch (e) {
    if (requestId === historySequence) {
      error.value = e instanceof Error ? e.message : '无法读取对话记录。'
    }
  } finally {
    if (requestId === historySequence) historyLoading.value = false
  }
}

async function loadHistory() {
  if (!currentUser.value) return
  const requestId = ++historySequence
  const user = currentUser.value.id
  historyLoading.value = true
  try {
    await refreshConversations()
    if (requestId !== historySequence || currentUser.value?.id !== user) return
    const latest = conversations.value[0]
    if (latest) await selectConversation(latest.id)
  } catch (e) {
    if (requestId === historySequence) {
      error.value = e instanceof Error ? e.message : '无法读取对话记录。'
    }
  } finally {
    if (requestId === historySequence) historyLoading.value = false
  }
}

async function toggleHistory() {
  historyOpen.value = !historyOpen.value
  if (historyOpen.value) {
    try {
      await refreshConversations()
    } catch (e) {
      error.value = e instanceof Error ? e.message : '无法读取对话记录。'
    }
  }
}

async function send() {
  if (busy.value || historyLoading.value || deletingId.value || !authReady.value) return
  if (!currentUser.value) {
    emit('navigate', 'login')
    return
  }
  if (!available.value) return
  const text = question.value.trim()
  if (!text) return

  if (messages.value[messages.value.length - 1]?.incomplete) {
    messages.value.splice(-2)
  }

  const id = ++sequence
  controller = new AbortController()
  busy.value = true
  progressMessage.value = '正在分析问题'
  error.value = ''
  question.value = ''
  let userAdded = false

  try {
    if (!conversationId.value) {
      const created = await authRequest('/api/ai/conversations', 'POST', {}, true, controller.signal)
      if (id !== sequence) return
      conversationId.value = created.id
    }

    messages.value.push({ role: 'user', content: text })
    userAdded = true
    void scrollLog(true)

    const response = await authStream(
      { message: text, web_search: webSearch.value, deep_thinking: deepThinking.value },
      controller.signal,
      '/api/ai/conversations/' + conversationId.value + '/stream',
    )
    const reader = response.body!.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let finished = false
    let assistantIndex = -1

    function assistant() {
      if (assistantIndex < 0) {
        assistantIndex = messages.value.length
        messages.value.push({ role: 'assistant', content: '' })
      }
      return messages.value[assistantIndex]!
    }

    try {
      while (!finished) {
        const chunk = await reader.read()
        buffer += decoder.decode(chunk.value, { stream: !chunk.done })
        if (buffer.length > 2_000_000) throw new Error('AI 回答过长，请缩小问题范围。')

        let boundary: RegExpExecArray | null
        while ((boundary = /\r?\n\r?\n/.exec(buffer))) {
          const frame = buffer.slice(0, boundary.index)
          buffer = buffer.slice(boundary.index + boundary[0].length)
          const data = frame
            .split(/\r?\n/)
            .filter(line => line.startsWith('data:'))
            .map(line => line.slice(5).trim())
            .join('\n')
          if (!data) continue

          const event = JSON.parse(data)
          if (id !== sequence) return

          if (event.type === 'progress' && typeof event.message === 'string') {
            progressMessage.value = event.message
          } else if (event.type === 'tool' && event.activity) {
            const activity: AiToolActivity = event.activity
            const turn = assistant()
            const trace = turn.trace ?? (turn.trace = [])
            const position = trace.findIndex(item => item.id === activity.id)
            if (position < 0) trace.push(activity)
            else trace[position] = activity
            void scrollLog()
          } else if (event.type === 'delta' && typeof event.text === 'string' && event.text) {
            assistant().content += event.text
            void scrollLog()
          } else if (event.type === 'error') {
            throw new Error(event.message || 'AI 回答中断，请重试。')
          } else if (event.type === 'done') {
            const turn = messages.value[assistantIndex]
            if (!turn?.content.trim()) throw new Error('AI 暂未生成回答，请重试。')
            turn.sources = event.sources
            turn.steps = event.steps
            if (Array.isArray(event.trace)) turn.trace = event.trace
            void scrollLog()
            turn.truncated = event.truncated
            finished = true
            void refreshConversations().catch(() => {})
          }
        }
        if (chunk.done && !finished) throw new Error('AI 回答中断，请重试。')
      }
    } finally {
      reader.releaseLock()
    }
  } catch (e) {
    if (id === sequence && !(e instanceof DOMException && e.name === 'AbortError')) {
      const last = messages.value[messages.value.length - 1]
      if (userAdded && last?.role === 'assistant') {
        last.incomplete = true
        for (const activity of last.trace ?? []) {
          if (activity.status === 'running') activity.status = 'interrupted'
        }
      } else {
        if (userAdded) messages.value.pop()
        question.value = text
      }
      error.value = e instanceof Error ? e.message : '分析暂未完成，请重试。'
    }
  } finally {
    if (id === sequence) busy.value = false
  }
}

function clear() {
  if (!busy.value && !deletingId.value) {
    historySequence++
    historyLoading.value = false
    conversationId.value = ''
    copiedMessage.value = -1
    messages.value = []
    error.value = ''
    question.value = ''
    historyOpen.value = false
  }
}

watch(
  () => currentUser.value?.id,
  () => {
    sequence++
    historySequence++
    listSequence++
    controller?.abort()
    busy.value = false
    messages.value = []
    conversations.value = []
    conversationId.value = ''
    error.value = ''
    question.value = ''
    historyOpen.value = false
    historyLoading.value = false
    deletingId.value = ''
    historyNotice.value = ''
    historyError.value = ''
    if (currentUser.value) void loadHistory()
  },
)

onMounted(async () => {
  try {
    const response = await fetch('/api/ai/status')
    if (response.ok) available.value = (await response.json()).available === true
  } catch {
    available.value = false
  } finally {
    checking.value = false
  }
  if (currentUser.value) void loadHistory()
})

onBeforeUnmount(() => {
  sequence++
  historySequence++
  listSequence++
  controller?.abort()
})
</script>

<template>
  <section class="ai-workbench" :class="{ 'is-compact': compact }" aria-label="AI 智能规划工作台">
    <!-- 背景环境光（仅在独立页面展示） -->
    <div v-if="!compact" class="ai-ambient" aria-hidden="true">
      <span class="orb orb-blue"></span>
      <span class="orb orb-violet"></span>
    </div>

    <div class="ai-shell">
      <!-- 01 · 左侧：历史会话侧栏（桌面端独立工作台常驻） -->
      <aside v-if="!compact" class="ai-rail-left" aria-label="对话记录与状态">
        <div class="rail-top">
          <div class="rail-brand">
            <span class="rail-eyebrow">AI 志愿规划</span>
            <strong>对话工作空间</strong>
          </div>
          <button
            ref="desktopNewChat"
            type="button"
            class="new-chat-primary button-ai"
            :disabled="busy || historyLoading || Boolean(deletingId) || !currentUser"
            @click="clear"
          >
            <span aria-hidden="true">＋</span> 新建对话
          </button>
        </div>

        <div class="model-status-pill" :class="{ 'is-ready': available, 'is-checking': checking }">
          <i aria-hidden="true"></i>
          <span>{{ statusText }}</span>
        </div>

        <div class="history-section">
          <div class="history-heading">
            <span>历史会话</span>
            <span v-if="currentUser && conversations.length" class="ds-tabular">{{ conversations.length }}</span>
          </div>

          <div v-if="!currentUser" class="history-guest-hint">
            <p>登录账号后，你的多轮咨询记录将自动保存在云端，方便随时回看对比。</p>
          </div>

          <template v-else>
            <div v-if="conversations.length" class="history-scroll">
              <div v-for="item in conversations" :key="item.id" class="history-row">
                <button type="button" class="history-item" :class="{ 'is-active': item.id === conversationId }"
                  :disabled="busy || historyLoading || Boolean(deletingId)" @click="selectConversation(item.id)">
                  <span class="history-title">{{ item.title }}</span>
                </button>
                <button type="button" class="history-delete" :aria-label="`删除对话：${item.title}`"
                  :disabled="busy || historyLoading || Boolean(deletingId)" @click="removeConversation(item, $event)">
                  {{ deletingId === item.id ? '删除中' : '删除' }}
                </button>
              </div>
            </div>
            <p v-else class="history-empty">暂无已保存的对话记录</p>
            <p v-if="historyError" class="history-feedback is-error" role="alert">{{ historyError }}</p>
            <p v-else-if="historyNotice" class="history-feedback" role="status">{{ historyNotice }}</p>
          </template>
        </div>

        <div class="rail-footer">
          <a href="/" class="back-home-link" @click.prevent="emit('home')">
            ← 返回海峡志愿首页
          </a>
        </div>
      </aside>

      <!-- 02 · 中间：主对话工作区（高对比度清晰阅读区 + Liquid Glass 输入台） -->
      <main class="ai-center-stage">
        <header class="stage-header">
          <div class="assistant-identity" :class="{ 'is-working': busy }">
            <span class="assistant-glyph" aria-hidden="true">✦</span>
            <div class="identity-copy">
              <strong>高考志愿分析助手</strong>
              <span>核查选科、对照投档记录、比较院校与专业</span>
            </div>
          </div>

          <!-- 移动端或悬浮窗模式下的历史/新建快捷按钮 -->
          <div v-if="currentUser" class="stage-mobile-actions" :class="{ 'is-always-shown': compact }">
            <button
              type="button"
              class="stage-chip-btn"
              :disabled="busy"
              :aria-expanded="historyOpen"
              @click="toggleHistory"
            >
              历史对话
            </button>
            <button
              ref="mobileNewChat"
              type="button"
              class="stage-chip-btn"
              :disabled="busy || historyLoading || Boolean(deletingId)"
              @click="clear"
            >
              ＋ 新对话
            </button>
          </div>
          <span v-else-if="compact" class="stage-status-mini" :class="{ 'is-ready': available }">
            <i aria-hidden="true"></i>{{ statusText }}
          </span>
        </header>

        <!-- 移动端 / 悬浮窗折叠历史面板 -->
        <div v-if="currentUser && historyOpen" class="stage-history-drawer" aria-label="历史对话列表">
          <div v-for="item in conversations" :key="item.id" class="history-row">
            <button type="button" class="history-item" :class="{ 'is-active': item.id === conversationId }"
              :disabled="busy || historyLoading || Boolean(deletingId)" @click="selectConversation(item.id)">
              <span class="history-title">{{ item.title }}</span>
            </button>
            <button type="button" class="history-delete" :aria-label="`删除对话：${item.title}`"
              :disabled="busy || historyLoading || Boolean(deletingId)" @click="removeConversation(item, $event)">
              {{ deletingId === item.id ? '删除中' : '删除' }}
            </button>
          </div>
          <p v-if="!conversations.length">还没有保存的对话记录</p>
          <p v-if="historyError" class="history-feedback is-error" role="alert">{{ historyError }}</p>
          <p v-else-if="historyNotice" class="history-feedback" role="status">{{ historyNotice }}</p>
        </div>

        <!-- 状态 1：确认鉴权中 -->
        <div v-if="!authReady" class="stage-state" role="status">
          <span class="pulse-ring" aria-hidden="true"></span>
          <p>正在确认登录状态…</p>
        </div>

        <!-- 状态 2：未登录引导门禁 -->
        <div v-else-if="!currentUser" class="stage-login-gate">
          <div class="gate-card">
            <div class="gate-orb" aria-hidden="true">✦</div>
            <h2>登录后开启 AI 志愿规划台</h2>
            <p>
              登录账号后即可与智能助手多轮探讨院校定位、相近专业差异与冲稳保梯度思路，并自动保存完整对话依据。
            </p>
            <div class="gate-actions">
              <button type="button" class="gate-primary-btn" @click="emit('navigate', 'login')">
                登录账号使用 AI
              </button>
              <span class="gate-register">
                还没有账号？
                <a href="/register/?next=ai" @click.prevent="emit('navigate', 'register')">立即免费注册</a>
              </span>
            </div>
          </div>
        </div>

        <!-- 状态 3：加载历史记录中 -->
        <div v-else-if="historyLoading" class="stage-state" role="status">
          <span class="pulse-ring" aria-hidden="true"></span>
          <p>正在读取对话记录…</p>
        </div>

        <!-- 状态 4：空对话欢迎屏 + 预设提示词 -->
        <div v-else-if="!messages.length && !busy" class="stage-welcome">
          <div class="welcome-hero">
            <div class="welcome-badge" aria-hidden="true">✦</div>
            <h1>你想查清哪一个志愿选择？</h1>
            <p>输入目标院校、专业或报考条件。核查选科与录取数据时，请注明生源省份、年份和科类。</p>
          </div>

        </div>

        <MessageScroller v-else ref="log" :messages="messages" :reset-key="conversationId">
          <template #default="{ message, index }">
            <ChatBubble :role="message.role" :avatar-src="currentUser?.avatar_url" :fallback="Array.from(currentUser?.nickname || currentUser?.username || '你')[0]" :label="message.role === 'user' ? (currentUser?.nickname || '你') : '志愿探索助手'" :streaming="busy && index === messages.length - 1 && Boolean(responses[index]?.answer)">
              <template v-if="message.role === 'assistant'">
                <AnalysisTrace
                  v-if="message.trace?.length || message.steps?.length || responses[index]?.summary"
                  :activities="message.trace" :steps="message.steps" :summary="responses[index]?.summary"
                  :active="busy && index === messages.length - 1" :progress="progressMessage" />
                <AssistantAnswer v-if="responses[index]?.answer" :content="responses[index]!.answer"
                  :partial="Boolean(message.incomplete || message.truncated || (busy && index === messages.length - 1))" />
              </template>
              <p v-else class="turn-text">{{ message.content }}</p>
              <p v-if="message.truncated" class="turn-cutoff">本次回答已达到单次长度上限，你可以继续追问具体细节</p>
              <p v-if="message.incomplete" class="turn-cutoff">回答已中断，可以重新提问</p>
              <details v-if="message.sources?.length" class="turn-sources" :open="message.sources.some(source => Boolean(source.kind))">
                <summary><span>本次检索依据 · {{ message.sources.length }} 项来源</span></summary>
                <div class="sources-list">
                  <div v-for="source in message.sources" :key="source.id" class="source-item" :class="{ 'is-archive': archiveLink(source.url) }">
                    <span v-if="archiveLink(source.url)" class="source-file-label" aria-hidden="true">
                      <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M6 3h8l4 4v14H6z"/><path d="M14 3v5h4M9 12h6m-6 4h6"/></svg>
                    </span>
                    <div class="source-copy">
                      <span v-if="source.kind === 'file' || archiveLink(source.url)" class="source-kind">原始资料</span>
                      <span v-else-if="source.kind === 'web'" class="source-kind">网页</span>
                      <a v-if="sourceHref(source)" :href="sourceHref(source)"
                        :target="source.url.startsWith('#') ? undefined : '_blank'"
                        rel="noopener noreferrer" @click="openSource($event, source)"
                      ><span>[{{ source.id }}] {{ source.title }}</span><span v-if="archiveLink(source.url)" class="source-preview">预览 ↗</span></a>
                      <span v-else>[{{ source.id }}] {{ source.title }}</span>
                      <small v-if="source.note">{{ source.note }}</small>
                    </div>
                  </div>
                  <button type="button" class="source-export" @click="downloadSources(message.sources)">下载资料清单（TXT）</button>
                </div>
              </details>
              <template v-if="responses[index]?.answer && !(busy && index === messages.length - 1)" #actions>
                <button type="button" class="bubble-copy" :aria-label="copiedMessage === index ? '已复制回答' : '复制回答'" @click="copyAnswer($event, index)">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/></svg>
                  {{ copiedMessage === index ? '已复制' : '复制' }}
                </button>
              </template>
            </ChatBubble>
          </template>
          <template #footer>
            <Transition name="thinking-reveal"><ThinkingOrb v-if="awaitingAnswer" :message="progressMessage" /></Transition>
          </template>
        </MessageScroller>

        <!-- 底部 Liquid Glass 输入工作台 -->
        <form v-if="authReady && currentUser" class="stage-composer-zone" :class="{ 'is-thinking': busy }" @submit.prevent="send">
          <div v-if="!messages.length && !historyLoading && !busy" class="prompt-suggestions" role="group" aria-label="快捷提问">
            <button
              v-for="example in examples"
              :key="example.label"
              type="button"
              :title="example.text"
              @click="selectExample(example.text)"
            ><span aria-hidden="true">✦</span>{{ example.label }}</button>
          </div>
          <p v-if="error" class="composer-error" role="alert">{{ error }}</p>

          <label class="sr-only" :for="inputId">输入你的问题</label>
          <GlassPanel tone="light" padding="none" interactive class="composer-glass">
            <span class="composer-light-beam" aria-hidden="true"></span>
            <span class="composer-spark" aria-hidden="true">✧</span>
            <textarea
              :id="inputId"
              ref="input"
              v-model="question"
              :disabled="busy"
              maxlength="2000"
              :rows="2"
              placeholder="输入你想了解的院校、专业对比或志愿梯度问题…"
              @keydown.ctrl.enter.prevent="send"
            />
            <div class="composer-toolbar">
              <div class="composer-options">
                <label class="composer-option">
                  <input v-model="deepThinking" type="checkbox" :disabled="busy">
                  <span>深度思考</span>
                </label>
                <label class="composer-option">
                  <input v-model="webSearch" type="checkbox" :disabled="busy">
                  <span>联网检索</span>
                </label>
              </div>
              <span class="composer-hint ds-tabular">
                {{ question.length }}/2000 · Ctrl + Enter 发送
              </span>
              <button
                type="submit"
                class="composer-send-btn button-ai"
                :disabled="busy || historyLoading || Boolean(deletingId) || checking || !authReady || !available || !question.trim()"
              >
                <span class="send-label">{{ busy ? '分析中' : '发送' }}</span>
                <span class="button-ai-icon" aria-hidden="true">↑</span>
              </button>
            </div>
          </GlassPanel>

          <p v-if="!checking && !available" class="composer-footnote is-warn">
            AI 服务当前暂不可用，请检查后端模型配置或稍后刷新重试。
          </p>
          <p v-else class="composer-footnote">
            完整对话保存在当前账号。提问和相关资料片段会发送至 DeepSeek，开启联网检索时也会发送搜索词。
          </p>
        </form>
      </main>

      <!-- 03 · 右侧：辅助数据联动与核验面板（桌面端独立工作台常驻） -->
      <aside v-if="!compact" class="ai-rail-right" aria-label="数据查询与核验指南">
        <div class="right-card">
          <span class="rail-eyebrow">DATA TOOLS</span>
          <h2>先查权威基准数据</h2>
          <p>与 AI 讨论前后，可随时联动核查站内结构化工具：</p>

          <div class="tool-links">
            <a
              v-for="tool in quickTools"
              :key="tool.key"
              :href="`/${tool.key}/`"
              class="tool-link-item"
              @click.prevent="emit('navigate', tool.key)"
            >
              <div class="tool-copy">
                <strong>{{ tool.title }}</strong>
                <small>{{ tool.desc }}</small>
              </div>
              <span class="tool-arrow" aria-hidden="true">→</span>
            </a>
          </div>
        </div>

        <div class="right-card is-subtle">
          <span class="rail-eyebrow">GROUNDING POLICY</span>
          <h3>关于查询依据与填报边界</h3>
          <p>
            助手可以在一次分析中对照院校、选科要求与历史投档，引用的资料可在回答下方打开。
          </p>
          <p>
            历史数据存在大小年与选科调整波动，正式填报请务必以考生所在省教育考试院当年公布的《招生计划》与高校《招生章程》为准。
          </p>
        </div>
      </aside>
    </div>
    <LibraryDocumentPreview ref="documentPreview" />
  </section>
</template>

<style scoped>
.ai-workbench {
  position: relative;
  isolation: isolate;
  flex: 1;
  min-height: calc(100svh - var(--ds-nav-h));
  background: #05070C;
  color: #F1F5F9;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.ai-ambient {
  position: absolute;
  inset: 0;
  z-index: -1;
  pointer-events: none;
  overflow: hidden;
}

.orb {
  position: absolute;
  border-radius: 50%;
  filter: blur(110px);
  opacity: 0.36;
}

.orb-blue {
  width: 520px;
  height: 520px;
  top: -180px;
  left: 16%;
  background: radial-gradient(circle, rgba(37, 99, 235, 0.52), transparent 70%);
}

.orb-violet {
  width: 460px;
  height: 460px;
  bottom: -160px;
  right: 8%;
  background: radial-gradient(circle, rgba(124, 92, 255, 0.42), transparent 70%);
}

.ai-shell {
  width: min(1480px, calc(100% - 40px));
  height: calc(100svh - var(--ds-nav-h));
  margin-inline: auto;
  padding-block: 18px;
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr) 284px;
  gap: 18px;
  min-height: 0;
}

/* ── 左侧历史会话栏 ── */
.ai-rail-left {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 18px;
  background: rgba(11, 18, 32, 0.86);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: var(--ds-r-md);
  min-height: 0;
}

.rail-top {
  display: grid;
  gap: 14px;
}

.rail-brand {
  display: grid;
  gap: 3px;
}

.rail-eyebrow {
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.12em;
  color: #6FA8FF;
}

.rail-brand strong {
  font-size: 16px;
  font-weight: 700;
  color: #FFFFFF;
}

.new-chat-primary {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  height: 42px;
  border-radius: 12px;
  border: 1px solid rgba(111, 168, 255, 0.35);
  background: linear-gradient(135deg, rgba(37, 99, 235, 0.92), rgba(99, 102, 241, 0.88));
  color: #FFFFFF;
  font-size: 13.5px;
  font-weight: 600;
  box-shadow: 0 8px 22px rgba(37, 99, 235, 0.28);
  transition: filter 160ms ease, transform 160ms ease;
}

.new-chat-primary:hover:not(:disabled) {
  filter: brightness(1.08);
}

.new-chat-primary:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.model-status-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.07);
  font-size: 12px;
  color: rgba(226, 232, 240, 0.72);
}

.model-status-pill i {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #64748B;
  flex-shrink: 0;
}

.model-status-pill.is-checking i {
  background: #F59E0B;
}

.model-status-pill.is-ready {
  color: #D1FAE5;
  border-color: rgba(16, 185, 129, 0.24);
  background: rgba(16, 185, 129, 0.08);
}

.model-status-pill.is-ready i {
  background: #10B981;
  box-shadow: 0 0 8px rgba(16, 185, 129, 0.8);
}

.history-section {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 6px;
  border-top: 1px solid rgba(255, 255, 255, 0.07);
}

.history-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11.5px;
  font-weight: 600;
  color: rgba(148, 163, 184, 0.85);
  padding: 0 4px;
}

.history-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 4px;
  scrollbar-width: thin;
}

.history-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: stretch;
  gap: 4px;
}

.history-item {
  min-width: 0;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid transparent;
  background: transparent;
  color: rgba(226, 232, 240, 0.78);
  font-size: 13px;
  text-align: left;
  transition: background 150ms ease, color 150ms ease, border-color 150ms ease;
}

.history-item:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.06);
  color: #FFFFFF;
}

.history-item.is-active {
  background: rgba(59, 130, 246, 0.16);
  border-color: rgba(96, 165, 250, 0.30);
  color: #FFFFFF;
  font-weight: 600;
}

.history-title {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.history-delete {
  min-width: 44px;
  min-height: 44px;
  padding-inline: 6px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--history-delete-color, #a52642);
  font-size: 12px;
  white-space: nowrap;
  transition: background 150ms ease;
}

.history-delete:hover:not(:disabled) {
  background: var(--history-delete-hover, #a5264217);
}

.history-delete:focus-visible,
.history-item:focus-visible {
  outline: 2px solid currentColor;
  outline-offset: -2px;
}

.history-delete:disabled {
  opacity: .55;
}

.history-feedback {
  margin: 2px 4px;
  font-size: 12px;
  color: var(--ds-muted, #475569);
}

.history-feedback.is-error {
  color: var(--history-delete-color, #a52642);
}

:global(html[data-user-theme="dark"]) .ai-workbench {
  --history-delete-color: #ffadbd;
  --history-delete-hover: #ffadbd24;
}

.history-guest-hint,
.history-empty {
  margin: 4px 0 0;
  padding: 12px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.03);
  color: rgba(148, 163, 184, 0.78);
  font-size: 12px;
  line-height: 1.65;
}

.history-guest-hint p {
  margin: 0;
}

.rail-footer {
  padding-top: 10px;
  border-top: 1px solid rgba(255, 255, 255, 0.07);
}

.back-home-link {
  display: inline-flex;
  align-items: center;
  font-size: 12.5px;
  color: rgba(148, 163, 184, 0.85);
  text-decoration: none;
}

.back-home-link:hover {
  color: #FFFFFF;
}

/* ── 中间核心对话区（保持清晰高对比度阅读体验） ── */
.ai-center-stage {
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
  background: #0B1220;
  border: 1px solid rgba(255, 255, 255, 0.09);
  border-radius: var(--ds-r-md);
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45);
  overflow: hidden;
}

.stage-header {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 15px 22px;
  background: rgba(15, 23, 42, 0.85);
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.assistant-identity {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.assistant-glyph {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  flex-shrink: 0;
  border-radius: 11px;
  background: linear-gradient(135deg, #2563EB, #7C5CFF);
  color: #FFFFFF;
  font-size: 18px;
  box-shadow: 0 6px 18px rgba(59, 130, 246, 0.35);
}

.identity-copy {
  display: grid;
  gap: 2px;
  min-width: 0;
}

.identity-copy strong {
  font-size: 14.5px;
  font-weight: 700;
  color: #FFFFFF;
}

.identity-copy span {
  font-size: 12px;
  color: rgba(148, 163, 184, 0.82);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.stage-mobile-actions {
  display: none;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.stage-mobile-actions.is-always-shown {
  display: flex;
}

.stage-chip-btn {
  height: 32px;
  padding: 0 11px;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  background: rgba(255, 255, 255, 0.06);
  color: #E2E8F0;
  font-size: 12px;
  font-weight: 500;
}

.stage-chip-btn:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.12);
}

.stage-status-mini {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  color: rgba(148, 163, 184, 0.85);
}
.stage-status-mini i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #64748B;
}
.stage-status-mini.is-ready i {
  background: #10B981;
}

.stage-history-drawer {
  flex: none;
  max-height: 190px;
  overflow-y: auto;
  padding: 10px 16px;
  background: #080E1A;
  border-bottom: 1px solid rgba(255, 255, 255, 0.09);
  display: grid;
  gap: 4px;
}

.stage-history-drawer .history-item {
  width: 100%;
  padding: 9px 12px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: rgba(226, 232, 240, 0.82);
  font-size: 12.5px;
  text-align: left;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.stage-history-drawer .history-item:hover:not(:disabled),
.stage-history-drawer .history-item.is-active {
  background: rgba(59, 130, 246, 0.18);
  color: #FFFFFF;
}

.stage-history-drawer p:not(.history-feedback) {
  margin: 6px;
  font-size: 12px;
  color: rgba(148, 163, 184, 0.75);
}

.stage-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 14px;
  color: rgba(148, 163, 184, 0.88);
  font-size: 14px;
}

.pulse-ring {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  border: 2.5px solid rgba(111, 168, 255, 0.25);
  border-top-color: #6FA8FF;
  animation: ai-spin 0.8s linear infinite;
}

@keyframes ai-spin {
  to { transform: rotate(360deg); }
}

/* 登录门禁 */
.stage-login-gate {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: grid;
  place-items: center;
  padding: 28px 24px;
}

.gate-card {
  max-width: 440px;
  text-align: center;
  padding: 36px 32px;
  border-radius: 20px;
  background: rgba(15, 23, 42, 0.72);
  border: 1px solid rgba(255, 255, 255, 0.10);
}

.gate-orb {
  width: 56px;
  height: 56px;
  margin: 0 auto 18px;
  border-radius: 18px;
  display: grid;
  place-items: center;
  font-size: 24px;
  color: #FFFFFF;
  background: linear-gradient(135deg, #2563EB, #7C5CFF);
  box-shadow: 0 12px 30px rgba(59, 130, 246, 0.35);
}

.gate-card h2 {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
  color: #FFFFFF;
}

.gate-card p {
  margin: 12px 0 24px;
  font-size: 13.5px;
  line-height: 1.75;
  color: rgba(226, 232, 240, 0.72);
}

.gate-actions {
  display: grid;
  gap: 14px;
  justify-items: center;
}

.gate-primary-btn {
  height: 44px;
  padding: 0 28px;
  border: 0;
  border-radius: 12px;
  background: linear-gradient(135deg, #2563EB, #6366F1);
  color: #FFFFFF;
  font-size: 14px;
  font-weight: 600;
  box-shadow: 0 8px 24px rgba(37, 99, 235, 0.36);
}

.gate-primary-btn:hover {
  filter: brightness(1.08);
}

.gate-register {
  font-size: 12.5px;
  color: rgba(148, 163, 184, 0.85);
}

.gate-register a {
  color: #6FA8FF;
  text-decoration: none;
  margin-left: 4px;
}

.gate-register a:hover {
  text-decoration: underline;
}

/* 欢迎页与预设卡片 */
.stage-welcome {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 36px 32px 24px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  max-width: 780px;
  width: 100%;
  margin-inline: auto;
}

.welcome-hero {
  text-align: center;
  margin-bottom: 30px;
}

.welcome-badge {
  width: 52px;
  height: 52px;
  margin: 0 auto 16px;
  border-radius: 16px;
  display: grid;
  place-items: center;
  font-size: 22px;
  color: #93C5FD;
  background: rgba(59, 130, 246, 0.14);
  border: 1px solid rgba(111, 168, 255, 0.28);
}

.welcome-hero h1 {
  margin: 0;
  font-size: clamp(22px, 2.4vw, 28px);
  font-weight: 700;
  letter-spacing: -0.02em;
  color: #FFFFFF;
}

.welcome-hero p {
  margin: 10px auto 0;
  max-width: 52ch;
  font-size: 13.5px;
  line-height: 1.7;
  color: rgba(226, 232, 240, 0.68);
}

.prompt-suggestions {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-bottom: 10px;
}
.prompt-suggestions button {
  min-height: 37px;
  border: 1px solid var(--ds-brand-border);
  padding: 4px 12px;
  border-radius: 999px;
  background: var(--ds-surface);
  color: var(--ds-ink-2);
  font: inherit;
  font-size: 12px;
  cursor: pointer;
}
.prompt-suggestions button span { margin-right: 6px; color: var(--ds-brand); }
.prompt-suggestions button:hover { background: var(--ds-brand-soft); color: var(--ds-brand); }
@media (pointer: coarse) { .prompt-suggestions button { min-height: 44px; } }

/* 对话阅读区（无模糊干扰，高可读性排版） */
.stage-chat-log {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 24px 28px;
  display: flex;
  flex-direction: column;
  gap: 20px;
  scrollbar-width: thin;
}

.chat-turn {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-width: 88%;
}

.chat-turn.is-user {
  align-self: flex-end;
  align-items: flex-end;
}

.chat-turn.is-assistant {
  align-self: flex-start;
  max-width: 94%;
}

.turn-role {
  font-size: 11.5px;
  font-weight: 600;
  color: rgba(148, 163, 184, 0.85);
  padding: 0 4px;
}

.chat-turn.is-assistant .turn-role {
  color: #93C5FD;
}

.turn-bubble {
  padding: 15px 18px;
  border-radius: 16px;
  background: #111B30;
  border: 1px solid rgba(255, 255, 255, 0.09);
  color: #F1F5F9;
}

.chat-turn.is-user .turn-bubble {
  background: linear-gradient(135deg, rgba(37, 99, 235, 0.34), rgba(79, 70, 229, 0.30));
  border-color: rgba(96, 165, 250, 0.36);
  color: #FFFFFF;
}

.turn-text {
  margin: 0;
  font-size: 14px;
  line-height: 1.86;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.turn-cutoff {
  margin: 10px 0 0;
  font-size: 12px;
  color: #FBBF24;
}

.turn-sources {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid rgba(255, 255, 255, 0.09);
  font-size: 12px;
}

.turn-sources summary {
  cursor: pointer;
  color: #6FA8FF;
  font-weight: 600;
}

.sources-list {
  margin-top: 10px;
  display: grid;
  gap: 10px;
}

.source-item {
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(5, 7, 12, 0.45);
  border: 1px solid rgba(255, 255, 255, 0.06);
}

.source-item.is-archive {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 11px;
  align-items: center;
}
.source-file-label {
  display: grid;
  place-items: center;
  width: 36px;
  height: 40px;
  border-radius: 8px;
  color: var(--ds-brand);
  background: var(--ds-brand-soft);
}
.source-copy { min-width: 0; overflow-wrap: anywhere; }
.source-item.is-archive a {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px 12px;
  flex-wrap: wrap;
  padding-block: 5px;
}
.source-preview { flex: none; font-size: 12px; white-space: nowrap; }
.source-item a {
  color: #93C5FD;
  font-weight: 600;
  text-decoration: none;
}

.source-item a:hover {
  text-decoration: underline;
}

.source-item small {
  display: block;
  margin-top: 4px;
  font-size: 11.5px;
  line-height: 1.6;
  color: rgba(148, 163, 184, 0.85);
}

.source-kind {
  display: inline-block;
  margin-inline-end: 8px;
  padding: 1px 6px;
  border: 1px solid currentColor;
  border-radius: 5px;
  font-size: 11px;
}

.source-export {
  justify-self: start;
  min-height: 44px;
  padding: 0 12px;
  border: 1px solid currentColor;
  border-radius: 8px;
  background: transparent;
  color: inherit;
  cursor: pointer;
  font-size: 12px;
}

.chat-streaming-indicator {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-size: 12.5px;
  color: #93C5FD;
  padding: 4px 6px;
}

.typing-dots {
  display: inline-flex;
  gap: 4px;
}

.typing-dots i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #6FA8FF;
  animation: dot-bounce 1.2s ease-in-out infinite;
}

.typing-dots i:nth-child(2) { animation-delay: 0.16s; }
.typing-dots i:nth-child(3) { animation-delay: 0.32s; }

@keyframes dot-bounce {
  0%, 80%, 100% { opacity: 0.3; transform: scale(0.85); }
  40% { opacity: 1; transform: scale(1.15); }
}

/* 底部 Liquid Glass 输入区 */
.stage-composer-zone {
  flex: none;
  padding: 12px 22px 16px;
  background: linear-gradient(180deg, rgba(11, 18, 32, 0), rgba(8, 13, 25, 0.92) 28%);
}

.composer-error {
  margin: 0 0 10px;
  padding: 10px 14px;
  border-radius: 10px;
  background: rgba(225, 29, 72, 0.16);
  border: 1px solid rgba(251, 113, 133, 0.34);
  color: #FECDD3;
  font-size: 12.5px;
}

.composer-glass {
  border-radius: 16px;
  overflow: hidden;
  transition: border-color 180ms ease, box-shadow 180ms ease;
}

.composer-glass:focus-within {
  border-color: rgba(111, 168, 255, 0.52);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.18), 0 16px 40px rgba(3, 7, 18, 0.45);
}

.composer-glass textarea {
  display: block;
  width: 100%;
  min-height: 68px;
  max-height: 180px;
  resize: vertical;
  padding: 14px 16px 6px;
  border: 0;
  outline: none;
  background: transparent;
  color: #FFFFFF;
  font: inherit;
  font-size: 14px;
  line-height: 1.65;
}

.composer-glass textarea::placeholder {
  color: rgba(148, 163, 184, 0.65);
}

.composer-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 6px 10px 10px 16px;
  flex-wrap: wrap;
}

.composer-options {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.composer-option {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-height: 44px;
  padding-inline: 8px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 12px;
  white-space: nowrap;
}

.composer-option input { margin: 0; accent-color: #3275c1; }
.composer-option:focus-within, .source-export:focus-visible { outline: 2px solid #538fd2; outline-offset: 2px; }
.composer-option:has(input:checked) { background: rgba(72, 138, 208, .14); }
.composer-option:has(input:disabled) { opacity: .65; cursor: progress; }

.composer-hint {
  font-size: 11.5px;
  color: rgba(148, 163, 184, 0.72);
}

.composer-send-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 36px;
  padding: 0 16px;
  border: 0;
  border-radius: 10px;
  background: linear-gradient(135deg, #2563EB, #6366F1);
  color: #FFFFFF;
  font-size: 13px;
  font-weight: 600;
  transition: filter 160ms ease, opacity 160ms ease;
}

.composer-send-btn:hover:not(:disabled) {
  filter: brightness(1.1);
}

.composer-send-btn:disabled {
  opacity: 0.42;
  cursor: not-allowed;
}

.composer-footnote {
  margin: 8px 2px 0;
  font-size: 11.5px;
  line-height: 1.55;
  color: rgba(148, 163, 184, 0.68);
}

.composer-footnote.is-warn {
  color: #FBBF24;
}

/* ── 右侧辅助信息栏 ── */
.ai-rail-right {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-height: 0;
  overflow-y: auto;
}

.right-card {
  padding: 20px;
  background: rgba(11, 18, 32, 0.86);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: var(--ds-r-md);
}

.right-card h2,
.right-card h3 {
  margin: 6px 0 8px;
  font-size: 15.5px;
  font-weight: 700;
  color: #FFFFFF;
}

.right-card p {
  margin: 0 0 12px;
  font-size: 12.5px;
  line-height: 1.72;
  color: rgba(226, 232, 240, 0.68);
}

.right-card p:last-child {
  margin-bottom: 0;
}

.right-card strong {
  color: #E2E8F0;
}

.tool-links {
  display: grid;
  gap: 8px;
  margin-top: 14px;
}

.tool-link-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 14px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.035);
  border: 1px solid rgba(255, 255, 255, 0.07);
  text-decoration: none;
  transition: background 160ms ease, border-color 160ms ease;
}

.tool-link-item:hover {
  background: rgba(59, 130, 246, 0.12);
  border-color: rgba(111, 168, 255, 0.30);
}

.tool-copy {
  display: grid;
  gap: 3px;
}

.tool-copy strong {
  font-size: 13px;
  font-weight: 600;
  color: #F8FAFC;
}

.tool-copy small {
  font-size: 11.5px;
  color: rgba(148, 163, 184, 0.8);
}

.tool-arrow {
  font-size: 13px;
  color: #6FA8FF;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  border: 0;
}

/* ── Compact 悬浮窗模式适配 ── */
.ai-workbench.is-compact {
  min-height: 0;
  height: 100%;
  width: 100%;
}

.ai-workbench.is-compact .ai-shell {
  width: 100%;
  height: 100%;
  padding: 0;
  display: block;
}

.ai-workbench.is-compact .ai-center-stage {
  height: 100%;
  border: 0;
  border-radius: 0;
  box-shadow: none;
}

.ai-workbench.is-compact .stage-header {
  padding: 10px 14px;
}

.ai-workbench.is-compact .assistant-glyph {
  width: 30px;
  height: 30px;
  font-size: 15px;
  border-radius: 9px;
}

.ai-workbench.is-compact .identity-copy strong {
  font-size: 13px;
}

.ai-workbench.is-compact .identity-copy span {
  font-size: 11px;
}

.ai-workbench.is-compact .stage-welcome {
  padding: 18px 16px;
  justify-content: flex-start;
}

.ai-workbench.is-compact .welcome-hero {
  margin-bottom: 16px;
}

.ai-workbench.is-compact .welcome-badge {
  width: 40px;
  height: 40px;
  font-size: 18px;
  margin-bottom: 10px;
}

.ai-workbench.is-compact .welcome-hero h1 {
  font-size: 17px;
}

.ai-workbench.is-compact .welcome-hero p {
  font-size: 12px;
}

.ai-workbench.is-compact .stage-chat-log {
  padding: 14px;
  gap: 14px;
}

.ai-workbench.is-compact .chat-turn {
  max-width: 100%;
}

.ai-workbench.is-compact .turn-bubble {
  padding: 11px 14px;
}

.ai-workbench.is-compact .turn-text {
  font-size: 12.5px;
  line-height: 1.75;
}

.ai-workbench.is-compact .stage-composer-zone {
  padding: 8px 12px 12px;
}

.ai-workbench.is-compact .composer-glass textarea {
  min-height: 50px;
  padding: 10px 12px 4px;
  font-size: 12.5px;
}

.ai-workbench.is-compact .composer-toolbar {
  padding: 4px 8px 8px 12px;
}

.ai-workbench.is-compact .composer-send-btn {
  height: 30px;
  padding: 0 12px;
  font-size: 12px;
}

.ai-workbench.is-compact .composer-footnote {
  font-size: 10.5px;
  margin-top: 6px;
}

/* ── 响应式断点 ── */
@media (max-width: 1180px) {
  .ai-shell {
    grid-template-columns: 236px minmax(0, 1fr);
  }
  .ai-rail-right {
    display: none;
  }
}

@media (max-width: 860px) {
  .ai-shell {
    width: calc(100% - 20px);
    padding-block: 10px;
    grid-template-columns: 1fr;
  }
  .ai-rail-left {
    display: none;
  }
  .stage-mobile-actions {
    display: flex;
  }
  .stage-welcome {
    padding: 24px 18px;
    justify-content: flex-start;
  }
  .stage-chat-log {
    padding: 16px;
  }
  .stage-composer-zone {
    padding: 10px 14px 14px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .new-chat-primary,
  .pulse-ring,
  .typing-dots i {
    animation: none;
    transition: none;
  }
}
</style>
