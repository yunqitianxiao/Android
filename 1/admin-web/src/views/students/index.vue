<template>
  <el-card shadow="never">
    <!-- 筛选区 -->
    <div class="toolbar">
      <el-input
        v-model="query.keyword"
        placeholder="学号 / 姓名"
        clearable
        style="width: 200px"
        @keyup.enter="loadData(1)"
      />
      <el-input
        v-model="query.class_name"
        placeholder="班级"
        clearable
        style="width: 160px"
        @keyup.enter="loadData(1)"
      />
      <el-select v-model="query.status" placeholder="状态" clearable style="width: 120px">
        <el-option label="正常" :value="1" />
        <el-option label="禁用" :value="0" />
      </el-select>
      <el-button type="primary" @click="loadData(1)">查询</el-button>

      <div class="toolbar-right">
        <el-button type="success" @click="showImport = true">批量导入</el-button>
        <el-button type="primary" @click="openCreate">新增学生</el-button>
      </div>
    </div>

    <el-table v-loading="loading" :data="rows" border stripe>
      <el-table-column prop="student_id" label="学号" width="130" />
      <el-table-column prop="name" label="姓名" width="120" />
      <el-table-column prop="major" label="专业" min-width="150" show-overflow-tooltip />
      <el-table-column prop="class_name" label="班级" width="120" />
      <el-table-column label="密码状态" width="110">
        <template #default="{ row }">
          <el-tag v-if="row.password_changed === 0" type="warning" size="small">
            初始密码
          </el-tag>
          <el-tag v-else type="success" size="small">已修改</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="USER_STATUS_LABELS[row.status]?.type" size="small">
            {{ USER_STATUS_LABELS[row.status]?.text }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="创建时间" width="160">
        <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="240" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="warning" @click="onResetPassword(row)">重置密码</el-button>
          <el-button link :type="row.status === 1 ? 'danger' : 'success'" @click="onToggleStatus(row)">
            {{ row.status === 1 ? '停用' : '启用' }}
          </el-button>
          <el-button link type="danger" @click="onDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-pagination
      class="pager"
      layout="total, sizes, prev, pager, next, jumper"
      :total="total"
      v-model:current-page="query.page"
      v-model:page-size="query.page_size"
      :page-sizes="[10, 20, 50, 100]"
      @change="loadData"
    />
  </el-card>

  <!-- 新增 / 编辑 -->
  <el-dialog v-model="dialogVisible" :title="editing ? '编辑学生' : '新增学生'" width="460px">
    <el-form ref="formRef" :model="form" :rules="formRules" label-width="80px">
      <el-form-item label="学号" prop="student_id">
        <el-input v-model="form.student_id" :disabled="!!editing" placeholder="8-12 位纯数字" />
      </el-form-item>
      <el-form-item label="姓名" prop="name">
        <el-input v-model="form.name" />
      </el-form-item>
      <el-form-item label="专业" prop="major">
        <el-input v-model="form.major" />
      </el-form-item>
      <el-form-item label="班级" prop="class_name">
        <el-input v-model="form.class_name" placeholder="如：编导2401" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="onSave">保存</el-button>
    </template>
  </el-dialog>

  <!-- 批量导入 -->
  <el-dialog v-model="showImport" title="学号批量导入" width="480px">
    <el-alert
      type="info"
      :closable="false"
      title="Excel 列：student_id、name、major、class_name；导入后初始密码统一为 123456"
    />
    <el-upload
      class="mt16"
      drag
      accept=".xlsx,.xls"
      :auto-upload="false"
      :limit="1"
      :on-change="onImportFileChange"
    >
      <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
      <div class="el-upload__text">拖拽 Excel 到此处，或 <em>点击选择</em></div>
    </el-upload>

    <!-- 导入结果 -->
    <div v-if="importResult" class="mt16">
      <el-alert
        :type="importResult.failed.length ? 'warning' : 'success'"
        :closable="false"
        :title="`成功导入 ${importResult.ok_count} 条，失败 ${importResult.failed.length} 条`"
      />
      <div v-if="importResult.failed.length" class="fail-list">
        <div v-for="f in importResult.failed" :key="f.row" class="fail-item">
          第 {{ f.row }} 行：{{ f.reason }}
        </div>
      </div>
      <el-button
        v-if="importResult.export_url"
        class="mt8"
        size="small"
        @click="downloadImportResult(importResult.export_url)"
      >
        下载账号分配清单
      </el-button>
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules, type UploadFile } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import {
  getStudents, createStudent, updateStudent, deleteStudent,
  importStudents, resetStudentPassword, downloadImportResult,
  type Student, type StudentImportResult, type StudentQuery,
} from '@/api/students'
import { formatDateTime } from '@/utils/format'
import { USER_STATUS_LABELS, DEFAULT_STUDENT_PASSWORD } from '@/utils/constants'

const loading = ref(false)
const rows = ref<Student[]>([])
const total = ref(0)
const query = reactive<StudentQuery>({ page: 1, page_size: 20, keyword: '', class_name: '' })

async function loadData(page?: number) {
  if (page) query.page = page
  loading.value = true
  try {
    const data = await getStudents({ ...query })
    rows.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

/* ---------- 新增 / 编辑 ---------- */
const dialogVisible = ref(false)
const saving = ref(false)
const editing = ref<Student | null>(null)
const formRef = ref<FormInstance>()
const form = reactive({ student_id: '', name: '', major: '', class_name: '' })
const formRules: FormRules = {
  student_id: [
    { required: true, message: '请输入学号', trigger: 'blur' },
    { pattern: /^\d{8,12}$/, message: '学号为 8-12 位纯数字', trigger: 'blur' },
  ],
  name: [{ required: true, message: '请输入姓名', trigger: 'blur' }],
}

function openCreate() {
  editing.value = null
  Object.assign(form, { student_id: '', name: '', major: '', class_name: '' })
  dialogVisible.value = true
}

function openEdit(row: Student) {
  editing.value = row
  Object.assign(form, {
    student_id: row.student_id,
    name: row.name,
    major: row.major,
    class_name: row.class_name,
  })
  dialogVisible.value = true
}

async function onSave() {
  const ok = await formRef.value?.validate().catch(() => false)
  if (!ok) return
  saving.value = true
  try {
    if (editing.value) {
      await updateStudent(editing.value.id, {
        name: form.name,
        major: form.major,
        class_name: form.class_name,
      })
      ElMessage.success('已保存')
    } else {
      await createStudent({ ...form })
      ElMessage.success(`已创建，初始密码 ${DEFAULT_STUDENT_PASSWORD}`)
    }
    dialogVisible.value = false
    await loadData()
  } finally {
    saving.value = false
  }
}

async function onResetPassword(row: Student) {
  await ElMessageBox.confirm(
    `确认将「${row.name}（${row.student_id}）」密码重置为 ${DEFAULT_STUDENT_PASSWORD}？`,
    '重置密码',
    { type: 'warning' },
  )
  await resetStudentPassword(row.id)
  ElMessage.success('密码已重置')
  await loadData()
}

async function onToggleStatus(row: Student) {
  const next = row.status === 1 ? 0 : 1
  const action = next === 1 ? '启用' : '停用'
  await ElMessageBox.confirm(`确认${action}「${row.name}」的账号？`, action + '账号', { type: 'warning' })
  await updateStudent(row.id, { status: next as 0 | 1 })
  ElMessage.success(`已${action}`)
  await loadData()
}

async function onDelete(row: Student) {
  await ElMessageBox.confirm(`确认删除「${row.name}（${row.student_id}）」？该操作不可恢复。`, '删除学生', { type: 'error' })
  await deleteStudent(row.id)
  ElMessage.success('已删除')
  await loadData()
}

/* ---------- 批量导入 ---------- */
const showImport = ref(false)
const importResult = ref<StudentImportResult | null>(null)
const importFile = ref<File | null>(null)

async function onImportFileChange(file: UploadFile) {
  importFile.value = (file.raw as File) ?? null
  importResult.value = null
  if (!importFile.value) return
  importResult.value = await importStudents(importFile.value)
  await loadData()
}

onMounted(() => loadData())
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
.mt16 {
  margin-top: 16px;
}
.mt8 {
  margin-top: 8px;
}
.fail-list {
  max-height: 180px;
  overflow-y: auto;
  margin-top: 8px;
  padding: 8px 12px;
  background: #fdf6ec;
  border-radius: 4px;
}
.fail-item {
  font-size: 12px;
  color: #b88230;
  line-height: 22px;
}
</style>
