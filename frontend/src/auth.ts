import { ref } from 'vue'

export interface User { id: string; username: string; nickname: string; role: string; avatar_key: string; avatar_url: string; avatar_custom?: boolean; created_at: string }
export const currentUser = ref<User | null>(null)
export const authReady = ref(false)
export const authNotice = ref('')
export const authServiceError = ref('')
let csrf = ''
export class ApiError extends Error {
  constructor(public code: string, message: string, public status: number, public retryAfter = 0) { super(message) }
}

async function fetchCsrf() {
  const response = await fetch('/api/auth/csrf', { credentials: 'include', headers: { 'X-CSRF-Fetch': '1' } })
  if (!response.ok) throw new ApiError('CSRF_UNAVAILABLE', '页面验证暂不可用，请刷新后重试', response.status)
  csrf = (await response.json()).csrf_token
}
export async function authRequest(path: string, method = 'GET', body?: unknown, protect = false, signal?: AbortSignal): Promise<any> {
  try {
    if (protect && !csrf) await fetchCsrf()
    const headers: Record<string, string> = {}
    if (body !== undefined) headers['Content-Type'] = 'application/json'
    if (protect) headers['X-CSRF-Token'] = csrf
    const response = await fetch(path.startsWith('/api/content/') || path.startsWith('/api/ai/') ? path : '/api/auth/' + path, { method, credentials: 'include', headers, body: body === undefined ? undefined : JSON.stringify(body), signal })
    const data = response.status === 204 ? null : await response.json()
    if (!response.ok) {
      if (response.status === 401) { currentUser.value = null; csrf = '' }
      if (data?.error?.code === 'CSRF_INVALID') {
        csrf = ''
        await fetchCsrf()
      }
      throw new ApiError(data?.error?.code || 'REQUEST_FAILED',
        data?.error?.message || (typeof data?.detail === 'string' ? data.detail : '操作失败，请稍后重试'),
        response.status, Number(response.headers.get('Retry-After')) || 0)
    }
    if (data?.csrf_token) csrf = data.csrf_token
    return data
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    if (error instanceof ApiError) throw error
    throw new ApiError('NETWORK_ERROR', path.startsWith('/api/ai/') ? 'AI 连接暂时中断，请稍后重试' : '无法连接账号服务，请检查网络后重试', 0)
  }
}
export async function authStream(body: unknown, signal: AbortSignal, path = '/api/ai/chat/stream'): Promise<Response> {
  try {
    if (!csrf) await fetchCsrf()
    const response = await fetch(path, {
      method: 'POST', credentials: 'include', signal,
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
      body: JSON.stringify(body)
    })
    if (!response.ok) {
      const data = await response.json()
      if (response.status === 401) { currentUser.value = null; csrf = '' }
      if (data?.error?.code === 'CSRF_INVALID') { csrf = ''; await fetchCsrf() }
      throw new ApiError(data?.error?.code || 'REQUEST_FAILED', data?.error?.message || (typeof data?.detail === 'string' ? data.detail : '分析暂未完成，请重试。'), response.status)
    }
    if (!response.body || !response.headers.get('content-type')?.includes('text/event-stream')) throw new ApiError('INVALID_STREAM', 'AI 连接异常，请稍后重试。', 0)
    return response
  } catch (error) {
    if (error instanceof ApiError || (error instanceof DOMException && error.name === 'AbortError')) throw error
    throw new ApiError('NETWORK_ERROR', 'AI 连接暂时中断，请稍后重试。', 0)
  }
}
export async function restoreAuth() {
  try {
    currentUser.value = (await authRequest('me')).user
    await fetchCsrf()
    authServiceError.value = ''
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) authServiceError.value = '账号服务暂不可用，可稍后重试登录'
  } finally { authReady.value = true }
}
export async function loginUser(username: string, password: string) {
  const data = await authRequest('login', 'POST', { username, password })
  currentUser.value = data.user
  authNotice.value = ''
  authServiceError.value = ''
}
export async function logoutUser() {
  await authRequest('logout', 'POST', undefined, true)
  currentUser.value = null; csrf = ''; authNotice.value = '已安全退出登录'
}
/** 浏览器端自动压缩：把大图缩到长边 maxSide、JPEG 质量 quality。
 *  手机直出照片常见 5–10MB，压完通常只剩 100–400KB，上传更快也不占服务器空间。
 *  小图直接原样返回，避免无谓的有损重编码。 */
export async function compressImage(file: File, maxSide = 1280, quality = 0.9): Promise<File> {
  if (file.size <= 400 * 1024) return file
  let bitmap: ImageBitmap
  try {
    // from-image 会自动应用 EXIF 方向，手机竖拍的照片不会横过来
    bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
  } catch {
    throw new ApiError('AVATAR_DECODE', '无法读取这张图片，请换用 JPG、PNG 或 WebP 格式', 0)
  }
  const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height))
  const width = Math.max(1, Math.round(bitmap.width * scale))
  const height = Math.max(1, Math.round(bitmap.height * scale))
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d')
  if (!ctx) { bitmap.close(); return file }
  ctx.imageSmoothingQuality = 'high'
  ctx.drawImage(bitmap, 0, 0, width, height)
  bitmap.close()
  const blob = await new Promise<Blob | null>(resolve => canvas.toBlob(resolve, 'image/jpeg', quality))
  if (!blob || blob.size >= file.size) return file   // 压完反而更大就保留原图
  const name = file.name.replace(/\.[^.]+$/, '') + '.jpg'
  return new File([blob], name, { type: 'image/jpeg' })
}
/** 上传真实照片作为头像（自动压缩 + multipart，复用现有 CSRF 令牌） */
export async function uploadAvatar(file: File, onStage?: (stage: string) => void): Promise<User> {
  try {
    const prepared = await compressImage(file)
    if (!csrf) await fetchCsrf()
    onStage?.('正在上传…')
    const form = new FormData()
    form.append('file', prepared)
    const response = await fetch('/api/auth/avatar', {
      method: 'POST', credentials: 'include',
      headers: { 'X-CSRF-Token': csrf },
      body: form,
    })
    const data = response.status === 204 ? null : await response.json()
    if (!response.ok) {
      if (response.status === 401) { currentUser.value = null; csrf = '' }
      if (data?.error?.code === 'CSRF_INVALID') { csrf = ''; await fetchCsrf() }
      throw new ApiError(data?.error?.code || 'REQUEST_FAILED',
        data?.error?.message || (typeof data?.detail === 'string' ? data.detail : '头像上传失败，请稍后重试'), response.status)
    }
    return data.user as User
  } catch (error) {
    if (error instanceof ApiError) throw error
    throw new ApiError('NETWORK_ERROR', '无法连接账号服务，请检查网络后重试', 0)
  }
}
/** 删除已上传的照片，恢复默认色块头像 */
export async function deleteAvatar(): Promise<User> {
  const data = await authRequest('avatar', 'DELETE', undefined, true)
  return data.user as User
}
export function signedOut(message: string) { currentUser.value = null; csrf = ''; authNotice.value = message }
