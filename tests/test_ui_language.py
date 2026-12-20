"""The window can show Traditional Chinese: display only, converted from the Simplified text the program uses."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from silverpalace import app


class UiLanguageTests(unittest.TestCase):
    def test_window_text_reads_as_traditional(self):
        for simplified, shown in [
            ("开始竞秘", "開始競秘"),
            ("请打开中文版游戏，客户区设为 1920 × 1080", "請打開中文版遊戲，客戶區設為 1920 × 1080"),
            ("逐关挑战，通关后切换角色", "逐關挑戰，通關後切換角色"),
            ("出牌、商店和回合结果会显示在这里。", "出牌、商店和回合結果會顯示在這裡。"),
            ("已复制最近的记录", "已複製最近的記錄"),
            ("咖啡需要保持前台", "咖啡需要保持前台"),
            ("领奖消耗空闲行程", "領獎消耗空閒行程"),
            ("剩余线索  12", "剩餘線索  12"),
            ("制作", "製作"),
            ("F8", "F8"),
        ]:
            self.assertEqual(app.traditional(simplified), shown)

    def test_only_converts_when_the_setting_is_on(self):
        with patch.object(app, "TC", False):
            self.assertEqual(app.T("游戏"), "游戏")
        with patch.object(app, "TC", True):
            self.assertEqual(app.T("游戏"), "遊戲")

    def test_setting_defaults_to_simplified(self):
        with tempfile.TemporaryDirectory() as d, patch.object(app, "UI_SETTING", Path(d) / "ui_language.txt"):
            self.assertFalse(app.ui_traditional())
            app.UI_SETTING.write_text("zh-Hant", encoding="utf-8")
            self.assertTrue(app.ui_traditional())
            app.UI_SETTING.write_text("zh-Hans", encoding="utf-8")
            self.assertFalse(app.ui_traditional())


if __name__ == "__main__":
    unittest.main()
