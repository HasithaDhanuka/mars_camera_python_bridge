from __future__ import annotations

import ctypes
import logging
import threading
import time
from collections.abc import Callable
from typing import Any

from .config import FRAME_TIMEOUT_MS
from .errors import BridgeError
from .frame_store import CameraFrame

LOGGER = logging.getLogger("mars_camera_bridge.camera")


class CameraWorker:
    """Own one IMV camera and publish each received trigger frame."""

    def __init__(
        self,
        api: Any,
        definitions: Any,
        camera_index: int,
        on_frame: Callable[[CameraFrame], None],
        stop_event: threading.Event,
    ) -> None:
        self.api = api
        self.definitions = definitions
        self.camera_index = camera_index
        self.on_frame = on_frame
        self.stop_event = stop_event
        self.camera = api.MvCamera()
        self._thread: threading.Thread | None = None
        self._opened = False
        self._grabbing = False

    def open(self) -> None:
        identifier = ctypes.c_void_p(self.camera_index)
        result = self.camera.IMV_CreateHandle(
            self.definitions.IMV_ECreateHandleMode.modeByIndex,
            ctypes.byref(identifier),
        )
        self._require_ok(result, "CreateHandle")
        result = self.camera.IMV_Open()
        if result != self.definitions.IMV_OK:
            self.camera.IMV_DestroyHandle()
            self._require_ok(result, "Open")
        self._opened = True
        result = self.camera.IMV_StartGrabbing()
        if result != self.definitions.IMV_OK:
            self.close()
            self._require_ok(result, "StartGrabbing")
        self._grabbing = True
        LOGGER.info("Camera %d opened and grabbing", self.camera_index + 1)

    def start(self) -> None:
        if not self._opened or not self._grabbing:
            raise BridgeError(f"Camera {self.camera_index} is not ready")
        self._thread = threading.Thread(
            target=self._capture_loop,
            name=f"camera-{self.camera_index + 1}",
            daemon=True,
        )
        self._thread.start()

    def _capture_loop(self) -> None:
        definitions = self.definitions
        while not self.stop_event.is_set():
            frame = definitions.IMV_Frame()
            result = self.camera.IMV_GetFrame(frame, FRAME_TIMEOUT_MS)
            if result != definitions.IMV_OK:
                continue
            try:
                rgb = self._convert_to_rgb(frame)
                info = frame.frameInfo
                self.on_frame(
                    CameraFrame(
                        camera_index=self.camera_index,
                        camera_number=self.camera_index + 1,
                        width=int(info.width),
                        height=int(info.height),
                        block_id=int(info.blockId),
                        captured_unix_ms=time.time_ns() // 1_000_000,
                        rgb=rgb,
                    )
                )
            except Exception:
                LOGGER.exception("Frame processing failed for camera %d", self.camera_index + 1)
                self.stop_event.set()
            finally:
                release_result = self.camera.IMV_ReleaseFrame(frame)
                if release_result != definitions.IMV_OK:
                    LOGGER.error(
                        "ReleaseFrame failed for camera %d (SDK error %s)",
                        self.camera_index + 1, release_result,
                    )

    def _convert_to_rgb(self, frame: Any) -> bytes:
        info = frame.frameInfo
        width = int(info.width)
        height = int(info.height)
        size = width * height * 3
        output = (ctypes.c_ubyte * size)()
        parameters = self.definitions.IMV_PixelConvertParam()
        parameters.nWidth = width
        parameters.nHeight = height
        parameters.ePixelFormat = info.pixelFormat
        parameters.pSrcData = frame.pData
        parameters.nSrcDataLen = info.size
        parameters.nPaddingX = info.paddingX
        parameters.nPaddingY = info.paddingY
        parameters.eBayerDemosaic = (
            self.definitions.IMV_EBayerDemosaic.demosaicNearestNeighbor
        )
        parameters.eDstPixelFormat = self.definitions.IMV_EPixelType.gvspPixelRGB8
        parameters.pDstBuf = output
        parameters.nDstBufSize = size
        result = self.camera.IMV_PixelConvert(parameters)
        if result != self.definitions.IMV_OK:
            raise BridgeError(
                f"Pixel conversion failed for camera {self.camera_index + 1} "
                f"(SDK error {result})"
            )
        converted_length = int(parameters.nDstDataLen)
        if converted_length != size:
            raise BridgeError(
                f"Unexpected RGB8 size for camera {self.camera_index + 1}: "
                f"{converted_length}, expected {size}"
            )
        return bytes(output)

    def close(self) -> None:
        if self._thread and self._thread.is_alive():
            self.stop_event.set()
            self._thread.join(timeout=2)
        if self._grabbing:
            result = self.camera.IMV_StopGrabbing()
            if result != self.definitions.IMV_OK:
                LOGGER.warning("StopGrabbing returned SDK error %s", result)
            self._grabbing = False
        if self._opened:
            result = self.camera.IMV_Close()
            if result != self.definitions.IMV_OK:
                LOGGER.warning("Close returned SDK error %s", result)
            self.camera.IMV_DestroyHandle()
            self._opened = False

    def _require_ok(self, result: int, operation: str) -> None:
        if result != self.definitions.IMV_OK:
            raise BridgeError(
                f"Camera {self.camera_index + 1} {operation} failed "
                f"(SDK error {result})"
            )
