"""OCR plumbing: no model, one PowerShell helper, clear stop when the language pack is missing."""

import unittest
from unittest.mock import patch

from silverpalace import look


class Server:
    """Stands in for the PowerShell OCR process: answers each request line from a list."""

    def __init__(self, answers):
        self.answers, self.asked = list(answers), []
        self.stdin = self.stdout = self

    def poll(self):
        return None

    def kill(self):
        pass

    def flush(self):
        pass

    def write(self, data):
        self.asked.append(data.decode().strip().rsplit("|", 1)[1])

    def readline(self):
        return self.answers.pop(0).encode()


class OcrTests(unittest.TestCase):
    def ask(self, answers, lang=look.LANG):
        server = Server(answers)
        with (
            patch.object(look, "_srv", server),
            patch.object(look.subprocess, "Popen", return_value=server),
            patch.object(look.time, "sleep"),
        ):
            return look.ocr(str(look.RESOURCES / "icon_public.png"), lang), server.asked

    def test_lines(self):
        lines, _ = self.ask(['[{"t":"开始竞秘","w":[]}]\n'])
        self.assertEqual(lines[0]["t"], "开始竞秘")

    def test_missing_game_language_stops(self):
        with self.assertRaises(SystemExit) as e:
            self.ask(["NOLANG zh-Hans-CN\n"])
        self.assertTrue(str(e.exception).startswith(look.LANG_ERR))

    def test_digits_fall_back_to_the_game_language(self):
        lines, asked = self.ask(["NOLANG en-US\n", '[{"t":"12","w":[]}]\n'], "en-US")
        self.assertEqual((lines[0]["t"], asked), ("12", ["en-US", look.language()]))  # whatever this PC has chosen

    def test_one_restart_then_error(self):
        lines, _ = self.ask(["ERR busy\n", "[]\n"])
        self.assertEqual(lines, [])
        with self.assertRaises(RuntimeError):
            self.ask(["ERR busy\n", "ERR busy\n"])

    def test_server_script_ships(self):
        self.assertTrue(look.SERVER.is_file())


class LanguageTests(unittest.TestCase):
    def test_traditional_pages_become_the_simplified_text_the_bot_matches(self):
        for traditional, simplified in [
            ("點擊空白處繼續", "点击空白处继续"), ("開始競秘", "开始竞秘"), ("紅藤盡頭", "红藤尽头"),
            ("領取獎勵", "领取奖励"), ("重新挑戰", "重新挑战"), ("購買鐵幣", "购买铁币"), ("行程不足", "行程不足"),
            ("桌邊服務", "桌边服务"), ("下一回合", "下一回合"), ("剩餘出牌次數", "剩余出牌次数"), ("棄牌", "弃牌"),
            ("對手得分", "对手得分"), ("已通關 3/3", "已通关 3/3"), ("解鎖條件", "解锁条件"), ("知情者 2/5", "知情者 2/5"),
        ]:  # fmt: skip
            self.assertEqual(look.simplify(traditional), simplified)

    def test_characters_windows_does_not_map(self):
        self.assertEqual(look.simplify("最後一戰 煙燻拉格"), "最后一战 烟熏拉格")

    def test_every_card_name_survives_a_round_trip(self):
        """Names are matched in Simplified: converting must leave them alone."""
        from silverpalace import market

        for name in [*market.WEIGHTS, *market.LAGER]:
            self.assertEqual(look.simplify(name), name)

    def test_misread_start_button(self):
        self.assertEqual(look.simplify("開始兢秘"), "开始竞秘")

    def test_simplified_and_ascii_unchanged(self):
        for text in ("开始竞秘", "5|购买", "Alt", ""):
            self.assertEqual(look.simplify(text), text)

    def test_setting(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as d, patch.object(look, "SETTING", Path(d) / "language.txt"):
            self.assertEqual(look.language(), "zh-Hans-CN")
            look.set_language("zh-Hant-TW")
            self.assertEqual(look.language(), "zh-Hant-TW")
            look.SETTING.write_text("klingon")
            self.assertEqual(look.language(), "zh-Hans-CN")
            with self.assertRaises(ValueError):
                look.set_language("klingon")

    def test_look_returns_simplified_lines(self):
        word = {"t": "開始競秘", "x": 1600, "y": 970, "w": 130, "h": 30}
        with (
            patch.object(look.capture, "grab", return_value=("frame.png", {})),
            patch.object(look, "ocr", return_value=[{"t": "開 始 競 秘", "w": [word]}]),
        ):
            self.assertEqual(look.look()[0], [dict(t="开始竞秘", cx=1665, cy=985)])

    def test_zoom_reads_a_region_of_the_last_frame(self):
        import tempfile
        from pathlib import Path

        from PIL import Image

        word = {"t": "回合", "x": 40, "y": 30, "w": 200, "h": 50}  # in the doubled crop
        with tempfile.TemporaryDirectory() as d:
            shot = str(Path(d) / "shot.png")
            Image.new("RGB", (1920, 1080)).save(shot)
            with (
                patch.object(look, "SHOT", shot),
                patch.object(look, "ocr", return_value=[{"t": "回 合 2 / 10", "w": [word]}]) as ocr,
            ):
                self.assertEqual(look.zoom((1620, 60, 1760, 130)), [dict(t="回合 2 / 10", cx=1690, cy=87)])
            with Image.open(ocr.call_args[0][0]) as crop:
                self.assertEqual(crop.size, (280, 140))
