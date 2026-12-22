<template>
  <el-row :gutter="16">
    <!-- 当前状态 -->
    <el-col :span="10">
      <el-card shadow="never" header="AI 服务状态">
        <div v-loading="loading">
          <div class="status-line">
            <span>服务状态</span>
            <el-tag :type="AI_STATUS[status?.status ?? 'inactive']?.type" size="large">
              {{ AI_STATUS[status?.status ?? 'inactive']?.text }}
            </el-tag>
          </div>
          <div class="status-line"><span>API Key</span><code>{{ status?.masked_key ?? '未配置' }}</code></div>
          <div class="status-line"><span>Base URL</span><code>{{ status?.base_url ?? '—' }}</code></div>
          <div class="status-line"><span>模型</span><code>{{ status?.model_name ?? '—' }}</code></div>
          <div class="status-line"><span>最近检测</span>{{ formatDateTime(status?.last_check_at) }}</div>
          <el-alert
            v-if="status?.status === 'error'"
            type="error"
            :closable="false"
            :title="status.error_message || '连接测试失败'"
            class="mt16"
          />
          <el-button class="mt16" :loading="loading" @click="loadStatus">重新检测</el-button>
        </div>
      </el-card>
    </el-col>

    <!-- 配置 -->
    <el-col :span="14">
      <el-card shadow="never" header="配置 API Key">
        <el-alert
          type="info"
          :closable="false"
          title="提交后系统将加密存储并自动连接测试；成功置为可用，失败不启用。完整 Key 不会回显。"
          class="mb16"
        />
        <el-form ref="formRef" :model="form" :rules="formRules" label-width="100px">
          <el-form-item label="API Key" prop="api_key">
            <el-input v-model="form.api_key" type="password" show-password placeholder="sk-..." />
          </el-form-item>
          <el-form-item label="Base URL">
            <el-input v-model="form.base_url" placeholder="可选，默认官方地址" />
          </el-form-item>
          <el-form-item label="模型名称">
            <el-input v-model="form.model_name" placeholder="可选" />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :loading="saving" @click="onSubmit">保存并测试连接</el-button>
          </el-form-item>
        </el-form>

        <el-result
          v-if="testResult"
          :icon="testResult.ok ? 'success' : 'error'"
          :title="testResult.ok ? '连接测试通过，AI 服务已启用' : '连接测试失败，未启用'"
          :sub-title="testResult.message"
        />
      </el-card>
    </el-col>
  </el-row>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { getAiStatus, submitAiKey, type AiConfigStatus, type AiKeyTestResult } from '@/api/settings'
import { useAppStore } from '@/stores/app'
import { formatDateTime } from '@/utils/format'
import { AI_STATUS } from '@/utils/constants'

const appStore = useAppStore()
const loading = ref(false)
const saving = ref(false)
const status = ref<AiConfigStatus | null>(null)
const testResult = ref<AiKeyTestResult | null>(null)
const formRef = ref<FormInstance>()
const form = reactive({ api_key: '', base_url: '', model_name: '' })
const formRules: FormRules = {
  api_key: [{ required: true, message: '请输入 API Key', trigger: 'blur' }],
}

async function loadStatus() {
  loading.value = true
  try {
    status.value = await getAiStatus()
    appStore.aiStatus = status.value.status
  } finally {
    loading.value = false
  }
}

async function onSubmit() {
  const ok = await formRef.value?.validate().catch(() => false)
  if (!ok) return
  saving.value = true
  try {
    testResult.value = await submitAiKey({
      api_key: form.api_key,
      base_url: form.base_url || undefined,
      model_name: form.model_name || undefined,
    })
    if (testResult.value.ok) {
      ElMessage.success('AI 服务已启用')
      form.api_key = ''
    } else {
      ElMessage.error(testResult.value.message || '连接测试失败')
    }
    await loadStatus()
  } finally {
    saving.value = false
  }
}

onMounted(() => loadStatus())
</script>

<style scoped>
.status-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 0;
  border-bottom: 1px dashed #ebeef5;
  font-size: 14px;
  color: #606266;
}
.status-line span:first-child {
  color: #909399;
}
.status-line code {
  background: #f4f4f5;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 13px;
}
.mt16 {
  margin-top: 16px;
}
.mb16 {
  margin-bottom: 16px;
}
</style>
