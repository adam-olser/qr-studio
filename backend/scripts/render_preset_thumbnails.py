"""Render one thumbnail per preset into frontend/public/presets/ (run from backend/).

The thumbnails are static assets served by Pages. Re-run this after changing a preset
(tests/unit/test_preset_thumbnails.py fails when they drift).
"""
import asyncio
from dataclasses import replace
from pathlib import Path

from app.services.qr_generator import QRGeneratorService

OUT = Path(__file__).resolve().parents[2] / "frontend" / "public" / "presets"


async def render(service: QRGeneratorService) -> dict[str, bytes]:
    return {
        name: await service.generate_qr_with_logo(
            replace(cfg, url="https://example.com", size=240, quantize_colors=0)
        )
        for name, cfg in service.get_preset_configs().items()
    }


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.png"):
        old.unlink()
    for name, png in asyncio.run(render(QRGeneratorService())).items():
        (OUT / f"{name}.png").write_bytes(png)
        print("wrote", name)
