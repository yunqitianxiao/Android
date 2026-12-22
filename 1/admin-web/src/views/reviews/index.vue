<template>
  <el-card shadow="never">
    <div class="toolbar">
      <span class="hint">互评流程：创建规则（维度 + 权重 + 分配方式）→ 评分 → 统计 / 仲裁 → 发布结果（发布后学生可见汇总）</span>
      <el-button type="primary" style="margin-left: auto" @click="openCreate">创建互评任务</el-button>
    </div>

    <el-table v-loading="loading" :data="rows" border stripe>
      <el-table-column prop="creation_title" label="关联创作任务" min-width="160" show-overflow-tooltip />
      <el-table-column label="分配方式" width="100">
        <template #default="{ row }">{{ assignModeText(row.assign_mode) }}</template>
      </el-table-column>
      <el-table-column prop="review_count" label="评阅份数" width="90" />
      <el-table-column label="匿名" width="80">
        <template #default="{ row }">
          <el-tag v-if="row.anonymous === 1" size="small" type="info">匿名</el-tag>
          <span v-else>实名</span>
        </template>
      </el-table-column>
      <el-table-column label="截止时间" width="160">
        <template #default="{ row }">{{ formatDateTime(row.deadline) }}</template>
      </el-table-column>
      <el-table-column label="结果发布" width="100">
        <template #default="{ row }">
          <el-tag :type="row.published === 1 ? 'success' : 'info'" size="small">
            {{ row.published === 1 ? '已发布' : '未发布' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="220" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openStats(row)">统计</el-button>
          <el-button link type="primary" @click="openScores(row)">明细</el-button>
          <el-button link type="warning" @click="openAppeals(row)">仲裁</el-button>
          <el-button v-if="row.published === 0" link type="success" @click="onPublish(row)">发布</el-button>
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

  <!-- 创建互评任务 -->
  <el-dialog v-model="dialogVisible" title="创建互评任务" width="680px">
    <el-form ref="formRef" :model="form" :rules="formRules" label-width="120px">
      <el-form-item label="关联创作任务" prop="creation_task_id">
        <el-select
          v-model="form.creation_task_id"
          style="width: 100%"
          placeholder="仅列出已发布的创作任务"
          @change="onCreationTaskChange"
        >
          <el-option v-for="t in creationTasks" :key="t.id" :label="t.title" :value="t.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="任务名称" prop="title">
        <el-input v-model="form.title" placeholder="互评任务名称" maxlength="128" />
      </el-form-item>
      <el-form-item label="分配方式" prop="assign_mode">
        <el-radio-group v-model="form.assign_mode">
          <el-radio-button v-for="m in ASSIGN_MODE_OPTIONS" :key="m.value" :value="m.value">
            {{ m.label }}
          </el-radio-button>
        </el-radio-group>
      </el-form-item>
      <el-form-item label="每人评阅份数">
        <el-input-number v-model="form.review_count" :min="1" :max="10" />
      </el-form-item>
      <el-form-item label="匿名互评">
        <el-switch v-model="form.anonymous" />
        <span class="form-hint">匿名模式下不显示作者信息（服务端 DTO 裁剪）</span>
      </el-form-item>
      <el-form-item label="评语最少字数">
        <el-input-number v-model="form.comment_min_length" :min="1" :max="100" />
      </el-form-item>
      <el-form-item label="分值区间">
        <el-slider v-model="form.scoreRange" range show-stops :min="1" :max="10" :marks="{ 1: '1', 5: '5', 10: '10' }" />
      </el-form-item>
      <el-form-item label="截止时间" prop="deadline">
        <el-date-picker
          v-model="form.deadline"
          type="datetime"
          style="width: 100%"
          value-format="YYYY-MM-DDTHH:mm:ss+08:00"
        />
      </el-form-item>

      <!-- 维度与权重 -->
      <el-form-item label="评分维度">
        <div class="dims">
          <div v-for="(d, i) in form.dimensions" :key="i" class="dim-row">
            <el-input v-model="d.name" placeholder="维度名称" style="width: 200px" />
            <el-input-number v-model="d.weight" :min="0.05" :max="1" :step="0.05" />
            <span class="dim-weight">{{ formatWeight(d.weight) }}</span>
            <el-button
              link
              type="danger"
              :disabled="form.dimensions.length <= 2"
              @click="form.dimensions.splice(i, 1)"
            >
              删除
            </el-button>
          </div>
          <div class="dim-footer">
            <el-button size="small" @click="addDimension">+ 添加维度</el-button>
            <span class="weight-sum" :class="{ 'weight-error': weightError }">
              权重合计 {{ formatWeight(weightSum) }}（需等于 100%）
            </span>
          </div>
        </div>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="onSave">创建</el-button>
    </template>
  </el-dialog>

  <!-- 统计 -->
  <el-drawer v-model="statsDrawer" :title="`互评统计 · ${current?.creation_title ?? ''}`" size="640px">
    <div v-if="stats" class="stats-body">
      <el-row :gutter="12">
        <el-col :span="6">
          <div class="mini-card">
            <div class="mini-value">{{ stats.assignment_total }}</div>
            <div class="mini-label">分配总数</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="mini-card">
            <div class="mini-value ok">{{ stats.completed }}</div>
            <div class="mini-label">已完成</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="mini-card">
            <div class="mini-value warn">{{ stats.pending }}</div>
            <div class="mini-label">待评</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="mini-card">
            <div class="mini-value">{{ stats.completion_rate !== null ? `${(stats.completion_rate * 100).toFixed(0)}%` : '—' }}</div>
            <div class="mini-label">完成率</div>
          </div>
        </el-col>
      </el-row>
      <div ref="statsChartEl" class="stats-chart" />
      <div class="weighted">加权总分均值：<b>{{ stats.weighted_avg ?? '—' }}</b></div>
    </div>
  </el-drawer>

  <!-- 评分明细 -->
  <el-drawer v-model="scoresDrawer" :title="`评分明细 · ${current?.creation_title ?? ''}`" size="760px">
    <el-table v-loading="scoresLoading" :data="scores" border size="small">
      <el-table-column prop="work_title" label="作品" min-width="140" show-overflow-tooltip />
      <el-table-column label="评阅人" width="90">
        <template #default="{ row }">{{ row.reviewer_name ?? '匿名' }}</template>
      </el-table-column>
      <el-table-column v-if="current?.anonymous !== 1" label="作者" width="90">
        <template #default="{ row }">{{ row.author_name ?? '—' }}</template>
      </el-table-column>
      <el-table-column label="各维度分" min-width="180">
        <template #default="{ row }">
          <el-tag v-for="(v, k) in row.scores" :key="k" size="small" class="score-tag">
            {{ dimName(String(k)) }} {{ v }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="comment" label="评语" min-width="180" show-overflow-tooltip />
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag
            :type="row.status === 'completed' ? 'success' : row.status === 'rejected' ? 'danger' : 'warning'"
            size="small"
          >
            {{ row.status === 'completed' ? '完成' : row.status === 'rejected' ? '已驳回' : '待评' }}
          </el-tag>
        </template>
      </el-table-column>
    </el-table>
  </el-drawer>

  <!-- 申诉仲裁 -->
  <el-drawer v-model="appealsDrawer" :title="`申诉仲裁 · ${current?.creation_title ?? ''}`" size="640px">
    <el-empty v-if="!appeals.length" description="暂无申诉" :image-size="80" />
    <el-card v-for="a in appeals" :key="a.id" shadow="never" class="appeal-card">
      <div class="appeal-head">
        <b>{{ a.work_title }}</b>
        <el-tag :type="APPEAL_STATUS_LABELS[a.status]?.type" size="small">
          {{ APPEAL_STATUS_LABELS[a.status]?.text }}
        </el-tag>
      </div>
      <div class="appeal-meta">{{ a.student_name }} · {{ formatDateTime(a.created_at) }}</div>
      <div class="appeal-reason">申诉理由：{{ a.reason }}</div>
      <div v-if="a.status === 'pending'" class="appeal-actions">
        <el-input v-model="appealComments[a.id]" placeholder="仲裁意见" size="small" />
        <el-button size="small" type="primary" @click="onResolveAppeal(a, 'uphold')">评语不当（维持申诉）</el-button>
        <el-button size="small" @click="onResolveAppeal(a, 'dismiss')">驳回申诉</el-button>
      </div>
      <div v-else-if="a.resolved_comment" class="appeal-resolved">仲裁结果：{{ a.resolved_comment }}</div>
    </el-card>
  </el-drawer>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, type Ref } from 'vue'
import type { EChartsOption } from 'echarts'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  getReviewTasks, createReviewTask, getReviewStatistics, getReviewScores,
  publishReviewTask, getReviewAppeals, resolveAppeal,
  type ReviewTask, type ReviewStatistics, type ReviewScoreDetail, type ReviewAppeal,
} from '@/api/reviews'
import { getCreationTasks, type CreationTask } from '@/api/creations'
import { useChart } from '@/composables/useChart'
import { formatDateTime, formatWeight } from '@/utils/format'
import {
  ASSIGN_MODE_OPTIONS, APPEAL_STATUS_LABELS, REVIEW_DIMENSION_TEMPLATE,
  REVIEW_DEFAULT_COUNT, COMMENT_MIN_LENGTH,
} from '@/utils/constants'

const loading = ref(false)
const rows = ref<ReviewTask[]>([])
const total = ref(0)
const query = reactive({ page: 1, page_size: 20 })
const creationTasks = ref<CreationTask[]>([])
const current = ref<ReviewTask | null>(null)

const assignModeText = (m: string) =>
  ASSIGN_MODE_OPTIONS.find((o) => o.value === m)?.label ?? m
const dimName = (key: string) =>
  current.value?.dimensions.find((d) => d.key === key)?.name ?? key

async function loadData(page?: number) {
  if (page) query.page = page
  loading.value = true
  try {
    const data = await getReviewTasks({ ...query })
    rows.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

/* ---------- 创建 ---------- */
const dialogVisible = ref(false)
const saving = ref(false)
const formRef = ref<FormInstance>()
const form = reactive({
  creation_task_id: undefined as number | undefined,
  title: '',
  assign_mode: 'random' as 'random' | 'class' | 'manual',
  review_count: REVIEW_DEFAULT_COUNT,
  anonymous: true,
  comment_min_length: COMMENT_MIN_LENGTH,
  scoreRange: [1, 5] as [number, number],
  deadline: '',
  dimensions: REVIEW_DIMENSION_TEMPLATE.map((d) => ({ ...d })),
})

const formRules: FormRules = {
  creation_task_id: [{ required: true, message: '请选择关联创作任务', trigger: 'change' }],
  title: [{ required: true, message: '请填写任务名称', trigger: 'blur' }],
  deadline: [{ required: true, message: '请选择截止时间', trigger: 'change' }],
}

function onCreationTaskChange(taskId: number) {
  if (form.title.trim()) return
  const task = creationTasks.value.find((t) => t.id === taskId)
  if (task) form.title = `${task.title} · 互评`
}

const weightSum = computed(() =>
  form.dimensions.reduce((s, d) => s + (Number(d.weight) || 0), 0),
)
const weightError = computed(() => Math.abs(weightSum.value - 1) > 0.001)

function addDimension() {
  const key = `dim_${form.dimensions.length + 1}_${Date.now() % 1000}`
  form.dimensions.push({ key, name: '', weight: 0.1 })
}

async function openCreate() {
  const data = await getCreationTasks({ page: 1, page_size: 100 })
  creationTasks.value = data.items.filter((t) => t.status === 1)
  dialogVisible.value = true
}

async function onSave() {
  const ok = await formRef.value?.validate().catch(() => false)
  if (!ok) return
  if (weightError.value) {
    ElMessage.warning('各维度权重之和必须等于 100%')
    return
  }
  if (form.dimensions.some((d) => !d.name.trim())) {
    ElMessage.warning('请填写所有维度名称')
    return
  }
  saving.value = true
  try {
    await createReviewTask({
      creation_task_id: form.creation_task_id!,
      title: form.title.trim(),
      assign_mode: form.assign_mode,
      review_count: form.review_count,
      anonymous: form.anonymous,
      comment_min_length: form.comment_min_length,
      score_range: [form.scoreRange[0], form.scoreRange[1]],
      dimensions: form.dimensions.map((d) => ({ ...d, weight: Number(d.weight) })),
      deadline: form.deadline,
    })
    ElMessage.success('互评任务已创建，等待评分完成')
    dialogVisible.value = false
    await loadData()
  } finally {
    saving.value = false
  }
}

/* ---------- 统计 ---------- */
const statsDrawer = ref(false)
const stats = ref<ReviewStatistics | null>(null)
const statsChartEl = ref(null) as Ref<HTMLElement | null>

useChart(statsChartEl, (): EChartsOption => {
  const dims = current.value?.dimensions ?? []
  return {
    tooltip: { trigger: 'axis' },
    grid: { left: 70, right: 20, top: 20, bottom: 60 },
    xAxis: {
      type: 'category',
      data: dims.map((d) => d.name),
      axisLabel: { interval: 0, rotate: 20 },
    },
    yAxis: { type: 'value', min: form.scoreRange[0], max: form.scoreRange[1] },
    series: [
      {
        name: '维度均分',
        type: 'bar',
        barWidth: 36,
        itemStyle: { color: '#409eff' },
        data: dims.map((d) => stats.value?.dimension_avg[d.key] ?? '-'),
      },
    ],
  }
})

async function openStats(row: ReviewTask) {
  current.value = row
  statsDrawer.value = true
  stats.value = await getReviewStatistics(row.id)
}

/* ---------- 明细 ---------- */
const scoresDrawer = ref(false)
const scoresLoading = ref(false)
const scores = ref<ReviewScoreDetail[]>([])

async function openScores(row: ReviewTask) {
  current.value = row
  scoresDrawer.value = true
  scoresLoading.value = true
  try {
    const data = await getReviewScores(row.id, { page: 1, page_size: 100 })
    scores.value = data.items
  } finally {
    scoresLoading.value = false
  }
}

/* ---------- 申诉仲裁 ---------- */
const appealsDrawer = ref(false)
const appeals = ref<ReviewAppeal[]>([])
const appealComments = reactive<Record<number, string>>({})

async function openAppeals(row: ReviewTask) {
  current.value = row
  appealsDrawer.value = true
  appeals.value = await getReviewAppeals(row.id)
}

async function onResolveAppeal(a: ReviewAppeal, result: 'uphold' | 'dismiss') {
  const comment = appealComments[a.id]?.trim()
  if (!comment) {
    ElMessage.warning('请填写仲裁意见')
    return
  }
  await ElMessageBox.confirm(
    `确认为「${a.work_title}」执行仲裁：${result === 'uphold' ? '评语不当（维持申诉）' : '驳回申诉'}？`,
    '仲裁确认',
    { type: 'warning' },
  )
  await resolveAppeal(a.id, { result, comment })
  ElMessage.success('仲裁完成')
  if (current.value) appeals.value = await getReviewAppeals(current.value.id)
}

/* ---------- 发布 ---------- */
async function onPublish(row: ReviewTask) {
  await ElMessageBox.confirm(
    `发布后学生端即可查看互评汇总结果，且不可撤回。确认发布「${row.creation_title ?? ''}」的互评结果？`,
    '发布互评结果',
    { type: 'warning' },
  )
  await publishReviewTask(row.id)
  ElMessage.success('已发布')
  await loadData()
}

onMounted(() => loadData())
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
.form-hint {
  margin-left: 12px;
  font-size: 12px;
  color: #c0c4cc;
}
.dims {
  width: 100%;
}
.dim-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}
.dim-weight {
  width: 44px;
  font-size: 12px;
  color: #909399;
}
.dim-footer {
  display: flex;
  align-items: center;
  gap: 12px;
}
.weight-sum {
  font-size: 12px;
  color: #909399;
}
.weight-sum.weight-error {
  color: #f56c6c;
  font-weight: 600;
}
.mini-card {
  background: #f7f8fa;
  border-radius: 8px;
  padding: 12px;
  text-align: center;
}
.mini-value {
  font-size: 22px;
  font-weight: 600;
}
.mini-value.ok {
  color: #67c23a;
}
.mini-value.warn {
  color: #e6a23c;
}
.mini-label {
  font-size: 12px;
  color: #909399;
  margin-top: 2px;
}
.stats-chart {
  height: 300px;
  margin-top: 16px;
}
.stats-body .weighted {
  margin-top: 8px;
  font-size: 14px;
}
.score-tag {
  margin: 2px 4px 2px 0;
}
.appeal-card {
  margin-bottom: 12px;
}
.appeal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.appeal-meta {
  font-size: 12px;
  color: #909399;
  margin: 4px 0 8px;
}
.appeal-reason {
  font-size: 13px;
  margin-bottom: 8px;
}
.appeal-actions {
  display: flex;
  gap: 8px;
  align-items: center;
}
.appeal-resolved {
  font-size: 12px;
  color: #67c23a;
}
</style>
