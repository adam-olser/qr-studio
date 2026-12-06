"""
QR Code Generation API Endpoints
"""

import io
import logging
from dataclasses import asdict, replace
from typing import Optional, Dict, Any
from fastapi import APIRouter, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask
from pydantic import BaseModel, Field, ValidationInfo, field_validator

from ..services.qr_generator import EYE_SHAPES, QRConfig, qr_service
from ..core.config import settings
from ..core.exceptions import (
    BadRequestException,
    ValidationException,
    FileUploadException,
    FileProcessingError,
    QRGenerationException,
    ValidationError,
)
from ..core.validators import (
    validate_url,
    validate_color,
    validate_file_upload,
    validate_qr_size,
    validate_border,
    validate_float_range,
    validate_enum_choice,
)
from ..core.security import sanitize_input, FileUploadSecurity
from ..core.cache import qr_cache
from ..core.webhook_lab import emit


router = APIRouter(tags=["qr"])
logger = logging.getLogger(__name__)


class QRGenerationRequest(BaseModel):
    """Request model for QR generation with comprehensive validation"""

    url: str = Field(
        ..., description="URL or text to encode in QR code", max_length=2000
    )
    size: int = Field(
        1024,
        description="QR code size in pixels",
        ge=settings.MIN_QR_SIZE,
        le=settings.MAX_QR_SIZE,
    )
    border: int = Field(4, description="Border size in modules", ge=0, le=20)
    style: str = Field("rounded", description="QR module style")
    dark_color: str = Field("#000000", description="Foreground color (hex format)")
    light_color: str = Field("#FFFFFF", description="Background color (hex format)")
    ec_level: str = Field("Q", description="Error correction level")
    eye_frame: str = Field("square", description="Shape of the eyes' outer ring")
    eye_ball: str = Field("square", description="Shape of the eyes' inner ball")
    eye_radius: float = Field(
        0.5, description="Roundness of 'rounded' eye shapes, 0-1", ge=0.0, le=1.0
    )
    eye_color: str = Field("", description="Eye color (hex); empty = dark_color")
    logo_scale: float = Field(0.22, description="Logo scale factor", ge=0.1, le=0.5)
    bg_padding: int = Field(20, description="Background padding", ge=0, le=100)
    bg_radius: int = Field(28, description="Background corner radius", ge=0, le=100)
    qr_radius: int = Field(0, description="Outer corner radius in px", ge=0, le=100)
    compress_level: int = Field(6, description="PNG compression level", ge=0, le=9)
    format: str = Field("png", description="Output format: png or svg")
    quantize_colors: int = Field(64, description="Color quantization", ge=2, le=256)

    @field_validator("url")
    @classmethod
    def validate_url_field(cls, v: str) -> str:
        # The payload becomes pixels, never HTML: entity-escaping here would
        # turn '&' into '&amp;' inside the code and break query strings.
        sanitized_url = sanitize_input(v, max_length=2000, allow_html=True)
        is_valid, error, warning = validate_url(sanitized_url)
        if not is_valid:
            raise ValueError(error)
        return sanitized_url

    @field_validator("style")
    @classmethod
    def validate_style_field(cls, v: str) -> str:
        valid_styles = [
            "square",
            "gapped",
            "dots",
            "rounded",
            "bars-vertical",
            "bars-horizontal",
        ]
        return validate_enum_choice(v, "style", valid_styles)

    @field_validator("format")
    @classmethod
    def validate_format_field(cls, v: str) -> str:
        return validate_enum_choice(v, "format", ["png", "svg"])

    @field_validator("ec_level")
    @classmethod
    def validate_ec_level_field(cls, v: str) -> str:
        return validate_enum_choice(v, "ec_level", ["L", "M", "Q", "H"])

    @field_validator("eye_frame", "eye_ball")
    @classmethod
    def validate_eye_shape_field(cls, v: str, info: ValidationInfo) -> str:
        return validate_enum_choice(v, str(info.field_name), list(EYE_SHAPES))

    @field_validator("eye_color")
    @classmethod
    def validate_eye_color(cls, v: str) -> str:
        return validate_color(v, "eye_color") if v else ""

    @field_validator("dark_color")
    @classmethod
    def validate_dark_color(cls, v: str) -> str:
        return validate_color(v, "dark_color")

    @field_validator("light_color")
    @classmethod
    def validate_light_color(cls, v: str) -> str:
        return validate_color(v, "light_color")


class QRGenerationResponse(BaseModel):
    """Response model for QR generation"""

    message: str
    size: int
    format: str = "PNG"


def _report_failure(exc: Exception, request: QRGenerationRequest) -> None:
    """Our failures only, and only the class: the message can echo the encoded URL."""
    emit("qr.failed", {"error": type(exc).__name__, "style": request.style, "size": request.size})


async def generate_qr(
    request: QRGenerationRequest,
    logo: Optional[UploadFile] = File(None),
    preview: bool = False,
) -> StreamingResponse:
    """
    Generate a QR code with optional logo overlay.

    Not a route itself: POST /generate-form is the one endpoint, because a
    request body plus a file upload cannot both be a JSON body.

    Returns the QR code as a PNG image stream.

    Raises:
        BadRequestException: Invalid request parameters
        FileUploadException: Logo file validation failed
        QRGenerationException: QR code generation failed
    """
    logger.info(
        f"QR generation request: {request.url[:50]}{'...' if len(request.url) > 50 else ''}"
    )

    try:
        # Validate and process logo file if provided
        logo_data = None
        if logo:
            if not logo.filename:
                raise FileUploadException("Logo file must have a filename")

            if not logo.content_type:
                raise FileUploadException("Logo file content type is required")

            # Sanitize filename
            safe_filename = FileUploadSecurity.validate_filename(logo.filename)
            logger.debug(f"Processing logo file: {safe_filename} ({logo.content_type})")

            # Read file content
            logo_content = await logo.read()

            # Security scan
            if not FileUploadSecurity.scan_file_content(logo_content, safe_filename):
                raise FileUploadException(
                    "File failed security scan", details={"filename": safe_filename}
                )

            # Validate file
            validate_file_upload(logo_content, safe_filename, logo.content_type)
            logo_data = logo_content

        # Create QR configuration
        config = QRConfig(**request.model_dump())

        # Check cache first
        logo_hash = None
        if logo_data:
            logo_hash = qr_cache.generate_logo_hash(logo_data)

        config_dict = asdict(config)
        cached_qr = await qr_cache.get_qr_code(config_dict, logo_hash)
        cache_hit = bool(cached_qr)
        cache_task = None

        if cached_qr:
            logger.info(f"QR code served from cache, size: {len(cached_qr)} bytes")
            qr_bytes = cached_qr
        else:
            # Generate QR code
            logger.debug("Starting QR code generation")
            render = (
                qr_service.generate_svg
                if config.format == "svg"
                else qr_service.generate_qr_with_logo
            )
            qr_bytes = await render(config, logo_data)

            if not qr_bytes:
                raise QRGenerationException("QR code generation returned empty result")

            # Cache the result
            # After the response is on its way: the caller never waits on Redis
            # Previews are one-offs (every slider tick is a new config): reading the
            # cache is free, but storing them only fills Redis with entries nobody reuses.
            if not preview:
                cache_task = BackgroundTask(
                    qr_cache.set_qr_code, config_dict, qr_bytes, logo_hash
                )
            logger.info(f"QR code generated, size: {len(qr_bytes)} bytes")

        # Metadata only: the encoded URL is user data and never leaves this service
        emit(
            "qr.generated",
            {
                "style": request.style,
                "size": request.size,
                "has_logo": logo_data is not None,
                "cache_hit": cache_hit,
            },
        )

        # Return as streaming response
        return StreamingResponse(
            io.BytesIO(qr_bytes),
            media_type="image/svg+xml" if config.format == "svg" else "image/png",
            background=cache_task,
            headers={
                "Content-Disposition": f"attachment; filename=qr_code_{request.size}x{request.size}.{config.format}",
                "Cache-Control": "no-cache, no-store, must-revalidate",
                "Pragma": "no-cache",
                "Expires": "0",
            },
        )

    except QRGenerationException as e:
        _report_failure(e, request)
        raise
    except (BadRequestException, FileUploadException, ValidationError):
        # The caller's mistake, not ours: re-raise without reporting
        raise
    except FileProcessingError as e:
        # Convert FileProcessingError to FileUploadException (400 status)
        raise FileUploadException(str(e), details=e.details)
    except Exception as e:
        logger.error(f"Unexpected error in QR generation: {str(e)}", exc_info=True)
        _report_failure(e, request)
        raise QRGenerationException(f"Failed to generate QR code: {str(e)}")


@router.post("/generate-form", response_class=StreamingResponse)
async def generate_qr_form(
    url: str = Form(...),
    size: int = Form(1024),
    border: int = Form(4),
    style: str = Form("rounded"),
    dark_color: str = Form("#000000"),
    light_color: str = Form("#FFFFFF"),
    ec_level: str = Form("Q"),
    eye_frame: str = Form("square"),
    eye_ball: str = Form("square"),
    eye_radius: float = Form(0.5),
    eye_color: str = Form(""),
    logo_scale: float = Form(0.22),
    bg_padding: int = Form(20),
    bg_radius: int = Form(28),
    qr_radius: int = Form(0),
    compress_level: int = Form(6),
    format: str = Form("png"),
    quantize_colors: int = Form(64),
    preview: bool = Form(False),
    logo: Optional[UploadFile] = File(None),
) -> StreamingResponse:
    """
    Generate a QR code using form data (alternative endpoint for form submissions)
    """
    # Create request object from form data
    request = QRGenerationRequest(
        url=url,
        size=size,
        border=border,
        style=style,
        dark_color=dark_color,
        light_color=light_color,
        ec_level=ec_level,
        eye_frame=eye_frame,
        eye_ball=eye_ball,
        eye_radius=eye_radius,
        eye_color=eye_color,
        logo_scale=logo_scale,
        bg_padding=bg_padding,
        bg_radius=bg_radius,
        qr_radius=qr_radius,
        compress_level=compress_level,
        quantize_colors=quantize_colors,
        format=format,
    )

    # Use the main generation function
    return await generate_qr(request, logo, preview)


@router.get("/presets")
async def get_presets() -> dict[str, dict[str, Any]]:
    """
    Get available QR styling presets
    """
    try:
        # Check cache first
        cached_presets = await qr_cache.get_presets()
        if cached_presets:
            logger.debug("Presets served from cache")
            return cached_presets["presets"]  # type: ignore

        # Generate presets
        presets = qr_service.get_preset_configs()

        # Convert to serializable format
        preset_data = {}
        for name, config in presets.items():
            preset_data[name] = {
                "name": name.title(),
                "description": f"{name.title()} QR code style",
                "config": {
                    "style": config.style,
                    "dark_color": config.dark_color,
                    "light_color": config.light_color,
                    "eye_frame": config.eye_frame,
                    "eye_ball": config.eye_ball,
                    "eye_radius": config.eye_radius,
                    "eye_color": config.eye_color,
                    "bg_radius": config.bg_radius,
                    "border": config.border,
                },
            }

        # Cache the result
        await qr_cache.set_presets(preset_data)
        logger.debug("Presets generated and cached")

        return preset_data

    except Exception as e:
        logger.error(f"Failed to get presets: {str(e)}", exc_info=True)
        raise QRGenerationException(f"Failed to get presets: {str(e)}")


_thumbnails: Dict[str, bytes] = {}  # presets are static, so render each once per process


@router.get("/presets/{name}/thumbnail", response_class=StreamingResponse)
async def get_preset_thumbnail(name: str) -> StreamingResponse:
    """A small rendering of a preset, so the UI can show what it looks like."""
    preset = qr_service.get_preset_configs().get(name)
    if preset is None:
        raise BadRequestException(f"Unknown preset: {name}")
    if name not in _thumbnails:
        _thumbnails[name] = await qr_service.generate_qr_with_logo(
            replace(preset, url="https://example.com", size=240, quantize_colors=0)
        )
    return StreamingResponse(
        io.BytesIO(_thumbnails[name]),
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/styles")
async def get_available_styles() -> dict[str, Any]:
    """
    Get available QR styles and options
    """
    return {
        "styles": [
            "square",
            "gapped",
            "dots",
            "rounded",
            "bars-vertical",
            "bars-horizontal",
        ],
        "eye_shapes": list(EYE_SHAPES),
        "error_correction_levels": ["L", "M", "Q", "H"],
        "size_limits": {"min": settings.MIN_QR_SIZE, "max": settings.MAX_QR_SIZE},
        "file_limits": {
            "max_size_mb": settings.MAX_FILE_SIZE / (1024 * 1024),
            "allowed_types": settings.ALLOWED_IMAGE_TYPES,
        },
    }


@router.get("/validate-url")
async def validate_url_endpoint(url: str) -> dict[str, Any]:
    """
    Validate a URL for QR code generation

    Args:
        url: URL to validate

    Returns:
        Validation result with status, warnings, and suggestions
    """
    logger.debug(f"Validating URL: {url[:100]}{'...' if len(url) > 100 else ''}")

    try:
        # Check cache first
        cached_validation = await qr_cache.get_url_validation(url)
        if cached_validation:
            logger.debug("URL validation served from cache")
            return {k: v for k, v in cached_validation.items() if k != "cached_at"}

        # Perform validation
        is_valid, error_message, warning_message = validate_url(url)

        result = {
            "valid": is_valid,
            "url": url.strip() if url else "",
            "length": len(url) if url else 0,
            "max_length": 2000,
        }

        if error_message:
            result["error"] = error_message

        if warning_message:
            result["warning"] = warning_message

        # Add suggestions for common issues
        if not is_valid and url:
            suggestions = []

            # Suggest adding protocol
            if not any(
                url.lower().startswith(p)
                for p in ["http://", "https://", "mailto:", "tel:"]
            ):
                if "." in url and not url.startswith("www."):
                    suggestions.append(f"https://{url}")
                elif url.startswith("www."):
                    suggestions.append(f"https://{url}")

            if suggestions:
                result["suggestions"] = suggestions

        # Cache the result
        await qr_cache.set_url_validation(url, result)

        logger.debug(f"URL validation result: {result['valid']}")
        return result

    except Exception as e:
        logger.error(f"Error validating URL: {str(e)}", exc_info=True)
        return {
            "valid": False,
            "error": "Failed to validate URL",
            "url": url if url else "",
        }
