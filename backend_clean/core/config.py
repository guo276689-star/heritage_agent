# config.py
# 修复：所有敏感凭证从环境变量读取，不再硬编码
import os
from pathlib import Path

from dotenv import load_dotenv

# 固定加载 backend_clean/.env（避免 PyCharm 工作目录不是本目录时读不到配置）
_ENV_FILE = Path(__file__).resolve().parent.parent / '.env'
load_dotenv(_ENV_FILE, override=True)


class Config:
    # ── 安全配置 ──────────────────────────────────────────────
    # 使用 os.environ.get，并提供一个开发环境的 fallback
    # 生产环境必须在 .env 中设置真实的随机密钥
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-fallback-key-change-in-production')

    # Session Cookie 安全设置（前后端分离时配合 SameSite=None）
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'   # 生产 HTTPS 环境改为 'None'
    SESSION_COOKIE_SECURE = False      # 生产 HTTPS 环境改为 True

    # ── MySQL 数据库配置 ──────────────────────────────────────
    DB_USER = os.environ.get('MYSQL_USER') or os.environ.get('DB_USER', 'root')
    DB_PASS = os.environ.get('MYSQL_PASSWORD') or os.environ.get('DB_PASS', '')
    DB_HOST = os.environ.get('MYSQL_HOST') or os.environ.get('DB_HOST', 'localhost')
    DB_PORT = int(os.environ.get('MYSQL_PORT') or os.environ.get('DB_PORT', '3306'))
    DB_NAME = os.environ.get('MYSQL_DATABASE') or os.environ.get('DB_NAME', 'heritage_db')

    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ── 讯飞星火大模型 ────────────────────────────────────────
    SPARK_APPID      = os.environ.get('XFYUN_APP_ID') or os.environ.get('SPARK_APPID', '')
    SPARK_API_SECRET = os.environ.get('XFYUN_API_SECRET') or os.environ.get('SPARK_API_SECRET', '')
    SPARK_API_KEY    = os.environ.get('XFYUN_API_KEY') or os.environ.get('SPARK_API_KEY', '')
    SPARK_URL        = 'wss://spark-api.xf-yun.com/v3.1/chat'
    SPARK_DOMAIN     = 'generalv3'

    IMAGE_URL = 'wss://spark-api.cn-huabei-1.xf-yun.com/v2.1/image'
    TTS_URL   = 'wss://tts-api.xfyun.cn/v2/tts'
    IAT_URL   = 'wss://iat.xf-yun.com/v1'  # 大模型版接口

    # ── 阿里云百炼（视频理解、地图标点简介等）────────────────
    DASHSCOPE_API_KEY  = (
        os.environ.get('DASHSCOPE_API_KEY') or os.environ.get('ALIYUN_API_KEY') or ''
    ).strip()
    DASHSCOPE_BASE_URL = (
        os.environ.get('DASHSCOPE_BASE_URL') or 'https://dashscope.aliyuncs.com/compatible-mode/v1'
    ).strip()
    VIDEO_MODEL      = (os.environ.get('VIDEO_MODEL') or 'qwen-vl-plus').strip()
    QWEN_INTRO_MODEL = (os.environ.get('QWEN_INTRO_MODEL') or 'qwen3-max').strip()
    # 地图标点简介：spark（默认，用讯飞）| qwen（需有效 DASHSCOPE_API_KEY）
    _marker_provider = (os.environ.get('MARKER_INTRO_PROVIDER') or 'spark').strip().lower()
    if _marker_provider in ('qwen3', 'qwen-max', 'dashscope'):
        _marker_provider = 'qwen'
    MARKER_INTRO_PROVIDER = _marker_provider if _marker_provider in ('spark', 'qwen') else 'spark'
    # 识图/视频溯源返回的地标数量上限
    SOURCE_TRACE_MAX_MARKERS = max(1, int(os.environ.get('SOURCE_TRACE_MAX_MARKERS', '10')))

    # ── 智谱 AI（文生图 + 图像理解双模型串联）──────────────────
    ZHIPU_API_KEY = os.environ.get('ZHIPU_API_KEY', '')
    ZHIPU_IMAGE_MODEL = os.environ.get('ZHIPU_IMAGE_MODEL', 'cogview-4-250304')
    ZHIPU_VISION_MODEL = os.environ.get('ZHIPU_VISION_MODEL', 'glm-4v')

    # 演示模式：焕新/识图等关键路径返回预置结果，避免现场 API 限流（true/1/yes）
    _demo_mode = (os.environ.get('DEMO_MODE') or 'false').strip().lower()
    DEMO_MODE = _demo_mode in ('1', 'true', 'yes')

    # ── 高德地图 ──────────────────────────────────────────────
    AMAP_API_KEY = os.environ.get('AMAP_API_KEY') or os.environ.get('GAODE_API_KEY', '')
