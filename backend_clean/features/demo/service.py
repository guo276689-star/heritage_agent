"""演示模式预置数据、识图缓存、对话降级回复。"""

import hashlib
import json
import logging
from pathlib import Path

from core.config import Config

logger = logging.getLogger(__name__)

_DATA = None
_source_cache: dict = {}
_SOURCE_CACHE_MAX = 32


def _load_data() -> dict:
    global _DATA
    if _DATA is None:
        path = Path(__file__).parent / 'data' / 'demo_data.json'
        with open(path, encoding='utf-8') as f:
            _DATA = json.load(f)
    return _DATA


def _image_hash(img_b64: str) -> str:
    raw = img_b64.split(',', 1)[1] if img_b64 and ',' in img_b64 else (img_b64 or '')
    return hashlib.md5(raw[:8192].encode('utf-8', errors='ignore')).hexdigest()


def get_demo_analyze_result(img_b64: str = None) -> tuple:
    """返回 (ai_text, markers, city)。"""
    presets = _load_data().get('analyze_presets') or []
    if not presets:
        return '演示识图结果', [], '广州市'
    idx = int(_image_hash(img_b64 or 'default'), 16) % len(presets)
    p = presets[idx]
    return p.get('ai_text', ''), list(p.get('markers') or []), p.get('city', '广州市')


def get_demo_art(prompt: str) -> tuple:
    """按 prompt 关键词匹配预置焕新图，返回 (image_data, analysis)。"""
    presets = _load_data().get('art_presets') or []
    prompt = prompt or ''
    for p in presets:
        kws = p.get('keywords') or []
        if kws and any(k in prompt for k in kws):
            return p.get('image_data', ''), p.get('analysis', '')
    fallback = presets[-1] if presets else {}
    return fallback.get('image_data', ''), fallback.get('analysis', '')


def get_demo_chat_reply(user_msg: str, tool_summary: str = '') -> str:
    """演示模式下 Agent 最终回答（不调星火）。"""
    msg = (user_msg or '').strip()
    for item in _load_data().get('chat_replies') or []:
        if any(k in msg for k in item.get('keywords') or []):
            base = item.get('text', '')
            if tool_summary and '（尚无工具结果）' not in tool_summary:
                return f'{base}\n\n（演示模式已模拟工具结果：{tool_summary[:200]}）'
            return base
    default = _load_data().get('chat_default', '')
    if tool_summary and '焕新作品已生成' in tool_summary:
        return (
            f'已为您完成非遗数字焕新（演示）。{tool_summary[:120]}\n\n'
            f'{default}'
        )
    return default


def get_cached_source(img_b64: str):
    key = _image_hash(img_b64)
    return _source_cache.get(key)


def set_cached_source(img_b64: str, payload: dict):
    if len(_source_cache) >= _SOURCE_CACHE_MAX:
        _source_cache.pop(next(iter(_source_cache)))
    _source_cache[_image_hash(img_b64)] = payload
