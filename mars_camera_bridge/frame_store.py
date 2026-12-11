from __future__ import annotations

import threading
from dataclasses import dataclass


@dataclass(frozen=True)
class CameraFrame:
    camera_index: int
    camera_number: int
    width: int
    height: int
    block_id: int
    captured_unix_ms: int
    rgb: bytes
    sequence: int = 0


class FrameStore:
    """Keep only the latest frame per camera to prevent TCP backlog."""

    def __init__(self) -> None:
        self._condition = threading.Condition()
        self._sequence = 0
        self._latest: dict[int, CameraFrame] = {}

    def publish(self, frame: CameraFrame) -> CameraFrame:
        with self._condition:
            self._sequence += 1
            stored = CameraFrame(
                camera_index=frame.camera_index,
                camera_number=frame.camera_number,
                width=frame.width,
                height=frame.height,
                block_id=frame.block_id,
                captured_unix_ms=frame.captured_unix_ms,
                rgb=frame.rgb,
                sequence=self._sequence,
            )
            self._latest[stored.camera_index] = stored
            self._condition.notify_all()
            return stored

    def next_frame(
        self, last_sequence_by_camera: dict[int, int], timeout: float
    ) -> CameraFrame | None:
        with self._condition:
            self._condition.wait_for(
                lambda: any(
                    frame.sequence > last_sequence_by_camera.get(index, 0)
                    for index, frame in self._latest.items()
                ),
                timeout=timeout,
            )
            candidates = [
                frame
                for index, frame in self._latest.items()
                if frame.sequence > last_sequence_by_camera.get(index, 0)
            ]
            if not candidates:
                return None
            return min(candidates, key=lambda frame: frame.sequence)
