"""Agent 可调用的业务能力封装，复用 utils / 图谱 / 路线等既有实现。"""

import json
import logging

from features.map.direction import plan_direction
from shared.utils import (
    apply_marker_intros,
    execute_zhipu_art_generation,
    get_retrieved_context,
    collect_markers_for_entries,
    get_markers_from_amap,
    iter_zhipu_art_generation,
    normalize_art_result_url,
    understand_image,
)

logger = logging.getLogger(__name__)

# 由 routes 在启动时注入，避免循环导入
_graph_engine = None
_normalize_city = None


def init_agent_tools(graph_engine, normalize_city_fn):
    """注册图谱引擎与地名规范化函数（来自 routes 模块）。"""
    global _graph_engine, _normalize_city
    _graph_engine = graph_engine
    _normalize_city = normalize_city_fn


def tool_search_heritage(query: str, top_k: int = 3) -> dict:
    """向量检索非遗百科上下文。"""
    text = get_retrieved_context(query)
    return {'ok': bool(text), 'context': text or '未检索到相关百科内容。'}


def tool_query_graph(question: str) -> dict:
    """知识图谱 Text2SQL 查询，返回自然语言答案与节点 ID。"""
    if _graph_engine is None:
        return {'ok': False, 'answer': '图谱引擎未初始化', 'node_ids': []}
    result = _graph_engine.query_structured(question)
    return result


def tool_search_places(city: str, keyword: str = None) -> dict:
    """按城市搜索非遗相关 POI 地标。"""
    city = (_normalize_city(city) if _normalize_city else city) or '广州市'
    kw = (keyword or '').strip()[:10] or None
    markers = get_markers_from_amap(city, kw)
    apply_marker_intros(markers, city=city)
    return {
        'ok': bool(markers),
        'city': city,
        'keyword': kw or '',
        'count': len(markers),
        'markers': markers[:12],
    }


def tool_plan_route(origin_lng, origin_lat, dest_lng, dest_lat, mode='driving', citycode='010') -> dict:
    """调用高德路线规划。"""
    return plan_direction(origin_lng, origin_lat, dest_lng, dest_lat, mode, citycode)


def tool_identify_image(image_b64: str) -> dict:
    """识图溯源：视觉模型解析 + 高德 POI 聚合。"""
    raw = image_b64.split(',', 1)[1] if ',' in image_b64 else image_b64
    prompt = (
        '请识别图片中的地点和非遗内容。\n'
        '每项一行，格式：【非遗条目】：XX省XX市 | 非遗项目名称\n'
        '最后一行用一句话描述图片非遗特色。'
    )
    ai_analysis = understand_image(raw, prompt)

    entries = []
    for line in ai_analysis.split('\n'):
        line = line.strip()
        if '【非遗条目】：' not in line:
            continue
        body = line.replace('【非遗条目】：', '').strip()
        if '|' in body:
            city_raw, kw_raw = body.split('|', 1)
        else:
            city_raw, kw_raw = body, ''
        city = _normalize_city(city_raw) if _normalize_city else city_raw
        entries.append((city, (kw_raw.strip()[:10] or None)))

    if not entries:
        entries = [('北京市', None)]

    markers = collect_markers_for_entries(entries)

    apply_marker_intros(markers, city=entries[0][0] if entries else None)

    return {
        'ok': True,
        'ai_text': ai_analysis,
        'city': entries[0][0],
        'markers': markers,
    }


def tool_revive_heritage(prompt: str, image_b64: str = None, on_progress=None) -> dict:
    """非遗数字焕新：GLM-4V 分析参考图 + CogView-4 生成。"""
    prompt = (prompt or '').strip()
    if not prompt:
        return {'ok': False, 'error': '缺少创作描述 prompt，请说明想要的风格或效果'}

    raw_b64 = None
    if image_b64:
        raw_b64 = image_b64.split(',', 1)[1] if ',' in image_b64 else image_b64

    def _progress(stage, text, detail=None):
        if on_progress:
            on_progress(stage, text, detail)

    result = execute_zhipu_art_generation(prompt, raw_b64, on_progress=_progress)
    if not result.get('success'):
        return {
            'ok': False,
            'error': result.get('msg') or '焕新生成失败',
            'suggestion': '可前往「非遗数字焕新」页面重试，或简化/调整创意描述后再次生成。',
        }

    url = normalize_art_result_url(result.get('data') or '')
    return {
        'ok': True,
        'url': url,
        'analysis': result.get('analysis') or '',
        'prompt': prompt,
    }


def iter_revive_heritage(prompt: str, image_b64: str = None):
    """焕新工具流式事件（供 Agent SSE）。"""
    prompt = (prompt or '').strip()
    if not prompt:
        yield {'type': 'result', 'ok': False, 'error': '缺少创作描述 prompt'}
        return

    raw_b64 = None
    if image_b64:
        raw_b64 = image_b64.split(',', 1)[1] if ',' in image_b64 else image_b64

    for event in iter_zhipu_art_generation(prompt, raw_b64):
        if event['type'] == 'progress':
            yield {'type': 'progress', 'stage': event.get('stage'), 'text': event.get('text', '')}
        elif event['type'] == 'result':
            if not event.get('success'):
                yield {
                    'type': 'result',
                    'ok': False,
                    'error': event.get('msg') or '焕新生成失败',
                    'suggestion': '可前往「非遗数字焕新」页面重试，或调整创意描述。',
                }
                return
            url = normalize_art_result_url(event.get('data') or '')
            yield {
                'type': 'result',
                'ok': True,
                'url': url,
                'analysis': event.get('analysis') or '',
                'prompt': prompt,
            }


TOOL_REGISTRY = {
    'search_heritage': {
        'fn': lambda args: tool_search_heritage(args.get('query', '')),
        'label': '检索非遗百科',
    },
    'query_graph': {
        'fn': lambda args: tool_query_graph(args.get('question', '')),
        'label': '查询知识图谱',
    },
    'search_places': {
        'fn': lambda args: tool_search_places(args.get('city', ''), args.get('keyword')),
        'label': '搜索文化地标',
    },
    'plan_route': {
        'fn': lambda args: tool_plan_route(
            args.get('origin_lng'), args.get('origin_lat'),
            args.get('dest_lng'), args.get('dest_lat'),
            args.get('mode', 'driving'), args.get('citycode', '010'),
        ),
        'label': '规划出行路线',
    },
    'identify_image': {
        'fn': lambda args: tool_identify_image(args.get('image_b64', '')),
        'label': '识别图片非遗元素',
    },
    'revive_heritage': {
        'fn': lambda args: tool_revive_heritage(
            args.get('prompt', ''),
            args.get('image_b64'),
        ),
        'label': '非遗数字焕新（GLM-4V + CogView-4）',
    },
}


def execute_tool(tool_name: str, args: dict) -> dict:
    """执行已注册工具，未知工具返回错误说明。"""
    entry = TOOL_REGISTRY.get(tool_name)
    if not entry:
        return {'ok': False, 'error': f'未知工具: {tool_name}'}
    try:
        return entry['fn'](args or {})
    except Exception as exc:
        logger.exception('工具 %s 执行失败', tool_name)
        return {'ok': False, 'error': str(exc)}


def tool_label(tool_name: str) -> str:
    return TOOL_REGISTRY.get(tool_name, {}).get('label', tool_name)
