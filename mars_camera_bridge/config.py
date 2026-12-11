from dataclasses import dataclass
from pathlib import Path
import sys


IS_FROZEN = getattr(sys, "frozen", False)
PROJECT_ROOT = (
    Path(sys.executable).resolve().parent
    if IS_FROZEN
    else Path(__file__).resolve().parent.parent
)
INSTALLED_ICENTRAL_ROOT = Path(r"C:\Program Files\iCentral\iCentral")
_BUNDLED_ICENTRAL_ROOT = Path(getattr(sys, "_MEIPASS", "")) / "iCentral"
ICENTRAL_ROOT = (
    _BUNDLED_ICENTRAL_ROOT
    if IS_FROZEN and _BUNDLED_ICENTRAL_ROOT.is_dir()
    else INSTALLED_ICENTRAL_ROOT
)
SDK_DIR = ICENTRAL_ROOT / "Development" / "Samples" / "Python" / "IMV" / "MVSDK"
RUNTIME_DIR = ICENTRAL_ROOT / "Runtime" / "x64"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
FRAME_TIMEOUT_MS = 100
DEFAULT_LOG_FILE = PROJECT_ROOT / "logs" / "mars_camera_bridge.log"
DEFAULT_CONFIG_FILE = PROJECT_ROOT / "bridge_config.json"


@dataclass(frozen=True)
class BridgeConfig:
    camera_indices: tuple[int, ...] | None = None
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    mode: str = "save"
    save_directory: Path = PROJECT_ROOT / "captures"
    image_format: str = "png"
    jpeg_quality: int = 95
    save_queue_size: int = 64
    save_worker_count: int = 4
    expected_frame_interval_ms: float = 60
