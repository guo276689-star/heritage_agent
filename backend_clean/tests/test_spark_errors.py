"""星火错误文案与清洗（不调用真实 API）。"""

import unittest

from shared.utils import format_spark_user_error, strip_legacy_spark_error_text


class TestSparkUserErrors(unittest.TestCase):
    def test_app_id_no_auth(self):
        msg = format_spark_user_error(11200, 'AppIdNoAuthError')
        self.assertIn('SPARK_APPID', msg)
        self.assertNotIn('11200', msg)
        self.assertNotIn('AppIdNoAuthError', msg)

    def test_strip_legacy_error_line(self):
        raw = '你好\n\n[接口错误 11200]: AppIdNoAuthError\n\n👉 [打开非遗地图](/map)'
        cleaned = strip_legacy_spark_error_text(raw)
        self.assertNotIn('接口错误', cleaned)
        self.assertIn('你好', cleaned)


if __name__ == '__main__':
    unittest.main()
