<template>
  <el-card shadow="never" header="Skill 版本管理">
    <el-alert
      type="info"
      :closable="false"
      title="Skill（skill.md）定义小新 AI 助手的人设、能力边界与回复规范；热重载无需重启后端服务"
      class="mb16"
    />

    <el-table v-loading="loading" :data="skills" border>
      <el-table-column prop="name" label="名称" width="160" />
      <el-table-column prop="version" label="版本" width="120" />
      <el-table-column prop="file_path" label="文件路径" min-width="220" show-overflow-tooltip />
      <el-table-column label="状态" width="120">
        <template #default="{ row }">
          <el-tag :type="row.active === 1 ? 'success' : 'info'" size="small">
            {{ row.active === 1 ? '当前生效' : '历史版本' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="加载时间" width="170">
        <template #default="{ row }">{{ formatDateTime(row.loaded_at) }}</template>
      </el-table-column>
      <el-table-column prop="description" label="说明" min-width="220" show-overflow-tooltip />
    </el-table>

    <div class="actions">
      <el-button type="primary" :loading="reloading" @click="onReload">热重载 Skill</el-button>
    </div>
  </el-card>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getSkillInfo, reloadSkill, type SkillInfo } from '@/api/settings'
import { formatDateTime } from '@/utils/format'

const loading = ref(false)
const reloading = ref(false)
const skills = ref<SkillInfo[]>([])

async function loadData() {
  loading.value = true
  try {
    skills.value = await getSkillInfo()
  } finally {
    loading.value = false
  }
}

async function onReload() {
  await ElMessageBox.confirm(
    '热重载将重新读取 skill.md 并替换当前生效版本，进行中的对话下一轮生效。确认执行？',
    '热重载 Skill',
    { type: 'warning' },
  )
  reloading.value = true
  try {
    const res = await reloadSkill()
    ElMessage.success(`已重载，评分锚点 ${res.rubric_version}`)
    await loadData()
  } finally {
    reloading.value = false
  }
}

onMounted(() => loadData())
</script>

<style scoped>
.mb16 {
  margin-bottom: 16px;
}
.actions {
  margin-top: 16px;
}
</style>
