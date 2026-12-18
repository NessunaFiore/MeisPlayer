"""Utilidades de escalado responsivo y modo compacto para tamaños de ventana."""

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class ResponsiveScale:
    """Métricas calculadas según el ancho/alto actual de la ventana."""

    width: int
    height: int
    tier: str  # "compact" | "normal" | "large"
    scale_factor: float
    title_pt: int
    body_pt: int
    small_pt: int
    icon_px: int
    cover_px: int
    margin_px: int
    spacing_px: int

    @property
    def is_compact(self) -> bool:
        return self.tier == "compact"

    @property
    def is_large(self) -> bool:
        return self.tier == "large"


def compute_responsive_scale(width: int, height: int) -> ResponsiveScale:
    """
    Calcula escalas equivalentes a clamp() y breakpoints para ventanas:
    - Compacta (ancho <= 940 o alto <= 650): oculta controles secundarios para
      conservar portada, título, play/pausa, anterior/siguiente y volumen sin aplastar.
    - Normal (base ~1040x740): escala 1.0x.
    - Grande (ancho >= 1360 y alto >= 860): escala proporcionalmente hasta 1.28x.
    """
    w = max(320, int(width or 1040))
    h = max(240, int(height or 740))

    if w <= 940 or h <= 650:
        tier = "compact"
        raw_factor = min(w / 1040.0, h / 740.0)
        factor = max(0.76, min(0.95, raw_factor))
    elif w >= 1360 and h >= 860:
        tier = "large"
        raw_factor = min(w / 1040.0, h / 740.0)
        factor = max(1.05, min(1.28, raw_factor))
    else:
        tier = "normal"
        raw_factor = min(w / 1040.0, h / 740.0)
        factor = max(0.90, min(1.08, raw_factor))

    def _clamp_int(base: float, min_v: int, max_v: int) -> int:
        return max(min_v, min(max_v, int(round(base * factor))))

    return ResponsiveScale(
        width=w,
        height=h,
        tier=tier,
        scale_factor=round(factor, 3),
        title_pt=_clamp_int(14.0, 11, 20),
        body_pt=_clamp_int(10.0, 9, 13),
        small_pt=_clamp_int(8.5, 8, 11),
        icon_px=_clamp_int(18.0, 15, 24),
        cover_px=_clamp_int(52.0, 44, 72),
        margin_px=_clamp_int(20.0, 12, 32),
        spacing_px=_clamp_int(10.0, 6, 16),
    )


def sidebar_width_for_window(width: int) -> Tuple[int, int]:
    """Devuelve (ancho_sidebar, ancho_boton_nav) estilo Aideo adaptado al ancho de ventana."""
    w = max(320, int(width or 1040))
    if w <= 940:
        return 172, 148
    if w >= 1400:
        return 216, 190
    return 198, 174