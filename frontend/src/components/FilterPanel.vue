<script setup lang="ts">
import { ref } from 'vue'

withDefaults(defineProps<{
  mode?: 'sidebar' | 'toolbar'
  title?: string
  activeCount?: number
  showReset?: boolean
}>(), {
  mode: 'toolbar',
  title: '筛选条件',
  activeCount: 0,
  showReset: false,
})

const emit = defineEmits<{
  reset: []
}>()

const drawerOpen = ref(false)
</script>

<template>
  <!-- 模式 1：SaaS 目录左侧固定筛选栏（移动端自动切换为抽屉） -->
  <div v-if="mode === 'sidebar'" class="ds-filter-sidebar-wrap">
    <div class="mobile-filter-bar">
      <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" @click="drawerOpen = true">
        <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3 5h14M6 10h8M8.5 15h3" /></svg>
        {{ title }}
        <span v-if="activeCount > 0" class="filter-count-pill">{{ activeCount }}</span>
      </button>
      <button v-if="showReset" type="button" class="reset-text-btn" @click="emit('reset')">重置筛选</button>
    </div>

    <div v-if="drawerOpen" class="filter-backdrop" @click="drawerOpen = false"></div>

    <aside class="ds-filter-sidebar" :class="{ 'is-open': drawerOpen }" aria-label="条件筛选">
      <div class="sidebar-header">
        <div class="sidebar-title-row">
          <strong>{{ title }}</strong>
          <span v-if="activeCount > 0" class="filter-count-pill">{{ activeCount }}</span>
        </div>
        <div class="sidebar-header-actions">
          <button v-if="showReset" type="button" class="reset-text-btn" @click="emit('reset')">清空</button>
          <button type="button" class="close-drawer-btn" aria-label="关闭筛选面板" @click="drawerOpen = false">×</button>
        </div>
      </div>

      <div class="sidebar-body">
        <slot />
      </div>

      <div class="sidebar-mobile-footer">
        <button type="button" class="ds-btn ds-btn-primary" style="width: 100%" @click="drawerOpen = false">查看结果</button>
      </div>
    </aside>
  </div>

  <!-- 模式 2：数据工作台顶部横向筛选栏 -->
  <section v-else class="ds-filter-toolbar" aria-label="查询条件">
    <div class="toolbar-fields">
      <slot />
    </div>
    <div v-if="$slots.actions || showReset" class="toolbar-actions">
      <slot name="actions" />
      <button v-if="showReset" type="button" class="ds-btn ds-btn-ghost ds-btn-sm" @click="emit('reset')">重置</button>
    </div>
  </section>
</template>

<style scoped>
.ds-filter-sidebar-wrap {
  min-width: 0;
}

.mobile-filter-bar,
.filter-backdrop,
.close-drawer-btn,
.sidebar-mobile-footer {
  display: none;
}

.mobile-filter-bar svg {
  width: 16px;
  height: 16px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
}

.ds-filter-sidebar {
  position: sticky;
  top: calc(var(--ds-nav-h) + 24px);
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-sm);
  padding: 20px;
}

.sidebar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding-bottom: 14px;
  margin-bottom: 16px;
  border-bottom: 1px solid var(--ds-border-soft);
}

.sidebar-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.sidebar-title-row strong {
  font-size: 15px;
  font-weight: 700;
  color: var(--ds-ink);
}

.filter-count-pill {
  display: inline-grid;
  place-items: center;
  min-width: 20px;
  height: 20px;
  padding: 0 6px;
  border-radius: 999px;
  background: var(--ds-brand);
  color: #FFFFFF;
  font-size: 11px;
  font-weight: 700;
}

.reset-text-btn {
  border: 0;
  background: transparent;
  color: var(--ds-brand);
  font-size: 12.5px;
  font-weight: 600;
  padding: 4px 6px;
  border-radius: 6px;
}
.reset-text-btn:hover {
  background: var(--ds-brand-soft);
}

.sidebar-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

/* 横向数据工具筛选栏 */
.ds-filter-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 14px 16px;
  padding: 20px 22px;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-r-md);
  box-shadow: var(--ds-shadow-sm);
}

.toolbar-fields {
  flex: 1 1 640px;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(156px, 1fr));
  gap: 14px;
  align-items: end;
}

.toolbar-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

@media (max-width: 960px) {
  .mobile-filter-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 14px;
  }

  .filter-backdrop {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 140;
    background: rgba(15, 23, 42, 0.46);
    backdrop-filter: blur(3px);
    -webkit-backdrop-filter: blur(3px);
  }

  .ds-filter-sidebar {
    position: fixed;
    top: 0;
    bottom: 0;
    left: 0;
    z-index: 150;
    width: min(340px, 88vw);
    border-radius: 0 20px 20px 0;
    display: flex;
    flex-direction: column;
    transform: translateX(-104%);
    transition: transform 240ms var(--ds-ease-out);
    box-shadow: var(--ds-shadow-lg);
  }

  .ds-filter-sidebar.is-open {
    transform: translateX(0);
  }

  .sidebar-body {
    flex: 1;
    overflow-y: auto;
    padding-right: 4px;
  }

  .close-drawer-btn {
    display: inline-grid;
    place-items: center;
    width: 30px;
    height: 30px;
    border: 0;
    border-radius: 8px;
    background: var(--ds-surface-muted);
    color: var(--ds-ink-2);
    font-size: 18px;
  }

  .sidebar-mobile-footer {
    display: block;
    padding-top: 14px;
    margin-top: 14px;
    border-top: 1px solid var(--ds-border-soft);
  }
}

@media (max-width: 640px) {
  .ds-filter-toolbar {
    padding: 16px;
  }
  .toolbar-fields {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .toolbar-actions {
    width: 100%;
  }
}
</style>
