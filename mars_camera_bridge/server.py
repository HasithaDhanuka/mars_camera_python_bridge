from __future__ import annotations

import logging
import socket
import threading

from .errors import BridgeError
from .frame_store import FrameStore
from .protocol import encode_frame

LOGGER = logging.getLogger("mars_camera_bridge.server")


class TcpFrameServer:
    """Serve latest RGB8 frames using the Flutter 4-byte length protocol."""

    def __init__(self, host: str, port: int, frame_store: FrameStore) -> None:
        self.host = host
        self.port = port
        self.frame_store = frame_store
        self._stop = threading.Event()
        self._socket: socket.socket | None = None
        self._accept_thread: threading.Thread | None = None
        self._client_lock = threading.Lock()
        self._clients: set[socket.socket] = set()

    def start(self) -> None:
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            listener.bind((self.host, self.port))
            listener.listen()
        except OSError as exc:
            listener.close()
            raise BridgeError(
                f"Could not listen on {self.host}:{self.port}: {exc}"
            ) from exc
        listener.settimeout(0.5)
        self._socket = listener
        self._accept_thread = threading.Thread(
            target=self._accept_loop, name="tcp-accept", daemon=True
        )
        self._accept_thread.start()
        LOGGER.info("TCP image server listening on %s:%d", self.host, self.port)

    def _accept_loop(self) -> None:
        assert self._socket is not None
        while not self._stop.is_set():
            try:
                client, address = self._socket.accept()
            except socket.timeout:
                continue
            except OSError:
                if not self._stop.is_set():
                    LOGGER.exception("TCP accept failed")
                return
            client.settimeout(2.0)
            with self._client_lock:
                self._clients.add(client)
            LOGGER.info("Flutter client connected: %s", address)
            threading.Thread(
                target=self._client_loop,
                args=(client, address),
                name=f"tcp-client-{address[0]}:{address[1]}",
                daemon=True,
            ).start()

    def _client_loop(self, client: socket.socket, address: tuple[str, int]) -> None:
        sent_by_camera: dict[int, int] = {}
        try:
            while not self._stop.is_set():
                frame = self.frame_store.next_frame(sent_by_camera, timeout=0.5)
                if frame is None:
                    continue
                client.sendall(encode_frame(frame))
                sent_by_camera[frame.camera_index] = frame.sequence
        except (ConnectionError, OSError, TimeoutError):
            if not self._stop.is_set():
                LOGGER.info("Flutter client disconnected: %s", address)
        except Exception:
            LOGGER.exception("Error sending frames to Flutter client %s", address)
        finally:
            with self._client_lock:
                self._clients.discard(client)
            try:
                client.close()
            except OSError:
                pass

    def close(self) -> None:
        self._stop.set()
        if self._socket is not None:
            try:
                self._socket.close()
            except OSError:
                pass
        with self._client_lock:
            clients = list(self._clients)
        for client in clients:
            try:
                client.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                client.close()
            except OSError:
                pass
        if self._accept_thread:
            self._accept_thread.join(timeout=2)
        LOGGER.info("TCP image server stopped")


def run_bridge(
    api,
    definitions,
    config,
    stop_event: threading.Event | None = None,
    parent_managed: bool = False,
) -> None:
    from .camera import CameraWorker
    from .frame_store import FrameStore
    from .image_writer import ImageWriter

    stop_event = stop_event or threading.Event()
    if stop_event.is_set():
        LOGGER.info("Bridge stop requested before camera startup")
        return
    frame_store = FrameStore()
    writer = None
    server = None
    cameras: list[CameraWorker] = []

    def on_frame(frame) -> None:
        frame_store.publish(frame)
        if writer is not None:
            writer.submit(frame)

    def on_save_error(error: Exception) -> None:
        LOGGER.error("Stopping acquisition after image writer failure: %s", error)
        stop_event.set()

    try:
        if config.mode in ("save", "both"):
            writer = ImageWriter(config, on_save_error)
            writer.start()
        if config.mode in ("tcp", "both"):
            server = TcpFrameServer(config.host, config.port, frame_store)
            server.start()

        for camera_index in config.camera_indices:
            camera = CameraWorker(
                api,
                definitions,
                camera_index,
                on_frame,
                stop_event,
            )
            camera.open()
            cameras.append(camera)
        for camera in cameras:
            camera.start()

        LOGGER.info("Bridge is running. Press Ctrl+C to stop.")
        if parent_managed:
            print("BRIDGE_READY", flush=True)
        while not stop_event.wait(0.5):
            pass
    finally:
        stop_event.set()
        for camera in reversed(cameras):
            camera.close()
        if server is not None:
            server.close()
        if writer is not None:
            writer.close()
