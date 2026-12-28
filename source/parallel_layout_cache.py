"""Bounded, session-local cache for already composed bilingual pages."""
from collections import OrderedDict
from dataclasses import dataclass
import logging
from math import isfinite
import os
from pathlib import Path
from stat import S_ISREG
from sys import getsizeof
from tempfile import TemporaryDirectory
from threading import Thread
from uuid import uuid4

from PySide6.QtCore import QObject, Signal, Qt
from PySide6.QtGui import QImage, QImageReader


MAX_HOT_PAGES = 8
MAX_HOT_BYTES = 64 * 1024**2
MAX_DISK_PAGES = 128
MAX_DISK_BYTES = 256 * 1024**2
# The two page limits also bound the total size of retained metadata.
MAX_METADATA_BYTES = 64 * 1024
MAX_READ_CALLBACKS = 8

_LOG = logging.getLogger(__name__)


def _metadata_fits(*values):
    remaining = MAX_METADATA_BYTES
    pending = list(values)
    while pending:
        value = pending.pop()
        kind = type(value)
        if kind not in (str, bytes, int, float, bool, type(None), list, tuple, dict):
            return False
        remaining -= getsizeof(value)
        if remaining < 0:
            return False
        if kind in (list, tuple):
            pending.extend(value)
        elif kind is dict:
            pending.extend(value)
            pending.extend(value.values())
    return True


def _coordinates(values, length):
    if type(values) not in (list, tuple) or len(values) != length:
        raise ValueError('Unexpected layout coordinates')
    if any(type(value) not in (int, float) or not isfinite(value) for value in values):
        raise ValueError('Invalid layout coordinates')
    return tuple(values)


@dataclass(frozen=True)
class _Page:
    key: object
    size: tuple
    boxes: dict
    ids: tuple
    pixels: tuple
    dpr: float

    def result(self, image):
        return QImage(image), self.size, self.boxes.copy(), self.ids


@dataclass
class _Read:
    index: int
    entry: tuple
    callbacks: list
    remove_file: bool = False


def _read_png(entry):
    page, path, size = entry
    try:
        info = path.lstat()
        if not S_ISREG(info.st_mode) or info.st_size != size:
            return None
        reader = QImageReader(str(path), b'png')
        if reader.size().toTuple() != page.pixels:
            return None
        image = reader.read()
    except (OSError, ValueError):
        return None
    if image.isNull() or image.sizeInBytes() > MAX_HOT_BYTES:
        return None
    image.setDevicePixelRatio(page.dpr)
    return image


def _call(callback, payload):
    try:
        callback(payload)
    except Exception:
        _LOG.exception('Layout cache callback failed')


class LayoutCache(QObject):
    """Keep one layout key per page, with decoded images and optional PNGs.

    ``png_path`` transfers a rendered file from inside the document's
    temporary directory. Missing files and failed moves only affect the cold
    tier. Use ``clear`` when the document or bilingual workspace closes.
    Call cache methods from the owning GUI thread. A worker only decodes PNGs.
    """

    _decoded = Signal(object, object)

    def __init__(self, parent_dir):
        super().__init__()
        self._parent = Path(parent_dir).resolve()
        self._directory = None
        self._disk_blocked = False
        self._hot = OrderedDict()
        self._disk = OrderedDict()
        self._hot_bytes = self._disk_bytes = 0
        self._active = self._pending = None
        self._cleanup_pending = False
        self._decoded.connect(self._finish_read, Qt.ConnectionType.QueuedConnection)

    def put(self, index, key, image, page_size, boxes, ids, png_path):
        if type(index) is not int or index < 0:
            return
        self.discard(index)
        if (image.isNull() or image.sizeInBytes() > MAX_HOT_BYTES
                or not _metadata_fits(key, page_size, boxes, ids)):
            return
        try:
            hash(key)  # Keep only immutable keys.
            size = _coordinates(page_size, 2)
            if (min(size) <= 0 or type(boxes) is not dict or any(type(key) is not str for key in boxes)
                    or type(ids) not in (list, tuple) or any(type(value) is not str for value in ids)):
                return
            page = _Page(key, size, {name: _coordinates(rect, 4) for name, rect in boxes.items()},
                         tuple(ids), image.size().toTuple(), image.devicePixelRatio())
        except (TypeError, ValueError, OverflowError, RecursionError):
            return
        self._warm(index, page, image)
        if png_path is not None and not (self._disk_blocked or self._cleanup_pending):
            self._store_png(index, page, Path(png_path))

    def get_hot(self, index, key):
        """Return a decoded entry without filesystem activity."""
        hot = self._hot.get(index)
        if hot is not None and hot[0].key == key:
            self._hot.move_to_end(index)
            if index in self._disk:
                self._disk.move_to_end(index)
            return hot[0].result(hot[1])
        return None

    def get(self, index, key):
        """Look up synchronously. Interactive callers should use ``get_async``."""
        hot = self.get_hot(index, key)
        if hot is not None:
            return hot
        entry = self._matching_png(index, key)
        if entry is not None:
            image = _read_png(entry)
            if self._promote(index, entry, image):
                return entry[0].result(image)
        return None

    def get_async(self, index, key, callback):
        """Return False on a miss, otherwise deliver one result on the GUI thread.

        One read can run and only the latest distinct request waits. Coalesced
        callbacks are bounded too. A replaced or invalidated request gets None.
        A hot hit or displaced waiter can be delivered before this call returns.
        """
        hot = self.get_hot(index, key)
        entry = self._matching_png(index, key) if hot is None else None
        if entry is None:
            previous, self._pending = self._pending, None
            if hot is not None:
                _call(callback, hot)
            if previous is not None:
                self._notify(previous)
            return hot is not None

        if self._pending is not None and self._pending.entry is entry:
            self._subscribe(self._pending, callback)
            return True

        previous, self._pending = self._pending, None
        if self._active is not None and self._active.entry is entry:
            self._subscribe(self._active, callback)
        else:
            self._pending = _Read(index, entry, [callback])
            self._start_read()
        if previous is not None:
            self._notify(previous)
        return True

    def _matching_png(self, index, key):
        cold = self._disk.get(index)
        return cold if cold is not None and cold[0].key == key else None

    def _subscribe(self, request, callback):
        if len(request.callbacks) < MAX_READ_CALLBACKS:
            request.callbacks.append(callback)
        else:
            _call(callback, None)

    def _start_read(self):
        if self._active is not None or self._pending is None:
            return
        request, self._pending = self._pending, None
        if self._disk.get(request.index) is not request.entry:
            self._notify(request)
            return
        self._active = request
        try:
            Thread(target=self._decode, args=(request,), daemon=True, name='PaperDesk layout cache').start()
        except RuntimeError:
            self._finish_read(request, None)

    def _decode(self, request):
        try:
            image = _read_png(request.entry)
        except Exception:
            image = None
            _LOG.exception('Layout cache decoding failed')
        self._decoded.emit(request, image)

    def _finish_read(self, request, image):
        self._active = None
        if self._cleanup_pending:
            self._cleanup_pending = False
            self._cleanup_directory()
        elif request.remove_file:
            self._unlink_png(request.entry)
        promoted = self._promote(request.index, request.entry, image)
        self._notify(request, image if promoted else None)
        self._start_read()

    def _notify(self, request, image=None):
        callbacks, request.callbacks = request.callbacks, []
        for callback in callbacks:
            still_current = image is not None and self._disk.get(request.index) is request.entry
            _call(callback, request.entry[0].result(image) if still_current else None)

    def _promote(self, index, entry, image):
        if self._disk.get(index) is not entry:
            return False
        if image is None:
            self._drop_png(index)
            return False
        page = entry[0]
        self._disk.move_to_end(index)
        self._warm(index, page, image)
        return True

    def discard(self, index):
        hot = self._hot.pop(index, None)
        if hot is not None:
            self._hot_bytes -= hot[2]
        self._drop_png(index)

    def clear(self):
        self._hot.clear()
        self._disk.clear()
        self._hot_bytes = self._disk_bytes = 0
        pending, self._pending = self._pending, None
        if self._active is not None:
            # The PNG reader can hold a Windows file handle until it returns.
            self._cleanup_pending = True
            self._notify(self._active)
        else:
            self._cleanup_directory()
        if pending is not None:
            self._notify(pending)

    def _cleanup_directory(self):
        if self._directory is not None:
            try:
                self._directory.cleanup()
            except OSError:
                self._disk_blocked = True
                return
            self._directory = None
        self._disk_blocked = False

    def _warm(self, index, page, image):
        size = image.sizeInBytes()
        previous = self._hot.pop(index, None)
        if previous is not None:
            self._hot_bytes -= previous[2]
        while len(self._hot) >= MAX_HOT_PAGES or self._hot_bytes + size > MAX_HOT_BYTES:
            _, (_, _, evicted_size) = self._hot.popitem(last=False)
            self._hot_bytes -= evicted_size
        self._hot[index] = (page, QImage(image), size)
        self._hot_bytes += size

    def _store_png(self, index, page, source):
        try:
            if source.suffix.lower() != '.png' or source.is_symlink():
                return
            source = source.resolve(strict=True)
            if not source.is_relative_to(self._parent):
                return
            info = source.stat()
            size = info.st_size
            if not S_ISREG(info.st_mode) or not 0 < size <= MAX_DISK_BYTES:
                return
            if self._directory is None:
                self._directory = TemporaryDirectory(prefix='parallel-cache-', dir=self._parent)
            directory = Path(self._directory.name)
            if source.is_relative_to(directory):
                return
            while (len(self._disk) + bool(self._active and self._active.remove_file) >= MAX_DISK_PAGES
                   or self._disk_bytes + size > MAX_DISK_BYTES):
                if not self._disk:
                    return
                self._drop_png(next(iter(self._disk)))
                if self._disk_blocked:
                    return
            target = directory / f'{index}-{uuid4().hex}.png'
            os.replace(source, target)
            self._disk[index] = (page, target, size)
            self._disk_bytes += size
        except (OSError, ValueError):
            return

    def _drop_png(self, index):
        entry = self._disk.pop(index, None)
        if entry is None:
            return
        if self._active is not None and self._active.entry is entry:
            self._active.remove_file = True
            return
        self._unlink_png(entry)

    def _unlink_png(self, entry):
        _, path, size = entry
        try:
            path.unlink(missing_ok=True)
        except OSError:
            # An undeleted file still consumes space. Pause admissions until
            # clear can remove it instead of accumulating orphan cache files.
            self._disk_blocked = True
        else:
            self._disk_bytes -= size
