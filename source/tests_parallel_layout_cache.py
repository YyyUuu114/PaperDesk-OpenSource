"""Real Qt image and filesystem regressions for the bilingual page cache."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import parallel_layout_cache as layouts


QA = Path(__file__).resolve().parents[1] / '.build/qa/parallel_layout_cache/cache'
APP = QApplication.instance() or QApplication([])
PAGE_SIZE = (600, 400)
BOXES = {'s1': [12, 22, 72, 42]}
IDS = ['s1']


class LayoutCacheTests(unittest.TestCase):
    def setUp(self):
        QA.mkdir(parents=True, exist_ok=True)
        self.temp = TemporaryDirectory(dir=QA)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'document'
        self.root.mkdir()
        self.worker = self.root / 'worker'
        self.worker.mkdir()
        self.cache = layouts.LayoutCache(self.root)
        self.addCleanup(self.cache.clear)

    def image(self, index=0, dimensions=(36, 24)):
        image = QImage(*dimensions, QImage.Format.Format_RGB32)
        image.fill(QColor(index % 256, 45, 181))
        return image

    def png(self, index, image):
        path = self.worker / f'from-worker-{index}.png'
        self.assertTrue(image.save(str(path), 'PNG'))
        return path

    def add(self, index, *, image=None, disk=True, key=None):
        if image is None:
            image = self.image(index)
        path = self.png(index, image) if disk else None
        self.cache.put(index, key if key is not None else ('doc', index), image, PAGE_SIZE, BOXES, IDS, path)
        return path

    def cached_files(self):
        return list(self.root.glob('parallel-cache-*/*.png'))

    def wait(self, condition):
        until = monotonic() + 5
        while not condition() and monotonic() < until:
            QTest.qWait(5)
        self.assertTrue(condition(), 'No layout cache completion')

    def cold_pages(self, count):
        for index in range(count):
            self.add(index)
        for index in range(count, count + layouts.MAX_HOT_PAGES):
            self.add(index, disk=False)

    def gate_first_read(self):
        started, release = Event(), Event()
        read = layouts._read_png
        calls = []

        def decode(entry):
            calls.append(entry[0].key)
            if len(calls) == 1:
                started.set()
                if not release.wait(5):
                    raise RuntimeError('Test did not release decoder')
            return read(entry)

        self.addCleanup(lambda: self.wait(lambda: self.cache._active is None))
        self.addCleanup(release.set)
        self.enterContext(patch.object(layouts, '_read_png', side_effect=decode))
        return started, release, calls

    def test_hot_hit_has_no_file_io_and_payload_is_isolated(self):
        img = self.image(7)
        boxes, ids = {'written': [10, 20, 30, 40]}, ['written']
        self.assertFalse(self.cached_files())
        self.cache.put(7, ('rev', 'text'), img, PAGE_SIZE, boxes, ids, None)
        img.fill(QColor('white'))
        boxes['written'][0] = 999
        ids[0] = 'changed'
        with patch.object(layouts, 'QImageReader', side_effect=AssertionError('unexpected disk read')):
            image, size, rects, result_ids = self.cache.get(7, ('rev', 'text'))
            self.assertEqual(size, PAGE_SIZE)
            self.assertEqual(rects, {'written': (10, 20, 30, 40)})
            self.assertEqual(result_ids, ('written',))
            self.assertEqual(image.pixelColor(0, 0), QColor(7, 45, 181))
            image.fill(QColor('black'))
            rects.clear()
            again = self.cache.get(7, ('rev', 'text'))
        self.assertEqual(again[0].pixelColor(0, 0), QColor(7, 45, 181))
        self.assertEqual(again[2], {'written': (10, 20, 30, 40)})
        self.assertIsNone(self.cache.get(7, ('rev', 'new text')))
        self.assertFalse(list(self.root.glob('parallel-cache-*')))

    def test_genuine_page_count_limits_and_disk_lru_promotion(self):
        limit = layouts.MAX_DISK_PAGES
        for index in range(limit):
            source = self.add(index)
            self.assertFalse(source.exists())
        self.assertEqual(len(self.cached_files()), limit)
        self.assertEqual(len(self.cache._hot), layouts.MAX_HOT_PAGES)
        self.assertNotIn(0, self.cache._hot)
        self.assertEqual(self.cache.get(0, ('doc', 0))[0].pixelColor(0, 0), QColor(0, 45, 181))
        self.assertIn(0, self.cache._hot)
        self.add(limit)
        self.assertEqual(len(self.cached_files()), limit)
        self.assertIsNone(self.cache.get(1, ('doc', 1)))
        self.assertIsNotNone(self.cache.get(0, ('doc', 0)))

    def test_hot_byte_budget_on_realistic_large_pages(self):
        image_bytes = self.image(dimensions=(2300, 1250)).sizeInBytes()
        count = layouts.MAX_HOT_BYTES // image_bytes
        self.assertLess(count, layouts.MAX_HOT_PAGES)
        for index in range(layouts.MAX_HOT_PAGES + 1):
            self.add(index, image=self.image(index, (2300, 1250)), disk=False)
            self.assertLessEqual(self.cache._hot_bytes, layouts.MAX_HOT_BYTES)
        oldest_hot = layouts.MAX_HOT_PAGES + 1 - count
        self.assertEqual(list(self.cache._hot), list(range(oldest_hot, layouts.MAX_HOT_PAGES + 1)))
        self.assertEqual(self.cache._hot_bytes, count * image_bytes)
        self.assertIsNone(self.cache.get(oldest_hot - 1, ('doc', oldest_hot - 1)))

    def test_disk_byte_limit_evicts_before_admission(self):
        image = self.image()
        size = self.png('measure', image).stat().st_size
        with patch.object(layouts, 'MAX_DISK_BYTES', size * 2), patch.object(layouts, 'MAX_HOT_PAGES', 1):
            for index in range(3):
                self.add(index, image=image)
            self.assertEqual(sum(path.stat().st_size for path in self.cached_files()), size * 2)
            self.assertIsNone(self.cache.get(0, ('doc', 0)))
            self.assertIsNotNone(self.cache.get(1, ('doc', 1)))

    def test_png_moved_as_is_and_cold_read_keeps_coordinates_and_dpr(self):
        image = self.image(0)
        image.setDevicePixelRatio(1.5)
        source = self.png(0, image)
        png = source.read_bytes()
        self.cache.put(0, 'key', image, PAGE_SIZE, BOXES, IDS, source)
        self.assertFalse(source.exists())
        [stored] = self.cached_files()
        self.assertEqual(stored.read_bytes(), png)
        for index in range(1, layouts.MAX_HOT_PAGES + 1):
            self.add(index, disk=False)
        decoded, size, boxes, ids = self.cache.get(0, 'key')
        self.assertEqual(decoded.pixelColor(0, 0), image.pixelColor(0, 0))
        self.assertEqual(decoded.devicePixelRatio(), 1.5)
        self.assertEqual((size, boxes, ids), (PAGE_SIZE, {'s1': (12, 22, 72, 42)}, ('s1',)))

    def test_failed_move_and_outside_source_retain_hot_only(self):
        with patch.object(layouts.os, 'replace', side_effect=PermissionError('locked file')):
            source = self.add(0)
        outside = Path(self.temp.name) / 'outside.png'
        self.assertTrue(self.image(1).save(str(outside), 'PNG'))
        self.cache.put(1, 'outside', self.image(1), PAGE_SIZE, BOXES, IDS, outside)
        self.assertTrue(source.exists() and outside.exists())
        self.assertFalse(self.cached_files())
        self.assertIsNotNone(self.cache.get(0, ('doc', 0)))
        self.assertIsNotNone(self.cache.get(1, 'outside'))

    def test_missing_or_corrupt_cold_file_becomes_a_miss(self):
        self.add(0)
        self.add(1)
        for index in range(2, layouts.MAX_HOT_PAGES + 2):
            self.add(index, disk=False)
        missing, corrupt = sorted(self.cached_files())
        missing.unlink()
        corrupt.write_bytes(bytes(corrupt.stat().st_size))
        self.assertIsNone(self.cache.get(0, ('doc', 0)))
        self.assertIsNone(self.cache.get(1, ('doc', 1)))
        self.assertFalse(self.cached_files())

    def test_delete_failure_bounds_physical_files_until_cleanup(self):
        self.add(0)
        with patch.object(layouts, 'MAX_DISK_PAGES', 1), patch.object(Path, 'unlink', side_effect=PermissionError):
            source = self.add(1)
        self.assertEqual(len(self.cached_files()), 1)
        self.assertTrue(source.exists())
        self.assertIsNotNone(self.cache.get(1, ('doc', 1)))
        self.cache.clear()
        self.assertFalse(list(self.root.glob('parallel-cache-*')))
        self.assertFalse(self.add(2).exists())

    def test_replacement_discard_and_clear_leave_other_workspace_files(self):
        note = self.root / 'other-render-data'
        note.write_bytes(b'keep')
        self.add(0, key='old')
        img = self.image(99)
        self.add(0, image=img, key='new')
        self.assertIsNone(self.cache.get(0, 'old'))
        self.assertEqual(self.cache.get(0, 'new')[0].pixelColor(0, 0), img.pixelColor(0, 0))
        self.cache.discard(0)
        self.assertFalse(self.cached_files())
        self.assertIsNone(self.cache.get(0, 'new'))
        self.add(1)
        self.cache.clear()
        self.assertIsNone(self.cache.get(1, ('doc', 1)))
        self.assertFalse(list(self.root.glob('parallel-cache-*')))
        self.assertEqual(note.read_bytes(), b'keep')

    def test_invalid_and_oversized_metadata_are_not_admitted(self):
        img = self.image(0)
        source = self.png(0, img)
        for key, boxes in (('x' * layouts.MAX_METADATA_BYTES, BOXES),
                           ('invalid', {'s1': [0, float('nan'), 3, 4]}),
                           ('many', {str(i): (0, 0, 10, 10) for i in range(4000)})):
            with self.subTest(key=key[:12]):
                self.cache.put(0, key, img, PAGE_SIZE, boxes, IDS, source)
                self.assertTrue(source.exists())
                self.assertIsNone(self.cache.get(0, key))
        self.assertFalse(list(self.root.glob('parallel-cache-*')))

    def test_async_hot_and_miss_do_not_enqueue_reads(self):
        self.add(0, disk=False)
        hits = []
        with patch.object(layouts, '_read_png', side_effect=AssertionError('unexpected decode')):
            self.assertTrue(self.cache.get_async(0, ('doc', 0), hits.append))
            self.assertFalse(self.cache.get_async(0, 'different key', hits.append))
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0][0].pixelColor(0, 0), self.image().pixelColor(0, 0))
        self.assertIsNone(self.cache._active)
        self.assertIsNone(self.cache._pending)

    def test_rapid_scroll_replaces_waiting_job_and_coalesces_latest(self):
        self.cold_pages(21)
        started, release, calls = self.gate_first_read()
        results = []
        deliver = lambda index: lambda value: results.append((index, value))
        self.assertTrue(self.cache.get_async(0, ('doc', 0), deliver(0)))
        self.wait(started.is_set)
        for index in range(1, 21):
            self.assertTrue(self.cache.get_async(index, ('doc', index), deliver(index)))
        self.assertTrue(self.cache.get_async(20, ('doc', 20), deliver(20)))
        self.assertEqual(results, [(index, None) for index in range(1, 20)])
        self.assertEqual(calls, [('doc', 0)])
        release.set()
        self.wait(lambda: len(results) == 22)
        self.assertEqual(calls, [('doc', 0), ('doc', 20)])
        self.assertEqual([index for index, payload in results if payload is not None], [0, 20, 20])
        self.assertIsNotNone(self.cache.get_hot(20, ('doc', 20)))

    def test_callback_limit_settles_overflow_without_extra_decodes(self):
        self.cold_pages(1)
        started, release, calls = self.gate_first_read()
        results = {}
        accepted = layouts.MAX_READ_CALLBACKS
        for number in range(accepted + 5):
            self.assertTrue(self.cache.get_async(0, ('doc', 0),
                lambda value, number=number: results.setdefault(number, []).append(value)))
        self.wait(started.is_set)
        self.assertEqual(results, {number: [None] for number in range(accepted, accepted + 5)})
        release.set()
        self.wait(lambda: len(results) == accepted + 5)
        self.assertEqual(calls, [('doc', 0)])
        self.assertTrue(all(len(values) == 1 for values in results.values()))
        self.assertTrue(all(results[number][0] is not None for number in range(accepted)))

    def test_new_key_retires_inflight_file_before_decoding_same_page_again(self):
        self.cold_pages(1)
        started, release, calls = self.gate_first_read()
        retired = []
        self.assertTrue(self.cache.get_async(0, ('doc', 0), retired.append))
        self.wait(started.is_set)
        [old_file] = self.cached_files()
        self.cache.discard(0)
        self.assertTrue(old_file.exists())
        self.add(0, image=self.image(22), key='new render')
        self.assertEqual(len(self.cached_files()), 2)
        release.set()
        self.wait(lambda: retired == [None])
        self.assertEqual(calls, [('doc', 0)])
        self.assertFalse(old_file.exists())
        [new_file] = self.cached_files()
        self.assertNotEqual(new_file, old_file)
        self.assertIsNone(self.cache.get_hot(0, ('doc', 0)))
        self.assertEqual(self.cache.get_hot(0, 'new render')[0].pixelColor(0, 0), self.image(22).pixelColor(0, 0))

    def test_clear_settles_both_reads_and_releases_directory_after_active_io(self):
        self.cold_pages(2)
        started, release, calls = self.gate_first_read()
        results = []
        self.assertTrue(self.cache.get_async(0, ('doc', 0), results.append))
        self.wait(started.is_set)
        self.assertTrue(self.cache.get_async(1, ('doc', 1), results.append))
        [old_directory] = list(self.root.glob('parallel-cache-*'))
        self.cache.clear()
        self.assertEqual(results, [None, None])
        self.assertTrue(old_directory.exists())
        source = self.add(0, key='next document')
        self.assertTrue(source.exists())
        release.set()
        self.wait(lambda: self.cache._active is None)
        self.assertEqual(results, [None, None])
        self.assertEqual(calls, [('doc', 0)])
        self.assertFalse(old_directory.exists())
        self.assertIsNotNone(self.cache.get_hot(0, 'next document'))
        self.assertFalse(self.add(1).exists())

    def test_missing_cold_file_settles_then_becomes_an_async_miss(self):
        self.cold_pages(1)
        [path] = self.cached_files()
        path.unlink()
        results = []
        self.assertTrue(self.cache.get_async(0, ('doc', 0), results.append))
        self.wait(lambda: results == [None])
        self.assertFalse(self.cache.get_async(0, ('doc', 0), results.append))
        self.assertEqual(results, [None])

    def test_cold_decoder_runs_off_gui_and_reports_on_gui_while_ticks_continue(self):
        self.add(0, image=self.image(0, (2300, 1250)))
        for index in range(1, layouts.MAX_HOT_PAGES + 1):
            self.add(index, disk=False)
        started, release, _ = self.gate_first_read()
        gui = get_ident()
        observed = []
        heartbeat = []
        timer = QTimer(interval=4)
        timer.timeout.connect(lambda: heartbeat.append(get_ident()))
        timer.start()
        self.addCleanup(timer.stop)
        self.assertTrue(self.cache.get_async(0, ('doc', 0), lambda payload: observed.append((get_ident(), payload))))
        self.wait(lambda: started.is_set() and len(heartbeat) >= 3)
        self.assertFalse(observed)
        release.set()
        self.wait(lambda: bool(observed))
        (delivered_thread, payload), = observed
        self.assertEqual(delivered_thread, gui)
        self.assertEqual(payload[0].size().toTuple(), (2300, 1250))
        self.assertTrue(all(thread == gui for thread in heartbeat))


if __name__ == '__main__':
    unittest.main()
