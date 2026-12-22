/**
 * 路由与守卫
 * 依据《详细设计说明书 V3.0》2.5 管理后台路由与视图
 */
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore } from '@/stores/user'

export const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/login/index.vue'),
    meta: { title: '登录' },
  },
  {
    path: '/change-password',
    name: 'change-password',
    component: () => import('@/views/login/change-password.vue'),
    meta: { title: '修改密码' },
  },
  {
    path: '/',
    component: () => import('@/layouts/AdminLayout.vue'),
    redirect: '/dashboard',
    children: [
      {
        path: 'dashboard',
        component: () => import('@/views/dashboard/index.vue'),
        meta: { title: '仪表盘', icon: 'Odometer', roles: ['super_admin', 'teacher', 'admin'] },
      },
      {
        path: 'students',
        component: () => import('@/views/students/index.vue'),
        meta: { title: '学生账号', icon: 'User', roles: ['super_admin', 'teacher', 'admin'] },
      },
      {
        path: 'courses',
        component: () => import('@/views/courses/index.vue'),
        meta: { title: '课程与章节', icon: 'Notebook', roles: ['super_admin', 'teacher'] },
      },
      {
        path: 'course-materials',
        component: () => import('@/views/materials/index.vue'),
        meta: { title: '课程资料', icon: 'FolderOpened', roles: ['super_admin', 'teacher'] },
      },
      {
        path: 'assessments',
        component: () => import('@/views/assessments/index.vue'),
        meta: { title: '测评任务', icon: 'Tickets', roles: ['super_admin', 'teacher'] },
      },
      {
        path: 'questions',
        component: () => import('@/views/questions/index.vue'),
        meta: { title: '题库维护', icon: 'Collection', roles: ['super_admin', 'teacher'] },
      },
      {
        path: 'creations',
        component: () => import('@/views/creations/index.vue'),
        meta: { title: '实训创作', icon: 'EditPen', roles: ['super_admin', 'teacher'] },
      },
      {
        path: 'reviews',
        component: () => import('@/views/reviews/index.vue'),
        meta: { title: '作品互评', icon: 'ChatDotRound', roles: ['super_admin', 'teacher'] },
      },
      {
        path: 'conversations',
        component: () => import('@/views/conversations/index.vue'),
        meta: { title: '对话记录', icon: 'Conversation', roles: ['super_admin', 'teacher'] },
      },
      {
        path: 'portraits',
        component: () => import('@/views/portraits/index.vue'),
        meta: { title: '学生画像', icon: 'DataAnalysis', roles: ['super_admin', 'teacher'] },
      },
      {
        path: 'ai',
        component: () => import('@/views/settings/ai.vue'),
        meta: { title: 'AI 服务配置', icon: 'Setting', roles: ['super_admin'] },
      },
      {
        path: 'skill',
        component: () => import('@/views/settings/skill.vue'),
        meta: { title: 'Skill 配置', icon: 'MagicStick', roles: ['super_admin'] },
      },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
})

router.beforeEach(async (to) => {
  const userStore = useUserStore()
  document.title = `${(to.meta.title as string) ?? ''} · 小新管理后台`

  // 未登录一律先进登录页
  if (!userStore.isLoggedIn) {
    if (to.path === '/login') return true
    return { path: '/login', query: { redirect: to.fullPath } }
  }

  // 拉取一次用户信息（刷新页面后 profile / 改密状态丢失）
  if (!userStore.profile || userStore.passwordChanged === null) {
    try {
      await userStore.fetchProfile()
    } catch {
      return { path: '/login' }
    }
  }

  // 初始密码未修改：后端只放行 /auth/me 与 /auth/password，先引导改密
  if (!userStore.passwordChanged) {
    return to.path === '/change-password' ? true : { path: '/change-password' }
  }

  // 已登录访问 /login → 回首页
  if (to.path === '/login') return '/dashboard'

  // 角色校验：服务端仍会二次校验，此处仅做入口收敛
  const required = (to.meta.roles as string[] | undefined) ?? []
  if (required.length && !required.some((r) => userStore.roles.includes(r as never))) {
    ElMessage.warning('没有访问权限')
    return '/dashboard'
  }
  return true
})

export default router
