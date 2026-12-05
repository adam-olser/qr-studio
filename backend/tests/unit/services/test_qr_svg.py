"""SVG renderer: well-formed output, geometry that matches the PNG renderer."""

import base64
import io
import xml.etree.ElementTree as ET

import pytest
from PIL import Image

from app.core.exceptions import ValidationError
from app.services.qr_generator import QRConfig, QRGeneratorService

SVG = "{http://www.w3.org/2000/svg}"
STYLES = ["square", "rounded", "dots", "gapped", "bars-vertical", "bars-horizontal"]
FINDER_DARK_MODULES = 33  # dark modules in one finder: 49 minus its 16 light-ring modules


@pytest.fixture
def service() -> QRGeneratorService:
    return QRGeneratorService()


def render(service: QRGeneratorService, logo: bytes = None, **kw) -> ET.Element:
    config = QRConfig(url="https://example.com/menu?table=12", format="svg", **kw)
    return ET.fromstring(service._render_svg(config, logo))


def paths(root: ET.Element):
    return root.findall(f".//{SVG}path")


@pytest.mark.parametrize("style", STYLES)
def test_every_style_is_well_formed_and_leaves_finders_to_the_eyes(service, style):
    config = QRConfig(url="https://example.com/menu?table=12", format="svg", style=style, size=640)
    qr = service._encode(config)
    root = ET.fromstring(service._render_svg(config, None))

    assert root.tag == f"{SVG}svg"
    assert (root.get("width"), root.get("viewBox")) == ("640", "0 0 640 640")

    modules, eyes = paths(root)
    dark = sum(map(sum, qr.modules))
    # One subpath per drawn module; the three finders are drawn as eyes instead
    assert modules.get("d").count("M") == dark - 3 * FINDER_DARK_MODULES
    # Frame outer + frame inner + ball, for each of three eyes
    assert eyes.get("d").count("M") == 9
    assert eyes.get("fill-rule") == "evenodd"


def test_eye_color_and_colors_are_applied(service):
    root = render(service, dark_color="#112233", light_color="#eeeeee", eye_color="#ff0000")
    modules, eyes = paths(root)
    assert (modules.get("fill"), eyes.get("fill")) == ("#112233", "#ff0000")
    assert root.find(f"{SVG}rect").get("fill") == "#eeeeee"


def test_eyes_default_to_the_foreground_color(service):
    assert paths(render(service, dark_color="#112233"))[1].get("fill") == "#112233"


def test_corner_radius_rounds_the_background_only(service):
    assert render(service, size=400, qr_radius=40).find(f"{SVG}rect").get("rx") == "40"


def test_logo_is_reencoded_as_a_plain_png_and_nothing_else_is_embedded(service):
    buf = io.BytesIO()
    Image.new("RGBA", (300, 200), (255, 0, 0, 255)).save(buf, "PNG")
    root = render(service, logo=buf.getvalue(), size=600, ec_level="H")

    image = root.find(f"{SVG}image")
    href = image.get("href")
    assert href.startswith("data:image/png;base64,")
    assert Image.open(io.BytesIO(base64.b64decode(href.split(",", 1)[1]))).format == "PNG"
    assert root.find(f".//{SVG}script") is None
    # The plate sits under the logo, in the background color
    assert len(root.findall(f"{SVG}rect")) == 2


def test_no_logo_means_no_image(service):
    assert render(service).find(f"{SVG}image") is None


def test_too_much_data_is_a_validation_error(service):
    config = QRConfig(url="https://example.com/" + "a" * 1500, ec_level="H", format="svg")
    with pytest.raises(ValidationError):
        service._render_svg(config, None)
