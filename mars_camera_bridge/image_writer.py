from __future__ import annotations

import binascii
import logging
import queue
import struct
import threading
import time
import zlib
from pathlib import Path
from typing import Callable

from .config import BridgeConfig
from .errors import BridgeError
from .frame_store import CameraFrame

LOGGER = logging.getLogger("mars_camera_bridge.image_writer")


class ImageWriter:
    """Save RGB8 frames with parallel workers so bursts do not stall capture."""

    def __init__(
        self, config: BridgeConfig, on_error: Callable[[Exception], None]
    ) -> None:
        self.config = config
        self.on_error = on_error
        self._queue: queue.Queue[CameraFrame | None] = queue.Queue(
            maxsize=config.save_queue_size
        )
        self._threads = [
            threading.Thread(
                target=self._worker,
                name=f"image-writer-{index + 1}",
                daemon=True,
            )
            for index in range(config.save_worker_count)
        ]
        self._count_lock = threading.Lock()
        self._count = 0

    def start(self) -> None:
        self.config.save_directory.mkdir(parents=True, exist_ok=True)
        for thread in self._threads:
            thread.start()
        LOGGER.info(
            "Image writer started: directory=%s workers=%d queue=%d",
            self.config.save_directory,
            len(self._threads),
            self.config.save_queue_size,
        )

    def submit(self, frame: CameraFrame) -> None:
        try:
            self._queue.put_nowait(frame)
        except queue.Full as exc:
            raise BridgeError(
                f"Image save queue is full ({self.config.save_queue_size} frames; "
                f"{len(self._threads)} workers). Acquisition is stopping to avoid "
                "silently losing trigger images. Reduce PNG compression, increase "
                "save_worker_count/save_queue_size, or use a faster output disk."
            ) from exc

    def close(self) -> None:
        active_threads = [thread for thread in self._threads if thread.is_alive()]
        if not active_threads:
            return
        # Let all already accepted frames finish before shutting workers down.
        self._queue.join()
        for _ in active_threads:
            self._queue.put(None)
        for thread in active_threads:
            thread.join()
        LOGGER.info("Image writer stopped after saving %d image(s)", self._count)

    def _worker(self) -> None:
        while True:
            frame = self._queue.get()
            try:
                if frame is None:
                    return
                self._save(frame)
            except Exception as exc:
                LOGGER.exception("Could not save captured image")
                self.on_error(exc)
            finally:
                self._queue.task_done()

    def _save(self, frame: CameraFrame) -> None:
        format_name = self.config.image_format.lower()
        extension = "jpg" if format_name == "jpeg" else format_name
        timestamp = time.strftime(
            "%Y%m%d_%H%M%S", time.localtime(frame.captured_unix_ms / 1000)
        )
        milliseconds = frame.captured_unix_ms % 1000
        filename = (
            f"cam{frame.camera_number:02d}_{timestamp}_{milliseconds:03d}_"
            f"frame{frame.block_id:010d}.{extension}"
        )
        output = self.config.save_directory / filename
        if format_name == "png":
            self._write_png(output, frame)
        elif format_name == "bmp":
            self._write_bmp(output, frame)
        elif format_name in ("jpg", "jpeg"):
            self._write_jpeg(output, frame)
        else:
            raise BridgeError(f"Unsupported image format: {format_name}")
        with self._count_lock:
            self._count += 1
            count = self._count
        if count == 1 or count % 100 == 0:
            LOGGER.info(
                "Saved %d image(s); pending queue=%d; latest file: %s",
                count, self._queue.qsize(), output,
            )

    @staticmethod
    def _write_png(path: Path, frame: CameraFrame) -> None:
        def chunk(tag: bytes, data: bytes) -> bytes:
            payload = tag + data
            crc = binascii.crc32(payload) & 0xFFFFFFFF
            return struct.pack(">I", len(data)) + payload + struct.pack(">I", crc)

        row_length = frame.width * 3
        scanlines = b"".join(
            b"\x00" + frame.rgb[offset : offset + row_length]
            for offset in range(0, len(frame.rgb), row_length)
        )
        png = (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", frame.width, frame.height, 8, 2, 0, 0, 0))
            # Level 1 keeps PNG lossless while reducing CPU time for fast triggers.
            + chunk(b"IDAT", zlib.compress(scanlines, level=1))
            + chunk(b"IEND", b"")
        )
        path.write_bytes(png)

    @staticmethod
    def _write_bmp(path: Path, frame: CameraFrame) -> None:
        row_bytes = frame.width * 3
        padded_row_bytes = (row_bytes + 3) & ~3
        padding = b"\0" * (padded_row_bytes - row_bytes)
        pixels = bytearray()
        for y in range(frame.height - 1, -1, -1):
            row = frame.rgb[y * row_bytes : (y + 1) * row_bytes]
            bgr = bytearray(row_bytes)
            bgr[0::3] = row[2::3]
            bgr[1::3] = row[1::3]
            bgr[2::3] = row[0::3]
            pixels.extend(bgr)
            pixels.extend(padding)
        image_size = len(pixels)
        file_header = struct.pack("<2sIHHI", b"BM", 54 + image_size, 0, 0, 54)
        dib_header = struct.pack(
            "<IiiHHIIiiII", 40, frame.width, frame.height, 1, 24, 0,
            image_size, 2835, 2835, 0, 0,
        )
        path.write_bytes(file_header + dib_header + pixels)

    def _write_jpeg(self, path: Path, frame: CameraFrame) -> None:
        try:
            from PIL import Image
        except ImportError as exc:
            raise BridgeError(
                "JPEG output requires Pillow. Install it with: python -m pip install Pillow"
            ) from exc
        image = Image.frombytes("RGB", (frame.width, frame.height), frame.rgb)
        image.save(path, format="JPEG", quality=self.config.jpeg_quality)
