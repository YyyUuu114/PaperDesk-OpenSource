"""Exercise the Windows OCR adapter with short local substitute processes."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from ocr import OCRError, recognize_png


REAL_POPEN = subprocess.Popen


@unittest.skipUnless(os.name == 'nt', 'Windows OCR adapter requires Windows')
class WindowsOCRAdapterTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.png = Path(folder.name) / 'fixture.png'
        self.png.touch()
        self.marker = Path(folder.name) / 'started'
        self.children = []
        self.outputs = []

    def spawn_fixture(self, code):
        def spawn(command, **kwargs):
            self.assertEqual(Path(command[0]).name, 'powershell.exe')
            self.assertIn('WindowsPowerShell', Path(command[0]).parts)
            self.assertIn('-NonInteractive', command)
            self.assertEqual(Path(command[command.index('-ImagePath') + 1]), self.png)
            self.assertEqual(kwargs['creationflags'], subprocess.CREATE_NO_WINDOW)
            output = Path(command[command.index('-OutputPath') + 1])
            self.outputs.append(output)
            process = REAL_POPEN([sys.executable, '-c', code, str(output), str(self.marker)], **kwargs)
            self.children.append(process)
            self.addCleanup(self.stop_fixture, process)
            return process

        return patch('ocr.subprocess.Popen', side_effect=spawn)

    def stop_fixture(self, process):
        if process.poll() is None:
            process.kill()
            process.communicate()

    def assert_fixture_stopped(self):
        self.assertEqual(len(self.children), 1)
        self.assertIsNotNone(self.children[0].poll())
        self.assertNotEqual(self.children[0].returncode, 0)
        self.assertFalse(self.outputs[0].parent.exists())

    def test_pre_cancel_does_not_spawn_powershell(self):
        cancelled = Mock(return_value=True)
        with patch('ocr.subprocess.Popen') as spawn, self.assertRaisesRegex(OCRError, '已取消'):
            recognize_png(self.png, cancelled=cancelled)
        spawn.assert_not_called()

    def test_in_flight_cancel_kills_reaps_and_removes_scratch(self):
        code = 'import pathlib, sys, time; pathlib.Path(sys.argv[2]).touch(); time.sleep(30)'
        start = time.monotonic()
        with self.spawn_fixture(code), self.assertRaisesRegex(OCRError, '已取消'):
            recognize_png(self.png, timeout=5, cancelled=self.marker.exists)
        self.assertTrue(self.marker.exists())
        self.assertLess(time.monotonic() - start, 5)
        self.assert_fixture_stopped()

    def test_timeout_kills_reaps_and_removes_scratch(self):
        with self.spawn_fixture('import time; time.sleep(30)'), self.assertRaisesRegex(OCRError, '识别超时'):
            recognize_png(self.png, timeout=.3, cancelled=lambda: False)
        self.assert_fixture_stopped()

    def test_missing_script_fails_without_spawning_powershell(self):
        missing = self.png.with_suffix('.ps1')
        with patch('ocr._script_path', return_value=missing), patch('ocr.subprocess.Popen') as spawn:
            with self.assertRaisesRegex(OCRError, '缺少 OCR 脚本'):
                recognize_png(self.png)
        spawn.assert_not_called()

    def test_external_kill_reports_process_exit_and_removes_scratch(self):
        code = 'import pathlib,sys,time; pathlib.Path(sys.argv[2]).touch(); time.sleep(30)'
        with self.spawn_fixture(code), ThreadPoolExecutor(1) as pool:
            future = pool.submit(recognize_png, self.png, timeout=5)
            deadline = time.monotonic() + 2
            while not self.marker.exists() and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertTrue(self.marker.exists())
            self.children[0].kill()
            with self.assertRaisesRegex(OCRError, '异常退出') as raised:
                future.result(timeout=2)
        self.assertNotIn('语言', str(raised.exception))
        self.assert_fixture_stopped()

    def test_exit_causes_are_distinct(self):
        cases = (
            ('raise MemoryError()', '内存或系统资源不足'),
            ('import os; os._exit(-1073741801)', '内存或系统资源不足'),  # STATUS_NO_MEMORY
            ('raise SystemExit("No suitable Windows OCR language is installed.")', '未找到可用的 Windows OCR 语言'),
            ('pass', '未返回结果文件'),
        )
        for code, message in cases:
            with self.subTest(message=message), self.spawn_fixture(code), self.assertRaisesRegex(OCRError, message):
                recognize_png(self.png)

    def test_malformed_result_or_box_is_rejected_before_ui_receives_it(self):
        for raw in ('{', '{"lines":[{"text":"broken"}]}', '{"lines":[{"text":"broken","rect":[1,2,0,3]}]}'):
            code = f'import pathlib,sys; pathlib.Path(sys.argv[1]).write_text({raw!r})'
            with self.subTest(raw=raw), self.spawn_fixture(code), self.assertRaisesRegex(OCRError, '无效结果'):
                recognize_png(self.png)

    def test_success_keeps_pixel_rect_and_normalizes_chinese_spaces(self):
        code = (
            'import json, pathlib, sys; '
            'result = {"lines": [{"text": "\\u4e2d \\u6587 test word", "rect": [10, 20, 30, 40]}]}; '
            'pathlib.Path(sys.argv[1]).write_text(json.dumps(result), encoding="utf-8-sig")'
        )
        with self.spawn_fixture(code) as spawn:
            result = recognize_png(self.png, language='zh-CN', cancelled=lambda: False)
        self.assertEqual(spawn.call_args.args[0][-2:], ['-Language', 'zh-CN'])
        self.assertEqual(result['lines'], [{'text': '中文 test word', 'raw_text': '中 文 test word',
                                           'rect': [10, 20, 30, 40]}])
        self.assertEqual(self.children[0].returncode, 0)
        self.assertFalse(self.outputs[0].parent.exists())


if __name__ == '__main__':
    unittest.main()
