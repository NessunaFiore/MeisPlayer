"""Cola de reproducción (lógica pura, sin Qt). H1: navegación básica.
H2 ampliará con shuffle/repeat/edición."""

from typing import Generic, List, Optional, TypeVar

T = TypeVar("T")


class PlayQueue(Generic[T]):
    def __init__(self) -> None:
        self.items: List[T] = []
        self.index: int = -1

    def set_items(self, items: List[T], start: int = -1) -> None:
        self.items = list(items)
        self.index = start if 0 <= start < len(self.items) else -1

    def append(self, item: T) -> None:
        self.items.append(item)

    def clear(self) -> None:
        self.items.clear()
        self.index = -1

    @property
    def current(self) -> Optional[T]:
        return self.items[self.index] if 0 <= self.index < len(self.items) else None

    def jump(self, index: int) -> Optional[T]:
        if 0 <= index < len(self.items):
            self.index = index
            return self.current
        return None

    def next(self) -> Optional[T]:
        """Avanza; devuelve None al final de la cola (no hace wrap en H1)."""
        if self.index + 1 < len(self.items):
            self.index += 1
            return self.current
        return None

    def previous(self) -> Optional[T]:
        if self.index > 0:
            self.index -= 1
            return self.current
        return self.current if self.items and self.index == 0 else None
