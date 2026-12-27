"""The logo of a tournament: ``logo.png`` (or .jpg) in the tournament folder, for the printouts and prize slides."""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

LOGO_FILE = "logo.png"                                   # an uploaded logo is always stored under this name
LOGO_FILES = (LOGO_FILE, "logo.jpg", "logo.jpeg")        # looked for in this order
MAX_UPLOAD = 20 * 1024 * 1024
STORED_SIZE = 1600                                       # pixels, longer side
PRINTED_SIZE = 800


class LogoError(Exception):
    pass


@dataclass
class Logo:
    png: bytes
    width: int
    height: int

    def fit(self, max_width: float, max_height: float) -> tuple[float, float]:
        """The largest size with the logo's proportions inside this box."""
        scale = min(max_width / self.width, max_height / self.height)
        return self.width * scale, self.height * scale

    def file(self) -> io.BytesIO:
        return io.BytesIO(self.png)


def logo_path(directory: Path) -> Path | None:
    return next((p for p in (Path(directory) / name for name in LOGO_FILES) if p.is_file()), None)


def _convert(data: bytes, size: int) -> Logo:
    """Any PNG or JPG as an upright PNG with transparency, at most ``size`` pixels wide and high."""
    from PIL import Image, ImageOps
    try:
        with Image.open(io.BytesIO(data), formats=("PNG", "JPEG")) as image:
            image = ImageOps.exif_transpose(image).convert("RGBA")
        image.thumbnail((size, size))
        out = io.BytesIO()
        image.save(out, "PNG")
    except Exception as e:                       # noqa: BLE001 - Pillow raises many kinds for broken files
        raise LogoError(f"not a readable PNG or JPG picture ({e})") from None
    return Logo(out.getvalue(), image.width, image.height)


def convert_upload(data: bytes) -> bytes:
    """The PNG to store for an uploaded picture. Raises LogoError."""
    if len(data) > MAX_UPLOAD:
        raise LogoError(f"the file is larger than {MAX_UPLOAD // 1024 // 1024} MB")
    return _convert(data, STORED_SIZE).png


def load_logo(directory: Path) -> Logo | None:
    """The logo for the PDFs, or None. A broken file must not stop the printing, so it counts as no logo."""
    path = logo_path(directory)
    if path is None:
        return None
    try:
        return _convert(path.read_bytes(), PRINTED_SIZE)
    except (LogoError, OSError):
        return None
