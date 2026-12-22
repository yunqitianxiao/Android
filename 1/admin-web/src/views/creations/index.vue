<template>
  <el-card shadow="never">
    <div class="toolbar">
      <span class="hint">状态机：草稿 0 → 已发布 1 → 已关闭 2；退回作品由学生修改后重新提交（受次数上限约束）</span>
      <el-button type="primary" style="margin-left: auto" @click="openCreate">新建创作任务</el-button>
    </div>

    <el-table v-loading="loading" :data="rows" border stripe>
      <el-table-column prop="title" label="任务标题" min-width="180" show-overflow-tooltip />
      <el-table-column prop="course_name" label="课程" width="140" />
      <el-table-column label="截止时间" width="160">
        <template #default="{ row }">{{ formatDateTime(row.deadline) }}</template>
      </el-table-column>
      <el-table-column label="AI 辅助" width="90">
        <template #default="{ row }">
          <el-tag :type="row.ai_assist_enabled === 1 ? 'success' : 'info'" size="small">
            {{ row.ai_assist_enabled === 1 ? '开启' : '关闭' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="CREATION_TASK_STATUS[row.status]?.type" size="small">
            {{ CREATION_TASK_STATUS[row.status]?.text }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="提交情况" width="150">
        <template #default="{ row }">
          <span v-if="row.work_count">{{ row.submitted_count ?? 0 }} / {{ row.work_count }}</span>
          <span v-else>—</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="260" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openWorks(row)">作品</el-button>
          <el-button v-if="row.status === 0" link type="success" @click="onSetStatus(row, 1)">发布</el-button>
          <el-button v-if="row.status === 1" link type="warning" @click="onSetStatus(row, 2)">关闭</el-button>
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button v-if="row.status === 0" link type="danger" @click="onDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-pagination
      class="pager"
      layout="total, prev, pager, next"
      :total="total"
      v-model:current-page="query.page"
      :page-size="query.page_size"
      @change="loadData"
    />
  </el-card>

  <!-- 新建 / 编辑任务 -->
  <el-dialog v-model="dialogVisible" :title="editing ? '编辑创作任务' : '新建创作任务'" width="560px">
    <el-form ref="formRef" :model="form" :rules="formRules" label-width="110px">
      <el-form-item label="课程" prop="course_id">
        <el-select v-model="form.course_id" style="width: 100%">
          <el-option v-for="c in courses" :key="c.id" :label="c.name" :value="c.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="任务标题" prop="title">
        <el-input v-model="form.title" placeholder="如：短视频脚本创作" />
      </el-form-item>
      <el-form-item label="任务要求" prop="requirements">
        <el-input v-model="form.requirements" type="textarea" :rows="5" placeholder="创作主题、形式、篇幅、评分侧重等" />
      </el-form-item>
      <el-form-item label="截止时间" prop="deadline">
        <el-date-picker
          v-model="form.deadline"
          type="datetime"
          style="width: 100%"
          value-format="YYYY-MM-DDTHH:mm:ss+08:00"
        />
      </el-form-item>
      <el-form-item label="AI 辅助">
        <el-switch v-model="form.ai_assist_enabled" active-text="允许学生使用 AI 求助" />
      </el-form-item>
      <el-form-item label="提交次数上限">
        <el-input-number v-model="form.max_submit_count" :min="1" :max="10" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="onSave">保存</el-button>
    </template>
  </el-dialog>

  <!-- 作品抽屉 -->
  <el-drawer v-model="worksDrawer" :title="`作品列表 · ${currentTask?.title ?? ''}`" size="720px">
    <el-table v-loading="worksLoading" :data="works" border size="small">
      <el-table-column prop="student_id" label="学号" width="100" />
      <el-table-column prop="name" label="姓名" width="80" />
      <el-table-column prop="title" label="作品标题" min-width="140" show-overflow-tooltip />
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="CREATION_WORK_STATUS[row.status]?.type" size="small">
            {{ CREATION_WORK_STATUS[row.status]?.text }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="AI 参与" width="80">
        <template #default="{ row }">
          <el-tag v-if="row.ai_involved === 1" type="warning" size="small">已声明</el-tag>
          <span v-else>—</span>
        </template>
      </el-table-column>
      <el-table-column label="提交时间" width="150">
        <template #default="{ row }">{{ formatDateTime(row.submitted_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="130" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="openWorkDetail(row)">查看</el-button>
          <el-button
            v-if="row.status === 'submitted'"
            link
            type="warning"
            size="small"
            @click="openFeedback(row)"
          >
            反馈
          </el-button>
        </template>
      </el-table-column>
    </el-table>
  </el-drawer>

  <!-- 作品详情 -->
  <el-dialog v-model="detailVisible" title="作品详情" width="640px">
    <template v-if="detailWork">
      <el-descriptions :column="2" border size="small">
        <el-descriptions-item label="作者">{{ detailWork.name }}（{{ detailWork.student_id }}）</el-descriptions-item>
        <el-descriptions-item label="班级">{{ detailWork.class_name }}</el-descriptions-item>
        <el-descriptions-item label="状态">{{ CREATION_WORK_STATUS[detailWork.status]?.text }}</el-descriptions-item>
        <el-descriptions-item label="提交次数">{{ detailWork.submit_count }}</el-descriptions-item>
        <el-descriptions-item label="提交时间" :span="2">{{ formatDateTime(detailWork.submitted_at) }}</el-descriptions-item>
      </el-descriptions>
      <div class="detail-content">{{ detailWork.content }}</div>
      <div v-if="detailWork.file_id" class="detail-file">
        <el-button size="small" @click="downloadWorkFile(detailWork.file_id)">
          下载附件：{{ detailWork.file_name ?? '附件' }}
        </el-button>
      </div>
      <div v-if="detailWork.teacher_comment" class="teacher-comment">
        教师意见：{{ detailWork.teacher_comment }}
      </div>
    </template>
  </el-dialog>

  <!-- 教师反馈 -->
  <el-dialog v-model="feedbackVisible" title="教师反馈" width="480px">
    <el-alert
      type="info"
      :closable="false"
      title="「退回」后学生可修改并重新提交（受任务提交次数上限约束）；「通过」仅记录意见"
    />
    <el-input
      v-model="feedbackComment"
      type="textarea"
      :rows="4"
      class="mt16"
      placeholder="填写反馈意见 / 退回原因"
    />
    <template #footer>
      <el-button @click="feedbackVisible = false">取消</el-button>
      <el-button :loading="savingFeedback" @click="onFeedback('approve')">通过</el-button>
      <el-button type="warning" :loading="savingFeedback" @click="onFeedback('return')">退回</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  getCreationTasks, createCreationTask, updateCreationTask, deleteCreationTask, setCreationTaskStatus,
  getCreationWorks, feedbackWork, downloadWorkFile,
  type CreationTask, type CreationWork,
} from '@/api/creations'
import { getCourses, type Course } from '@/api/courses'
import { formatDateTime } from '@/utils/format'
import { CREATION_TASK_STATUS, CREATION_WORK_STATUS } from '@/utils/constants'

const loading = ref(false)
const rows = ref<CreationTask[]>([])
const total = ref(0)
const query = reactive({ page: 1, page_size: 20 })
const courses = ref<Course[]>([])

async function loadData(page?: number) {
  if (page) query.page = page
  loading.value = true
  try {
    const data = await getCreationTasks({ ...query })
    rows.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

/* ---------- 任务 CRUD ---------- */
const dialogVisible = ref(false)
const saving = ref(false)
const editing = ref<CreationTask | null>(null)
const formRef = ref<FormInstance>()
const form = reactive({
  course_id: undefined as number | undefined,
  title: '',
  requirements: '',
  deadline: '',
  ai_assist_enabled: true,
  max_submit_count: 3,
})
const formRules: FormRules = {
  course_id: [{ required: true, message: '请选择课程', trigger: 'change' }],
  title: [{ required: true, message: '请输入标题', trigger: 'blur' }],
  requirements: [{ required: true, message: '请填写任务要求', trigger: 'blur' }],
  deadline: [{ required: true, message: '请选择截止时间', trigger: 'change' }],
}

function openCreate() {
  editing.value = null
  Object.assign(form, { course_id: undefined, title: '', requirements: '', deadline: '', ai_assist_enabled: true, max_submit_count: 3 })
  dialogVisible.value = true
}

function openEdit(row: CreationTask) {
  editing.value = row
  Object.assign(form, {
    course_id: row.course_id,
    title: row.title,
    requirements: row.requirements,
    deadline: row.deadline,
    ai_assist_enabled: row.ai_assist_enabled === 1,
    max_submit_count: row.max_submit_count,
  })
  dialogVisible.value = true
}

async function onSave() {
  const ok = await formRef.value?.validate().catch(() => false)
  if (!ok) return
  saving.value = true
  try {
    const payload = {
      ...form,
      course_id: form.course_id!,
      ai_assist_enabled: (form.ai_assist_enabled ? 1 : 0) as 0 | 1,
    }
    if (editing.value) await updateCreationTask(editing.value.id, payload)
    else await createCreationTask(payload)
    ElMessage.success('已保存')
    dialogVisible.value = false
    await loadData()
  } finally {
    saving.value = false
  }
}

async function onSetStatus(row: CreationTask, status: 1 | 2) {
  const action = status === 1 ? '发布' : '关闭'
  await ElMessageBox.confirm(`确认${action}创作任务「${row.title}」？`, action + '任务', { type: 'warning' })
  await setCreationTaskStatus(row.id, status)
  ElMessage.success(`已${action}`)
  await loadData()
}

async function onDelete(row: CreationTask) {
  await ElMessageBox.confirm(`确认删除草稿任务「${row.title}」？`, '删除任务', { type: 'error' })
  await deleteCreationTask(row.id)
  ElMessage.success('已删除')
  await loadData()
}

/* ---------- 作品 ---------- */
const worksDrawer = ref(false)
const worksLoading = ref(false)
const works = ref<CreationWork[]>([])
const currentTask = ref<CreationTask | null>(null)

async function openWorks(row: CreationTask) {
  currentTask.value = row
  worksDrawer.value = true
  worksLoading.value = true
  try {
    const data = await getCreationWorks(row.id, { page: 1, page_size: 100 })
    works.value = data.items
  } finally {
    worksLoading.value = false
  }
}

/* ---------- 作品详情 ---------- */
const detailVisible = ref(false)
const detailWork = ref<CreationWork | null>(null)

function openWorkDetail(row: CreationWork) {
  detailWork.value = row
  detailVisible.value = true
}

/* ---------- 反馈 ---------- */
const feedbackVisible = ref(false)
const feedbackWorkItem = ref<CreationWork | null>(null)
const feedbackComment = ref('')
const savingFeedback = ref(false)

function openFeedback(row: CreationWork) {
  feedbackWorkItem.value = row
  feedbackComment.value = ''
  feedbackVisible.value = true
}

async function onFeedback(action: 'approve' | 'return') {
  if (!feedbackComment.value.trim()) {
    ElMessage.warning('请填写反馈意见')
    return
  }
  savingFeedback.value = true
  try {
    await feedbackWork(feedbackWorkItem.value!.id, { action, comment: feedbackComment.value.trim() })
    ElMessage.success(action === 'return' ? '已退回' : '已记录意见')
    feedbackVisible.value = false
    if (currentTask.value) await openWorks(currentTask.value)
  } finally {
    savingFeedback.value = false
  }
}

onMounted(async () => {
  const c = await getCourses({ page: 1, page_size: 100 })
  courses.value = c.items
  await loadData()
})
</script>

<style scoped>
.toolbar {
  display: flex;
  align-items: center;
  margin-bottom: 16px;
}
.hint {
  font-size: 12px;
  color: #c0c4cc;
}
.pager {
  margin-top: 16px;
  justify-content: flex-end;
}
.detail-content {
  margin-top: 16px;
  padding: 12px;
  background: #f7f8fa;
  border-radius: 6px;
  white-space: pre-wrap;
  line-height: 1.7;
  max-height: 320px;
  overflow-y: auto;
}
.detail-file {
  margin-top: 12px;
}
.teacher-comment {
  margin-top: 12px;
  padding: 10px 12px;
  background: #fdf6ec;
  border-radius: 6px;
  color: #b88230;
  font-size: 13px;
}
.mt16 {
  margin-top: 16px;
}
</style>
