<template>
  <div v-loading="loading">
    <!-- 统计卡片 -->
    <el-row :gutter="16">
      <el-col :span="6" v-for="card in cards" :key="card.label">
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">{{ card.label }}</div>
          <div class="stat-value" :class="card.class || ''">
            {{ card.value }}
            <span v-if="card.extra" class="stat-extra">{{ card.extra }}</span>
          </div>
          <div class="stat-sub">{{ card.sub }}</div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" class="mt16">
      <!-- 创作与互评进度 -->
      <el-col :span="12">
        <el-card shadow="never" header="创作与互评进度">
          <div ref="progressChartEl" class="chart chart-lg" />
        </el-card>
      </el-col>
      <!-- 班级五维画像均分 -->
      <el-col :span="12">
        <el-card shadow="never" header="班级画像维度均分">
          <div ref="radarChartEl" class="chart chart-lg" />
        </el-card>
      </el-col>
    </el-row>

    <!-- 最近动态 -->
    <el-card shadow="never" header="最近动态" class="mt16">
      <el-empty v-if="!recent.length" description="暂无动态" :image-size="80" />
      <el-timeline v-else style="padding-left: 6px">
        <el-timeline-item
          v-for="(item, i) in recent"
          :key="i"
          :timestamp="formatDateTime(item.time)"
        >
          {{ item.text }}
        </el-timeline-item>
      </el-timeline>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, type Ref } from 'vue'
import type { EChartsOption } from 'echarts'
import { getDashboard, type DashboardData } from '@/api/dashboard'
import { useChart } from '@/composables/useChart'
import { formatDateTime } from '@/utils/format'
import { AI_STATUS, PORTRAIT_DIMENSIONS } from '@/utils/constants'

const loading = ref(false)
const data = ref<DashboardData | null>(null)

const recent = computed(() => data.value?.recent ?? [])

const cards = computed(() => {
  const d = data.value
  const creationRate = d?.creation.total && d.creation.submitted !== null ? d.creation.submitted / d.creation.total : null
  const reviewRate = d?.review.total ? d.review.completed / d.review.total : null
  const ai = d ? (AI_STATUS[d.ai_status]?.text ?? d.ai_status) : '—'
  return [
    { label: '学生总数', value: d?.student_count ?? '—', sub: '在册学生账号' },
    { label: '后台账号', value: d?.admin_count ?? '—', sub: '教师 / 管理员' },
    {
      label: 'AI 服务',
      value: ai,
      class: d?.ai_status === 'active' ? 'ok' : d?.ai_status === 'error' ? 'err' : '',
      sub: d?.ai_status === 'active' ? '服务正常' : '未配置或异常',
    },
    { label: '画像数', value: d?.portrait_count ?? '—', sub: '已生成媒介素养画像' },
    {
      label: '创作进度',
      value: creationRate === null ? '—' : `${(creationRate * 100).toFixed(0)}%`,
      extra: d && d.creation.submitted !== null ? `（${d.creation.submitted}/${d.creation.total}）` : '',
      sub: '作品提交率',
    },
    {
      label: '互评进度',
      value: reviewRate === null ? '—' : `${(reviewRate * 100).toFixed(0)}%`,
      extra: d ? `（${d.review.completed}/${d.review.total}）` : '',
      sub: '评分完成率',
    },
  ]
})

/* 进度条形图 */
const progressChartEl = ref(null) as Ref<HTMLElement | null>
useChart(progressChartEl, (): EChartsOption => ({
  tooltip: { trigger: 'axis' },
  grid: { left: 50, right: 20, top: 40, bottom: 30 },
  legend: { data: ['完成数', '总数'], top: 0 },
  xAxis: { type: 'category', data: ['实训创作', '作品互评'] },
  yAxis: { type: 'value', minInterval: 1 },
  series: [
    {
      name: '总数',
      type: 'bar',
      barWidth: 44,
      itemStyle: { color: '#c6d4ec' },
      data: [data.value?.creation.total ?? 0, data.value?.review.total ?? 0],
    },
    {
      name: '完成数',
      type: 'bar',
      barWidth: 44,
      itemStyle: { color: '#409eff' },
      data: [data.value?.creation.submitted ?? 0, data.value?.review.completed ?? 0],
    },
  ],
}))

/* 五维雷达图（班级均分；null 维度不绘制数值，标注数据不足） */
const radarChartEl = ref(null) as Ref<HTMLElement | null>
useChart(radarChartEl, (): EChartsOption => {
  const classes = data.value?.class_dimension_avg ?? []
  const dimNames = PORTRAIT_DIMENSIONS.map((d) => d.name)
  return {
    tooltip: {},
    legend: { data: classes.map((c) => c.class_name), top: 0 },
    radar: {
      indicator: dimNames.map((name) => ({ name, max: 100 })),
      radius: '62%',
    },
    series: [
      {
        type: 'radar',
        data: classes.map((c) => ({
          name: c.class_name,
          value: PORTRAIT_DIMENSIONS.map(
            (d) => c.dimensions[d.key] ?? '-', // null → '-' 表示数据不足
          ),
        })),
      },
    ],
  }
})

onMounted(async () => {
  loading.value = true
  try {
    data.value = await getDashboard()
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.stat-card {
  height: 108px;
}
.mt16 {
  margin-top: 16px;
}
.stat-label {
  font-size: 13px;
  color: #909399;
}
.stat-value {
  font-size: 26px;
  font-weight: 600;
  color: #303133;
  margin-top: 6px;
}
.stat-value.ok {
  color: #67c23a;
}
.stat-value.err {
  color: #f56c6c;
}
.stat-extra {
  font-size: 13px;
  font-weight: 400;
  color: #909399;
}
.stat-sub {
  font-size: 12px;
  color: #c0c4cc;
  margin-top: 2px;
}
.chart {
  width: 100%;
}
.chart-lg {
  height: 320px;
}
</style>
