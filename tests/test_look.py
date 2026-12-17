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
        self.assertEqual((lines[0]["t"], asked), ("12", ["en-US", look.LANG]))

    def test_one_restart_then_error(self):
        lines, _ = self.ask(["ERR busy\n", "[]\n"])
        self.assertEqual(lines, [])
        with self.assertRaises(RuntimeError):
            self.ask(["ERR busy\n", "ERR busy\n"])

    def test_server_script_ships(self):
        self.assertTrue(look.SERVER.is_file())
