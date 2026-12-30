"""Distance on the Earth: the one rule, for the services and the settings helpers."""

import math


def km_apart(one, two):
    """Return the distance in kilometres between two (latitude, longitude) points (haversine)."""
    lat1, lon1, lat2, lon2 = (math.radians(float(v)) for v in (*one, *two))
    a = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6371.0 * math.asin(min(1.0, math.sqrt(a)))
