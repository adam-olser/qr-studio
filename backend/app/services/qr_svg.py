"""
SVG (vector) rendering of a QR code.

Mirrors the PNG renderer: the same module shapes (the shapes qrcode's PIL
drawers produce, redrawn as paths), the same eye geometry (a 1-module ring
around a 3x3 ball), the same logo plate. Coordinates are in module units
inside one scaled group, so the file is resolution-independent.
"""

import base64
import io
from typing import Callable, List, Optional

from PIL import Image

# Closure-free formatting: trim trailing zeros so paths stay small
def _n(v: float) -> str:
    return f"{v:.3f}".rstrip("0").rstrip(".") or "0"


def _rect(x: float, y: float, w: float, h: float) -> str:
    return f"M{_n(x)} {_n(y)}h{_n(w)}v{_n(h)}h{_n(-w)}z"


def _rrect(x: float, y: float, w: float, h: float, r: float) -> str:
    r = min(r, w / 2, h / 2)
    if r <= 0:
        return _rect(x, y, w, h)
    a = f"A{_n(r)} {_n(r)} 0 0 1 "
    return (
        f"M{_n(x + r)} {_n(y)}H{_n(x + w - r)}{a}{_n(x + w)} {_n(y + r)}"
        f"V{_n(y + h - r)}{a}{_n(x + w - r)} {_n(y + h)}"
        f"H{_n(x + r)}{a}{_n(x)} {_n(y + h - r)}"
        f"V{_n(y + r)}{a}{_n(x + r)} {_n(y)}z"
    )


def _ellipse(x: float, y: float, w: float, h: float) -> str:
    rx, ry, cy = w / 2, h / 2, y + h / 2
    arc = f"A{_n(rx)} {_n(ry)} 0 1 0 "
    return f"M{_n(x)} {_n(cy)}{arc}{_n(x + w)} {_n(cy)}{arc}{_n(x)} {_n(cy)}z"


def _shape(kind: str, x: float, y: float, w: float, h: float, r: float) -> str:
    if kind == "circle":
        return _ellipse(x, y, w, h)
    if kind == "rounded":
        return _rrect(x, y, w, h, r)
    return _rect(x, y, w, h)


def _corner_rect(x: float, y: float, nw: float, ne: float, se: float, sw: float) -> str:
    """A unit square with an individual radius per corner (the 'rounded' style)."""

    def arc(r: float, to: str) -> str:
        return f"A{_n(r)} {_n(r)} 0 0 1 {to}" if r else ""

    return (
        f"M{_n(x + nw)} {_n(y)}H{_n(x + 1 - ne)}{arc(ne, f'{_n(x + 1)} {_n(y + ne)}')}"
        f"V{_n(y + 1 - se)}{arc(se, f'{_n(x + 1 - se)} {_n(y + 1)}')}"
        f"H{_n(x + sw)}{arc(sw, f'{_n(x)} {_n(y + 1 - sw)}')}"
        f"V{_n(y + nw)}{arc(nw, f'{_n(x + nw)} {_n(y)}')}z"
    )


def _bar(x: float, y: float, cap_start: bool, cap_end: bool, vertical: bool) -> str:
    """One module of a bar: 0.8 wide, with elliptical caps where the run ends."""

    # u runs across the bar, v along it. A horizontal bar is the vertical one
    # transposed, which also flips the arcs' winding.
    def pt(u: float, v: float) -> str:
        return f"{_n(x + u)} {_n(y + v)}" if vertical else f"{_n(x + v)} {_n(y + u)}"

    rx, ry = (0.4, 0.5) if vertical else (0.5, 0.4)
    arc = f"A{rx} {ry} 0 0 {1 if vertical else 0} "
    d = f"M{pt(0.1, 0.5)}"
    d += f"{arc}{pt(0.9, 0.5)}" if cap_start else f"L{pt(0.1, 0)}L{pt(0.9, 0)}L{pt(0.9, 0.5)}"
    d += f"{arc}{pt(0.1, 0.5)}" if cap_end else f"L{pt(0.9, 1)}L{pt(0.1, 1)}L{pt(0.1, 0.5)}"
    return d + "z"


def _module_path(style: str, modules: List[List[bool]], r: int, c: int) -> str:
    n = len(modules)
    on: Callable[[int, int], bool] = lambda rr, cc: 0 <= rr < n and 0 <= cc < n and modules[rr][cc]
    x, y = c, r
    N, S, W, E = on(r - 1, c), on(r + 1, c), on(r, c - 1), on(r, c + 1)
    if style == "dots":
        return _ellipse(x, y, 1, 1)
    if style == "gapped":
        return _rect(x + 0.1, y + 0.1, 0.8, 0.8)
    if style == "rounded":
        return _corner_rect(
            x, y,
            0 if (W or N) else 0.5, 0 if (N or E) else 0.5,
            0 if (E or S) else 0.5, 0 if (S or W) else 0.5,
        )
    if style == "bars-vertical":
        return _bar(x, y, not N, not S, vertical=True)
    if style == "bars-horizontal":
        return _bar(x, y, not W, not E, vertical=False)
    return _rect(x, y, 1, 1)


def _eye_path(frame: str, ball: str, radius: float, ox: int, oy: int) -> str:
    """A frame ring plus a ball, as one even-odd path (the ball sits in the hole)."""
    r = max(0.0, min(1.0, radius))
    frame_r = r * 3.5
    return (
        _shape(frame, ox, oy, 7, 7, frame_r)
        + _shape(frame, ox + 1, oy + 1, 5, 5, max(0.0, frame_r - 1))
        + _shape(ball, ox + 2, oy + 2, 3, 3, r * 1.5)
    )


def render_svg(qr, config, logo: Optional[Image.Image]) -> str:  # type: ignore[no-untyped-def]
    """Render an already-encoded qrcode.QRCode as an SVG document."""
    modules = qr.modules
    n, border, size = qr.modules_count, config.border, config.size
    scale = size / (n + 2 * border)
    finders = ((0, 0), (n - 7, 0), (0, n - 7))

    def in_finder(r: int, c: int) -> bool:
        return any(fy <= r < fy + 7 and fx <= c < fx + 7 for fx, fy in finders)

    body = "".join(
        _module_path(config.style, modules, r, c)
        for r in range(n)
        for c in range(n)
        if modules[r][c] and not in_finder(r, c)
    )
    eyes = "".join(
        _eye_path(config.eye_frame, config.eye_ball, config.eye_radius, fx, fy)
        for fx, fy in finders
    )
    eye_color = config.eye_color or config.dark_color

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{size}" height="{size}" viewBox="0 0 {size} {size}" role="img" aria-label="QR code">',
        f'<rect width="{size}" height="{size}" rx="{config.qr_radius}" fill="{config.light_color}"/>',
        f'<g transform="scale({_n(scale)}) translate({border} {border})">',
        f'<path fill="{config.dark_color}" d="{body}"/>',
        f'<path fill="{eye_color}" fill-rule="evenodd" d="{eyes}"/>',
        "</g>",
    ]
    if logo is not None:
        parts.append(_logo(logo, config))
    parts.append("</svg>")
    return "".join(parts)


def _logo(logo: Image.Image, config) -> str:  # type: ignore[no-untyped-def]
    size = config.size
    w = int(size * max(0.05, min(config.logo_scale, 0.35)))
    h = int(w / (logo.width / logo.height))
    pad = config.bg_padding
    plate_w, plate_h = w + 2 * pad, h + 2 * pad
    px, py = (size - plate_w) // 2, (size - plate_h) // 2

    # Re-encode through Pillow rather than embedding the upload's own bytes,
    # so nothing but a plain PNG ever lands inside the SVG.
    small = logo.copy()
    small.thumbnail((w * 2, h * 2), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    small.save(buf, format="PNG", optimize=True)
    data = base64.b64encode(buf.getvalue()).decode("ascii")
    return (
        f'<rect x="{px}" y="{py}" width="{plate_w}" height="{plate_h}" '
        f'rx="{min(config.bg_radius, plate_w // 2, plate_h // 2)}" fill="{config.light_color}"/>'
        f'<image x="{px + pad}" y="{py + pad}" width="{w}" height="{h}" '
        f'href="data:image/png;base64,{data}" xlink:href="data:image/png;base64,{data}"/>'
    )
