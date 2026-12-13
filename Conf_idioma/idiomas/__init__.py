from .esp import TEXTOS_ESP
from .eng import TEXTOS_ENG
from .prt import TEXTOS_PRT
from .itl import TEXTOS_ITL

IDIOMAS = {
    "esp": TEXTOS_ESP,
    "eng": TEXTOS_ENG,
    "prt": TEXTOS_PRT,
    "itl": TEXTOS_ITL,
}

__all__ = ["TEXTOS_ESP", "TEXTOS_ENG", "TEXTOS_PRT", "TEXTOS_ITL", "IDIOMAS"]