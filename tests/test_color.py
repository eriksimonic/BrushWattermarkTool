import io
from pathlib import Path

import pytest
from PIL import Image, ImageCms

from brush_watermark.models import Settings
from brush_watermark.services.color import convert_to_srgb, mark_exif_srgb
from brush_watermark.services.document import Document


def _wide_profile() -> bytes:
    """An sRGB profile with red and green colorants swapped: any conversion is easy to see."""
    data = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    count = int.from_bytes(data[128:132], "big")
    entries = {bytes(data[132 + 12 * i : 136 + 12 * i]): 132 + 12 * i for i in range(count)}
    red, green = entries[b"rXYZ"], entries[b"gXYZ"]
    data[red + 4 : red + 12], data[green + 4 : green + 12] = data[green + 4 : green + 12], data[red + 4 : red + 12]
    desc = entries[b"desc"]
    offset, size = (int.from_bytes(data[desc + k : desc + k + 4], "big") for k in (4, 8))
    text = bytes(data[offset : offset + size])
    data[offset : offset + size] = text.replace("sRGB".encode("utf-16-be"), "wide".encode("utf-16-be"))
    return bytes(data)


def _save(path: Path, profile: bytes | None, exif: Image.Exif | None = None) -> Path:
    kwargs = {"icc_profile": profile} if profile else {}
    if exif is not None:
        kwargs["exif"] = exif
    Image.new("RGB", (64, 48), (200, 60, 40)).save(path, quality=100, subsampling=0, **kwargs)
    return path


def test_other_colour_space_is_converted_to_srgb(tmp_path):
    exif = Image.Exif()
    exif[271] = "NIKON"
    exif.get_ifd(0x8769)[0xA001] = 65535
    exif.get_ifd(0x8769)[0x8827] = 400
    doc = Document(_save(tmp_path / "wide.jpg", _wide_profile(), exif), Settings())
    r, g, b = doc.original.getpixel((10, 10))
    assert (r, g, b) == pytest.approx((60, 200, 40), abs=4)

    out = tmp_path / "out.jpg"
    doc.original.save(out, exif=doc.exif_bytes, icc_profile=doc.icc_profile)
    with Image.open(out) as saved:
        profile = ImageCms.ImageCmsProfile(io.BytesIO(saved.info["icc_profile"]))
        assert "srgb" in ImageCms.getProfileDescription(profile).lower()
        assert saved.getexif()[271] == "NIKON"
        assert saved.getexif().get_ifd(0x8769)[0xA001] == 1
        assert saved.getexif().get_ifd(0x8769)[0x8827] == 400


@pytest.mark.parametrize("profile", [None, b"not a profile"])
def test_missing_or_broken_profile_leaves_pixels_alone(tmp_path, profile):
    path = _save(tmp_path / "plain.jpg", profile)
    doc = Document(path, Settings())
    with Image.open(path) as opened:
        assert doc.original.tobytes() == opened.convert("RGB").tobytes()


def test_srgb_is_not_converted(tmp_path):
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    with Image.open(_save(tmp_path / "srgb.jpg", profile)) as opened:
        assert convert_to_srgb(opened) is None


def test_mark_exif_srgb_without_exif():
    assert mark_exif_srgb(b"") == b""
