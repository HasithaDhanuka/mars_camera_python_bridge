import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def configure_logging(
    log_file: Path, level: str, console_enabled: bool = True
) -> logging.Logger:
    """Configure console and rotating UTF-8 file logging."""
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("mars_camera_bridge")
    logger.setLevel(getattr(logging, level.upper()))
    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter(
        "%(asctime)s.%(msecs)03d %(levelname)s [%(threadName)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler = RotatingFileHandler(
        log_file, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    if console_enabled:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    return logger
