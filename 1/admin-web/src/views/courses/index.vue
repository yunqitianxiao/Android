<template>
  <el-card shadow="never">
    <div class="toolbar">
      <el-button type="primary" @click="openCreate">新增课程</el-button>
      <span class="hint">点击课程行的「章节管理」维护章节目录</span>
    </div>

    <el-table v-loading="loading" :data="rows" border stripe>
      <el-table-column prop="name" label="课程名称" min-width="180" />
      <el-table-column prop="code" label="课程代码" width="120" />
      <el-table-column prop="semester" label="学期" width="140" />
      <el-table-column prop="teacher_name" label="授课教师" width="110" />
      <el-table-column prop="student_count" label="学生数" width="90" />
      <el-table-column label="操作" width="220" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openChapters(row)">章节管理</el-button>
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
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

  <!-- 课程编辑 -->
  <el-dialog v-model="dialogVisible" :title="editing ? '编辑课程' : '新增课程'" width="460px">
    <el-form ref="formRef" :model="form" :rules="formRules" label-width="90px">
      <el-form-item label="课程名称" prop="name">
        <el-input v-model="form.name" placeholder="如：新媒体概论" />
      </el-form-item>
      <el-form-item label="课程代码" prop="code">
        <el-input v-model="form.code" />
      </el-form-item>
      <el-form-item label="学期" prop="semester">
        <el-input v-model="form.semester" placeholder="如：2026-2027-1" />
      </el-form-item>
      <el-form-item label="授课教师" prop="teacher_name">
        <el-input v-model="form.teacher_name" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="onSave">保存</el-button>
    </template>
  </el-dialog>

  <!-- 章节管理抽屉 -->
  <el-drawer v-model="chapterDrawer" :title="`章节管理 · ${currentCourse?.name ?? ''}`" size="460px">
    <div style="margin-bottom: 12px">
      <el-button type="primary" size="small" @click="onAddChapter">新增章节</el-button>
    </div>
    <el-table :data="chapters" border size="small">
      <el-table-column prop="sort_order" label="序号" width="60" />
      <el-table-column label="章节标题">
        <template #default="{ row }">
          <el-input v-if="editingChapterId === row.id" v-model="chapterTitle" size="small" />
          <span v-else>{{ row.title }}</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="150">
        <template #default="{ row }">
          <template v-if="editingChapterId === row.id">
            <el-button link type="primary" size="small" @click="onSaveChapter(row)">保存</el-button>
            <el-button link size="small" @click="editingChapterId = null">取消</el-button>
          </template>
          <template v-else>
            <el-button link type="primary" size="small" @click="onEditChapter(row)">编辑</el-button>
            <el-button link type="danger" size="small" @click="onDeleteChapter(row)">删除</el-button>
          </template>
        </template>
      </el-table-column>
    </el-table>
  </el-drawer>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  getCourses, createCourse, updateCourse, deleteCourse,
  getChapters, createChapter, updateChapter, deleteChapter,
  type Course, type Chapter,
} from '@/api/courses'

const loading = ref(false)
const rows = ref<Course[]>([])
const total = ref(0)
const query = reactive({ page: 1, page_size: 20 })

async function loadData(page?: number) {
  if (page) query.page = page
  loading.value = true
  try {
    const data = await getCourses({ ...query })
    rows.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

/* ---------- 课程 CRUD ---------- */
const dialogVisible = ref(false)
const saving = ref(false)
const editing = ref<Course | null>(null)
const formRef = ref<FormInstance>()
const form = reactive({ name: '', code: '', semester: '', teacher_name: '' })
const formRules: FormRules = {
  name: [{ required: true, message: '请输入课程名称', trigger: 'blur' }],
  code: [{ required: true, message: '请输入课程代码', trigger: 'blur' }],
}

function openCreate() {
  editing.value = null
  Object.assign(form, { name: '', code: '', semester: '', teacher_name: '' })
  dialogVisible.value = true
}

function openEdit(row: Course) {
  editing.value = row
  Object.assign(form, {
    name: row.name,
    code: row.code,
    semester: row.semester,
    teacher_name: row.teacher_name,
  })
  dialogVisible.value = true
}

async function onSave() {
  const ok = await formRef.value?.validate().catch(() => false)
  if (!ok) return
  saving.value = true
  try {
    if (editing.value) await updateCourse(editing.value.id, { ...form })
    else await createCourse({ ...form })
    ElMessage.success('已保存')
    dialogVisible.value = false
    await loadData()
  } finally {
    saving.value = false
  }
}

async function onDelete(row: Course) {
  await ElMessageBox.confirm(`确认删除课程「${row.name}」？关联章节与资料将一并失效。`, '删除课程', { type: 'error' })
  await deleteCourse(row.id)
  ElMessage.success('已删除')
  await loadData()
}

/* ---------- 章节管理 ---------- */
const chapterDrawer = ref(false)
const currentCourse = ref<Course | null>(null)
const chapters = ref<Chapter[]>([])
const editingChapterId = ref<number | null>(null)
const chapterTitle = ref('')

async function openChapters(row: Course) {
  currentCourse.value = row
  editingChapterId.value = null
  chapterDrawer.value = true
  chapters.value = await getChapters(row.id)
}

async function onAddChapter() {
  const course = currentCourse.value
  if (!course) return
  let input = ''
  const ok = await ElMessageBox.prompt('请输入章节标题', '新增章节', {
    inputPattern: /\S+/,
    inputErrorMessage: '标题不能为空',
  })
    .then((r) => ((input = r.value), true))
    .catch(() => false)
  if (!ok) return
  const sortOrder = (chapters.value.at(-1)?.sort_order ?? 0) + 1
  await createChapter(course.id, { title: input, sort_order: sortOrder })
  chapters.value = await getChapters(course.id)
}

function onEditChapter(row: Chapter) {
  editingChapterId.value = row.id
  chapterTitle.value = row.title
}

async function onSaveChapter(row: Chapter) {
  if (!chapterTitle.value.trim()) return
  await updateChapter(row.id, { title: chapterTitle.value.trim() })
  editingChapterId.value = null
  if (currentCourse.value) chapters.value = await getChapters(currentCourse.value.id)
  ElMessage.success('已保存')
}

async function onDeleteChapter(row: Chapter) {
  await ElMessageBox.confirm(`确认删除章节「${row.title}」？`, '删除章节', { type: 'warning' })
  await deleteChapter(row.id)
  if (currentCourse.value) chapters.value = await getChapters(currentCourse.value.id)
}

onMounted(() => loadData())
</script>

<style scoped>
.toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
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
