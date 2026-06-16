"""Agent 工具调用解析（无重型依赖，可供单元测试直接导入）。"""

import json
import re

# 图谱关系类问题（不含单独「哪」，避免「在哪里」误触发）
GRAPH_HINT_KEYWORDS = [
    '传承', '属于', '地区', '分布', '传承人', '关系', '项目', '类别', '批次',
    '谁', '哪些人', '哪个省', '哪些省', '什么关系', '关联',
]

# 实地位置 / 导航 / POI
LOCATION_HINT_KEYWORDS = (
    '在哪里', '在哪', '去哪儿', '去哪', '什么地方', '什么位置',
    '地址', '附近', '周边', '怎么去', '怎么走', '路线',
    '地图', '场馆', '剧院', '博物馆', '定位', '实地', '能看到',
    '地点', '非遗地点', '哪里', '哪儿', '去哪看', '在哪看', '文化地标',
)

REVIVE_HINT_KEYWORDS = (
    '焕新', '风格', '赛博', '重绘', '生成', '作画', '插画', '潮玩', '国潮',
)

REPORT_HINT_KEYWORDS = ('研学报告', '学习报告', '总结报告', '我的报告')

COMMUNITY_HINT_KEYWORDS = ('打卡', '晒足迹', '打卡广场', '分享打卡')

SOURCE_HINT_KEYWORDS = ('识图', '认图', '识别这张', '上传图', '照片是什么', '视频里')

# 百科叙述 / 「XX是什么」类（走向量库 Chroma，非图谱 SQL）
HERITAGE_KB_HINT_KEYWORDS = (
    '是什么', '什么是', '什么意思', '介绍一下', '介绍', '讲讲', '说说',
    '有哪些特点', '有什么特点', '什么叫', '概述', '简要介绍', '简单介绍',
    '百科', '了解一下', '想知道', '有哪些流派', '有哪些种类', '起源',
)

TOOL_CALL_RE = re.compile(r'<tool_call>\s*(\{.*?\})\s*</tool_call>', re.DOTALL)

KNOWN_TOOLS = frozenset({
    'search_heritage', 'query_graph', 'search_places',
    'plan_route', 'identify_image', 'revive_heritage',
})

# Agent 文末推荐链接：路径 → 默认按钮文案（不含 /quiz，对话不引导至闯关页）
AGENT_PATH_LABELS = {
    '/map': '打开非遗地图',
    '/revive': '非遗焕新',
    '/graph': '知识图谱',
    '/source': '识图溯源',
    '/report': '研学报告',
    '/community': '打卡广场',
}

VALID_AGENT_PATHS = frozenset(AGENT_PATH_LABELS.keys())

_QUIZ_PATH_RE = re.compile(r'/quiz', re.IGNORECASE)

_MALFORMED_PATH_LINK_RE = re.compile(r'\[(/[a-z]+)\](?!\s*\()', re.IGNORECASE)
_SUGGEST_LINE_RE = re.compile(r'👉[^\n]*\[[^\]]+\]\(/[a-z]+\)', re.IGNORECASE)
_PATH_IN_LINK_RE = re.compile(r'\]\((/[a-z]+)\)', re.IGNORECASE)
_FULL_MARKDOWN_LINK_RE = re.compile(r'\[([^\]]+)\]\((/[^)]+)\)', re.IGNORECASE)

AGENT_ROUTE_RULES = """
【站内页面跳转 — 仅下列路径，格式必须为 [链接文字](/路径)】

1. /map — 非遗地图：POI 位置、标点 ai_intro、路线规划；识图结果可高亮到地图。
   ✓ 在哪里、去哪看、附近、地址、怎么去、剧场/博物馆位置

2. /source — 识图溯源：上传图片/视频识别非遗并标注地图。
   ✓ 要认图、发图、视频里是什么；无图不提

3. /graph — 知识图谱：传承人/地区/类别/项目关系（非导航地址）。
   ✓ 谁传承、属于哪里(文化分布)、有什么关系
   ✗ 「剧院在哪、怎么去」→ /map

4. /revive — 数字焕新：参考图+文案 AI 作画。
5. /report — 研学报告：汇总打卡/答题/创作。
6. /community — 打卡广场：实地打卡分享。

【严禁】
- 将工具名或 API 路径作为站内链接（如 /search_heritage、/query_graph）。
- 推荐 /quiz 或「闯关答题」；用户若要答题请自行从侧边栏进入，对话内不提供跳转。
百科类问题须先调用 search_heritage 工具检索，文末只能推荐上表 6 个页面路径。

【推荐正例】
- 地点：👉 已找到多处相关场馆，要在地图上查看位置吗？[打开非遗地图](/map)
- 关系：👉 想看清传承脉络吗？[知识图谱](/graph)

【推荐反例 — 禁止】
- ❌ [开始闯关](/quiz) 或任何 /quiz 链接
"""


def should_hint_location(message: str) -> bool:
    m = message or ''
    return any(kw in m for kw in LOCATION_HINT_KEYWORDS)


def should_hint_graph(message: str) -> bool:
    m = message or ''
    if should_hint_location(m):
        return False
    return any(kw in m for kw in GRAPH_HINT_KEYWORDS)


def should_hint_revive(message: str) -> bool:
    m = message or ''
    return any(kw in m for kw in REVIVE_HINT_KEYWORDS)


def should_hint_heritage_kb(message: str) -> bool:
    """百科/「是什么」类问题：应优先 search_heritage（Chroma），而非仅靠模型记忆。"""
    m = message or ''
    if should_hint_location(m) or should_hint_revive(m):
        return False
    if should_hint_graph(m):
        return False
    if any(k in m for k in SOURCE_HINT_KEYWORDS):
        return False
    return any(kw in m for kw in HERITAGE_KB_HINT_KEYWORDS)


def extract_heritage_search_query(message: str) -> str:
    """从「粤剧是什么」等问句提取向量检索关键词。"""
    m = (message or '').strip()
    for prefix in (
        '请介绍一下', '介绍一下', '请介绍', '帮我介绍', '帮我讲讲', '讲讲',
        '说说', '想了解', '想知道', '请说说',
    ):
        if m.startswith(prefix):
            m = m[len(prefix):].strip()
            break
    for suffix in sorted(
        (
            '是什么意思', '什么意思', '是什么', '什么是', '有哪些特点', '有什么特点',
            '有哪些', '有什么', '的定义', '的简介', '的概述', '概况', '介绍',
            '历史', '起源', '吗', '呢', '？', '?', '什么叫', '百科',
        ),
        key=len,
        reverse=True,
    ):
        if m.endswith(suffix):
            m = m[:-len(suffix)].strip()
            break
    m = re.sub(r'^[的\s]+', '', m)
    m = re.sub(r'[\s？?！!。，,、]+$', '', m).strip('「」『』""\'')
    return (m[:30] if m else (message or '').strip()[:20]) or '非遗'


def extract_place_search_args(message: str) -> dict:
    """从用户句提取 search_places 的 city / keyword（启发式）。"""
    m = (message or '').strip()
    city = ''
    city_m = re.search(r'([\u4e00-\u9fa5]{2,10}?)([省市])(?:的)?', m)
    if city_m:
        city = city_m.group(1) + city_m.group(2)

    keyword = m
    for loc in LOCATION_HINT_KEYWORDS:
        keyword = keyword.replace(loc, '')
    for noise in (
        '吗', '呢', '？', '?', '请', '帮', '我想知道', '请问', '帮我', '查一下',
        '一下', '有没有', '哪里可以', '什么地方有', '我想了解', '想了解', '了解',
        '非遗地点', '的地点', '地点', '非遗',
    ):
        keyword = keyword.replace(noise, '')
    keyword = re.sub(r'\s+', '', keyword).strip()
    keyword = re.sub(r'的+$', '', keyword).strip()[:12]
    if not keyword:
        keyword = '非遗'

    return {'city': city or '广州市', 'keyword': keyword}


def _revive_succeeded(scratchpad: list) -> bool:
    return any(
        s.get('tool') == 'revive_heritage'
        and isinstance(s.get('result'), dict)
        and s['result'].get('ok')
        for s in (scratchpad or [])
    )


def infer_suggest_path(user_msg: str, scratchpad: list = None) -> str | None:
    """根据用户句与已执行工具推断应推荐的页面路径（不含 /quiz）。"""
    scratchpad = scratchpad or []
    tools_used = [s.get('tool') for s in scratchpad if s.get('tool')]
    m = user_msg or ''

    # 用户主诉求为焕新生图时，优先推荐焕新页，不因附带识图而推地图
    if _revive_succeeded(scratchpad) and not should_hint_location(m):
        return '/revive'

    if 'search_places' in tools_used or 'plan_route' in tools_used:
        return '/map'
    if 'identify_image' in tools_used:
        for s in scratchpad:
            res = s.get('result') if isinstance(s, dict) else None
            if isinstance(res, dict) and res.get('markers'):
                return '/map'
        return '/source'
    if 'query_graph' in tools_used:
        return '/graph'
    if 'search_heritage' in tools_used:
        return '/graph'
    if 'revive_heritage' in tools_used:
        return '/revive'

    if should_hint_heritage_kb(m):
        return '/graph'

    if should_hint_location(m):
        return '/map'
    if should_hint_revive(m):
        return '/revive'
    if any(k in m for k in REPORT_HINT_KEYWORDS):
        return '/report'
    if any(k in m for k in COMMUNITY_HINT_KEYWORDS):
        return '/community'
    if any(k in m for k in SOURCE_HINT_KEYWORDS) or '图片' in m:
        return '/source'
    if should_hint_graph(m):
        return '/graph'
    return None


def format_suggest_path_hint(user_msg: str, scratchpad: list = None) -> str:
    path = infer_suggest_path(user_msg, scratchpad)
    if not path:
        return ''
    label = AGENT_PATH_LABELS.get(path, '前往')
    forbidden = '禁止推荐 /quiz 或闯关答题链接。'
    if path == '/revive':
        forbidden += ' 禁止推荐 /map（本轮为数字焕新生图，非查地点）。'
    elif path == '/graph':
        forbidden += ' 禁止推荐 /map（除非用户同时问地址）。'
    return (
        f'\n【系统建议的下一步页面】{path} '
        f'（文末推荐必须使用 [{label}]({path})，优先采用；{forbidden}）\n'
    )


def _rewrite_quiz_links_to(text: str, target_path: str) -> str:
    """将文本中的 /quiz 推荐改为合法路径或移除该行。"""
    if not text:
        return text
    label = AGENT_PATH_LABELS.get(target_path, '前往')
    replacement = f'[{label}]({target_path})'

    def _line_repl(line: str) -> str:
        if not _QUIZ_PATH_RE.search(line):
            return line
        if line.strip().startswith('👉'):
            return f'👉 {replacement}'.replace(f'[{label}]({target_path})', replacement)
        return _FULL_MARKDOWN_LINK_RE.sub(
            lambda m: replacement if _QUIZ_PATH_RE.search(m.group(2)) else m.group(0),
            line,
        )

    lines = []
    for line in text.split('\n'):
        if line.strip().startswith('👉') and _QUIZ_PATH_RE.search(line):
            lines.append(
                f'👉 想继续探索吗？{replacement}'
                if target_path in VALID_AGENT_PATHS else line
            )
        else:
            lines.append(_line_repl(line))
    return '\n'.join(lines)


def enforce_suggest_path(text: str, preferred_path: str | None) -> str:
    """当模型推荐了与意图不符的路径时，修正文末 👉 推荐行。"""
    if not text:
        return text

    fix_path = preferred_path if preferred_path in VALID_AGENT_PATHS else '/graph'
    text = _rewrite_quiz_links_to(text, fix_path)

    if not preferred_path:
        return text

    label = AGENT_PATH_LABELS.get(preferred_path, '前往')
    correct_tail = f'[{label}]({preferred_path})'

    hint_templates = {
        '/map': f'👉 要在地图上查看位置与路线吗？{correct_tail}',
        '/graph': f'👉 想查看相关传承与地区关系吗？{correct_tail}',
        '/revive': f'👉 想尝试数字焕新创作吗？{correct_tail}',
        '/source': f'👉 上传照片可识图溯源并标注地图。{correct_tail}',
        '/report': f'👉 可生成您的非遗研学报告。{correct_tail}',
        '/community': f'👉 欢迎实地打卡分享体验。{correct_tail}',
    }
    default_line = hint_templates.get(preferred_path, f'👉 {correct_tail}')

    lines = text.split('\n')
    new_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith('👉'):
            m = _PATH_IN_LINK_RE.search(line)
            path_in_line = m.group(1) if m else None
            if _QUIZ_PATH_RE.search(line) or (path_in_line and path_in_line != preferred_path):
                new_lines.append(default_line)
                continue
        new_lines.append(line)

    result = '\n'.join(new_lines)
    if not _SUGGEST_LINE_RE.search(result):
        result = result.rstrip() + '\n\n' + default_line
    return _rewrite_quiz_links_to(result, preferred_path)


def normalize_agent_suggest_links(text: str, preferred_path: str | None = None) -> str:
    """将 [/graph]、[/search_heritage?query=…]、[/quiz] 等修正为合法站内路径。"""
    if not text:
        return text

    fix_path = preferred_path if preferred_path in VALID_AGENT_PATHS else '/graph'

    def _repl(match: re.Match) -> str:
        path = match.group(1)
        if _QUIZ_PATH_RE.search(path):
            label = AGENT_PATH_LABELS.get(fix_path, '前往')
            return f'[{label}]({fix_path})'
        label = AGENT_PATH_LABELS.get(path, '前往')
        return f'[{label}]({path})'

    text = _MALFORMED_PATH_LINK_RE.sub(_repl, text)

    def _path_repl(match: re.Match) -> str:
        label, path = match.group(1), match.group(2)
        base = path.split('?')[0].rstrip('/')
        if _QUIZ_PATH_RE.search(base):
            fix_label = AGENT_PATH_LABELS.get(fix_path, label)
            return f'[{fix_label}]({fix_path})'
        if base in VALID_AGENT_PATHS:
            return match.group(0)
        fix_label = AGENT_PATH_LABELS.get(fix_path, label)
        return f'[{fix_label}]({fix_path})'

    text = _FULL_MARKDOWN_LINK_RE.sub(_path_repl, text)
    return _rewrite_quiz_links_to(text, fix_path)


def parse_tool_call(text: str, known_tools: frozenset = None):
    """解析 LLM 输出中的 tool_call，返回 (tool_name, args) 或 None。"""
    known_tools = known_tools or KNOWN_TOOLS
    if not text:
        return None
    match = TOOL_CALL_RE.search(text)
    if not match:
        return None
    try:
        payload = json.loads(match.group(1))
        tool = payload.get('tool')
        args = payload.get('args') or {}
        if tool and tool in known_tools:
            return tool, args
    except json.JSONDecodeError:
        pass
    return None


def summarize_tool_result(result, limit: int = 400) -> str:
    if isinstance(result, dict):
        if result.get('ok') and result.get('context'):
            text = (result.get('context') or '').strip()
            return text if len(text) <= limit else text[:limit] + '…'
        if result.get('ok') is False:
            err = result.get('error') or result.get('msg') or '未知错误'
            sug = result.get('suggestion', '')
            text = f'工具执行失败：{err}'
            if sug:
                text += f'。建议：{sug}'
            return text
        if result.get('ok') and result.get('url'):
            analysis = (result.get('analysis') or '')[:120]
            prefix = '焕新作品已生成'
            if analysis:
                prefix += f'（分析摘要：{analysis}）'
            return prefix
    if isinstance(result, str):
        text = result
    else:
        text = json.dumps(result, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + '…'
