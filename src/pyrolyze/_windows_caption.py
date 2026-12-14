"""Per-window DWM decoration for the Windows Qt and Tk desktop providers."""

import ctypes as c
from ctypes import wintypes as wt

_GA_ROOT = 2
_USE_IMMERSIVE_DARK_MODE = 20
_CAPTION_COLOR = 35
_TEXT_COLOR = 36
_COLOR_DEFAULT = 0xFFFFFFFF
_SPI_GETHIGHCONTRAST = 0x0042
_HCF_HIGHCONTRASTON = 1


class _HighContrast(c.Structure):
    _fields_ = [("size", wt.UINT), ("flags", wt.DWORD), ("scheme", wt.LPWSTR)]


def _colorref(rgb: str) -> int:
    return int.from_bytes(bytes.fromhex(rgb.removeprefix("#")), "little")


def apply_caption(handle: int, *, dark: bool, canvas: str, text: str) -> None:
    """Use the native frame. Tk supplies a client HWND inside its frame."""
    user = c.windll.user32
    ancestor = user.GetAncestor
    ancestor.restype = wt.HWND
    hwnd = ancestor(wt.HWND(handle), _GA_ROOT)
    if not hwnd:
        return
    try:
        write = c.windll.dwmapi.DwmSetWindowAttribute
    except (AttributeError, OSError):
        return

    def set_attr(attribute: int, value: int) -> bool:
        data = wt.DWORD(value)
        return write(wt.HWND(hwnd), attribute, c.byref(data), c.sizeof(data)) == 0

    contrast = _HighContrast(c.sizeof(_HighContrast))
    user.SystemParametersInfoW(_SPI_GETHIGHCONTRAST, contrast.size, c.byref(contrast), 0)
    high_contrast = bool(contrast.flags & _HCF_HIGHCONTRASTON)
    set_attr(_USE_IMMERSIVE_DARK_MODE, int(dark and not high_contrast))
    # Older DWM builds may support only the scheme. Never leave half a
    # foreground/background pair or override Windows high-contrast colours.
    if high_contrast or not (
        set_attr(_CAPTION_COLOR, _colorref(canvas)) and set_attr(_TEXT_COLOR, _colorref(text))
    ):
        set_attr(_CAPTION_COLOR, _COLOR_DEFAULT)
        set_attr(_TEXT_COLOR, _COLOR_DEFAULT)
