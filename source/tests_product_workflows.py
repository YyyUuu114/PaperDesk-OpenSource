"""Offline checks across canvas, OCR rendering, and AI transport boundaries."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import app
from ai_client import chat, respond
from ai_reading import (PAGE_EXPLANATION_MAX_OUTPUT_TOKENS, READING_SYSTEM,
                        TRANSLATION_MAX_OUTPUT_TOKENS, page_explanation_prompt,
                        prepare_translation_messages)
from ai_session import ReadingSession
from canvas import PageView
from engine import PDFEngine
from ocr_region import render_region_png
from tests_ai_services import CHAT_REPLY, endpoint


class RegionWorkflowTests(unittest.TestCase):
    def test_zoomed_mouse_region_renders_only_selected_rotated_crop(self):
        application = QApplication.instance() or QApplication([])
        with fitz.open() as document:
            page = document.new_page(width=600, height=500)
            page.set_cropbox(fitz.Rect(45, 30, 545, 430))
            region = fitz.Rect(180, 150, 320, 250)
            landmarks = ((fitz.Point(205, 173), (255, 0, 0)),
                         (fitz.Point(298, 227), (0, 0, 255)))
            for point, rgb in landmarks:
                box = fitz.Rect(point.x - 12, point.y - 12, point.x + 12, point.y + 12)
                page.draw_rect(box, color=None, fill=tuple(value / 255 for value in rgb))
            page.draw_rect(fitz.Rect(120, 120, 155, 240), color=None, fill=(0, 1, 0))
            view = PageView()
            try:
                view.resize(840, 660)
                view.show()
                application.processEvents()
                for rotation in (0, 90, 180, 270):
                    with self.subTest(rotation=rotation, dpr=view.devicePixelRatioF()):
                        page.set_rotation(rotation)
                        original = document.tobytes(no_new_id=True)
                        view.set_page_source(page.rect, lambda scale, clip: page.get_pixmap(
                            matrix=fitz.Matrix(scale, scale), clip=fitz.Rect(clip)))
                        view.fit_page()
                        view.zoom(1.3)
                        view.set_interaction_mode('region')
                        application.processEvents()
                        self.check_drag_crop(view, page, region, landmarks)
                        self.assertEqual(document.tobytes(no_new_id=True), original)
            finally:
                view.close()
                view.deleteLater()
                QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def check_drag_crop(self, view, page, region, landmarks):
        display = region * page.rotation_matrix
        start = view.mapFromScene(QPointF(display.x1, display.y1))
        end = view.mapFromScene(QPointF(display.x0, display.y0))
        viewport = view.viewport()
        self.assertTrue(viewport.rect().contains(start))
        self.assertTrue(viewport.rect().contains(end))
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(viewport, end, 10)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=end)
        selected = view.selected_region()
        self.assertIsNotNone(selected)
        tolerance = 1.1 / view.transform().m11()
        for actual, expected in zip(selected, display):
            self.assertAlmostEqual(actual, expected, delta=tolerance)

        pixmap = fitz.Pixmap(render_region_png(page, selected))
        # The small selection uses the renderer's full OCR scale. Allow for
        # viewport integer positions and outward rounding at the PNG edges.
        self.assertAlmostEqual(pixmap.width, display.width * 2.5, delta=5)
        self.assertAlmostEqual(pixmap.height, display.height * 2.5, delta=5)
        for point, rgb in landmarks:
            point = point * page.rotation_matrix
            x = int(pixmap.width * (point.x - display.x0) / display.width)
            y = int(pixmap.height * (point.y - display.y0) / display.height)
            self.assertEqual(pixmap.pixel(x, y), rgb)
        samples = pixmap.samples
        self.assertNotIn((0, 255, 0), zip(samples[::3], samples[1::3], samples[2::3]))


class WindowsOCRWorkflowTests(unittest.TestCase):
    def test_positioned_ocr_on_rotated_crop_keeps_search_hit_and_visible_pixels(self):
        application = QApplication.instance() or QApplication([])
        with TemporaryDirectory(prefix='paperdesk-cropped-ocr-') as temp:
            source = Path(temp) / 'scan.pdf'
            target = fitz.Rect(40, 50, 78, 225)
            with fitz.open() as document:
                page = document.new_page(width=420, height=320)
                page.set_cropbox(fitz.Rect(37.4, 31.25, 375.5, 270.75))
                page.draw_rect(target, color=None, fill=(1, 0, 0))
                page.set_rotation(270)
                matrix = fitz.Matrix(2.5, 2.5)
                pixel_box = target * page.rotation_matrix * matrix
                expected_image = page.get_pixmap(matrix=matrix, alpha=False)
                original_pixels = page.get_pixmap().samples
                document.save(source)

            def recognize(image, *, cancelled):
                self.assertFalse(cancelled())
                pixmap = fitz.Pixmap(image)
                self.assertEqual((pixmap.width, pixmap.height), (expected_image.width, expected_image.height))
                self.assertEqual(pixmap.samples, expected_image.samples)
                return {'lines': [{'text': 'OCRRANGE', 'rect': list(pixel_box)}]}

            window = app.MainWindow()
            errors = []
            window.error = errors.append
            try:
                window.show()
                frames = []
                window.view.renderFinished.connect(lambda: frames.append(True))
                window.open_file(str(source))
                # The mocked OCR can finish before the real raster worker's
                # first frame. Editing is intentionally gated until that frame.
                deadline = monotonic() + 10
                while (not frames or window.view.page_transition_pending or window.view.render_busy) and monotonic() < deadline:
                    QTest.qWait(10)
                self.assertTrue(frames, 'The initial PDF frame did not arrive')
                self.assertFalse(window.view.page_transition_pending)
                self.assertFalse(window.view.render_busy)
                self.assertGreater(window.view.render_scale, 0)
                with patch.object(app, 'choose_modal', return_value='page'), \
                        patch.object(app, 'recognize_png', side_effect=recognize) as mock:
                    window.start_ocr()
                    deadline = monotonic() + 5
                    while window.worker is not None and monotonic() < deadline:
                        QTest.qWait(10)
                    self.assertIsNone(window.worker)
                    mock.assert_called_once()
                self.assertFalse(errors)
                self.assertFalse(window.engine.dirty)
                line = window.ocr_lines[0][0]
                for actual, expected in zip(line['rect'], target):
                    self.assertAlmostEqual(actual, expected, delta=0.1)

                window.apply_ocr()
                self.assertFalse(errors)
                page = window.engine.doc[0]
                hits = page.search_for('OCRRANGE')
                self.assertEqual(len(hits), 1)
                displayed_target = target * page.rotation_matrix
                displayed_hit = hits[0] * page.rotation_matrix
                control_target = fitz.Rect(50, 50, 225, 88)
                # Search bounds reflect font metrics and can overhang the OCR
                # box. Compare all four offsets against an unrotated control.
                with fitz.open() as control:
                    control.new_page(width=420, height=320)
                    engine = PDFEngine()
                    engine.doc = control
                    engine.add_ocr_layer(0, [{'text': 'OCRRANGE', 'rect': control_target, 'rotate': 0}])
                    control_hit = control[0].search_for('OCRRANGE')[0]
                for hit, box, control_glyph, control_box in zip(
                        displayed_hit, displayed_target, control_hit, control_target):
                    self.assertAlmostEqual(hit - box, control_glyph - control_box, delta=0.1)
                self.assertEqual(page.get_pixmap().samples, original_pixels)
            finally:
                window._update_close_approved = True
                window.close()
                application.processEvents()


class ReadingWorkflowTests(unittest.TestCase):
    def test_interleaved_reading_requests_preserve_wire_prefix_and_history(self):
        for protocol in ('responses', 'chat'):
            with self.subTest(protocol=protocol):
                self.check_reading_requests(protocol)

    def check_reading_requests(self, protocol):
        session = ReadingSession()
        image = 'data:image/png;base64,iVBORw0KGgo='
        first, pending, _ = session.prepare(
            READING_SYSTEM, 'fixture-page-a', page_explanation_prompt('fixture-question-a'),
            page_key=0, image_supplier=lambda: image, scope='fixture-document-a')
        translation = prepare_translation_messages('fixture-word', 'fixture-paragraph')
        reply = {'output': [], 'usage': {}} if protocol == 'responses' else CHAT_REPLY
        with endpoint(reply) as (base, server):
            self.send(base, protocol, first, PAGE_EXPLANATION_MAX_OUTPUT_TOKENS)
            session.commit(pending, 'fixture-explanation-a')
            self.send(base, protocol, translation, TRANSLATION_MAX_OUTPUT_TOKENS)
            followup, _, _ = session.prepare(
                READING_SYSTEM, 'fixture-page-a', page_explanation_prompt('fixture-followup'),
                page_key=0, scope='fixture-document-a')
            self.send(base, protocol, followup, PAGE_EXPLANATION_MAX_OUTPUT_TOKENS)
            other_document, _, _ = session.prepare(
                READING_SYSTEM, 'fixture-page-b', page_explanation_prompt(),
                page_key=0, scope='fixture-document-b')
            self.send(base, protocol, other_document, PAGE_EXPLANATION_MAX_OUTPUT_TOKENS)

        bodies = [request['body'] for request in server.requests]
        input_key, limit_key = ('input', 'max_output_tokens') if protocol == 'responses' else ('messages', 'max_tokens')
        first, translation, followup, other_document = [body[input_key] for body in bodies]
        for messages in (translation, followup, other_document):
            self.assertEqual(json.dumps(messages[0]), json.dumps(first[0]))
        self.assertEqual(followup[:len(first)], first)
        translation_text = json.dumps(translation)
        followup_text = json.dumps(followup)
        other_document_text = json.dumps(other_document)
        self.assertEqual(followup_text.count(image), 1)
        self.assertIn('fixture-explanation-a', followup_text)
        self.assertIn('fixture-paragraph', translation_text)
        self.assertNotIn('fixture-page-a', translation_text)
        self.assertNotIn('fixture-explanation-a', translation_text)
        self.assertNotIn('fixture-word', followup_text)
        self.assertNotIn('fixture-page-a', other_document_text)
        self.assertNotIn('fixture-explanation-a', other_document_text)
        self.assertNotIn(image, other_document_text)
        self.assertTrue(all('tools' not in body for body in bodies))
        self.assertEqual([body[limit_key] for body in bodies], [
            PAGE_EXPLANATION_MAX_OUTPUT_TOKENS, TRANSLATION_MAX_OUTPUT_TOKENS,
            PAGE_EXPLANATION_MAX_OUTPUT_TOKENS, PAGE_EXPLANATION_MAX_OUTPUT_TOKENS])

    @staticmethod
    def send(base, protocol, messages, limit):
        if protocol == 'responses':
            return respond(base, 'fixture-key', 'gpt-6.1-terra', messages, max_output_tokens=limit)
        return chat(base, 'fixture-key', 'deepseek-flash', messages, extra_payload={'max_tokens': limit})
