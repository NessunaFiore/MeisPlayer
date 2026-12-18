"""Cola de reproducción (lógica pura, sin Qt) con shuffle y repeat (off/all/one)."""

import random
from typing import Generic, List, Optional, TypeVar

T = TypeVar("T")

REPEAT_MODES = ("off", "all", "one")


class PlayQueue(Generic[T]):
    def __init__(self) -> None:
        self.items: List[T] = []
        self.index: int = -1
        self.shuffle: bool = False
        self.repeat_mode: str = "off"  # "off" | "all" | "one"
        self._order: List[int] = []
        self._order_pos: int = -1

    def set_items(self, items: List[T], start: int = -1) -> None:
        self.items = list(items)
        self.index = start if 0 <= start < len(self.items) else -1
        self._rebuild_order()

    def append(self, item: T) -> None:
        idx = len(self.items)
        self.items.append(item)
        if self.shuffle:
            self._order.append(idx)

    def insert_next(self, item: T) -> None:
        """Inserta una pista inmediatamente después de la pista actual."""
        if not self.items or self.index < 0:
            self.items.append(item)
            self.index = 0
            self._rebuild_order()
            return

        if self.shuffle:
            new_idx = len(self.items)
            self.items.append(item)
            if not self._order:
                self._rebuild_order()
            insert_pos = max(0, self._order_pos + 1)
            self._order.insert(insert_pos, new_idx)
            return

        insert_pos = self.index + 1
        self.items.insert(insert_pos, item)
        self._rebuild_order()

    def remove_at(self, idx: int) -> None:
        if not (0 <= idx < len(self.items)):
            return
        self.items.pop(idx)
        if not self.items:
            self.index = -1
            self._order.clear()
            self._order_pos = -1
            return
        if idx < self.index:
            self.index -= 1
        elif idx == self.index:
            if self.index >= len(self.items):
                self.index = len(self.items) - 1
        self._rebuild_order()

    def move(self, src: int, dst: int) -> None:
        if not (0 <= src < len(self.items) and 0 <= dst < len(self.items)) or src == dst:
            return
        cur = self.current
        item = self.items.pop(src)
        self.items.insert(dst, item)
        if cur is not None:
            for i, candidate in enumerate(self.items):
                if candidate is cur:
                    self.index = i
                    break
        self._rebuild_order()

    def clear(self) -> None:
        self.items.clear()
        self.index = -1
        self._order.clear()
        self._order_pos = -1

    def set_shuffle(self, enabled: bool) -> None:
        self.shuffle = bool(enabled)
        self._rebuild_order()

    def set_repeat_mode(self, mode: str) -> None:
        if mode not in REPEAT_MODES:
            raise ValueError(f"Modo repeat inválido: {mode}")
        self.repeat_mode = mode

    def cycle_repeat(self) -> str:
        idx = (REPEAT_MODES.index(self.repeat_mode) + 1) % len(REPEAT_MODES)
        self.repeat_mode = REPEAT_MODES[idx]
        return self.repeat_mode

    def _rebuild_order(self) -> None:
        n = len(self.items)
        if not self.shuffle or n == 0:
            self._order = list(range(n))
            self._order_pos = self.index if 0 <= self.index < n else -1
            return
        others = [i for i in range(n) if i != self.index]
        random.shuffle(others)
        if 0 <= self.index < n:
            self._order = [self.index] + others
            self._order_pos = 0
        else:
            self._order = others
            self._order_pos = -1

    @property
    def current(self) -> Optional[T]:
        return self.items[self.index] if 0 <= self.index < len(self.items) else None

    def upcoming(self) -> List[T]:
        """Devuelve la pista actual seguida del resto de la cola en orden real
        (aleatorio si shuffle está activo, o el orden completo de la lista)."""
        if not self.items:
            return []
        if self.shuffle:
            pos = max(0, self._order_pos)
            return [self.items[i] for i in self._order[pos:]]
        start = max(0, self.index)
        return list(self.items[start:]) + list(self.items[:start])

    def jump(self, index: int) -> Optional[T]:
        if 0 <= index < len(self.items):
            self.index = index
            if self.shuffle:
                if index in self._order:
                    self._order_pos = self._order.index(index)
                else:
                    self._rebuild_order()
            return self.current
        return None

    def next(self, auto: bool = False) -> Optional[T]:
        """Avanza a la siguiente pista respetando repeat_mode y shuffle."""
        if not self.items:
            return None
        if auto and self.repeat_mode == "one" and self.current is not None:
            return self.current

        if self.shuffle:
            if not self._order:
                self._rebuild_order()
            if self._order_pos + 1 < len(self._order):
                self._order_pos += 1
                self.index = self._order[self._order_pos]
                return self.current
            if self.repeat_mode in ("all", "one"):
                self.index = -1
                self._rebuild_order()
                if self._order:
                    self._order_pos = 0
                    self.index = self._order[0]
                    return self.current
            return None

        if self.index + 1 < len(self.items):
            self.index += 1
            return self.current
        if self.repeat_mode in ("all", "one"):
            self.index = 0
            return self.current
        return None

    def previous(self) -> Optional[T]:
        """Retrocede a la pista anterior respetando repeat_mode y shuffle."""
        if not self.items:
            return None
        if self.shuffle:
            if self._order_pos > 0:
                self._order_pos -= 1
                self.index = self._order[self._order_pos]
                return self.current
            if self.repeat_mode in ("all", "one") and self._order:
                self._order_pos = len(self._order) - 1
                self.index = self._order[self._order_pos]
                return self.current
            return self.current

        if self.index > 0:
            self.index -= 1
            return self.current
        if self.repeat_mode in ("all", "one"):
            self.index = len(self.items) - 1
            return self.current
        return self.current if self.index == 0 else None