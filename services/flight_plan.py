"""Plan a flight ahead of time: waypoints, the rules, splitting and the report.

R-MSN-09, 11 to 21 and 25 (CL-037). Everything here works in feet, miles and mph; metres exist only
in `flight_kmz.py`, when the file is written. Nothing here talks to a drone.

A waypoint is a dict: lat, lon, height_ft, speed_mph, heading, turn, tilt_deg, action, stay_s.
A heading is {"mode": "follow"}, {"mode": "angle", "angle": -180..180} or {"mode": "poi", "poi": n}.
A flight is a dict: drone, waypoints, pois (points of interest), end_action, signal_lost, speed_mph.
"""

import copy
import math

from services.drone_model import DRONES, MAVIC
from util.geo import km_apart

MAX_WAYPOINTS = 50  # the plan's own limit (DJI gives none); a longer path is split into flights
MAX_SPEED_MPH = 33
# The file holds a speed to a tenth of a metre a second, so a slower speed would be written as 0.
MIN_SPEED_MPH = 0.2
MIN_GAP_FEET = 2
# DJI's longest leg is 1,999 m, measured in a straight line (the climb counts as well as the ground).
MAX_GAP_FEET = 6558
MIN_WAYPOINTS = 2  # DJI flies no mission of fewer
MAX_STAY_S = 51 * 60  # the Mavic 4 Pro's longest flight; no stay can outlast the battery
HEIGHT_WARNING_FEET = 400
MAX_HEIGHT_FEET = 1640  # 500 m above take-off, the highest altitude limit DJI Fly allows
MIN_TILT_DEG = -90  # the camera straight down
MAX_TILT_DEG = 70  # the most the Mavic 4 Pro's camera tilts up
FEET_PER_METRE = 1 / 0.3048
MPH_PER_METRE_PER_SECOND = 2.236936
FEET_PER_MILE = 5280

HEADING_MODES = ("follow", "angle", "poi")
TURNS = ("stop", "curve")
ACTIONS = ("take_photo", "start_recording", "stop_recording")
END_ACTIONS = ("go_home", "land", "hover", "first_point")
SIGNAL_LOST_CHOICES = ("continue", "go_back")

_CHANGEABLE = (
    "lat",
    "lon",
    "height_ft",
    "speed_mph",
    "heading",
    "turn",
    "tilt_deg",
    "action",
    "stay_s",
)


def ft_to_m(feet):
    """Return `feet` as metres (only the file uses this)."""
    return feet * 0.3048


def mph_to_ms(mph):
    """Return `mph` as metres a second (only the file uses this)."""
    return mph * 0.44704


def new_waypoint(
    lat,
    lon,
    height_ft=100,
    speed_mph=15,
    heading=None,
    turn="stop",
    tilt_deg=0,
    action=None,
    stay_s=0,
):
    """Return a waypoint. Nothing is checked here: `check_waypoint` does that."""
    return {
        "lat": lat,
        "lon": lon,
        "height_ft": height_ft,
        "speed_mph": speed_mph,
        "heading": heading if heading is not None else {"mode": "follow"},
        "turn": turn,
        "tilt_deg": tilt_deg,
        "action": action,
        "stay_s": stay_s,
    }


def new_flight(drone=MAVIC):
    """Return an empty flight for `drone`, or raise ValueError for a drone that is not listed."""
    if drone not in DRONES:
        raise ValueError(f"{drone} is not a drone this planner knows.")
    return {
        "drone": drone,
        "waypoints": [],
        "pois": [],
        "end_action": "go_home",
        "signal_lost": "go_back",
        "speed_mph": 15,
    }


def add_poi(flight, lat, lon, height_ft=100):
    """Add a point of interest to the flight and return its number."""
    flight["pois"].append({"lat": lat, "lon": lon, "height_ft": height_ft})
    return len(flight["pois"]) - 1


def add_action(waypoint, action):
    """Give the waypoint a camera action; a second one is refused with ValueError."""
    if action not in ACTIONS:
        raise ValueError(f"{action} is not a camera action.")
    if waypoint.get("action"):
        raise ValueError("A waypoint carries at most one camera action.")
    waypoint["action"] = action
    return waypoint


def _number(value):
    """True for a real, finite number (not a flag, not infinity, not "not a number")."""
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:  # a whole number too large for a float
        return False


def is_position(point):
    """True when the point has a valid latitude and longitude."""
    lat, lon = point.get("lat"), point.get("lon")
    return _number(lat) and _number(lon) and -90 <= lat <= 90 and -180 <= lon <= 180


def check_speed(speed_mph):
    """Return the problem with a speed, or None when it is from 0.2 to 33 mph."""
    if not _number(speed_mph) or not MIN_SPEED_MPH <= speed_mph <= MAX_SPEED_MPH:
        return f"A speed must be from {MIN_SPEED_MPH} to {MAX_SPEED_MPH} mph."
    return None


def check_waypoint(waypoint):
    """Return a list of problems with one waypoint (empty when it is fine)."""
    problems = []
    if not is_position(waypoint):
        problems.append("The position is not a valid latitude and longitude.")
    height = waypoint.get("height_ft")
    if not (_number(height) and 0 <= height <= MAX_HEIGHT_FEET):
        problems.append(f"The height must be from 0 to {MAX_HEIGHT_FEET:,} feet above take-off.")
    speed_problem = check_speed(waypoint.get("speed_mph"))
    if speed_problem:
        problems.append(speed_problem)
    heading = waypoint.get("heading") or {}
    mode = heading.get("mode")
    if mode not in HEADING_MODES:
        problems.append("The heading must be follow the path, a set angle or face a point.")
    elif (mode == "angle" or "angle" in heading) and not (
        _number(heading.get("angle")) and -180 <= heading["angle"] <= 180
    ):
        problems.append("A set angle must be from -180 to 180 degrees.")
    elif mode == "poi" and not (
        isinstance(heading.get("poi"), int) and not isinstance(heading.get("poi"), bool)
    ):
        problems.append("Facing a point needs the point's number.")
    if waypoint.get("turn") not in TURNS:
        problems.append("The turn must be stop at the point or pass through on a curve.")
    tilt = waypoint.get("tilt_deg")
    if not (_number(tilt) and MIN_TILT_DEG <= tilt <= MAX_TILT_DEG):
        problems.append(
            f"The camera tilt must be from {MIN_TILT_DEG} to {MAX_TILT_DEG} degrees "
            "(-90 is straight down)."
        )
    if waypoint.get("action") not in (None, *ACTIONS):
        problems.append("The camera action must be take photo, start or stop recording.")
    stay = waypoint.get("stay_s")
    if not _number(stay) or stay < 0:
        problems.append("The stay must be 0 or more seconds.")
    elif stay > MAX_STAY_S:
        problems.append(
            f"The stay must be no more than {MAX_STAY_S:,} seconds, the drone's longest flight."
        )
    return problems


def distance_feet(a, b):
    """Return the ground distance between two points that have lat and lon, in feet."""
    return km_apart((a["lat"], a["lon"]), (b["lat"], b["lon"])) * 1000 * FEET_PER_METRE


def leg_feet(a, b):
    """Return the straight-line length between two waypoints in feet: the ground and the climb."""
    climb = 0.0
    if _number(a.get("height_ft")) and _number(b.get("height_ft")):
        climb = float(b["height_ft"]) - float(a["height_ft"])
    return math.hypot(distance_feet(a, b), climb)


def check_flight(flight, for_export=True):
    """Return {"errors": [...], "warnings": [...]} for a flight. Errors stop an export.

    Nothing is changed or fixed: the user decides. With `for_export` False (a save), a flight of
    fewer than 2 waypoints is a plan still being made, so its length is not an error.
    """
    errors, warnings = [], []
    waypoints = flight.get("waypoints", [])
    if flight.get("drone") not in DRONES:
        errors.append("The drone is not one this planner knows.")
    if for_export and len(waypoints) < MIN_WAYPOINTS:
        errors.append(f"A flight needs at least {MIN_WAYPOINTS} waypoints.")
    if len(waypoints) > MAX_WAYPOINTS:
        errors.append(
            f"A flight holds at most {MAX_WAYPOINTS} waypoints (this one has {len(waypoints)}); "
            "split it into more flights."
        )
    pois = flight.get("pois", [])
    for number, poi in enumerate(pois, start=1):
        if not is_position(poi):
            errors.append(
                f"Point of interest {number}: The position is not a valid latitude and longitude."
            )
        poi_height = poi.get("height_ft")
        if not _number(poi_height):
            errors.append(f"Point of interest {number}: The height must be a number of feet.")
        elif not -MAX_HEIGHT_FEET <= poi_height <= MAX_HEIGHT_FEET:
            errors.append(
                f"Point of interest {number}: The height must be from -{MAX_HEIGHT_FEET:,} "
                f"to {MAX_HEIGHT_FEET:,} feet from take-off."
            )
    for number, waypoint in enumerate(waypoints, start=1):
        errors.extend(f"Waypoint {number}: {text}" for text in check_waypoint(waypoint))
        heading = waypoint.get("heading") or {}
        if heading.get("mode") == "poi" and not (
            isinstance(heading.get("poi"), int) and 0 <= heading["poi"] < len(pois)
        ):
            errors.append(f"Waypoint {number} faces a point of interest that does not exist.")
        height = waypoint.get("height_ft")
        if _number(height) and height > HEIGHT_WARNING_FEET:
            warnings.append(
                f"Waypoint {number} is {height:g} feet high; the usual limit is "
                f"{HEIGHT_WARNING_FEET} feet. It can still be exported."
            )
    for number, (a, b) in enumerate(zip(waypoints, waypoints[1:]), start=1):
        if not (is_position(a) and is_position(b)):
            continue  # a point with no real position is already reported above
        gap = distance_feet(a, b)
        leg = leg_feet(a, b)
        if gap < MIN_GAP_FEET:
            errors.append(
                f"Waypoints {number} and {number + 1} are {gap:.1f} feet apart; "
                f"the least is {MIN_GAP_FEET} feet."
            )
        elif leg > MAX_GAP_FEET:
            errors.append(
                f"Waypoints {number} and {number + 1} are {leg:,.0f} feet apart, counting the "
                f"climb; the most is {MAX_GAP_FEET:,} feet."
            )
    if flight.get("end_action") not in END_ACTIONS:
        errors.append("The end action must be go home, land, hover or go back to the first point.")
    if flight.get("signal_lost") not in SIGNAL_LOST_CHOICES:
        errors.append("If the signal is lost, the flight must continue or go back.")
    speed_problem = check_speed(flight.get("speed_mph"))
    if speed_problem:
        errors.append(f"The speed between points: {speed_problem[0].lower()}{speed_problem[1:]}")
    return {"errors": errors, "warnings": warnings}


def report(flight):
    """Return the report shown before export: distance, time, problems and warnings.

    It only reads the flight.
    """
    found = check_flight(flight)
    waypoints = flight.get("waypoints", [])
    feet = 0.0
    minutes = 0.0
    for a, b in zip(waypoints, waypoints[1:]):
        if not (is_position(a) and is_position(b)):
            continue  # a point with no real position is listed in the problems instead
        leg = distance_feet(a, b)
        feet += leg
        speed = a.get("speed_mph")
        if _number(speed) and speed > 0:
            minutes += leg / FEET_PER_MILE / speed * 60
    stays = [point.get("stay_s") for point in waypoints if isinstance(point, dict)]
    minutes += sum(stay for stay in stays if _number(stay) and stay > 0) / 60
    return {
        "distance_miles": round(feet / FEET_PER_MILE, 3),
        "minutes": round(minutes, 1),
        "problems": found["errors"],
        "warnings": found["warnings"],
    }


def split_path(points):
    """Split a path into flights of at most 50 points; each starts where the last ended.

    The shared point counts toward both flights.
    """
    parts = []
    start = 0
    while start < len(points):
        parts.append(points[start : start + MAX_WAYPOINTS])
        if start + MAX_WAYPOINTS >= len(points):
            break
        start += MAX_WAYPOINTS - 1
    return parts


def split_flight(flight):
    """Split a whole flight into flights of at most 50 waypoints; return the list.

    Each flight keeps the drone, settings and points of interest. The flight given is not changed.
    """
    flights = []
    for part in split_path(flight["waypoints"]):
        piece = copy.deepcopy({key: value for key, value in flight.items() if key != "waypoints"})
        piece["waypoints"] = copy.deepcopy(part)
        flights.append(piece)
    return flights


def _index(flight, index):
    if not isinstance(index, int) or not 0 <= index < len(flight["waypoints"]):
        raise ValueError(f"There is no waypoint {index}.")
    return index


def add_waypoint(flight, waypoint):
    """Add a waypoint at the end."""
    flight["waypoints"].append(waypoint)
    return flight


def insert_waypoint(flight, index, waypoint):
    """Insert a waypoint so it sits at `index`."""
    if not isinstance(index, int) or not 0 <= index <= len(flight["waypoints"]):
        raise ValueError(f"There is no place {index} to insert at.")
    flight["waypoints"].insert(index, waypoint)
    return flight


def move_waypoint(flight, index, lat, lon):
    """Move one waypoint to a new position."""
    waypoint = flight["waypoints"][_index(flight, index)]
    waypoint["lat"], waypoint["lon"] = lat, lon
    return flight


def delete_waypoint(flight, index):
    """Delete one waypoint."""
    del flight["waypoints"][_index(flight, index)]
    return flight


def change_waypoints(flight, indexes, **fields):
    """Set the same fields on many waypoints at once."""
    unknown = [name for name in fields if name not in _CHANGEABLE]
    if unknown:
        raise ValueError(f"A waypoint has no field {unknown[0]}.")
    chosen = [flight["waypoints"][_index(flight, i)] for i in indexes]
    for waypoint in chosen:
        waypoint.update(fields)
    return flight
