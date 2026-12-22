<template>
  <el-card shadow="never">
    <el-alert
      type="info"
      :closable="false"
      title="仅可查看授权课程范围内的学生会话；跨课程数据访问由服务端过滤"
      class="mb16"
    />

    <div class="toolbar">
      <el-input
        v-model="query.keyword"
        placeholder="学号 / 姓名"
        clearable
        style="width: 200px"
        @keyup.enter="loadData(1)"
      />
      <el-select v-model="query.course_id" placeholder="按课程筛选" clearable style="width: 200px" @change="loadData(1)">
        <el-option v-for="c in courses" :key="c.id" :label="c.name" :value="c.id" />
      </el-select>
      <el-button type="primary" @click="loadData(1)">查询</el-button>
    </div>

    <el-table v-loading="loading" :data="rows" border stripe>
      <el-table-column prop="student_id" label="学号" width="120" />
      <el-table-column prop="student_name" label="姓名" width="100" />
      <el-table-column prop="class_name" label="班级" width="110" />
      <el-table-column prop="course_name" label="所属课程" width="140">
        <template #default="{ row }">{{ row.course_name ?? '—' }}</template>
      </el-table-column>
      <el-table-column prop="message_count" label="消息数" width="90" />
      <el-table-column label="最近活跃" width="160">
        <template #default="{ row }">{{ formatDateTime(row.updated_at) }}</template>
      </el-table-column>
      <el-table-column label="创建时间" width="160">
        <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openDetail(row)">查看</el-button>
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

  <!-- 会话消息 -->
  <el-drawer
    v-model="detailDrawer"
    :title="`会话记录 · ${current?.student_name ?? ''}（${current?.student_id ?? ''}）`"
    size="600px"
  >
    <div v-loading="messagesLoading" class="msg-list">
      <div v-for="m in messages" :key="m.id" class="msg-item" :class="`msg-${m.role}`">
        <div class="msg-role">
          {{ m.role === 'user' ? (current?.student_name ?? '学生') : m.role === 'assistant' ? '小新 AI' : '系统' }}
        </div>
        <div class="msg-bubble">
          <div class="msg-content">{{ m.content }}</div>
          <div class="msg-time">
            {{ formatDateTime(m.created_at) }}
            <el-tag
              v-if="m.role === 'assistant' && m.model_status && m.model_status !== 'success'"
              type="danger"
              size="small"
              class="msg-status"
            >
              {{ m.model_status === 'timeout' ? '响应超时' : '调用失败' }}
            </el-tag>
          </div>
        </div>
      </div>
      <el-empty v-if="!messagesLoading && !messages.length" description="暂无消息" :image-size="80" />
    </div>
  </el-drawer>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import {
  getConversations, getConversationMessages,
  type Conversation, type ChatMessage, type ConversationQuery,
} from '@/api/conversations'
import { getCourses, type Course } from '@/api/courses'
import { formatDateTime } from '@/utils/format'

const loading = ref(false)
const rows = ref<Conversation[]>([])
const total = ref(0)
const courses = ref<Course[]>([])
const query = reactive<ConversationQuery>({ page: 1, page_size: 20, keyword: '', course_id: undefined })

async function loadData(page?: number) {
  if (page) query.page = page
  loading.value = true
  try {
    const data = await getConversations({
      ...query,
      keyword: query.keyword || undefined,
      course_id: query.course_id || undefined,
    })
    rows.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

/* ---------- 会话详情 ---------- */
const detailDrawer = ref(false)
const messagesLoading = ref(false)
const messages = ref<ChatMessage[]>([])
const current = ref<Conversation | null>(null)

async function openDetail(row: Conversation) {
  current.value = row
  detailDrawer.value = true
  messagesLoading.value = true
  try {
    messages.value = await getConversationMessages(row.id)
  } finally {
    messagesLoading.value = false
  }
}

onMounted(async () => {
  const c = await getCourses({ page: 1, page_size: 100 })
  courses.value = c.items
  await loadData()
})
</script>

<style scoped>
.mb16 {
  margin-bottom: 16px;
}
.toolbar {
  display: flex;
  gap: 10px;
  margin-bottom: 16px;
}
.pager {
  margin-top: 16px;
  justify-content: flex-end;
}
.msg-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.msg-item {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}
.msg-assistant {
  align-items: flex-start;
}
.msg-user {
  align-items: flex-end;
}
.msg-user .msg-bubble {
  background: #ecf5ff;
  border: 1px solid #d9ecff;
}
.msg-assistant .msg-bubble {
  background: #f4f4f5;
  border: 1px solid #e9e9eb;
}
.msg-system .msg-bubble {
  background: #fdf6ec;
  border: 1px solid #faecd8;
  color: #b88230;
  font-size: 12px;
}
.msg-role {
  font-size: 12px;
  color: #909399;
  margin-bottom: 4px;
}
.msg-bubble {
  max-width: 86%;
  padding: 10px 14px;
  border-radius: 8px;
  line-height: 1.6;
}
.msg-content {
  white-space: pre-wrap;
  font-size: 14px;
}
.msg-time {
  margin-top: 6px;
  font-size: 11px;
  color: #c0c4cc;
}
.msg-status {
  margin-left: 6px;
}
</style>
