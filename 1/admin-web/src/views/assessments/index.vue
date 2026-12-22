<template>
  <el-card shadow="never">
    <div class="toolbar">
      <span class="hint">测评任务由教师人工维护：新建任务、上传试卷/资料文件、查看成绩</span>
      <el-button type="primary" style="margin-left: auto" @click="openCreate">新建测评任务</el-button>
    </div>

    <el-table v-loading="loading" :data="rows" border stripe>
      <el-table-column prop="title" label="任务标题" min-width="200" show-overflow-tooltip />
      <el-table-column prop="course_name" label="课程" width="150" />
      <el-table-column label="截止时间" width="160">
        <template #default="{ row }">{{ formatDateTime(row.deadline) }}</template>
      </el-table-column>
      <el-table-column prop="total_score" label="总分" width="80" />
      <el-table-column label="完成情况" width="160">
        <template #default="{ row }">
          <el-progress
            v-if="row.student_count"
            :percentage="Math.round(((row.submit_count ?? 0) / row.student_count) * 100)"
          />
          <span v-else>—</span>
        </template>
      </el-table-column>
      <el-table-column label="创建时间" width="160">
        <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="180" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openGrades(row)">成绩</el-button>
          <el-button v-if="row.file_id" link type="primary" @click="downloadFile(row.file_id!)">试卷</el-button>
          <el-button link type="danger" @click="onDelete(row)">删除</el-button>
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

  <!-- 新建任务 -->
  <el-dialog v-model="dialogVisible" title="新建测评任务" width="520px">
    <el-form ref="formRef" :model="form" :rules="formRules" label-width="90px">
      <el-form-item label="课程" prop="course_id">
        <el-select v-model="form.course_id" style="width: 100%">
          <el-option v-for="c in courses" :key="c.id" :label="c.name" :value="c.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="任务标题" prop="title">
        <el-input v-model="form.title" placeholder="如：第一单元随堂测验" />
      </el-form-item>
      <el-form-item label="截止时间" prop="deadline">
        <el-date-picker
          v-model="form.deadline"
          type="datetime"
          style="width: 100%"
          value-format="YYYY-MM-DDTHH:mm:ss+08:00"
          placeholder="选择截止时间"
        />
      </el-form-item>
      <el-form-item label="总分" prop="total_score">
        <el-input-number v-model="form.total_score" :min="1" :max="1000" />
      </el-form-item>
      <el-form-item label="试卷文件">
        <el-upload
          drag
          :auto-upload="false"
          :limit="1"
          accept=".pdf,.doc,.docx,.zip"
          :on-change="(f: UploadFile) => (form.file = (f.raw as File) ?? null)"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">可选，拖拽或 <em>点击选择</em>（≤ 50MB）</div>
        </el-upload>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="onSave">保存</el-button>
    </template>
  </el-dialog>

  <!-- 成绩抽屉 -->
  <el-drawer v-model="gradesDrawer" :title="`成绩 · ${current?.title ?? ''}`" size="560px">
    <el-table :data="grades" border size="small" v-loading="gradesLoading">
      <el-table-column prop="student_id" label="学号" width="110" />
      <el-table-column prop="name" label="姓名" width="90" />
      <el-table-column prop="class_name" label="班级" width="90" />
      <el-table-column label="分数" width="80">
        <template #default="{ row }">
          <span v-if="row.score !== null">{{ row.score }}</span>
          <el-tag v-else size="small" type="info">未提交</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="提交时间">
        <template #default="{ row }">{{ formatDateTime(row.submitted_at) }}</template>
      </el-table-column>
    </el-table>
  </el-drawer>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules, type UploadFile } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import {
  getAssessments, createAssessment, deleteAssessment, getAssessmentGrades,
  type Assessment, type AssessmentGrade,
} from '@/api/assessments'
import { getCourses, type Course } from '@/api/courses'
import { downloadFile } from '@/utils/download'
import { formatDateTime } from '@/utils/format'

const loading = ref(false)
const rows = ref<Assessment[]>([])
const total = ref(0)
const query = reactive({ page: 1, page_size: 20 })
const courses = ref<Course[]>([])

async function loadData(page?: number) {
  if (page) query.page = page
  loading.value = true
  try {
    const data = await getAssessments({ ...query })
    rows.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

/* ---------- 新建 ---------- */
const dialogVisible = ref(false)
const saving = ref(false)
const formRef = ref<FormInstance>()
const form = reactive({
  course_id: undefined as number | undefined,
  title: '',
  deadline: '',
  total_score: 100,
  file: null as File | null,
})
const formRules: FormRules = {
  course_id: [{ required: true, message: '请选择课程', trigger: 'change' }],
  title: [{ required: true, message: '请输入标题', trigger: 'blur' }],
  deadline: [{ required: true, message: '请选择截止时间', trigger: 'change' }],
}

function openCreate() {
  Object.assign(form, { course_id: undefined, title: '', deadline: '', total_score: 100, file: null })
  dialogVisible.value = true
}

async function onSave() {
  const ok = await formRef.value?.validate().catch(() => false)
  if (!ok) return
  saving.value = true
  try {
    await createAssessment({
      course_id: form.course_id!,
      title: form.title,
      deadline: form.deadline,
      total_score: form.total_score,
      file: form.file ?? undefined,
    })
    ElMessage.success('任务已创建')
    dialogVisible.value = false
    await loadData()
  } finally {
    saving.value = false
  }
}

async function onDelete(row: Assessment) {
  await ElMessageBox.confirm(`确认删除测评「${row.title}」？`, '删除测评', { type: 'warning' })
  await deleteAssessment(row.id)
  ElMessage.success('已删除')
  await loadData()
}

/* ---------- 成绩 ---------- */
const gradesDrawer = ref(false)
const gradesLoading = ref(false)
const grades = ref<AssessmentGrade[]>([])
const current = ref<Assessment | null>(null)

async function openGrades(row: Assessment) {
  current.value = row
  gradesDrawer.value = true
  gradesLoading.value = true
  try {
    grades.value = await getAssessmentGrades(row.id)
  } finally {
    gradesLoading.value = false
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
</style>
