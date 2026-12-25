"""
QR Code Generation Service

Renders styled QR codes with custom finder patterns ("eyes") and an optional
centered logo.
"""

import asyncio
import io
from typing import Tuple, Optional, Union
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageColor
import qrcode
from qrcode.constants import (
    ERROR_CORRECT_L,
    ERROR_CORRECT_M,
    ERROR_CORRECT_Q,
    ERROR_CORRECT_H,
)
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.colormasks import SolidFillColorMask
from qrcode.image.styles.moduledrawers import (
    SquareModuleDrawer,
    GappedSquareModuleDrawer,
    CircleModuleDrawer,
    RoundedModuleDrawer,
    VerticalBarsDrawer,
    HorizontalBarsDrawer,
)

from ..core.exceptions import ValidationError
from ..core.validators import LOGO_FORMATS
from .qr_svg import render_svg

EYE_SHAPES = ("square", "rounded", "circle")

# Eyes are drawn this many times larger and downsampled, so curves are smooth.
EYE_SUPERSAMPLE = 4


@dataclass
class QRConfig:
    """Configuration for QR code generation"""

    # Basic settings
    url: str
    size: int = 1024
    border: int = 4

    # Style settings
    style: str = (
        "rounded"  # square, gapped, dots, rounded, bars-vertical, bars-horizontal
    )
    dark_color: str = "#000000"
    light_color: str = "#FFFFFF"
    ec_level: str = "Q"  # L, M, Q, H

    # Eyes (finder patterns): a 7x7 frame ring around a 3x3 ball
    eye_frame: str = "square"  # square, rounded, circle
    eye_ball: str = "square"  # square, rounded, circle
    eye_radius: float = 0.5  # roundness of "rounded" shapes: 0 = square, 1 = fully round
    eye_color: str = ""  # empty = same as dark_color

    # Logo settings
    logo_scale: float = 0.22
    bg_padding: int = 20
    bg_radius: int = 28

    # Output settings
    format: str = "png"  # png, svg
    qr_radius: int = 0  # outer corner radius in px; corners become transparent
    compress_level: int = 6
    quantize_colors: int = 64


class QRGeneratorService:
    """Service for generating QR codes with logos and custom styling"""

    def __init__(self) -> None:
        self._module_drawers = {
            "square": SquareModuleDrawer(),
            "gapped": GappedSquareModuleDrawer(),
            "dots": CircleModuleDrawer(),
            "rounded": RoundedModuleDrawer(),
            "bars-vertical": VerticalBarsDrawer(),
            "bars-horizontal": HorizontalBarsDrawer(),
        }

        self._error_correction_levels = {
            "L": ERROR_CORRECT_L,
            "M": ERROR_CORRECT_M,
            "Q": ERROR_CORRECT_Q,
            "H": ERROR_CORRECT_H,
        }

    async def generate_qr_with_logo(
        self, config: QRConfig, logo_data: Optional[bytes] = None
    ) -> bytes:
        """Generate a PNG QR code; rendering is CPU-bound so it runs off the event loop."""
        try:
            return await asyncio.to_thread(self._render, config, logo_data)
        except ValidationError:
            raise  # the caller's input, not a rendering failure
        except Exception as e:
            raise ValueError(f"QR generation failed: {str(e)}")

    async def generate_svg(
        self, config: QRConfig, logo_data: Optional[bytes] = None
    ) -> bytes:
        """Generate the same code as a vector SVG document."""
        try:
            return await asyncio.to_thread(self._render_svg, config, logo_data)
        except ValidationError:
            raise
        except Exception as e:
            raise ValueError(f"QR generation failed: {str(e)}")

    def _render_svg(self, config: QRConfig, logo_data: Optional[bytes]) -> bytes:
        qr = self._encode(config)
        logo = self._load_logo_from_bytes(logo_data) if logo_data else None
        return render_svg(qr, config, logo).encode("utf-8")

    def _encode(self, config: QRConfig) -> qrcode.QRCode:
        """Fit the payload into the smallest version, or say it can't fit."""
        qr = qrcode.QRCode(
            version=None,
            error_correction=self._error_correction_levels[config.ec_level],
            border=config.border,
        )
        qr.add_data(config.url)
        try:
            qr.make(fit=True)
        except ValueError:
            raise ValidationError(
                "Too much data for a QR code at this error-correction level. "
                "Shorten the text or lower the error correction.",
                field="url",
            )
        return qr

    def _render(self, config: QRConfig, logo_data: Optional[bytes]) -> bytes:
        img = self._make_qr(config)
        if logo_data:
            img = self._compose_with_logo(img, self._load_logo_from_bytes(logo_data), config)
        if config.qr_radius > 0:
            img = self._round_corners(img, config.qr_radius)
        return self._image_to_bytes(self._optimize_image(img, config), config)

    def _make_qr(self, config: QRConfig) -> Image.Image:
        """Create the base QR code with custom styling"""
        qr = self._encode(config)

        # Render at (or just above) the target size and downsample once: even
        # module widths and smooth curves, instead of upscaling 10px modules.
        # Box size must be even: the rounded drawer builds each module from
        # int(box_size / 2) quarters and leaves a 1px seam when it's odd.
        total_modules = qr.modules_count + 2 * config.border
        box = max(10, -(-config.size // total_modules))
        qr.box_size = box + box % 2

        dark_rgb = ImageColor.getcolor(config.dark_color, "RGB")
        light_rgb = ImageColor.getcolor(config.light_color, "RGB")

        img = qr.make_image(
            image_factory=StyledPilImage,
            module_drawer=self._module_drawers.get(config.style, SquareModuleDrawer()),
            color_mask=SolidFillColorMask(back_color=light_rgb, front_color=dark_rgb),
        ).convert("RGBA")

        self._draw_eyes(img, qr, config)

        resized: Image.Image = img.resize(
            (config.size, config.size), resample=Image.Resampling.LANCZOS
        )
        return resized

    def _draw_eyes(self, img: Image.Image, qr: qrcode.QRCode, config: QRConfig) -> None:
        """Replace the three finder patterns with styled eyes."""
        box, border, n = qr.box_size, qr.border, qr.modules_count
        light = ImageColor.getcolor(config.light_color, "RGBA")
        color = ImageColor.getcolor(config.eye_color or config.dark_color, "RGBA")
        mask = self._eye_mask(box, config)

        for mx, my in ((0, 0), (n - 7, 0), (0, n - 7)):
            x, y = (border + mx) * box, (border + my) * box
            # Wipe the library's finder first, or its square corners show
            # around round eyes.
            img.paste(light, (x, y, x + 7 * box, y + 7 * box))
            img.paste(color, (x, y), mask)

    def _eye_mask(self, box: int, config: QRConfig) -> Image.Image:
        """
        Alpha mask for one eye: a ring 1 module wide around a 3x3 ball, keeping
        the 1:1:3:1:1 proportions scanners look for whatever the shape.
        """
        m = box * EYE_SUPERSAMPLE  # one module, supersampled
        r = max(0.0, min(1.0, config.eye_radius))
        mask = Image.new("L", (7 * m, 7 * m), 0)
        draw = ImageDraw.Draw(mask)

        frame_r = r * 3.5 * m
        _fill_shape(draw, config.eye_frame, (0, 0, 7 * m - 1, 7 * m - 1), frame_r, 255)
        # Inner radius shrinks by the ring width so the ring stays even.
        _fill_shape(draw, config.eye_frame, (m, m, 6 * m - 1, 6 * m - 1), max(0.0, frame_r - m), 0)
        _fill_shape(draw, config.eye_ball, (2 * m, 2 * m, 5 * m - 1, 5 * m - 1), r * 1.5 * m, 255)

        return mask.resize((7 * box, 7 * box), resample=Image.Resampling.LANCZOS)

    def _load_logo_from_bytes(self, logo_data: bytes) -> Image.Image:
        """Load logo from bytes data"""
        logo_stream = io.BytesIO(logo_data)
        return Image.open(logo_stream, formats=LOGO_FORMATS).convert("RGBA")

    def _compose_with_logo(
        self, qr_img: Image.Image, logo_img: Image.Image, config: QRConfig
    ) -> Image.Image:
        """Center the logo on a plate in the QR's background color"""
        qr_w, qr_h = qr_img.size

        target_logo_w = int(qr_w * max(0.05, min(config.logo_scale, 0.35)))
        logo_aspect = logo_img.width / logo_img.height
        target_logo_h = int(target_logo_w / logo_aspect)
        logo_resized = logo_img.resize(
            (target_logo_w, target_logo_h), resample=Image.Resampling.LANCZOS
        )

        bg_w = target_logo_w + config.bg_padding * 2
        bg_h = target_logo_h + config.bg_padding * 2
        bg = self._draw_rounded_rect(
            (bg_w, bg_h),
            config.bg_radius,
            config.light_color,
        )

        composed = qr_img.copy()
        center_x = (qr_w - bg_w) // 2
        center_y = (qr_h - bg_h) // 2
        composed.alpha_composite(bg, (center_x, center_y))
        composed.alpha_composite(
            logo_resized, (center_x + config.bg_padding, center_y + config.bg_padding)
        )
        return composed

    def _round_corners(self, img: Image.Image, radius: int) -> Image.Image:
        """Make the corners outside a rounded rectangle transparent"""
        mask = self._draw_rounded_rect(img.size, radius).getchannel("A")
        rounded = img.copy()
        rounded.putalpha(mask)
        return rounded

    def _draw_rounded_rect(
        self,
        size: Tuple[int, int],
        radius: int,
        color: Union[str, Tuple[int, int, int, int]] = "white",
    ) -> Image.Image:
        """Draw a rounded rectangle"""
        width, height = size
        bg = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(bg)
        draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=radius, fill=color)
        return bg

    def _optimize_image(self, img: Image.Image, config: QRConfig) -> Image.Image:
        """Optimize image for file size; keeps alpha only when corners are rounded"""
        keep_alpha = config.qr_radius > 0
        image_to_save = img.convert("RGBA" if keep_alpha else "RGB")

        if config.quantize_colors > 0:
            colors = max(2, min(256, config.quantize_colors))
            image_to_save = image_to_save.quantize(
                colors=colors,
                # MEDIANCUT can't do RGBA; FASTOCTREE can
                method=Image.Quantize.FASTOCTREE if keep_alpha else Image.Quantize.MEDIANCUT,
                dither=Image.Dither.NONE,
            )

        return image_to_save

    def _image_to_bytes(self, img: Image.Image, config: QRConfig) -> bytes:
        """Convert PIL Image to bytes"""
        output_buffer = io.BytesIO()
        img.save(
            output_buffer,
            format="PNG",
            optimize=True,
            compress_level=max(0, min(9, config.compress_level)),
        )
        return output_buffer.getvalue()

    def get_preset_configs(self) -> dict:
        """Get predefined QR styling presets"""
        return {
            "classic": QRConfig(
                url="",
                style="square",
                dark_color="#000000",
                light_color="#FFFFFF",
                eye_frame="square",
                eye_ball="square",
            ),
            "modern": QRConfig(
                url="",
                style="rounded",
                dark_color="#1a1a1a",
                light_color="#FFFFFF",
                eye_frame="rounded",
                eye_ball="rounded",
                eye_radius=0.6,
                bg_radius=32,
            ),
            "dots": QRConfig(
                url="",
                style="dots",
                dark_color="#1d4ed8",
                light_color="#FFFFFF",
                eye_frame="circle",
                eye_ball="circle",
            ),
            "retro": QRConfig(
                url="",
                style="square",
                dark_color="#7c3f12",
                light_color="#f5deb3",
                eye_frame="square",
                eye_ball="rounded",
                eye_radius=0.4,
                bg_radius=8,
                border=3,
            ),
            "dark": QRConfig(
                url="",
                style="rounded",
                dark_color="#ffffff",
                light_color="#04070b",
                eye_frame="rounded",
                eye_ball="circle",
                eye_radius=0.5,
                bg_radius=16,
                border=4,
            ),
            "neon": QRConfig(
                url="",
                style="dots",
                dark_color="#00ff88",
                light_color="#111111",
                eye_frame="rounded",
                eye_ball="rounded",
                eye_radius=0.8,
                eye_color="#ff3d9a",
                bg_radius=20,
                border=4,
            ),
        }


def _fill_shape(
    draw: ImageDraw.ImageDraw,
    shape: str,
    xy: Tuple[int, int, int, int],
    radius: float,
    fill: int,
) -> None:
    if shape == "circle":
        draw.ellipse(xy, fill=fill)
    elif shape == "rounded" and radius >= 1:
        draw.rounded_rectangle(xy, radius=int(radius), fill=fill)
    else:
        draw.rectangle(xy, fill=fill)


# Global service instance
qr_service = QRGeneratorService()
