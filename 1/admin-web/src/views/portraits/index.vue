<template>
  <el-card shadow="never">
    <el-tabs v-model="activeTab">
      <!-- 学生画像列表 -->
      <el-tab-pane label="学生画像" name="list">
        <div class="toolbar">
          <el-input
            v-model="query.keyword"
            placeholder="学号 / 姓名"
            clearable
            style="width: 200px"
            @keyup.enter="loadPortraits(1)"
          />
          <el-input
            v-model="query.class_name"
            placeholder="班级"
            clearable
            style="width: 150px"
            @keyup.enter="loadPortraits(1)"
          />
          <el-select v-model="query.status" placeholder="画像状态" clearable style="width: 140px">
            <el-option label="证据充分" value="sufficient" />
            <el-option label="初步画像" value="provisional" />
            <el-option label="待观察" value="insufficient" />
          </el-select>
          <el-button type="primary" @click="loadPortraits(1)">查询</el-button>
        </div>

        <el-table v-loading="loading" :data="rows" border stripe>
          <el-table-column prop="student_id" label="学号" width="120" />
          <el-table-column prop="name" label="姓名" width="100" />
          <el-table-column prop="class_name" label="班级" width="110" />
          <el-table-column label="画像状态" width="110">
            <template #default="{ row }">
              <el-tag :type="PORTRAIT_STATUS[row.status]?.type" size="small">
                {{ PORTRAIT_STATUS[row.status]?.text }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="evidence_count" label="证据数" width="90" />
          <el-table-column label="更新时间" width="160">
            <template #default="{ row }">{{ formatDateTime(row.updated_at) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="120" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openPortrait(row)">详情</el-button>
            </template>
          </el-table-column>
        </el-table>

        <el-pagination
          class="pager"
          layout="total, prev, pager, next"
          :total="total"
          v-model:current-page="query.page"
          :page-size="query.page_size"
          @change="loadPortraits"
        />
      </el-tab-pane>

      <!-- 班级统计 -->
      <el-tab-pane label="班级画像统计" name="class">
        <div ref="classChartEl" class="class-chart" />
        <el-empty v-if="!classLoading && !classData.length" description="暂无班级统计" />
      </el-tab-pane>
    </el-tabs>
  </el-card>

  <!-- 画像详情 -->
  <el-drawer
    v-model="detailDrawer"
    :title="`画像 · ${detail?.name ?? ''}（${detail?.student_id ?? ''}）`"
    size="640px"
  >
    <div v-loading="detailLoading">
      <template v-if="detail">
        <div class="detail-head">
          <el-tag :type="PORTRAIT_STATUS[detail.status]?.type">
            {{ PORTRAIT_STATUS[detail.status]?.text }}
          </el-tag>
          <span class="detail-meta">
            证据 {{ detail.evidence_count }} 条 · 更新于 {{ formatDateTime(detail.updated_at) }}
          </span>
        </div>

        <!-- 五维雷达：score=null 的维度不绘制数值，标注「数据不足」 -->
        <div ref="radarEl" class="radar" />

        <!-- 能力详情 -->
        <el-collapse class="dim-collapse">
          <el-collapse-item
            v-for="d in detail.dimensions"
            :key="d.key"
            :name="d.key"
          >
            <template #title>
              <span class="dim-title">{{ dimLabel(d.key) }}</span>
              <el-tag :type="DIMENSION_STATUS[d.status]?.type" size="small" class="dim-tag">
                {{ DIMENSION_STATUS[d.status]?.text }}
              </el-tag>
              <b class="dim-score">{{ d.score ?? '—' }}</b>
            </template>
            <div class="dim-body">
              <p v-if="d.performance"><b>表现：</b>{{ d.performance }}</p>
              <p v-if="d.evidence_summary"><b>证据摘要：</b>{{ d.evidence_summary }}</p>
              <p v-if="d.strengths"><b>优势：</b>{{ d.strengths }}</p>
              <p v-if="d.improvements"><b>待改进：</b>{{ d.improvements }}</p>
              <p v-if="d.suggestion"><b>建议：</b>{{ d.suggestion }}</p>
              <el-button link type="primary" size="small" @click="openRevise(d)">人工修正</el-button>
            </div>
          </el-collapse-item>
        </el-collapse>
      </template>
    </div>
  </el-drawer>

  <!-- 人工修正 -->
  <el-dialog v-model="reviseVisible" title="画像人工修正" width="440px">
    <el-alert type="info" :closable="false" :title="`维度：${reviseTarget ? dimLabel(reviseTarget.key) : ''}（当前 ${reviseTarget?.score ?? '—'} 分）`" />
    <el-form label-width="80px" class="mt16">
      <el-form-item label="修正分数">
        <el-input-number v-model="reviseForm.score" :min="0" :max="100" />
      </el-form-item>
      <el-form-item label="修正说明">
        <el-input v-model="reviseForm.note" type="textarea" :rows="3" placeholder="修正依据（留档为教师修正记录）" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="reviseVisible = false">取消</el-button>
      <el-button type="primary" :loading="revising" @click="onRevise">提交修正</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { nextTick, onMounted, reactive, ref, type Ref } from 'vue'
import type { EChartsOption } from 'echarts'
import { ElMessage } from 'element-plus'
import {
  getPortraits, getPortraitDetail, revisePortrait, getClassAnalytics,
  type StudentPortrait, type PortraitDimension, type PortraitQuery, type ClassAnalytics,
} from '@/api/portraits'
import { useChart } from '@/composables/useChart'
import { formatDateTime } from '@/utils/format'
import { PORTRAIT_DIMENSIONS, PORTRAIT_STATUS, DIMENSION_STATUS } from '@/utils/constants'

const activeTab = ref('list')
const dimLabel = (key: string) =>
  PORTRAIT_DIMENSIONS.find((d) => d.key === key)?.name ?? key

/* ---------- 列表 ---------- */
const loading = ref(false)
const rows = ref<StudentPortrait[]>([])
const total = ref(0)
const query = reactive<PortraitQuery>({ page: 1, page_size: 20, keyword: '', class_name: '', status: '' })

async function loadPortraits(page?: number) {
  if (page) query.page = page
  loading.value = true
  try {
    const data = await getPortraits({
      ...query,
      keyword: query.keyword || undefined,
      status: query.status || undefined,
    })
    rows.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

/* ---------- 详情 ---------- */
const detailDrawer = ref(false)
const detailLoading = ref(false)
const detail = ref<StudentPortrait | null>(null)
const radarEl = ref(null) as Ref<HTMLElement | null>

const { render: renderRadar } = useChart(radarEl, (): EChartsOption => {
  const dims = detail.value?.dimensions ?? []
  return {
    tooltip: {},
    radar: {
      indicator: PORTRAIT_DIMENSIONS.map((d) => ({ name: d.name, max: 100 })),
      radius: '64%',
    },
    series: [
      {
        type: 'radar',
        data: [
          {
            value: PORTRAIT_DIMENSIONS.map((d) => {
              const v = dims.find((x) => x.key === d.key)?.score
              return v ?? '-' // null → 不绘制数值
            }),
            areaStyle: { opacity: 0.25 },
          },
        ],
      },
    ],
  }
})

const detailBase = ref<Pick<StudentPortrait, 'student_id' | 'name' | 'class_name'> | null>(null)

async function openPortrait(row: StudentPortrait) {
  detailDrawer.value = true
  detailLoading.value = true
  detailBase.value = { student_id: row.student_id, name: row.name, class_name: row.class_name }
  try {
    detail.value = await getPortraitDetail(row.user_id, detailBase.value)
    await nextTick()
    renderRadar()
  } finally {
    detailLoading.value = false
  }
}

/* ---------- 人工修正 ---------- */
const reviseVisible = ref(false)
const revising = ref(false)
const reviseTarget = ref<PortraitDimension | null>(null)
const reviseForm = reactive({ score: 0, note: '' })

function openRevise(d: PortraitDimension) {
  reviseTarget.value = d
  reviseForm.score = d.score ?? 0
  reviseForm.note = ''
  reviseVisible.value = true
}

async function onRevise() {
  if (!reviseTarget.value) return
  if (!reviseForm.note.trim()) {
    ElMessage.warning('请填写修正说明')
    return
  }
  revising.value = true
  try {
    await revisePortrait(detail.value!.user_id, {
      dimension_key: reviseTarget.value.key,
      score: reviseForm.score,
      note: reviseForm.note.trim(),
    })
    ElMessage.success('已提交修正，生成新画像版本')
    reviseVisible.value = false
    detail.value = await getPortraitDetail(detail.value!.user_id, detailBase.value ?? undefined)
    await nextTick()
    renderRadar()
  } finally {
    revising.value = false
  }
}

/* ---------- 班级统计 ---------- */
const classLoading = ref(false)
const classData = ref<ClassAnalytics[]>([])
const classChartEl = ref(null) as Ref<HTMLElement | null>

useChart(classChartEl, (): EChartsOption => ({
  tooltip: {},
  legend: { data: classData.value.map((c) => c.class_name), top: 0 },
  radar: {
    indicator: PORTRAIT_DIMENSIONS.map((d) => ({ name: d.name, max: 100 })),
    radius: '60%',
  },
  series: [
    {
      type: 'radar',
      data: classData.value.map((c) => ({
        name: c.class_name,
        value: PORTRAIT_DIMENSIONS.map((d) => c.dimension_avg[d.key] ?? '-'),
      })),
    },
  ],
}))

async function loadClassData() {
  classLoading.value = true
  try {
    classData.value = await getClassAnalytics()
  } finally {
    classLoading.value = false
  }
}

onMounted(async () => {
  await loadPortraits()
  await loadClassData()
})
</script>

<style scoped>
.toolbar {
  display: flex;
  gap: 10px;
  margin-bottom: 16px;
}
.pager {
  margin-top: 16px;
  justify-content: flex-end;
}
.class-chart {
  height: 420px;
}
.radar {
  height: 280px;
  margin-bottom: 8px;
}
.detail-head {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 8px;
}
.detail-meta {
  font-size: 12px;
  color: #909399;
}
.dim-collapse {
  margin-top: 12px;
}
.dim-title {
  font-size: 14px;
  margin-right: 8px;
}
.dim-tag {
  margin-right: 8px;
}
.dim-score {
  margin-left: auto;
  margin-right: 12px;
  color: #409eff;
}
.dim-body p {
  margin: 4px 0;
  font-size: 13px;
  color: #606266;
  line-height: 1.7;
}
.mt16 {
  margin-top: 16px;
}
</style>
