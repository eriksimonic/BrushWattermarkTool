"""Colour management: photos are edited and saved as sRGB."""

import io
from typing import Optional

from PIL import Image, ImageCms

_COLOR_SPACE_TAG = 0xA001
_EXIF_IFD = 0x8769
_SRGB = 1


def convert_to_srgb(image: Image.Image) -> Optional[Image.Image]:
    """Return an sRGB copy of an RGB image with another embedded profile.

    None means nothing was converted: no profile, already sRGB, not RGB, or a
    profile that can't be read.
    """
    profile_bytes = image.info.get("icc_profile")
    if not profile_bytes or image.mode != "RGB":
        return None
    try:
        source = ImageCms.ImageCmsProfile(io.BytesIO(profile_bytes))
        if "srgb" in ImageCms.getProfileDescription(source).lower():
            return None
        return ImageCms.profileToProfile(
            image,
            source,
            ImageCms.createProfile("sRGB"),
            renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,
            outputMode="RGB",
            flags=ImageCms.Flags.BLACKPOINTCOMPENSATION,
        )
    except (ImageCms.PyCMSError, OSError, TypeError, ValueError):
        return None


def srgb_profile_bytes() -> bytes:
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def mark_exif_srgb(exif_bytes: bytes) -> bytes:
    """Set the EXIF ColorSpace tag to sRGB, keeping everything else."""
    if not exif_bytes:
        return exif_bytes
    exif = Image.Exif()
    exif.load(exif_bytes)
    ifd = exif.get_ifd(_EXIF_IFD)
    if _COLOR_SPACE_TAG not in ifd:
        return exif_bytes
    ifd[_COLOR_SPACE_TAG] = _SRGB
    return exif.tobytes()
