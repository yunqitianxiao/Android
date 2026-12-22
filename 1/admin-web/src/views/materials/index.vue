<template>
  <el-card shadow="never">
    <div class="toolbar">
      <el-select v-model="query.course_id" placeholder="按课程筛选" clearable style="width: 200px" @change="loadData(1)">
        <el-option v-for="c in courses" :key="c.id" :label="c.name" :value="c.id" />
      </el-select>
      <el-input
        v-model="query.keyword"
        placeholder="资料标题"
        clearable
        style="width: 200px"
        @keyup.enter="loadData(1)"
      />
      <el-button type="primary" @click="loadData(1)">查询</el-button>
      <div class="toolbar-right">
        <el-button type="primary" @click="openUpload">上传资料</el-button>
      </div>
    </div>

    <el-table v-loading="loading" :data="rows" border stripe>
      <el-table-column prop="title" label="资料标题" min-width="200" show-overflow-tooltip />
      <el-table-column label="课程" width="160">
        <template #default="{ row }">{{ courseName(row.course_id) }}</template>
      </el-table-column>
      <el-table-column prop="file_name" label="文件名" min-width="180" show-overflow-tooltip />
      <el-table-column label="大小" width="100">
        <template #default="{ row }">{{ formatSize(row.file_size) }}</template>
      </el-table-column>
      <el-table-column prop="visible_range" label="可见范围" width="120" />
      <el-table-column label="上传时间" width="160">
        <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="140" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="downloadMaterial(row.file_id)">下载</el-button>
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

  <!-- 上传 -->
  <el-dialog v-model="uploadVisible" title="上传课程资料" width="520px">
    <el-form ref="formRef" :model="form" :rules="formRules" label-width="90px">
      <el-form-item label="课程" prop="course_id">
        <el-select v-model="form.course_id" style="width: 100%" @change="onCourseChange">
          <el-option v-for="c in courses" :key="c.id" :label="c.name" :value="c.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="章节" prop="chapter_id">
        <el-select v-model="form.chapter_id" clearable style="width: 100%" placeholder="可选">
          <el-option v-for="ch in chapters" :key="ch.id" :label="`${ch.sort_order}. ${ch.title}`" :value="ch.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="资料标题" prop="title">
        <el-input v-model="form.title" />
      </el-form-item>
      <el-form-item label="可见范围" prop="visible_scope">
        <el-select v-model="form.visible_scope" style="width: 100%">
          <el-option label="选课学生" value="enrolled" />
          <el-option label="全部学生" value="all" />
        </el-select>
      </el-form-item>
      <el-form-item label="文件" prop="file">
        <el-upload
          drag
          :auto-upload="false"
          :limit="1"
          accept=".pdf,.doc,.docx,.ppt,.pptx,.mp4,.zip,.rar"
          :on-change="(f: UploadFile) => (form.file = (f.raw as File) ?? null)"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">拖拽文件到此处，或 <em>点击选择</em>（单文件 ≤ 50MB）</div>
        </el-upload>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="uploadVisible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="onUpload">上传</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules, type UploadFile } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import {
  getMaterials, uploadMaterial, deleteMaterial, downloadMaterial,
  getCourses, getChapters, type CourseMaterial, type Course, type Chapter,
} from '@/api/courses'
import { formatDateTime } from '@/utils/format'
import { MAX_UPLOAD_MB } from '@/utils/constants'

const loading = ref(false)
const rows = ref<CourseMaterial[]>([])
const total = ref(0)
const courses = ref<Course[]>([])
const query = reactive({ page: 1, page_size: 20, course_id: undefined as number | undefined, keyword: '' })

const courseName = (id: number) => courses.value.find((c) => c.id === id)?.name ?? id

function formatSize(bytes: number): string {
  if (!bytes) return '—'
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

async function loadData(page?: number) {
  if (page) query.page = page
  loading.value = true
  try {
    const data = await getMaterials({ ...query, keyword: query.keyword || undefined })
    rows.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

/* ---------- 上传 ---------- */
const uploadVisible = ref(false)
const saving = ref(false)
const formRef = ref<FormInstance>()
const chapters = ref<Chapter[]>([])
const form = reactive({
  course_id: undefined as number | undefined,
  chapter_id: undefined as number | undefined,
  title: '',
  visible_scope: 'enrolled',
  file: null as File | null,
})
const formRules: FormRules = {
  course_id: [{ required: true, message: '请选择课程', trigger: 'change' }],
  title: [{ required: true, message: '请输入资料标题', trigger: 'blur' }],
  file: [{ required: true, message: '请选择文件', trigger: 'change' }],
}

function openUpload() {
  Object.assign(form, { course_id: undefined, chapter_id: undefined, title: '', visible_scope: 'enrolled', file: null })
  chapters.value = []
  uploadVisible.value = true
}

async function onCourseChange(courseId: number) {
  form.chapter_id = undefined
  chapters.value = await getChapters(courseId)
}

async function onUpload() {
  const ok = await formRef.value?.validate().catch(() => false)
  if (!ok) return
  if (!form.file) return
  if (form.file.size > MAX_UPLOAD_MB * 1024 * 1024) {
    ElMessage.error(`文件大小超过 ${MAX_UPLOAD_MB}MB 上限`)
    return
  }
  saving.value = true
  try {
    await uploadMaterial(form.file, {
      course_id: form.course_id!,
      chapter_id: form.chapter_id,
      title: form.title,
      visible_scope: form.visible_scope,
    })
    ElMessage.success('上传成功')
    uploadVisible.value = false
    await loadData(1)
  } finally {
    saving.value = false
  }
}

async function onDelete(row: CourseMaterial) {
  await ElMessageBox.confirm(`确认删除资料「${row.title}」？`, '删除资料', { type: 'warning' })
  await deleteMaterial(row.id)
  ElMessage.success('已删除')
  await loadData()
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
  gap: 10px;
  margin-bottom: 16px;
}
.toolbar-right {
  margin-left: auto;
}
.pager {
  margin-top: 16px;
  justify-content: flex-end;
}
</style>
