<template>
  <div class="login-page">
    <div class="login-card">
      <div class="login-brand">
        <div class="brand-mark">小新</div>
        <h1 class="brand-title">修改密码</h1>
        <p class="brand-sub">
          {{ forced ? '首次登录需先修改初始密码' : '验证原密码后设置新密码' }}
        </p>
      </div>
      <el-form ref="formRef" :model="form" :rules="rules" size="large" @keyup.enter="onSubmit">
        <el-form-item prop="oldPassword">
          <el-input
            v-model="form.oldPassword"
            :type="oldVisible ? 'text' : 'password'"
            :placeholder="forced ? '原密码（初始密码 123456）' : '原密码'"
            :prefix-icon="Lock"
            autocomplete="current-password"
          >
            <template #suffix>
              <span class="pwd-eye" role="button" @mousedown.prevent @click="oldVisible = !oldVisible">
                <el-icon><Hide v-if="oldVisible" /><View v-else /></el-icon>
              </span>
            </template>
          </el-input>
        </el-form-item>
        <el-form-item prop="newPassword">
          <el-input
            v-model="form.newPassword"
            :type="newVisible ? 'text' : 'password'"
            placeholder="新密码：8—20 位，须含字母和数字"
            :prefix-icon="Lock"
            autocomplete="new-password"
          >
            <template #suffix>
              <span class="pwd-eye" role="button" @mousedown.prevent @click="newVisible = !newVisible">
                <el-icon><Hide v-if="newVisible" /><View v-else /></el-icon>
              </span>
            </template>
          </el-input>
        </el-form-item>
        <el-form-item prop="confirmPassword">
          <el-input
            v-model="form.confirmPassword"
            type="password"
            placeholder="再次输入新密码"
            :prefix-icon="Lock"
            autocomplete="new-password"
          />
        </el-form-item>
        <el-button type="primary" size="large" class="login-btn" :loading="loading" @click="onSubmit">
          确认修改
        </el-button>
      </el-form>
      <p class="login-footer">
        修改成功后旧登录态立即失效，页面会自动使用新密码继续
        <el-link type="primary" :underline="false" @click="onLogout">退出登录</el-link>
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { Lock, View, Hide } from '@element-plus/icons-vue'
import { changePassword } from '@/api/auth'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const userStore = useUserStore()

const formRef = ref<FormInstance>()
const loading = ref(false)
const oldVisible = ref(false)
const newVisible = ref(false)
const forced = computed(() => userStore.passwordChanged === false)
const form = reactive({ oldPassword: '', newPassword: '', confirmPassword: '' })

const rules: FormRules = {
  oldPassword: [{ required: true, message: '请输入原密码', trigger: 'blur' }],
  newPassword: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    {
      pattern: /^(?=.*[A-Za-z])(?=.*\d)[A-Za-z\d!@#$%^&*_-]{8,20}$/,
      message: '需为 8—20 位且同时包含字母和数字',
      trigger: 'blur',
    },
  ],
  confirmPassword: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (_rule, value: string, callback) => {
        if (value !== form.newPassword) callback(new Error('两次输入的密码不一致'))
        else callback()
      },
      trigger: 'blur',
    },
  ],
}

async function onSubmit() {
  const ok = await formRef.value?.validate().catch(() => false)
  if (!ok) return
  loading.value = true
  try {
    const res = await changePassword({
      old_password: form.oldPassword,
      new_password: form.newPassword,
      confirm_password: form.confirmPassword,
      mode: forced.value ? 'first' : 'normal',
    })
    userStore.setToken(res.token)
    userStore.setPasswordChanged(true)
    ElMessage.success('密码修改成功')
    router.push('/dashboard')
  } finally {
    loading.value = false
  }
}

async function onLogout() {
  await userStore.logout()
  router.push('/login')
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
.login-footer {
  margin-top: 18px;
  text-align: center;
  font-size: 12px;
  color: #c0c4cc;
}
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
</style>
