"""What a photo or video says about itself: its place and its capture time, for the Mission Planner's import
(services/missions.py). Only reads; nothing here moves or changes a file."""

import logging
import os
from datetime import datetime

from PIL import Image
from PIL.ExifTags import GPSTAGS, IFD

from util.logutil import warn_once

log = logging.getLogger(__name__)


def _dms_to_deg(dms, ref):
    try:
        deg = float(dms[0]) + float(dms[1]) / 60 + float(dms[2]) / 3600
    except (TypeError, ValueError, IndexError, ZeroDivisionError):
        return None
    if str(ref or "").upper() in ("S", "W"):
        deg = -deg
    return deg


def read_exif_gps_time(path):
    """(lat, lon, taken_at) from a photo's EXIF; each is None when absent or unreadable. taken_at is a datetime."""
    lat = lon = taken_at = None
    try:
        with Image.open(path) as img:
            exif = img.getexif()
            raw_dt = exif.get(306)  # DateTime
            if not raw_dt:
                try:
                    exif_ifd = exif.get_ifd(IFD.Exif)
                    raw_dt = exif_ifd.get(36867) or exif_ifd.get(
                        36868
                    )  # DateTimeOriginal / DateTimeDigitized
                except (KeyError, AttributeError, ValueError):
                    raw_dt = None
            if raw_dt:
                try:
                    taken_at = datetime.strptime(str(raw_dt), "%Y:%m:%d %H:%M:%S")
                except ValueError:
                    taken_at = None
            try:
                gps_ifd = exif.get_ifd(IFD.GPSInfo)
            except (KeyError, AttributeError, ValueError):
                gps_ifd = None
            if gps_ifd:
                gps = {GPSTAGS.get(k, k): v for k, v in gps_ifd.items()}
                lat_dms, lat_ref = gps.get("GPSLatitude"), gps.get("GPSLatitudeRef")
                lon_dms, lon_ref = gps.get("GPSLongitude"), gps.get("GPSLongitudeRef")
                if lat_dms and lat_ref:
                    lat = _dms_to_deg(lat_dms, lat_ref)
                if lon_dms and lon_ref:
                    lon = _dms_to_deg(lon_dms, lon_ref)
    except Exception as e:  # a corrupt or unsupported image must not fail the whole scan
        warn_once(log, "missions exif read", e)
    return lat, lon, taken_at


def video_taken_at(path):
    """Best-effort capture time for a video: its own file-modified date (no video-metadata library is a project
    dependency, so this is the only date available without adding one; see services/missions.py)."""
    try:
        return datetime.fromtimestamp(os.path.getmtime(path))
    except OSError:
        return None
