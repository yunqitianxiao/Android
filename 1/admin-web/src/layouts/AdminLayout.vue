<template>
  <el-container class="layout">
    <!-- 侧边栏 -->
    <el-aside width="220px" class="aside">
      <div class="logo">
        <span class="logo-mark">小新</span>
        <span class="logo-sub">新媒体教学管理后台</span>
      </div>
      <el-menu
        :default-active="$route.path"
        router
        background-color="#1d2535"
        text-color="#a3adc2"
        active-text-color="#ffffff"
        class="menu"
      >
        <template v-for="group in menuGroups" :key="group.title">
          <div class="menu-group-title">{{ group.title }}</div>
          <el-menu-item
            v-for="item in group.items"
            :key="item.path"
            :index="item.path"
          >
            <el-icon><component :is="item.icon" /></el-icon>
            <span>{{ item.title }}</span>
          </el-menu-item>
        </template>
      </el-menu>
    </el-aside>

    <el-container>
      <!-- 顶栏 -->
      <el-header class="header">
        <el-breadcrumb separator="/">
          <el-breadcrumb-item>小新管理后台</el-breadcrumb-item>
          <el-breadcrumb-item>{{ pageTitle }}</el-breadcrumb-item>
        </el-breadcrumb>

        <div class="header-right">
          <el-tooltip content="AI 服务状态" placement="bottom">
            <el-tag
              :type="appStore.aiAvailable ? 'success' : 'info'"
              effect="plain"
              size="small"
              class="ai-tag"
            >
              AI · {{ appStore.aiAvailable ? '可用' : '未连接' }}
            </el-tag>
          </el-tooltip>

          <el-dropdown @command="onCommand">
            <span class="user-info">
              <el-avatar :size="30" class="user-avatar">
                {{ userStore.displayName.slice(0, 1) }}
              </el-avatar>
              <span class="user-name">{{ userStore.displayName }}</span>
              <el-tag size="small" type="primary" effect="plain" class="role-tag">
                {{ userStore.roles.map((r) => ROLE_LABELS[r]).join(' / ') || '未知角色' }}
              </el-tag>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="logout">退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>

      <el-main class="main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Odometer, User, Notebook, FolderOpened, Tickets, Collection,
  EditPen, ChatDotRound, ChatLineRound, DataAnalysis, Setting, MagicStick,
} from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'
import { useAppStore } from '@/stores/app'
import { ROLE_LABELS } from '@/utils/constants'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const appStore = useAppStore()

const allMenus = [
  { title: '仪表盘', icon: Odometer, path: '/dashboard', roles: ['super_admin', 'teacher', 'admin'] },
  { title: '学生账号', icon: User, path: '/students', roles: ['super_admin', 'teacher', 'admin'] },
  { title: '课程与章节', icon: Notebook, path: '/courses', roles: ['super_admin', 'teacher'] },
  { title: '课程资料', icon: FolderOpened, path: '/course-materials', roles: ['super_admin', 'teacher'] },
  { title: '测评任务', icon: Tickets, path: '/assessments', roles: ['super_admin', 'teacher'] },
  { title: '题库维护', icon: Collection, path: '/questions', roles: ['super_admin', 'teacher'] },
  { title: '实训创作', icon: EditPen, path: '/creations', roles: ['super_admin', 'teacher'] },
  { title: '作品互评', icon: ChatDotRound, path: '/reviews', roles: ['super_admin', 'teacher'] },
  { title: '对话记录', icon: ChatLineRound, path: '/conversations', roles: ['super_admin', 'teacher'] },
  { title: '学生画像', icon: DataAnalysis, path: '/portraits', roles: ['super_admin', 'teacher'] },
  { title: 'AI 服务配置', icon: Setting, path: '/ai', roles: ['super_admin'] },
  { title: 'Skill 配置', icon: MagicStick, path: '/skill', roles: ['super_admin'] },
]

/** 按角色过滤菜单，并按功能分组 */
const menuGroups = computed(() => {
  const allowed = allMenus.filter(
    (m) => !m.roles.length || m.roles.some((r) => userStore.roles.includes(r as never)),
  )
  return [
    {
      title: '概览',
      items: allowed.filter((m) => ['/dashboard'].includes(m.path)),
    },
    {
      title: '教学管理',
      items: allowed.filter((m) =>
        ['/students', '/courses', '/course-materials', '/assessments', '/questions'].includes(m.path)),
    },
    {
      title: '创作与互评',
      items: allowed.filter((m) => ['/creations', '/reviews'].includes(m.path)),
    },
    {
      title: '数据洞察',
      items: allowed.filter((m) => ['/conversations', '/portraits'].includes(m.path)),
    },
    {
      title: '系统设置',
      items: allowed.filter((m) => ['/ai', '/skill'].includes(m.path)),
    },
  ].filter((g) => g.items.length)
})

const pageTitle = computed(() => (route.meta.title as string) ?? '')

async function onCommand(cmd: string) {
  if (cmd === 'logout') {
    await userStore.logout()
    router.push('/login')
  }
}

onMounted(() => {
  appStore.refreshAiStatus()
})
</script>

<style scoped>
.layout {
  height: 100vh;
}
.aside {
  background: #1d2535;
  overflow-y: auto;
}
.logo {
  display: flex;
  flex-direction: column;
  padding: 18px 16px 14px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}
.logo-mark {
  color: #fff;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: 4px;
}
.logo-sub {
  color: #7d8aa2;
  font-size: 12px;
  margin-top: 4px;
}
.menu {
  border-right: none;
}
.menu-group-title {
  color: #5d6b85;
  font-size: 12px;
  padding: 14px 20px 6px;
}
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #fff;
  border-bottom: 1px solid #e8ebf0;
  height: 56px;
}
.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}
.ai-tag {
  cursor: default;
}
.user-info {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
}
.user-avatar {
  background: #409eff;
  color: #fff;
  font-weight: 600;
}
.user-name {
  font-size: 14px;
  color: #303133;
}
.role-tag {
  margin-right: 4px;
}
.main {
  overflow-y: auto;
}
</style>
