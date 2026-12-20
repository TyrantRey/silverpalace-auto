"""The window is Traditional Chinese. Its own text is written that way; game text and old log lines are converted."""

import unittest

from silverpalace import app


class UiLanguageTests(unittest.TestCase):
    def test_simplified_text_reads_as_traditional(self):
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

    def test_traditional_text_is_left_alone(self):
        for text in [
            "開始競秘",
            "請開啟中文版遊戲，客戶區設為 1920 × 1080",
            "執行時請勿移動滑鼠或最小化遊戲",
            "已複製最近的記錄",
            "遊戲不在前台，切換失敗，未操作",
            "循環領獎，行程不足時停止，不自動補充",
            "製作",
        ]:
            self.assertEqual(app.traditional(text), text)

    def test_log_lines_show_game_text_in_traditional(self):
        # the bot writes its own words in Traditional and game names in the Simplified form it matches
        new = "12:00:01 3/10 120 / 600 出棄 3 2 AM AR 双发 884 play [1, 2]"
        old = "12:00:01 3/10 120 / 600 出弃 3 2 AM AR 双发 884 play [1, 2]"  # written by an older version
        for line in (new, old):
            stamp, tag, body, _ = app.pretty(line)
            self.assertEqual((stamp, tag), ("12:00:01", "出牌"))
            self.assertIn("雙發", body)
        self.assertEqual(app.pretty("12:00:02 買入 双射之冠 5 7 knower")[2], "雙射之冠  ·  花費 5   剩餘 7")
        self.assertEqual(app.pretty("12:00:03 失败，重新挑战")[1:3], ("提示", "失敗，重新挑戰"))
        self.assertEqual(app.pretty("12:00:04 通關，點結算")[1], "完成")


if __name__ == "__main__":
    unittest.main()
