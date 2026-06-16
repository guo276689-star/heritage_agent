# 项目说明

## 项目背景

「时空匠影 · 跨模态非遗研学 Agent 工作站」是个人/课程/竞赛项目，目标是在本地可运行的环境中模拟非遗研学业务场景。项目不使用企业业务数据，主要用于验证 AI 全栈应用链路，包括前端交互、后端模块拆分、Agent 工具调用、RAG 检索、Text2SQL、向量数据库和第三方多模态 API 封装。

## 业务流程

1. 用户登录后进入研学工作站。
2. 用户通过 Agent 对话提出研学目标，例如查询非遗知识、规划路线或生成创作灵感。
3. Agent 根据意图调用工具：RAG 百科检索、MySQL 图谱查询、高德 POI、图片/视频识别或数字焕新。
4. 前端通过 SSE 展示长耗时任务的过程结果。
5. 用户可以在地图页查看文化地标，在图谱页查看知识关系，在答题和社区模块沉淀学习记录。
6. 研学报告模块聚合用户学习行为，生成结构化总结。
7. 管理后台用于模拟用户、反馈、打卡审核和统计管理场景。

## 技术架构

```text
前端层
Vue3 / Vite / Pinia / Element Plus / Three.js / 高德地图 JS API

接口层
Axios REST / fetch SSE / Flask Session Cookie

后端层
Flask app.py / Flask Blueprint / SQLAlchemy / PyMySQL

AI 编排层
Agent Engine / Tool Calling / Prompt / SSE Event

数据层
MySQL 业务表与 graph_nodes、graph_edges / ChromaDB 向量库 / JSON 清洗数据

第三方服务
讯飞星火 / 智谱 GLM-CogView / 阿里云百炼 DashScope / 高德地图
```

## 数据流转

- 用户输入：文本、图片、语音、视频或地图交互由前端统一封装到 `src/api/index.js`。
- 请求进入后端：Flask 按 Blueprint 分发到 `api/routes.py` 或 `features/*/routes.py`。
- 会话数据：登录态、会话标题、聊天历史、报告和社区数据写入 MySQL。
- 图谱数据：`clean_nodes.json` / `clean_edges.json` 导入 MySQL 后，用于 Text2SQL 查询和 Three.js 图谱展示。
- 向量数据：`backend_clean/chroma_db/` 保存 ChromaDB 预构建向量库，用于 RAG 检索。
- 输出结果：短任务以 JSON 返回，长任务通过 SSE 分片推送到前端页面。

## AI 调用链路

```text
用户问题
  -> HeritageAgent 识别意图
  -> 工具选择
      -> search_heritage: ChromaDB RAG 检索
      -> query_graph: Text2SQL + MySQL 图谱查询
      -> search_places: 高德 POI 检索
      -> revive_heritage: GLM-4V 分析 + CogView 生图
      -> analyze_source: 图片/视频理解 + 地标聚合
  -> 结果整理
  -> SSE / JSON 返回前端
```

未配置真实密钥时，外部模型能力会返回配置缺失或调用失败提示。设置 `DEMO_MODE=true` 可验证部分演示流程，但不等同于完整第三方 API 验证。

## 前后端交互链路

- 前端路由：`vue-ep-frontend/src/core/router/index.js` 管理页面访问。
- 状态管理：`features/auth/auth.js` 使用 Pinia 管理登录态和管理员状态。
- API 封装：`src/api/index.js` 统一维护 REST、SSE、语音和媒体接口。
- 后端入口：`backend_clean/app.py` 注册主 API、答题、报告和社区 Blueprint。
- 鉴权：后端通过 Flask Session 和 `auth_required` / `admin_required` 控制访问。
- 流式返回：对话、答题、焕新、报告使用 `text/event-stream`，前端逐段解析并更新 UI。

## 面试时可以讲的技术点

- 为什么用 Flask Blueprint 拆分后端模块，以及如何降低单文件路由复杂度。
- Agent 工具调用如何做意图识别、工具选择、结果归一化和前端推荐跳转。
- RAG 与 Text2SQL 的适用边界：向量检索适合百科语义召回，SQL 适合结构化图谱查询。
- ChromaDB 本地向量库如何随项目验证，什么时候需要重建。
- SSE 相比普通 HTTP 轮询在 AI 长耗时任务中的体验优势。
- WebSocket/签名鉴权类第三方 API 的封装方式，以及如何处理 Key 缺失、超时和错误码。
- 高德地图 POI 与路线规划如何与 Agent 对话、识图结果和地图页面联动。
- Three.js 图谱页面如何处理节点搜索、相机聚焦和前端性能。
- Postman 联调中如何验证正常路径、缺参路径、无密钥路径和数据库异常路径。
- 公开 GitHub 项目如何避免泄露真实 API Key、数据库密码和本地缓存。
