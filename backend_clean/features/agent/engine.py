"""轻量多步 Agent：LLM 决策工具调用，最终流式生成回答。"""

import logging

from features.agent.parse import (
    AGENT_ROUTE_RULES,
    enforce_suggest_path,
    extract_heritage_search_query,
    extract_place_search_args,
    format_suggest_path_hint,
    infer_suggest_path,
    normalize_agent_suggest_links,
    parse_tool_call,
    should_hint_graph,
    should_hint_heritage_kb,
    should_hint_location,
    should_hint_revive,
    summarize_tool_result,
)
from core.config import Config
from features.agent.profile import build_user_profile, format_user_profile_block
from features.agent.tools import TOOL_REGISTRY, execute_tool, iter_revive_heritage, tool_label
from features.revive.artwork import save_user_artwork
from features.demo.service import get_demo_chat_reply
from shared.utils import (
    format_spark_user_error,
    strip_legacy_spark_error_text,
    sync_spark_call_meta,
)

logger = logging.getLogger(__name__)

MAX_ROUNDS = 5

_TOOL_USAGE_RULES = """
工具选用补充：
- 用户问「XX是什么」「介绍一下XX」等百科叙述时，必须先 search_heritage(query) 检索向量百科再回答；
  勿仅用模型自身知识编造条目细节；禁止将 search_heritage 写成文末链接路径。
- 用户问某非遗项目的实地位置、场馆、去哪体验、附近有什么时，必须优先 search_places(city, keyword)，
  不要用 query_graph 代替导航地址；回答后推荐 [打开非遗地图](/map)。
- query_graph 用于传承人、行政/文化归属、项目关系，不用于「剧院在哪、怎么去」。
"""

AGENT_SYSTEM = f"""你是「时空匠影」非遗研学工作站的多能力 Agent。
当需要外部数据时，输出且仅输出一个工具调用块：
<tool_call>
{{"tool": "工具名", "args": {{ ... }}}}
</tool_call>

可用工具：
- search_heritage(query) — 向量检索非遗百科
- query_graph(question) — 知识图谱（传承人/地区/类别关系）
- search_places(city, keyword) — 搜索城市文化地标（问「在哪里」「附近」「地址」时优先）
- plan_route(origin_lng, origin_lat, dest_lng, dest_lat, mode, citycode) — 路线规划
- identify_image(image_b64) — 图片识图溯源（仅当用户提供了图片数据）
- revive_heritage(prompt, image_b64) — 非遗数字焕新：GLM-4V 分析参考图 + CogView-4 生成艺术品

{_TOOL_USAGE_RULES}

规则：
1. 每次最多调用 1 个工具，等待结果后再决定下一步。
2. 信息足够时，不要用工具，直接用自然语言回答（不要输出 tool_call）。
3. 回答须准确引用工具返回的数据；若工具返回失败（ok:false），向用户说明原因并给出替代建议，勿编造结果。
4. 在最终回答末尾用 1 行主动推荐下一步（须与用户意图一致），Markdown 格式：👉 引导语？[链接文字](/路径)
5. 焕新作品生成成功后，在回答中简要说明创作思路，并提示用户可在对话中查看图片。

{AGENT_ROUTE_RULES}"""


class HeritageAgent:
    """非遗研学 Agent：多轮工具调用 + 最终流式回答。"""

    def __init__(self, graph_engine=None, image_b64: str = None, user_id: int = None):
        self.image_b64 = image_b64
        self.user_id = user_id
        self._scratchpad = []
        self._profile_block = format_user_profile_block(build_user_profile(user_id))
        self._spark_degraded = False

    def run(self, user_msg: str, history: list = None, stream: bool = True):
        """
        生成器：yield 事件 dict。
        type: thinking | tool_call | tool_result | text | done
        """
        history = history or []
        yield {'type': 'thinking', 'text': '正在分析您的问题…'}

        if self.image_b64 and not any(s.get('tool') == 'identify_image' for s in self._scratchpad):
            yield from self._run_tool('identify_image', {'image_b64': self.image_b64})

        if should_hint_location(user_msg) and not any(s.get('tool') == 'search_places' for s in self._scratchpad):
            place_args = extract_place_search_args(user_msg)
            yield from self._run_tool('search_places', place_args)

        if should_hint_heritage_kb(user_msg) and not any(s.get('tool') == 'search_heritage' for s in self._scratchpad):
            query = extract_heritage_search_query(user_msg)
            yield from self._run_tool('search_heritage', {'query': query})

        if should_hint_graph(user_msg) and not any(s.get('tool') == 'query_graph' for s in self._scratchpad):
            yield from self._run_tool('query_graph', {'question': user_msg})

        if should_hint_revive(user_msg):
            if not any(s.get('tool') == 'revive_heritage' for s in self._scratchpad):
                yield from self._run_tool('revive_heritage', {'prompt': user_msg or '非遗国潮焕新'})

        spark_fail_streak = 0
        for _ in range(MAX_ROUNDS):
            if Config.DEMO_MODE:
                yield from self._emit_demo_final(user_msg)
                return
            decision = self._decide(user_msg, history)
            parsed = parse_tool_call(decision, frozenset(TOOL_REGISTRY.keys()))
            if parsed:
                spark_fail_streak = 0
                tool, args = parsed
                yield from self._run_tool(tool, args)
                continue
            if decision and '<tool_call>' not in decision:
                yield from self._emit_text_chunks(decision.strip(), user_msg)
                return
            if not (decision or '').strip():
                spark_fail_streak += 1
                if spark_fail_streak >= 1 and should_hint_location(user_msg):
                    yield from self._ensure_place_search(user_msg)
                if self._scratchpad:
                    yield from self._emit_text_chunks(
                        self._fallback_reply_from_tools(user_msg), user_msg,
                    )
                    return
                if spark_fail_streak >= 2:
                    break

        if should_hint_location(user_msg):
            yield from self._ensure_place_search(user_msg)

        yield from self._stream_final(user_msg, history)

    def _ensure_place_search(self, user_msg: str):
        """地点类问题在星火不可用时仍尝试高德 POI（不依赖大模型）。"""
        if any(s.get('tool') == 'search_places' for s in self._scratchpad):
            return
        place_args = extract_place_search_args(user_msg)
        yield from self._run_tool('search_places', place_args)

    def _run_tool(self, tool: str, args: dict):
        if tool == 'revive_heritage' and not args.get('image_b64') and self.image_b64:
            args = {**args, 'image_b64': self.image_b64}

        yield {
            'type': 'tool_call',
            'tool': tool,
            'label': tool_label(tool),
            'args': {k: v for k, v in (args or {}).items() if k != 'image_b64'},
        }

        if tool == 'revive_heritage':
            result = None
            for evt in iter_revive_heritage(args.get('prompt', ''), args.get('image_b64')):
                if evt['type'] == 'progress':
                    yield {
                        'type': 'revive_progress',
                        'stage': evt.get('stage'),
                        'text': evt.get('text', ''),
                    }
                elif evt['type'] == 'result':
                    result = evt
            if result is None:
                result = {'ok': False, 'error': '焕新流程异常结束'}
        else:
            result = execute_tool(tool, args)

        summary = summarize_tool_result(result)
        self._scratchpad.append({'tool': tool, 'args': args, 'result': result, 'summary': summary})
        yield {'type': 'tool_result', 'tool': tool, 'summary': summary, 'data': result}
        if tool == 'revive_heritage' and isinstance(result, dict) and result.get('ok') and result.get('url'):
            if self.user_id:
                save_user_artwork(
                    self.user_id,
                    result.get('prompt', args.get('prompt', '')),
                    result['url'],
                    result.get('analysis', ''),
                    'agent',
                )
            yield {'type': 'art_image', 'url': result['url'], 'prompt': result.get('prompt', '')}

    def _finalize_response_text(self, text: str, user_msg: str) -> str:
        text = strip_legacy_spark_error_text(text or '')
        preferred = infer_suggest_path(user_msg, self._scratchpad)
        text = enforce_suggest_path(text, preferred)
        return normalize_agent_suggest_links(text, preferred_path=preferred)

    def _fallback_reply_from_tools(self, user_msg: str) -> str:
        """星火不可用时，根据已执行工具结果生成简短说明。"""
        from features.agent.parse import _revive_succeeded, should_hint_location

        revive_done = _revive_succeeded(self._scratchpad)
        parts = []
        for s in self._scratchpad:
            tool = s.get('tool')
            res = s.get('result') if isinstance(s.get('result'), dict) else {}
            if tool == 'revive_heritage' and res.get('ok'):
                parts.append('已按您的描述完成非遗数字焕新，请在对话中查看上方生成图片。')
                analysis = (res.get('analysis') or '').strip()
                if analysis:
                    parts.append(analysis[:280])
            elif tool == 'identify_image' and res.get('ok') and not revive_done:
                parts.append('已完成图片识图溯源，可在地图中查看标注的文化地标。')
            elif tool == 'identify_image' and res.get('ok') and revive_done and should_hint_location(user_msg):
                parts.append('识图结果已关联地图标点，可在非遗地图中查看位置。')
            elif tool == 'search_places' and res.get('ok'):
                cnt = res.get('count') or len(res.get('markers') or [])
                city = res.get('city') or ''
                markers = res.get('markers') or []
                names = [
                    m.get('base_name') for m in markers[:6]
                    if isinstance(m, dict) and m.get('base_name')
                ]
                line = f'已在【{city}】为您检索到 {cnt} 处与非遗相关的文化地标。'
                if names:
                    line += ' 包括：' + '、'.join(names) + '。'
                parts.append(line)
            elif tool == 'query_graph' and res.get('ok'):
                ans = (res.get('answer') or '').strip()
                if ans:
                    parts.append(ans[:400])
            elif tool == 'search_heritage' and res.get('context'):
                ctx = (res.get('context') or '').strip()
                if ctx:
                    parts.append(ctx[:400])

        if not parts:
            if should_hint_location(user_msg):
                parts.append(
                    '地图检索已完成，但星火文字总结暂不可用；请点击文末链接在非遗地图中查看标点详情。'
                )
            else:
                parts.append(
                    '相关功能已执行，但星火文字总结暂不可用，请稍后在侧边栏继续使用地图、图谱或焕新等功能。',
                )
        body = '\n\n'.join(parts)
        if self._spark_degraded and body:
            body += (
                '\n\n（说明：星火大模型鉴权未通过，以上为工具直接返回的结果；'
                '请在 .env 中核对 SPARK_APPID / SPARK_API_KEY / SPARK_API_SECRET。）'
            )
        return self._finalize_response_text(body, user_msg)

    def _decide(self, user_msg: str, history: list) -> str:
        history_text = '\n'.join(
            f"{h.get('role', 'user')}: {h.get('content', '')[:200]}"
            for h in (history or [])[-6:]
        )
        tool_notes = '\n'.join(
            f"- {s['tool']}: {s['summary']}" for s in self._scratchpad
        ) or '（尚无工具结果）'

        profile = f'\n\n{self._profile_block}' if self._profile_block else ''
        suggest_hint = format_suggest_path_hint(user_msg, self._scratchpad)
        prompt = f"""{AGENT_SYSTEM}{profile}{suggest_hint}

【对话摘要】
{history_text}

【已执行工具】
{tool_notes}

【用户问题】
{user_msg}

请决定：输出 <tool_call> 或给出可直接回复用户的完整答案（含与意图一致的单行主动推荐）。"""
        text, user_err = sync_spark_call_meta(prompt)
        if user_err:
            if not self._spark_degraded:
                logger.warning('星火不可用，将尽量仅用工具结果回答: %s', user_err[:100])
                self._spark_degraded = True
            return ''
        return text

    def _emit_demo_final(self, user_msg: str):
        tool_block = '\n'.join(s['summary'] for s in self._scratchpad) or ''
        text = get_demo_chat_reply(user_msg, tool_block)
        yield from self._emit_text_chunks(text, user_msg)

    def _emit_text_chunks(self, text: str, user_msg: str = ''):
        """将同步决策结果按字切片推送，保留打字机效果且避免二次调用 LLM。"""
        text = strip_legacy_spark_error_text(text or '')
        if not text.strip():
            yield {'type': 'done'}
            return
        text = self._finalize_response_text(text, user_msg)
        step = 8
        for i in range(0, len(text), step):
            yield {'type': 'text', 'text': text[i:i + step]}
        yield {'type': 'done'}

    def _stream_final(self, user_msg: str, history: list):
        """达到最大轮次后，基于全部工具结果流式生成最终回答。"""
        if Config.DEMO_MODE:
            yield from self._emit_demo_final(user_msg)
            return
        tool_block = '\n\n'.join(
            f"【{s['tool']}】\n{s['summary']}" for s in self._scratchpad
        ) or '无'
        history_text = '\n'.join(
            f"{h.get('role')}: {h.get('content', '')[:300]}"
            for h in (history or [])[-8:]
        )
        profile = f'\n\n{self._profile_block}' if self._profile_block else ''
        suggest_hint = format_suggest_path_hint(user_msg, self._scratchpad)
        prompt = f"""你是时空匠影非遗向导。请结合工具检索结果，专业、准确地回答用户。
若某工具失败，说明原因并建议用户换用其他功能，勿编造数据。
回答末尾用 1 行 👉 主动推荐，须与用户意图一致；链接格式 [链接文字](/路径)。

{AGENT_ROUTE_RULES}
{suggest_hint}{profile}

【工具检索结果】
{tool_block}

【近期对话】
{history_text}

【用户问题】
{user_msg}
"""
        text, user_err = sync_spark_call_meta(
            prompt, temperature=0.5, max_tokens=2048,
        )
        text = strip_legacy_spark_error_text(text)
        if user_err or not text.strip():
            if should_hint_location(user_msg):
                yield from self._ensure_place_search(user_msg)
            if self._scratchpad:
                yield from self._emit_text_chunks(
                    self._fallback_reply_from_tools(user_msg), user_msg,
                )
            else:
                yield from self._emit_text_chunks(
                    user_err or format_spark_user_error(), user_msg,
                )
            return
        yield from self._emit_text_chunks(text, user_msg)

