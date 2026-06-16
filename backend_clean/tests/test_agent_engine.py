"""Agent 引擎单元测试（不依赖讯飞 API）。"""

import unittest

from features.agent.parse import (
    AGENT_PATH_LABELS,
    enforce_suggest_path,
    extract_heritage_search_query,
    extract_place_search_args,
    infer_suggest_path,
    normalize_agent_suggest_links,
    parse_tool_call,
    should_hint_graph,
    should_hint_heritage_kb,
    should_hint_location,
    summarize_tool_result,
)


class TestParseToolCall(unittest.TestCase):
    def test_valid_tool_call(self):
        text = (
            '正在查询。\n<tool_call>\n'
            '{"tool": "query_graph", "args": {"question": "白蛇传说类别"}}\n'
            '</tool_call>'
        )
        parsed = parse_tool_call(text)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed[0], 'query_graph')
        self.assertEqual(parsed[1]['question'], '白蛇传说类别')

    def test_revive_heritage_tool_call(self):
        text = (
            '<tool_call>\n'
            '{"tool": "revive_heritage", "args": {"prompt": "赛博朋克风格剪纸"}}\n'
            '</tool_call>'
        )
        parsed = parse_tool_call(text)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed[0], 'revive_heritage')

    def test_no_tool_call_returns_none(self):
        self.assertIsNone(parse_tool_call('直接回答用户。'))

    def test_invalid_json_returns_none(self):
        text = '<tool_call>{not json}</tool_call>'
        self.assertIsNone(parse_tool_call(text))


class TestGraphHint(unittest.TestCase):
    def test_hint_keywords(self):
        self.assertTrue(should_hint_graph('白蛇传说属于什么类别？'))
        self.assertFalse(should_hint_graph('今天天气怎么样'))

    def test_location_question_not_graph(self):
        self.assertFalse(should_hint_graph('皮影戏在哪里？'))
        self.assertTrue(should_hint_location('皮影戏在哪里？'))


class TestPlaceSearchArgs(unittest.TestCase):
    def test_extract_shadow_puppet(self):
        args = extract_place_search_args('皮影戏在哪里？')
        self.assertEqual(args['keyword'], '皮影戏')
        self.assertEqual(args['city'], '广州市')

    def test_extract_with_city(self):
        args = extract_place_search_args('广州的英歌舞在哪里看')
        self.assertIn('广州', args['city'])


class TestHeritageKbHint(unittest.TestCase):
    def test_what_is_triggers_kb(self):
        self.assertTrue(should_hint_heritage_kb('粤剧是什么'))
        self.assertFalse(should_hint_heritage_kb('粤剧在哪里'))

    def test_extract_query(self):
        self.assertEqual(extract_heritage_search_query('粤剧是什么'), '粤剧')

    def test_graph_question_not_kb(self):
        self.assertFalse(should_hint_heritage_kb('皮影戏有哪些传承人？'))


class TestInferSuggestPath(unittest.TestCase):
    def test_location_question_maps_to_map(self):
        self.assertEqual(infer_suggest_path('皮影戏在哪里？'), '/map')

    def test_heritage_place_keyword(self):
        self.assertTrue(should_hint_location('我想了解皮影戏的非遗地点'))
        args = extract_place_search_args('我想了解皮影戏的非遗地点')
        self.assertEqual(args['keyword'], '皮影戏')

    def test_heritage_kb_maps_to_graph(self):
        self.assertEqual(infer_suggest_path('粤剧是什么'), '/graph')

    def test_search_heritage_scratchpad_maps_to_graph(self):
        pad = [{'tool': 'search_heritage', 'result': {'ok': True, 'context': '【非遗项目科普】粤剧'}}]
        self.assertEqual(infer_suggest_path('粤剧是什么', pad), '/graph')

    def test_revive_with_identify_maps_to_revive_not_map(self):
        pad = [
            {'tool': 'identify_image', 'result': {'ok': True, 'markers': [{'id': '1'}]}},
            {'tool': 'revive_heritage', 'result': {'ok': True, 'url': 'data:image/png;base64,x'}},
        ]
        msg = '请按国潮插画风格焕新我上传的图片'
        self.assertEqual(infer_suggest_path(msg, pad), '/revive')

    def test_search_places_scratchpad_maps_to_map(self):
        pad = [{'tool': 'search_places', 'result': {'ok': True, 'markers': []}}]
        self.assertEqual(infer_suggest_path('介绍一下', pad), '/map')

    def test_quiz_intent_not_recommended(self):
        self.assertNotEqual(infer_suggest_path('出几道题考考我'), '/quiz')
        self.assertNotIn('/quiz', AGENT_PATH_LABELS)

    def test_graph_intent(self):
        self.assertEqual(infer_suggest_path('皮影戏有哪些传承人？'), '/graph')


class TestEnforceSuggestPath(unittest.TestCase):
    def test_replace_wrong_quiz_with_map(self):
        raw = '广州有皮影剧场。\n\n👉 想挑战皮影戏知识吗？[开始闯关](/quiz)'
        fixed = enforce_suggest_path(raw, '/map')
        self.assertIn('(/map)', fixed)
        self.assertNotIn('(/quiz)', fixed)

    def test_append_map_when_missing(self):
        raw = '广州有皮影剧场。'
        fixed = enforce_suggest_path(raw, '/map')
        self.assertIn('[打开非遗地图](/map)', fixed)


class TestSummarize(unittest.TestCase):
    def test_long_string_truncated(self):
        s = summarize_tool_result('x' * 500)
        self.assertLessEqual(len(s), 403)

    def test_dict_summary(self):
        s = summarize_tool_result({'status': 'success', 'markers': [1, 2]})
        self.assertIn('success', s)

    def test_failed_tool_summary(self):
        s = summarize_tool_result({'ok': False, 'error': 'API 限流', 'suggestion': '稍后重试'})
        self.assertIn('失败', s)
        self.assertIn('稍后重试', s)

    def test_heritage_context_summary(self):
        s = summarize_tool_result({'ok': True, 'context': '【非遗项目科普】粤剧属于戏曲类别'})
        self.assertIn('粤剧', s)


class TestNormalizeSuggestLinks(unittest.TestCase):
    def test_fix_malformed_quiz_link_to_graph(self):
        raw = '👉 了解更多关于英歌舞的信息？[/quiz]'
        fixed = normalize_agent_suggest_links(raw)
        self.assertIn('[知识图谱](/graph)', fixed)
        self.assertNotIn('(/quiz)', fixed)
        self.assertNotIn('？[/quiz]', fixed)

    def test_fix_invalid_search_heritage_link(self):
        raw = '👉 想了解更多？[非遗百科](/search_heritage?query=粤剧)'
        fixed = normalize_agent_suggest_links(raw, preferred_path='/graph')
        self.assertIn('[知识图谱](/graph)', fixed)
        self.assertNotIn('search_heritage', fixed)

    def test_keep_valid_markdown_link(self):
        raw = '👉 想查看关系吗？[知识图谱](/graph)'
        self.assertEqual(normalize_agent_suggest_links(raw), raw)

    def test_path_labels_no_quiz(self):
        self.assertIn('/map', AGENT_PATH_LABELS)
        self.assertNotIn('/quiz', AGENT_PATH_LABELS)


if __name__ == '__main__':
    unittest.main()
