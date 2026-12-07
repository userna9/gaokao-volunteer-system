<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { currentUser, authReady, authServiceError, logoutUser } from '../auth'
const emit = defineEmits<{ navigate: [view: 'login' | 'register' | 'account', tab?: string] }>()
const open = ref(false), busy = ref(false), error = ref(''), root = ref<HTMLElement | null>(null)
function navigate(view: 'login' | 'register' | 'account', tab = '') { open.value = false; error.value = ''; emit('navigate', view, tab) }
function outside(event: PointerEvent) { if (root.value && !root.value.contains(event.target as Node)) open.value = false }
function blur(event: FocusEvent) { if (!(event.currentTarget as HTMLElement).contains(event.relatedTarget as Node | null)) open.value = false }
async function logout() { busy.value = true; error.value = ''; try { await logoutUser(); open.value = false } catch (e) { error.value = (e as Error).message } finally { busy.value = false } }
onMounted(() => document.addEventListener('pointerdown', outside))
onBeforeUnmount(() => document.removeEventListener('pointerdown', outside))
</script>
<template>
  <div class="account-header" ref="root" @mouseenter="open = true" @mouseleave="open = false" @focusout="blur" @keydown.esc="open = false">
    <span v-if="!authReady" class="account-loading">账号加载中</span>
    <div v-else-if="!currentUser" class="account-entry"><a href="/login/" @click.prevent="navigate('login')" :title="authServiceError || '登录账号'">登录</a><span aria-hidden="true">|</span><a href="/register/" @click.prevent="navigate('register')">注册</a></div>
    <template v-else>
      <button class="account-trigger" aria-controls="account-menu" :aria-expanded="open" @click="open = true" @focus="open = true"><img :src="currentUser.avatar_url" alt="" width="24" height="24" /><span>{{ currentUser.nickname }}</span><span aria-hidden="true">⌄</span></button>
      <div v-show="open" class="account-dropdown" id="account-menu">
        <div class="account-preview"><img :src="currentUser.avatar_url" alt="当前头像" width="46" height="46" /><div><strong>{{ currentUser.nickname }}</strong><small>@{{ currentUser.username }}</small><span>{{ currentUser.role === 'admin' ? '管理员' : '普通用户' }}</span></div></div>
        <a href="/account/" @click.prevent="navigate('account')">个人资料<span>昵称与头像</span></a>
        <a href="/account/?tab=favorites" @click.prevent="navigate('account', 'favorites')">我的收藏<span>查看收藏的院校</span></a>
        <a href="/account/?tab=volunteer-plans" @click.prevent="navigate('account', 'volunteer-plans')">我的志愿表<span>按文件夹整理备选院校</span></a>
        <a href="/account/?tab=security" @click.prevent="navigate('account', 'security')">账号安全<span>绑定邮箱与修改密码</span></a>
        <a v-if="currentUser.role === 'admin'" href="/account/?tab=users" @click.prevent="navigate('account', 'users')">用户管理<span>查看和管理注册账号</span></a>
        <button class="account-logout" @click="logout" :disabled="busy">{{ busy ? '正在退出…' : '退出登录' }}</button>
        <p v-if="error" class="account-menu-error" role="alert">{{ error }}</p>
      </div>
    </template>
  </div>
</template>
