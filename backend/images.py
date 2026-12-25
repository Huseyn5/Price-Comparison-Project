"""Make every store's pictures look alike: trimmed, centred on a white square, small WebP files."""
import hashlib
import io

from PIL import Image, ImageChops, ImageOps

import config

SIZES = (320, 800)
Image.MAX_IMAGE_PIXELS = 60_000_000  # refuse absurdly large files


def normalise(data):
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGBA")
    flat = Image.new("RGBA", image.size, "white")
    flat.alpha_composite(image)
    flat = flat.convert("RGB")
    # Trim borders that are white or nearly white.
    difference = ImageChops.difference(flat, Image.new("RGB", flat.size, "white")).convert("L")
    box = difference.point(lambda v: 255 if v > 12 else 0).getbbox()
    if not box:
        raise ValueError("blank picture")
    flat = flat.crop(box)
    if max(flat.size) < 60:
        raise ValueError("picture too small")
    side = round(max(flat.size) * 1.1)
    square = Image.new("RGB", (side, side), "white")
    square.paste(flat, ((side - flat.width) // 2, (side - flat.height) // 2))
    return square


def save(source, data):
    """Write both sizes and return the key used in their file names."""
    square = normalise(data)
    key = hashlib.sha1(source.encode()).hexdigest()[:20]
    config.IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    for size in SIZES:
        copy = square.copy()
        copy.thumbnail((size, size), Image.LANCZOS)
        copy.save(config.IMAGE_DIR / f"{key}-{size}.webp", "WEBP", quality=82)
    return key
