# API 说明

> 本文档面向本地联调和面试讲解，列出核心接口分类。接口默认前缀为 `/api`，大部分业务接口需要先登录并携带 Flask Session Cookie。

## Agent 对话接口

用途：处理非遗研学多轮对话，支持工具调用、推荐跳转和 SSE 流式返回。

请求方式：`POST /api/chat`

请求参数示例：

```json
{
  "message": "帮我规划广州非遗研学路线",
  "session_id": 1
}
```

返回字段示例：

```json
{
  "type": "delta",
  "text": "正在为你查询相关非遗地点..."
}
```

常见异常：

- 未登录：返回登录态错误或 401。
- 缺少第三方模型密钥：返回模型配置缺失或调用失败提示。
- 工具调用失败：返回兜底文本和可读错误信息。

## RAG 检索接口

用途：通过 Agent 工具或图谱模块检索非遗百科、结构化图谱数据。

请求方式：

- `POST /api/graph/query`
- `GET /api/graph_data`

请求参数示例：

```json
{
  "question": "白蛇传传说属于哪一类非遗？"
}
```

返回字段示例：

```json
{
  "status": "success",
  "answer": "白蛇传传说属于民间文学类。",
  "node_ids": ["I-6"]
}
```

常见异常：

- MySQL 未启动或库表缺失：返回 SQL 连接或查询错误。
- Text2SQL 生成失败：返回可读的图谱查询失败提示。
- ChromaDB 数据缺失：RAG 结果为空或走兜底回复。

## 地图 POI 接口

用途：基于城市、关键词或 IP 定位查询非遗相关地标，并生成路线规划。

请求方式：

- `GET /api/default_local`
- `GET /api/map/search?city=广州市&keyword=粤剧`
- `POST /api/route_plan`
- `POST /api/direction`

请求参数示例：

```json
{
  "origin": { "lng": 113.2644, "lat": 23.1291 },
  "destination": { "lng": 113.275, "lat": 23.117 },
  "waypoints": []
}
```

返回字段示例：

```json
{
  "status": "success",
  "city": "广州市",
  "markers": [
    {
      "name": "粤剧艺术博物馆",
      "lng": 113.264,
      "lat": 23.12,
      "ai_intro": "..."
    }
  ]
}
```

常见异常：

- `AMAP_API_KEY` 未配置或无效：返回地图服务失败提示。
- 城市或关键词为空：返回参数错误。
- 第三方接口超时：返回空标点或兜底路线信息。

## 图片/视频识别接口

用途：识别图片或视频中的非遗元素，并结合地图 POI 返回溯源地标。

请求方式：

- `POST /api/analyze_source`
- `POST /api/analyze_source_video`

请求参数示例：

```json
{
  "image": "data:image/jpeg;base64,...",
  "voice_hint": "这可能是皮影戏"
}
```

返回字段示例：

```json
{
  "status": "success",
  "items": [
    {
      "name": "皮影戏",
      "reason": "图像中出现皮影人物和幕布特征"
    }
  ],
  "markers": []
}
```

常见异常：

- 图片格式不合法或体积过大：返回参数错误。
- `XFYUN_*` / `DASHSCOPE_API_KEY` 未配置：返回模型配置缺失。
- 视频理解失败：返回百炼模型错误或超时信息。

## 研学报告接口

用途：聚合用户对话、答题、打卡和数字创作记录，生成结构化研学报告。

请求方式：

- `GET /api/report/latest`
- `POST /api/report/generate`
- `POST /api/report/generate/stream`

请求参数示例：

```json
{}
```

返回字段示例：

```json
{
  "status": "success",
  "report": {
    "overview": "本次研学围绕粤剧、醒狮等主题展开。",
    "keywords": ["粤剧", "醒狮", "广府文化"],
    "artworks": []
  }
}
```

常见异常：

- 未登录：无法获取用户学习记录。
- 用户数据不足：返回空报告或提示先完成研学任务。
- 数据库写入失败：SSE 返回 `save_warning`。

## 管理后台接口

用途：管理用户、反馈、打卡审核和热力图统计。

请求方式：

- `GET /api/admin/users`
- `POST /api/admin/user/<uid>/ban`
- `POST /api/admin/user/<uid>/unban`
- `GET /api/admin/feedbacks`
- `POST /api/admin/feedback/<fid>/reply`
- `GET /api/admin/checkins`
- `POST /api/admin/checkin/<cid>/review`
- `DELETE /api/admin/checkin/<cid>/delete`
- `GET /api/admin/stats`
- `GET /api/admin/heatmap/heritage`
- `GET /api/admin/heatmap/checkin`

请求参数示例：

```json
{
  "status": 1,
  "reason": "内容通过审核"
}
```

返回字段示例：

```json
{
  "status": "success",
  "data": [],
  "total": 0
}
```

常见异常：

- 非管理员访问：返回权限错误。
- 目标记录不存在：返回 404 或业务错误。
- MySQL 连接失败：返回数据库错误。
