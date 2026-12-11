import json
import struct

from .frame_store import CameraFrame


def encode_frame(frame: CameraFrame) -> bytes:
    header = {
        "camera_index": frame.camera_index,
        "camera_number": frame.camera_number,
        "width": frame.width,
        "height": frame.height,
        "block_id": frame.block_id,
        "captured_unix_ms": frame.captured_unix_ms,
        "pixel_format": "RGB8",
        "data_length": len(frame.rgb),
    }
    encoded_header = json.dumps(
        header, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    if len(encoded_header) > 65536:
        raise ValueError("Encoded frame header is too large")
    return struct.pack("!I", len(encoded_header)) + encoded_header + frame.rgb
