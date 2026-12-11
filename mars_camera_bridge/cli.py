import argparse
import contextlib
import io
import json
import sys
import threading
from dataclasses import replace
from pathlib import Path

from . import __version__
from .config import (
    BridgeConfig,
    DEFAULT_CONFIG_FILE,
    DEFAULT_HOST,
    DEFAULT_LOG_FILE,
    DEFAULT_PORT,
)
from .errors import BridgeError
from .logging_setup import configure_logging
from .sdk import enumerate_devices, load_sdk
from .server import run_bridge


def _strip_json_comments(source: str) -> str:
    """Remove JSONC comments while preserving comment markers in strings."""
    output = list(source)
    in_string = False
    escaped = False
    index = 0
    while index < len(source):
        current = source[index]
        following = source[index + 1] if index + 1 < len(source) else ""
        if in_string:
            if escaped:
                escaped = False
            elif current == "\\":
                escaped = True
            elif current == '"':
                in_string = False
            index += 1
        elif current == '"':
            in_string = True
            index += 1
        elif current == "/" and following == "/":
            output[index] = output[index + 1] = " "
            index += 2
            while index < len(source) and source[index] != "\n":
                output[index] = " "
                index += 1
        elif current == "/" and following == "*":
            output[index] = output[index + 1] = " "
            index += 2
            closed = False
            while index + 1 < len(source):
                if source[index] == "*" and source[index + 1] == "/":
                    output[index] = output[index + 1] = " "
                    index += 2
                    closed = True
                    break
                if source[index] != "\n":
                    output[index] = " "
                index += 1
            if not closed:
                raise ValueError("Unterminated block comment")
        else:
            index += 1
    return "".join(output)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Acquire Mars camera frames for saving and/or Flutter streaming."
    )
    parser.add_argument("--list", action="store_true", help="list cameras detected by the IMV SDK")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_FILE, help="JSON settings file")
    parser.add_argument("--mode", choices=("save", "tcp", "both"), help="override JSON mode")
    parser.add_argument("--camera", type=int, help="use one camera by zero-based index")
    parser.add_argument("--cameras", help="camera indexes such as 0,1 or 'all'")
    parser.add_argument("--host", help=f"override bind address (default: {DEFAULT_HOST})")
    parser.add_argument("--port", type=int, help=f"override TCP port (default: {DEFAULT_PORT})")
    parser.add_argument("--save-directory", type=Path, help="override image output folder")
    parser.add_argument("--image-format", choices=("png", "bmp", "jpg", "jpeg"), help="override image format")
    parser.add_argument("--log-file", type=Path, default=DEFAULT_LOG_FILE, help="log file")
    parser.add_argument("--log-level", choices=("DEBUG", "INFO", "WARNING", "ERROR"), default="INFO")
    parser.add_argument(
        "--parent-managed",
        action="store_true",
        help="accept STOP on stdin and exit when the parent application closes",
    )
    return parser


def load_bridge_config(path: Path, args: argparse.Namespace) -> BridgeConfig:
    try:
        raw = json.loads(_strip_json_comments(path.read_text(encoding="utf-8")))
    except FileNotFoundError as exc:
        raise BridgeError(f"Configuration file not found: {path}") from exc
    except ValueError as exc:
        raise BridgeError(f"Invalid JSON in {path}: {exc}") from exc
    except OSError as exc:
        raise BridgeError(f"Could not read configuration {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise BridgeError("Configuration JSON must contain an object")

    try:
        mode = args.mode or raw.get("mode", "save")
        selected = raw.get("camera_indices", raw.get("camera_index", "all"))
        if args.cameras is not None:
            selected = args.cameras
        if args.camera is not None:
            selected = [args.camera]
        if isinstance(selected, str):
            camera_indices = None if selected.strip().lower() == "all" else tuple(
                int(value.strip()) for value in selected.split(",") if value.strip()
            )
        elif isinstance(selected, int):
            camera_indices = (selected,)
        elif isinstance(selected, list):
            camera_indices = tuple(int(index) for index in selected)
        else:
            raise ValueError("camera_indices must be 'all' or a list of indexes")

        host = args.host or raw.get("host", DEFAULT_HOST)
        port = args.port if args.port is not None else int(raw.get("port", DEFAULT_PORT))
        output = args.save_directory or Path(raw.get("save_directory", "captures"))
        image_format = (args.image_format or raw.get("image_format", "png")).lower()
        jpeg_quality = int(raw.get("jpeg_quality", 95))
        queue_size = int(raw.get("save_queue_size", 64))
        worker_count = int(raw.get("save_worker_count", 4))
        expected_interval_ms = float(raw.get("expected_frame_interval_ms", 60))
    except (TypeError, ValueError) as exc:
        raise BridgeError(f"Invalid value in configuration {path}: {exc}") from exc

    if not output.is_absolute():
        output = (path.resolve().parent / output).resolve()
    if mode not in ("save", "tcp", "both"):
        raise BridgeError("mode must be 'save', 'tcp', or 'both'")
    if image_format not in ("png", "bmp", "jpg", "jpeg"):
        raise BridgeError("image_format must be png, bmp, jpg, or jpeg")
    if not 1 <= queue_size <= 100:
        raise BridgeError("save_queue_size must be between 1 and 100")
    if not 1 <= worker_count <= 16:
        raise BridgeError("save_worker_count must be between 1 and 16")
    if not 1 <= jpeg_quality <= 100:
        raise BridgeError("jpeg_quality must be between 1 and 100")
    if not 1 <= port <= 65535:
        raise BridgeError("port must be between 1 and 65535")
    if not 0.1 <= expected_interval_ms <= 60000:
        raise BridgeError("expected_frame_interval_ms must be between 0.1 and 60000")
    return BridgeConfig(
        camera_indices=camera_indices,
        host=host,
        port=port,
        mode=mode,
        save_directory=output,
        image_format=image_format,
        jpeg_quality=jpeg_quality,
        save_queue_size=queue_size,
        save_worker_count=worker_count,
        expected_frame_interval_ms=expected_interval_ms,
    )


def _hide_owned_console() -> bool:
    """Hide a dedicated console without hiding a parent shell."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        kernel32.GetConsoleWindow.restype = ctypes.c_void_p
        kernel32.GetConsoleProcessList.argtypes = (
            ctypes.POINTER(ctypes.c_ulong),
            ctypes.c_ulong,
        )
        kernel32.GetConsoleProcessList.restype = ctypes.c_ulong
        kernel32.GetCurrentProcessId.restype = ctypes.c_ulong
        user32 = ctypes.windll.user32
        user32.ShowWindow.argtypes = (ctypes.c_void_p, ctypes.c_int)
        user32.ShowWindow.restype = ctypes.c_int
        console_window = kernel32.GetConsoleWindow()
        if not console_window:
            return
        process_ids = (ctypes.c_ulong * 2)()
        process_count = kernel32.GetConsoleProcessList(process_ids, 2)
        current_pid = kernel32.GetCurrentProcessId()
        # A console shared with PowerShell has multiple attached processes.
        if process_count == 1 and process_ids[0] == current_pid:
            user32.ShowWindow(console_window, 0)  # SW_HIDE
            return True
    except Exception:
        return False
    return False


def _watch_parent_stdin(stop_event: threading.Event) -> None:
    """Stop cleanly when Flutter requests shutdown or closes the pipe."""
    try:
        for line in sys.stdin:
            if line.strip().upper() in {"STOP", "QUIT", "EXIT"}:
                stop_event.set()
                return
    finally:
        # EOF means the parent exited or closed its child-process pipe.
        stop_event.set()


def main() -> int:
    args = build_parser().parse_args()
    config = None
    if not args.list:
        try:
            config = load_bridge_config(args.config, args)
        except BridgeError as exc:
            logger = configure_logging(args.log_file, args.log_level)
            logger.error("Bridge stopped: %s", exc)
            print(f"Bridge error: {exc}", file=sys.stderr)
            return 1

    stop_event = threading.Event()
    parent_stop_event = threading.Event()
    if args.parent_managed:
        def watch_parent() -> None:
            _watch_parent_stdin(stop_event)
            parent_stop_event.set()

        threading.Thread(
            target=watch_parent,
            name="parent-process-watch",
            daemon=True,
        ).start()

    hide_console = config is not None and config.mode == "tcp"
    if hide_console:
        _hide_owned_console()
    logger = configure_logging(
        args.log_file, args.log_level, console_enabled=not hide_console
    )
    logger.info("Mars Camera Bridge v%s starting", __version__)
    logger.info("Log file: %s", args.log_file.resolve())
    dll_directory = None
    try:
        if hide_console:
            with contextlib.redirect_stdout(io.StringIO()):
                api, definitions, dll_directory = load_sdk()
        else:
            api, definitions, dll_directory = load_sdk()
        devices = enumerate_devices(api, definitions)
        if args.list:
            if not devices:
                logger.warning("No camera found. Check USB connection, driver, and iCentral state.")
                print("No camera found.")
                return 1
            for device in devices:
                print(
                    f"[{device['index']}] {device['type']}  {device['vendor']}  "
                    f"{device['model']}  S/N: {device['serial']}"
                )
            return 0

        assert config is not None
        if not devices:
            raise BridgeError("No camera found. Check USB connection and iCentral camera driver.")
        camera_indices = (
            tuple(range(len(devices))) if config.camera_indices is None else config.camera_indices
        )
        if not camera_indices:
            raise BridgeError("camera_indices selected no cameras")
        if len(set(camera_indices)) != len(camera_indices):
            raise BridgeError("camera_indices contains duplicate indexes")
        for index in camera_indices:
            if index < 0 or index >= len(devices):
                raise BridgeError(f"Camera index {index} is not in the detected device list")
            logger.info("Selected camera: %s", devices[index])
        config = replace(config, camera_indices=camera_indices)
        logger.info("If iCentral owns the camera, close its camera connection before continuing.")
        logger.info(
            "Mode=%s; cameras=%s; output=%s; format=%s; expected interval=%.1f ms; save queue=%d; save workers=%d",
            config.mode, [index + 1 for index in config.camera_indices],
            config.save_directory, config.image_format,
            config.expected_frame_interval_ms, config.save_queue_size,
            config.save_worker_count,
        )
        run_bridge(
            api,
            definitions,
            config,
            stop_event=stop_event,
            parent_managed=args.parent_managed,
        )
        if parent_stop_event.is_set():
            logger.info("Bridge stop requested by Flutter parent")
        return 0
    except KeyboardInterrupt:
        logger.info("Bridge stopped by user")
        return 0
    except BridgeError as exc:
        logger.error("Bridge stopped: %s", exc)
        if not hide_console:
            print(f"Bridge error: {exc}", file=sys.stderr)
        return 1
    except Exception:
        logger.exception("Unexpected fatal error")
        if not hide_console:
            print("Unexpected error. See the log file for details.", file=sys.stderr)
        return 1
    finally:
        if dll_directory is not None:
            dll_directory.close()
