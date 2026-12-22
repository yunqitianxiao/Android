# 小新 · 管理端 Web 后台

> 小新——新媒体概论 AI 实训创作与作品互评平台 · 管理端前端
> 依据《总体设计说明书 V3.0》《详细设计说明书 V3.0》编写

## 技术栈

- **Vue 3.5 + TypeScript + Vite 6**
- **UI**：Element Plus（中文 locale）
- **状态**：Pinia（`useUserStore` 登录态与角色、`useAppStore` 全局配置）
- **路由**：Vue Router 4（`/admin/*` 布局 + 角色守卫）
- **图表**：ECharts 5（仪表盘进度、互评维度均分、五维画像雷达图）
- **请求**：Axios，`baseURL=/api/v1`

## 快速开始

```bash
npm install
npm run dev      # http://localhost:5173，/api 代理到 http://localhost:8000
npm run build    # 产物输出到 dist/
```

后端地址在 `vite.config.ts` 的 `server.proxy` 中修改。

## 目录结构

```
src/
├── api/            # 按设计文档 5.9 接口分组封装
│   ├── request.ts  # Axios 封装（统一响应体 / 401xx / 502xx / blob 下载）
│   ├── adapt.ts   # 后端 DTO → 设计文档字段的适配层
│   ├── auth.ts dashboard.ts students.ts courses.ts
│   └── assessments.ts creations.ts reviews.ts conversations.ts
│       portraits.ts settings.ts
├── stores/         # Pinia：useUserStore、useAppStore
├── router/         # 路由与角色守卫（与 2.5 管理后台路由一一对应）
├── layouts/        # AdminLayout：侧边菜单 + 顶栏
├── composables/    # useChart（ECharts init/resize/dispose）
├── utils/          # 常量（枚举字典 / 错误码表）、格式化、鉴权下载
└── views/          # 13 个视图（2.5 节路由表）
    ├── login/ dashboard/ students/ courses/ materials/
    ├── assessments/ questions/ creations/ reviews/
    └── conversations/ portraits/ settings/(ai.vue skill.vue)
```

## 功能与角色

| 路由 | 功能 | 所需角色 |
| --- | --- | --- |
| /admin/dashboard | 统计卡片（学生数 / 账号数 / AI 状态 / 画像数）、创作与互评进度、班级画像雷达图、最近动态 | 全部后台角色 |
| /admin/students | 学号批量导入（初始密码 123456）、编辑、停用、重置密码 | 教师（只读）/ 管理员 / 超管 |
| /admin/courses | 课程与章节维护 | 教师 / 超管 |
| /admin/course-materials | 资料上传与可见范围 | 教师 / 超管 |
| /admin/assessments | 测评任务、试卷文件、成绩查看 | 教师 / 超管 |
| /admin/questions | 题库人工录入与批量导入（单选 / 多选 / 判断 / 简答） | 教师 / 超管 |
| /admin/creations | 创作任务状态机（草稿→发布→关闭）、作品查看与反馈退回 | 教师 / 超管 |
| /admin/reviews | 互评规则（维度 + 权重）、评分明细、申诉仲裁、结果发布 | 教师 / 超管 |
| /admin/conversations | 授权范围内学生会话查看 | 教师 / 超管 |
| /admin/portraits | 五维画像、证据、人工修正、班级统计 | 教师 / 超管 |
| /admin/ai | API Key 配置与连接测试（加密存储，不回显完整 Key） | **超级管理员** |
| /admin/skill | Skill 版本查看与热重载 | **超级管理员** |

前端角色守卫仅做入口收敛，所有权限以服务端校验为准（设计红线：不得仅靠前端隐藏）。

## 已实现的关键约定

- **统一响应体**：`{ code, message, data, request_id }`，HTTP 恒 200；请求层自动解包 `data`
- **错误处理**：`401xx` 清除登录态跳登录页；`502xx` 展示 AI 降级话术；其余按 7.4 错误码表提示
- **分页**：`page / page_size`（默认 20，上限 100），`data` 返回 `{ total, items }`
- **文件下载**：`responseType=blob`，按 `Content-Disposition` 取文件名，走 `/files/{id}/download` 鉴权下载
- **画像红线**：`score=null` 的维度一律显示「数据不足」，不绘制为 0 分

## 需要与后端对齐的点

1. **后台登录接口**：设计文档 5.2 仅定义了学生端 `POST /auth/login`；本项目按 `POST /auth/admin/login` 对接（账号 + 密码，JWT 8 小时），如有差异只需改 `src/api/auth.ts`
2. 管理端各接口的请求 / 响应字段以文档 5.9 分组为骨架，个别明细字段（如仪表盘 `class_dimension_avg`、作品反馈 `action` 值）按合理默认约定实现，联调时对齐即可
