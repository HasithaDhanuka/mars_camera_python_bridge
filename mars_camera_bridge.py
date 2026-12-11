"""Backward-compatible launcher for the Mars camera bridge package."""

from mars_camera_bridge.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
