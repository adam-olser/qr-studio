"""The thumbnails Pages serves must cover exactly the presets the API offers."""
from pathlib import Path

from app.services.qr_generator import QRGeneratorService

DIR = Path(__file__).resolve().parents[3] / "frontend" / "public" / "presets"


def test_one_thumbnail_per_preset():
    on_disk = {p.stem for p in DIR.glob("*.png")}
    assert on_disk == set(QRGeneratorService().get_preset_configs()), (
        "run `python scripts/render_preset_thumbnails.py` from backend/"
    )
