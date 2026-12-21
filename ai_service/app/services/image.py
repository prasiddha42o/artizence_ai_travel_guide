import io

from PIL import Image, ImageOps, UnidentifiedImageError

from ..errors import ServiceError

MAX_SIDE = 1024
GPS_IFD = 0x8825


def _to_degrees(value, ref):
    degrees, minutes, seconds = (float(part) for part in value)
    result = degrees + minutes / 60 + seconds / 3600
    return -result if ref in ("S", "W") else result


def read_gps(image):
    """Return (lat, lng) from EXIF if the photo has GPS data, else None."""
    try:
        gps = image.getexif().get_ifd(GPS_IFD)
        if not gps or 2 not in gps or 4 not in gps:
            return None
        lat = _to_degrees(gps[2], gps.get(1, "N"))
        lng = _to_degrees(gps[4], gps.get(3, "E"))
    except (TypeError, ValueError, ZeroDivisionError, KeyError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    return lat, lng


def preprocess(data):
    """Resize the longest side to 1024px, fix rotation, return (jpeg_bytes, gps)."""
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError):
        raise ServiceError("invalid_image", "The file is not a readable image.", 400)

    gps = read_gps(image)
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((MAX_SIDE, MAX_SIDE))

    output = io.BytesIO()
    image.save(output, format="JPEG", quality=85)
    return output.getvalue(), gps
