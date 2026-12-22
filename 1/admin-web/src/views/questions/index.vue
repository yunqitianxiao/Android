<template>
  <el-card shadow="never">
    <div class="toolbar">
      <el-select v-model="query.type" placeholder="题型" clearable style="width: 130px" @change="loadData(1)">
        <el-option v-for="t in QUESTION_TYPE_OPTIONS" :key="t.value" :label="t.label" :value="t.value" />
      </el-select>
      <el-input
        v-model="query.keyword"
        placeholder="题干关键词"
        clearable
        style="width: 220px"
        @keyup.enter="loadData(1)"
      />
      <el-button type="primary" @click="loadData(1)">查询</el-button>
      <div class="toolbar-right">
        <el-button type="success" @click="showImport = true">批量导入</el-button>
        <el-button type="primary" @click="openCreate">录入题目</el-button>
      </div>
    </div>

    <el-table v-loading="loading" :data="rows" border stripe>
      <el-table-column label="题型" width="90">
        <template #default="{ row }">
          <el-tag size="small" effect="plain">{{ QUESTION_TYPE_LABELS[row.type] ?? row.type }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="stem" label="题干" min-width="300" show-overflow-tooltip />
      <el-table-column prop="score" label="分值" width="80" />
      <el-table-column label="难度" width="90">
        <template #default="{ row }">
          <el-rate :model-value="row.difficulty" disabled size="small" />
        </template>
      </el-table-column>
      <el-table-column label="操作" width="140" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="danger" @click="onDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-pagination
      class="pager"
      layout="total, sizes, prev, pager, next"
      :total="total"
      v-model:current-page="query.page"
      v-model:page-size="query.page_size"
      :page-sizes="[10, 20, 50]"
      @change="loadData"
    />
  </el-card>

  <!-- 录入 / 编辑 -->
  <el-dialog v-model="dialogVisible" :title="editing ? '编辑题目' : '录入题目'" width="640px">
    <el-form ref="formRef" :model="form" :rules="formRules" label-width="90px">
      <el-form-item label="所属课程" prop="course_id">
        <el-select v-model="form.course_id" placeholder="请选择课程" style="width: 260px">
          <el-option v-for="c in courses" :key="c.id" :label="c.name" :value="c.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="题型" prop="type">
        <el-radio-group v-model="form.type" @change="onTypeChange">
          <el-radio-button v-for="t in QUESTION_TYPE_OPTIONS" :key="t.value" :value="t.value">
            {{ t.label }}
          </el-radio-button>
        </el-radio-group>
      </el-form-item>
      <el-form-item label="题干" prop="stem">
        <el-input v-model="form.stem" type="textarea" :rows="3" />
      </el-form-item>

      <!-- 选择题选项 -->
      <template v-if="form.type === 'single' || form.type === 'multiple'">
        <el-form-item
          v-for="(_, i) in form.options"
          :key="i"
          :label="`选项 ${String.fromCharCode(65 + i)}`"
        >
          <div class="option-row">
            <el-input v-model="form.options[i]" />
            <el-button
              link
              type="danger"
              :disabled="form.options.length <= 2"
              @click="form.options.splice(i, 1)"
            >
              删除
            </el-button>
          </div>
        </el-form-item>
        <el-form-item label=" ">
          <el-button size="small" @click="form.options.push('')">+ 添加选项</el-button>
        </el-form-item>
        <el-form-item label="答案" prop="answer">
          <el-select
            v-model="answerLetters"
            :multiple="form.type === 'multiple'"
            style="width: 240px"
          >
            <el-option
              v-for="(_, i) in form.options"
              :key="i"
              :label="String.fromCharCode(65 + i)"
              :value="String.fromCharCode(65 + i)"
            />
          </el-select>
        </el-form-item>
      </template>

      <!-- 判断题 -->
      <el-form-item v-if="form.type === 'judge'" label="答案" prop="answer">
        <el-radio-group v-model="form.answer">
          <el-radio value="对">对（正确）</el-radio>
          <el-radio value="错">错（错误）</el-radio>
        </el-radio-group>
      </el-form-item>

      <!-- 简答题 -->
      <el-form-item v-if="form.type === 'essay'" label="参考答案">
        <el-input v-model="form.answer" type="textarea" :rows="3" placeholder="参考答案要点，供教师评阅" />
      </el-form-item>

      <el-form-item label="分值" prop="score">
        <el-input-number v-model="form.score" :min="1" :max="100" />
      </el-form-item>
      <el-form-item label="难度" prop="difficulty">
        <el-rate v-model="form.difficulty" :max="3" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="onSave">保存</el-button>
    </template>
  </el-dialog>

  <!-- 批量导入 -->
  <el-dialog v-model="showImport" title="题目批量导入" width="460px">
    <el-upload
      drag
      accept=".xlsx,.xls,.csv"
      :auto-upload="false"
      :limit="1"
      :on-change="onImportChange"
    >
      <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
      <div class="el-upload__text">拖拽 Excel / CSV 到此处，或 <em>点击选择</em></div>
    </el-upload>
    <div v-if="importResult" class="mt16">
      <el-alert
        :type="importResult.failed.length ? 'warning' : 'success'"
        :closable="false"
        :title="`成功 ${importResult.ok_count} 条，失败 ${importResult.failed.length} 条`"
      />
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules, type UploadFile } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import {
  getQuestions, createQuestion, updateQuestion, deleteQuestion, importQuestions,
  type Question, type QuestionQuery,
} from '@/api/assessments'
import { getCourses, type Course } from '@/api/courses'
import { QUESTION_TYPE_OPTIONS, QUESTION_TYPE_LABELS } from '@/utils/constants'

const loading = ref(false)
const rows = ref<Question[]>([])
const total = ref(0)
const query = reactive<QuestionQuery>({ page: 1, page_size: 20, type: '', keyword: '' })

async function loadData(page?: number) {
  if (page) query.page = page
  loading.value = true
  try {
    const data = await getQuestions({ ...query, type: query.type || undefined })
    rows.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

/* ---------- 录入 / 编辑 ---------- */
const dialogVisible = ref(false)
const saving = ref(false)
const editing = ref<Question | null>(null)
const formRef = ref<FormInstance>()
const courses = ref<Course[]>([])
const form = reactive({
  course_id: null as number | null,
  type: 'single' as Question['type'],
  stem: '',
  options: ['', '', '', ''],
  answer: '',
  score: 5,
  difficulty: 2 as 1 | 2 | 3,
})
const formRules: FormRules = {
  course_id: [{ required: true, message: '请选择所属课程', trigger: 'change' }],
  stem: [{ required: true, message: '请输入题干', trigger: 'blur' }],
  answer: [{ required: true, message: '请设置答案', trigger: 'change' }],
}

/** 选项字母 ↔ 答案文本双向映射：A → options[0] */
const answerLetters = computed<string | string[]>({
  get: () => {
    if (form.type === 'multiple') {
      return form.answer ? form.answer.split(',').filter(Boolean) : []
    }
    return form.answer
  },
  set: (v) => {
    form.answer = Array.isArray(v) ? v.sort().join(',') : v
  },
})

function onTypeChange() {
  form.answer = ''
  form.options = ['', '', '', '']
}

function openCreate() {
  editing.value = null
  Object.assign(form, {
    course_id: courses.value[0]?.id ?? null,
    type: 'single',
    stem: '',
    options: ['', '', '', ''],
    answer: '',
    score: 5,
    difficulty: 2,
  })
  dialogVisible.value = true
}

function openEdit(row: Question) {
  editing.value = row
  Object.assign(form, {
    course_id: row.course_id ?? courses.value[0]?.id ?? null,
    type: row.type,
    stem: row.stem,
    options: row.options?.length ? [...row.options] : ['', '', '', ''],
    answer: row.answer,
    score: row.score,
    difficulty: row.difficulty,
  })
  dialogVisible.value = true
}

async function onSave() {
  const ok = await formRef.value?.validate().catch(() => false)
  if (!ok) return
  saving.value = true
  try {
    const payload = {
      course_id: form.course_id,
      type: form.type,
      stem: form.stem,
      options: form.type === 'single' || form.type === 'multiple' ? form.options.filter(Boolean) : [],
      answer: form.answer,
      score: form.score,
      difficulty: form.difficulty,
    }
    if (editing.value) await updateQuestion(editing.value.id, payload)
    else await createQuestion(payload)
    ElMessage.success('已保存')
    dialogVisible.value = false
    await loadData()
  } finally {
    saving.value = false
  }
}

async function onDelete(row: Question) {
  await ElMessageBox.confirm('确认删除该题目？', '删除题目', { type: 'warning' })
  await deleteQuestion(row.id)
  ElMessage.success('已删除')
  await loadData()
}

/* ---------- 批量导入 ---------- */
const showImport = ref(false)
const importResult = ref<{ ok_count: number; failed: Array<{ row: number; reason: string }> } | null>(null)

async function onImportChange(file: UploadFile) {
  if (!file.raw) return
  importResult.value = null
  importResult.value = await importQuestions(file.raw as File)
  await loadData()
}

onMounted(async () => {
  const data = await getCourses({ page: 1, page_size: 100 })
  courses.value = data.items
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
.option-row {
  display: flex;
  gap: 8px;
  width: 100%;
}
.mt16 {
  margin-top: 16px;
}
</style>
