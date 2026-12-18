"""Paquete de arranque y ciclo de vida de la aplicación (Hito 1)."""

from .single_instance import SingleInstanceGuard
from .window_config import (
    VINYL_DEFAULT_HEIGHT,
    VINYL_DEFAULT_WIDTH,
    VINYL_MAX_HEIGHT,
    VINYL_MAX_WIDTH,
    VINYL_MIN_HEIGHT,
    VINYL_MIN_WIDTH,
    WINDOW_DEFAULT_HEIGHT,
    WINDOW_DEFAULT_WIDTH,
    WINDOW_MAX_HEIGHT,
    WINDOW_MAX_WIDTH,
    WINDOW_MIN_HEIGHT,
    WINDOW_MIN_WIDTH,
    WindowBounds,
    WindowPositioner,
)

__all__ = [
    "SingleInstanceGuard",
    "VINYL_DEFAULT_HEIGHT",
    "VINYL_DEFAULT_WIDTH",
    "VINYL_MAX_HEIGHT",
    "VINYL_MAX_WIDTH",
    "VINYL_MIN_HEIGHT",
    "VINYL_MIN_WIDTH",
    "WINDOW_DEFAULT_HEIGHT",
    "WINDOW_DEFAULT_WIDTH",
    "WINDOW_MAX_HEIGHT",
    "WINDOW_MAX_WIDTH",
    "WINDOW_MIN_HEIGHT",
    "WINDOW_MIN_WIDTH",
    "WindowBounds",
    "WindowPositioner",
]
