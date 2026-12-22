<template>
  <div class="login-page">
    <div class="login-card">
      <div class="login-brand">
        <div class="brand-mark">小新</div>
        <h1 class="brand-title">新媒体概论 AI 实训创作与作品互评平台</h1>
        <p class="brand-sub">管理后台 · New Media AI Studio &amp; Peer Review</p>
      </div>
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        size="large"
        @keyup.enter="onSubmit"
      >
        <el-form-item prop="username">
          <el-input v-model="form.username" placeholder="账号" :prefix-icon="User" />
        </el-form-item>
        <el-form-item prop="password">
          <el-input
            v-model="form.password"
            :type="pwdVisible ? 'text' : 'password'"
            placeholder="密码"
            :prefix-icon="Lock"
            autocomplete="current-password"
          >
            <template #suffix>
              <span
                class="pwd-eye"
                role="button"
                :aria-label="pwdVisible ? '隐藏密码' : '显示密码'"
                @mousedown.prevent
                @click="pwdVisible = !pwdVisible"
              >
                <el-icon><Hide v-if="pwdVisible" /><View v-else /></el-icon>
              </span>
            </template>
          </el-input>
        </el-form-item>
        <el-button
          type="primary"
          size="large"
          class="login-btn"
          :loading="loading"
          @click="onSubmit"
        >
          登 录
        </el-button>
      </el-form>
      <p class="login-footer">初始密码 123456，首次登录后需修改 · 登录态 8 小时</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { User, Lock, View, Hide } from '@element-plus/icons-vue'
import { adminLogin } from '@/api/auth'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()

const formRef = ref<FormInstance>()
const loading = ref(false)
const pwdVisible = ref(false)
const form = reactive({ username: '', password: '' })

const rules: FormRules = {
  username: [{ required: true, message: '请输入账号', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

async function onSubmit() {
  const ok = await formRef.value?.validate().catch(() => false)
  if (!ok) return
  loading.value = true
  try {
    const res = await adminLogin({ ...form })
    userStore.setToken(res.token)
    userStore.setProfile(res.profile)
    userStore.setPasswordChanged(res.password_changed)
    if (!res.password_changed) {
      ElMessage.warning('首次登录需先修改初始密码')
      router.push('/change-password')
      return
    }
    ElMessage.success('登录成功')
    router.push((route.query.redirect as string) || '/dashboard')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #1d2535 0%, #2b3a55 60%, #35507a 100%);
}
.login-card {
  width: 400px;
  padding: 40px 36px 28px;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 18px 50px rgba(10, 20, 40, 0.35);
}
.login-brand {
  text-align: center;
  margin-bottom: 28px;
}
.brand-mark {
  display: inline-block;
  padding: 8px 18px;
  background: #409eff;
  color: #fff;
  font-size: 22px;
  font-weight: 700;
  letter-spacing: 6px;
  border-radius: 8px;
}
.brand-title {
  margin: 16px 0 6px;
  font-size: 16px;
  color: #303133;
}
.brand-sub {
  font-size: 12px;
  color: #909399;
  letter-spacing: 1px;
}
.login-btn {
  width: 100%;
  margin-top: 4px;
}
/* 不用 el-input 自带 show-password：浏览器密码管理器图标会盖住它，导致点不动 */
.pwd-eye {
  display: flex;
  align-items: center;
  padding: 0 2px;
  color: #909399;
  cursor: pointer;
  position: relative;
  z-index: 3;
}
.pwd-eye:hover {
  color: #409eff;
}
:deep(input::-ms-reveal),
:deep(input::-ms-clear) {
  display: none;
}
.login-footer {
  margin-top: 18px;
  text-align: center;
  font-size: 12px;
  color: #c0c4cc;
}
</style>
