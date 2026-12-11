import importlib
import logging
import os
import sys
from pathlib import Path
from typing import Any

from .config import RUNTIME_DIR, SDK_DIR
from .errors import BridgeError

LOGGER = logging.getLogger("mars_camera_bridge.sdk")


def load_sdk() -> tuple[Any, Any, Any]:
    """Load iCentral's IMV Python API and keep its DLL search path alive."""
    if not SDK_DIR.is_dir():
        raise BridgeError(f"SDK Python folder not found: {SDK_DIR}")
    dll_path = RUNTIME_DIR / "MVSDKmd.dll"
    if not dll_path.is_file():
        raise BridgeError(f"64-bit SDK DLL not found: {dll_path}")

    dll_directory = os.add_dll_directory(str(RUNTIME_DIR))
    old_cwd = os.getcwd()
    sys.path.insert(0, str(SDK_DIR))
    try:
        # The vendor sample loads MVSDKmd.dll using a relative path.
        os.chdir(SDK_DIR)
        api = importlib.import_module("IMVApi")
        definitions = importlib.import_module("IMVDefines")
    except Exception as exc:
        dll_directory.close()
        raise BridgeError(f"Could not load the iCentral IMV SDK: {exc}") from exc
    finally:
        os.chdir(old_cwd)
    LOGGER.info("Loaded IMV SDK from %s", SDK_DIR)
    return api, definitions, dll_directory


def _decode(value: bytes) -> str:
    return value.split(b"\0", 1)[0].decode("utf-8", errors="replace")


def enumerate_devices(api: Any, definitions: Any) -> list[dict[str, Any]]:
    devices = definitions.IMV_DeviceList()
    result = api.MvCamera.IMV_EnumDevices(
        devices, definitions.IMV_EInterfaceType.interfaceTypeAll
    )
    if result != definitions.IMV_OK:
        raise BridgeError(f"Camera enumeration failed (SDK error {result})")

    found: list[dict[str, Any]] = []
    for index in range(devices.nDevNum):
        info = devices.pDevInfo[index]
        camera_type = (
            "USB3 Vision"
            if info.nCameraType == definitions.typeU3vCamera
            else "Other"
        )
        found.append(
            {
                "index": index,
                "type": camera_type,
                "vendor": _decode(info.vendorName),
                "model": _decode(info.modelName),
                "serial": _decode(info.serialNumber),
            }
        )
    LOGGER.info("IMV SDK detected %d camera(s)", len(found))
    for device in found:
        LOGGER.info(
            "Camera [%d]: %s %s, type=%s, serial=%s",
            device["index"], device["vendor"], device["model"],
            device["type"], device["serial"],
        )
    return found
