# 时空匠影 · 跨模态非遗研学 Agent 工作站

> 个人/课程/竞赛项目，本地可运行。项目用于模拟非遗研学业务场景，验证 AI 全栈应用链路，不代表线上业务系统或企业业务系统。

## 项目简介

「时空匠影」是一个面向非遗文化研学场景的 AI 全栈应用工作站。系统将 Agent 对话、RAG 检索、Text2SQL 知识图谱查询、图片/视频识别、地图 POI、研学报告和 3D 图谱可视化整合到一个前后端分离项目中，用于展示 AI 应用从前端交互、后端编排、第三方模型调用到结构化/向量化数据检索的完整链路。

## 项目亮点

- 跨模态 Agent：支持文本、图片、语音、视频相关入口，并通过工具调用串联识图、地图、图谱、焕新和问答模块。
- RAG 与 Text2SQL 双检索：ChromaDB 用于非遗百科语义检索，MySQL 图谱表用于结构化查询和知识图谱问答。
- 流式体验：Agent 对话、AI 出题、数字焕新、研学报告等模块使用 SSE 返回过程态结果。
- 地图研学闭环：结合高德地图 API 完成定位、POI 检索、文化地标简介和路线规划。
- 3D 可视化：前端使用 Three.js 展示非遗知识图谱，并支持节点搜索、相机聚焦和对话/地图联动。
- 可演示降级：未接入真实密钥时，可通过 `DEMO_MODE=true` 验证部分页面流程和兜底逻辑。

## 技术栈

| 层级 | 技术 |
| --- | --- |
| 后端 | Python、Flask、Flask Blueprint、SQLAlchemy、PyMySQL |
| 前端 | Vue 3、Vite、Pinia、Vue Router、Element Plus、Axios |
| AI / Agent | 讯飞星火、智谱 GLM/CogView、阿里云百炼 DashScope、Agent 工具调用 |
| 数据与检索 | MySQL、ChromaDB、RAG、Text2SQL、JSON 图谱数据 |
| 实时交互 | SSE、WebSocket、第三方多模态 API 封装 |
| 可视化与地图 | Three.js、高德地图 API |
| 工程协作 | Postman 接口联调、异常兜底、环境变量配置、GitHub 文档化 |

## 功能模块

- Agent 对话：多轮对话、工具调用、推荐跳转、会话管理和 SSE 流式返回。
- 非遗 RAG：基于 ChromaDB 的百科检索，用于辅助 Agent 回答。
- 知识图谱：MySQL 图谱表、Text2SQL 查询、Three.js 3D 图谱展示。
- 识图溯源：图片/视频识别非遗条目，并结合 POI 返回相关文化地标。
- 数字焕新：GLM-4V 图像理解 + CogView 生图，输出非遗视觉再创作。
- 地图研学：IP 定位、POI 检索、路线规划、地图标点简介。
- 闯关答题：AI 生成题目、答题提交、排行榜和后台热力图。
- 研学报告：汇总用户对话、答题、打卡和创作结果，生成结构化报告。
- 社区与后台：打卡、反馈、评论、用户管理、审核和统计接口。

## 我的负责内容

- 使用 Flask Blueprint 拆分后端模块，将认证、Agent、图谱、地图、答题、报告、社区后台等能力按业务边界组织。
- 使用 Vue3 + Pinia 管理前端登录态、页面路由和模块状态，封装统一 API 调用层。
- 设计 Agent 工具调用链路，将搜索、图谱查询、地图 POI、数字焕新等工具纳入对话编排。
- 实现 RAG 检索链路，使用 ChromaDB 承载非遗文本向量数据，并在 Agent 回答中做知识补充。
- 实现 Text2SQL / MySQL 结构化查询，将自然语言问题转为图谱 SQL 查询并返回可解释结果。
- 接入 ChromaDB 向量数据库，支持本地预构建向量库随项目验证。
- 实现 SSE 流式对话和报告/出题/焕新过程态推送，改善长耗时 AI 调用体验。
- 封装 WebSocket / 第三方多模态 API，包括讯飞星火、语音能力、智谱 GLM/CogView、阿里云百炼等。
- 接入高德地图 POI / 路线规划能力，用于研学地点推荐、地图标点和出行规划。
- 使用 Three.js 实现知识图谱联动展示，支持搜索定位、节点高亮和相机聚焦。
- 使用 Postman 做接口联调，并为无密钥、模型失败、地图查询失败等场景补充异常兜底。

## 系统架构说明

```text
Vue3 + Pinia + Three.js
        |
        | REST / SSE
        v
Flask app.py
        |
        +-- api/routes.py                 认证、Agent、地图、识图、焕新、图谱
        +-- features/agent                Agent 编排与工具调用
        +-- features/graph                Text2SQL + MySQL 图谱查询
        +-- features/map                  高德路线规划
        +-- features/quiz                 AI 出题与排行榜
        +-- features/report               研学报告聚合
        +-- features/community            打卡、反馈、后台管理
        |
        +-- MySQL                         用户、会话、报告、图谱结构化数据
        +-- ChromaDB                      非遗文本向量检索
        +-- 第三方 AI / 地图 API          星火、智谱、百炼、高德
```

后端入口为 `backend_clean/app.py`，前端入口为 `vue-ep-frontend/src/main.js`。前端开发服务器通过 Vite 将 `/api` 代理到 Flask 后端。

## 仓库结构

```text
heritage_merged/
├── backend_clean/              # Flask 后端
│   ├── api/                    # 主 API 蓝图
│   ├── core/                   # 配置、模型、数据库扩展、鉴权
│   ├── features/               # Agent / 图谱 / 地图 / 答题 / 报告 / 社区
│   ├── chroma_db/              # 本地 ChromaDB 向量库
│   ├── clean_nodes.json        # 图谱节点数据
│   └── clean_edges.json        # 图谱边数据
├── vue-ep-frontend/            # Vue3 前端
├── docs/                       # 项目说明、接口说明和截图目录
└── .env.example                # 环境变量占位模板
```

## 本地启动方式

### 1. 准备环境变量

```bash
cp .env.example backend_clean/.env
```

编辑 `backend_clean/.env`，填入本地 MySQL 配置和需要验证的第三方 API Key。`.env` 文件已被 `.gitignore` 忽略，不要提交。

### 2. 启动后端

```bash
cd backend_clean
pip install -r requirements.txt
python app.py
```

默认服务地址：`http://localhost:5000`。

首次需要准备 MySQL 图谱数据时，可执行：

```bash
python scripts/import_to_mysql.py
```

### 3. 启动前端

```bash
cd vue-ep-frontend
cp .env.example .env.local
# 编辑 .env.local：填写 VITE_AMAP_KEY、VITE_AMAP_SECURITY_JS_CODE
npm install
npm run dev
```

默认前端地址：`http://localhost:5173`。

生产构建验证：

```bash
npm run build
```

## 环境变量说明

| 变量 | 说明 |
| --- | --- |
| `SECRET_KEY` | Flask Session 密钥，本地自行生成 |
| `MYSQL_HOST` / `MYSQL_PORT` / `MYSQL_USER` / `MYSQL_PASSWORD` / `MYSQL_DATABASE` | MySQL 连接信息 |
| `DB_HOST` / `DB_PORT` / `DB_USER` / `DB_PASS` / `DB_NAME` | 兼容旧版配置的 MySQL 别名 |
| `CHROMA_DB_PATH` | ChromaDB 本地向量库路径 |
| `XFYUN_APP_ID` / `XFYUN_API_KEY` / `XFYUN_API_SECRET` | 讯飞星火和语音相关能力 |
| `SPARK_APPID` / `SPARK_API_KEY` / `SPARK_API_SECRET` | 兼容旧版代码的讯飞变量别名 |
| `ZHIPU_API_KEY` | 智谱 GLM-4V / CogView 调用 |
| `ALIYUN_API_KEY` / `DASHSCOPE_API_KEY` | 阿里云百炼 DashScope 调用 |
| `AMAP_API_KEY` | 高德地图定位、POI、路线规划 |
| `VITE_AMAP_KEY` / `VITE_AMAP_SECURITY_JS_CODE` | 前端高德地图 JS API，本地写入 `vue-ep-frontend/.env.local` |
| `MARKER_INTRO_PROVIDER` | 地图标点简介来源，支持 `spark` 或 `qwen` |
| `SOURCE_TRACE_MAX_MARKERS` | 识图/视频溯源最多返回的地图标点数量 |
| `DEMO_MODE` | `true` 时部分 AI 能力走预置演示数据 |

## 未接入真实密钥时的运行说明

- 可以启动前端页面和后端 Flask 基础服务，但依赖第三方 API 的功能会返回配置缺失或调用失败提示。
- 可设置 `DEMO_MODE=true` 验证部分演示流程，例如 Agent 兜底、识图/焕新预置结果等。
- MySQL 未配置或未启动时，登录、会话、报告、图谱查询等依赖数据库的接口无法完整验证。
- ChromaDB 目录已随项目保留，用于本地验证 RAG 检索链路；如重建向量库，需要按后端文档执行脚本。

## 项目截图位置说明

截图目录：`docs/images/`。

项目截图待补充：建议补充对话页、知识图谱页、地图页、RAG 返回页、后台管理页。

## API Key 安全说明

- 真实 `.env`、`.env.local`、API Key、Secret、Token、数据库密码、日志和本地缓存均不应提交。
- `.env.example` 只保留占位符，用于说明需要哪些变量。
- 后端配置已改为从环境变量读取第三方密钥，不在源码中写入真实 Key。
- 如果需要公开仓库，请在推送前再次执行敏感信息扫描。

## 适合投递岗位说明

该项目适合用于投递 AI 全栈开发实习生、AI 应用开发实习生、Python 后端开发实习生、前端工程化/可视化方向实习岗位。项目重点展示本地可运行的 AI 应用链路，包括前后端分离、Agent 编排、RAG、Text2SQL、向量数据库、第三方模型封装和工程化文档。

## 文档索引

- [接口说明](docs/API.md)
- [项目说明](docs/PROJECT_OVERVIEW.md)
- [后端详细说明](backend_clean/README.md)
- [前端详细说明](vue-ep-frontend/README.md)

## 后续优化方向

- 增加统一健康检查接口，便于本地和 CI 验证服务状态。
- 为 Agent 工具调用、RAG 检索和 Text2SQL 结果增加更系统的自动化测试。
- 将第三方 API 调用抽象为可替换 Provider，提升无密钥环境下的 mock 能力。
- 补充 Docker Compose，统一 MySQL、后端、前端和向量库的本地启动方式。
- 优化知识图谱数据导入流程，减少手动初始化步骤。
- 补充项目截图和短视频演示，方便 HR 和技术面试官快速理解功能效果。
