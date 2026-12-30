"""Write and read the flight file: DJI's waypoint format (`wpml` 1.0.6) in a `.kmz` zip.

R-MSN-22 to 25 (CL-037). The layout copies the file the Litchi Hub writes for the Mavic 4 Pro
(`docs/litchi-research.md`): a zip holding `wpmz/template.kml` and `wpmz/waylines.wpml`. The drone's DJI
model number comes from `drone_model.py` (68 for the Mavic 4 Pro).
This is the only place a metric figure appears: heights and speeds are feet and mph everywhere
else and become metres here, rounded to a tenth. Files are only ever created, never overwritten, and
only inside the folder given.
"""

import io
import os
import re
import time
import zipfile
from xml.etree import ElementTree

import features
from services import drone_model
from services import flight_plan as fp

KML_NS = "http://www.opengis.net/kml/2.2"
WPML_NS = "http://www.dji.com/wpmz/1.0.6"
NS = {"kml": KML_NS, "wpml": WPML_NS}

AUTHOR = "khadijah"
TURN_DAMPING_METRES = (
    0.2  # a small turn size that fits the closest allowed waypoints (2 feet apart)
)

_FINISH = {
    "go_home": "goHome",
    "land": "autoLand",
    "hover": "noAction",
    "first_point": "gotoFirstWaypoint",
}
_CAMERA_FUNCS = {
    "take_photo": "takePhoto",
    "start_recording": "startRecord",
    "stop_recording": "stopRecord",
}
_HEADING_MODES = {"follow": "followWayline", "angle": "smoothTransition", "poi": "towardPOI"}
_STOP = "toPointAndStopWithContinuityCurvature"
_PASS = "toPointAndPassWithContinuityCurvature"
_BAD_NAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _num(value, places=1):
    """Return a number as plain text, rounded to `places` with no trailing zero (30.0 becomes 30).

    Never in exponent form ("1e-05") and never "-0", which a strict reader may not take.
    """
    text = f"{value:.{places}f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def _metres(feet):
    return _num(fp.ft_to_m(feet))


def _metres_per_second(mph):
    return _num(fp.mph_to_ms(mph))


def _tag(name, value):
    return f"<wpml:{name}>{value}</wpml:{name}>"


def _mission_config(flight, model):
    lost = (
        _tag("exitOnRCLost", "goContinue")
        if flight["signal_lost"] == "continue"
        else _tag("exitOnRCLost", "executeLostAction") + _tag("executeRCLostAction", "goBack")
    )
    return (
        "<wpml:missionConfig>"
        + _tag("flyToWaylineMode", "safely")
        + _tag("finishAction", _FINISH[flight["end_action"]])
        + lost
        + _tag("globalTransitionalSpeed", _metres_per_second(flight["speed_mph"]))
        + f"<wpml:droneInfo>{_tag('droneEnumValue', model)}{_tag('droneSubEnumValue', 0)}</wpml:droneInfo>"
        + "</wpml:missionConfig>"
    )


def _document(body, flight, model):
    now = str(int(time.time() * 1000))
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<kml xmlns="{KML_NS}" xmlns:wpml="{WPML_NS}"><Document>'
        + _tag("author", AUTHOR)
        + _tag("createTime", now)
        + _tag("updateTime", now)
        + _mission_config(flight, model)
        + body
        + "</Document></kml>\n"
    )


class _Ids:
    """Counters for action groups and actions, which count up through the whole file."""

    def __init__(self):
        self.group = 0
        self.action = 0


def _action(ids, func, params):
    ids.action += 1
    return (
        "<wpml:action>"
        + _tag("actionId", ids.action)
        + _tag("actionActuatorFunc", func)
        + "<wpml:actionActuatorFuncParam>"
        + "".join(_tag(name, value) for name, value in params)
        + "</wpml:actionActuatorFuncParam></wpml:action>"
    )


def _group(ids, index, actions):
    ids.group += 1
    return (
        "<wpml:actionGroup>"
        + _tag("actionGroupId", ids.group)
        + _tag("actionGroupStartIndex", index)
        + _tag("actionGroupEndIndex", index)
        + _tag("actionGroupMode", "parallel")
        + "<wpml:actionTrigger>"
        + _tag("actionTriggerType", "reachPoint")
        + "</wpml:actionTrigger>"
        + "".join(actions)
        + "</wpml:actionGroup>"
    )


def _camera_params(action):
    params = [("payloadPositionIndex", 0)]
    if action != "stop_recording":
        params.append(("useGlobalPayloadLensIndex", 1))
    return params


def _gimbal_params(tilt):
    return [
        ("gimbalRotateMode", "absoluteAngle"),
        ("gimbalPitchRotateEnable", 1),
        ("gimbalPitchRotateAngle", _num(tilt, 6)),
        ("gimbalRollRotateEnable", 0),
        ("gimbalRollRotateAngle", 0),
        ("gimbalYawRotateEnable", 0),
        ("gimbalYawRotateAngle", 0),
        ("gimbalRotateTimeEnable", 0),
        ("gimbalRotateTime", 0),
        ("payloadPositionIndex", 0),
        ("gimbalHeadingYawBase", "aircraft"),
    ]


def _actions_xml(ids, index, waypoint, previous_tilt=None):
    """The action groups of one waypoint: a camera tilt, a camera action and a stay.

    The first waypoint always has a tilt and shares one group, as in the Hub's file; every
    other waypoint has a group for each action it has. A tilt is written wherever it differs
    from the previous point's, so a camera tilted down is levelled again at a point set to 0
    (the drone keeps its last tilt until told otherwise).
    """
    actions = []
    tilt = waypoint["tilt_deg"]
    if index == 0 or tilt != previous_tilt:
        actions.append(("gimbalRotate", _gimbal_params(tilt)))
    action = waypoint.get("action")  # a waypoint sent with no camera action has none
    if action:
        actions.append((_CAMERA_FUNCS[action], _camera_params(action)))
    if waypoint["stay_s"]:
        actions.append(("hover", [("hoverTime", _num(waypoint["stay_s"], 6))]))
    if index == 0 and actions:
        return _group(ids, index, [_action(ids, func, params) for func, params in actions])
    return "".join(_group(ids, index, [_action(ids, func, params)]) for func, params in actions)


def _placemark(ids, flight, index):
    waypoints = flight["waypoints"]
    waypoint = waypoints[index]
    ends = index in (0, len(waypoints) - 1)
    heading = waypoint["heading"]
    poi_point, poi_index = "0.000000,0.000000,0.000000", 0
    if heading["mode"] == "poi":
        poi_index = heading["poi"]
        poi = flight["pois"][poi_index]
        poi_point = f"{poi['lat']:.6f},{poi['lon']:.6f},{fp.ft_to_m(poi['height_ft']):.6f}"
    turn = _PASS if waypoint["turn"] == "curve" and not ends else _STOP
    return (
        "<Placemark>"
        f"<Point><coordinates>{waypoint['lon']:.8f},{waypoint['lat']:.8f}</coordinates></Point>"
        + _tag("index", index)
        + _tag("executeHeight", _metres(waypoint["height_ft"]))
        + _tag("waypointSpeed", _metres_per_second(waypoint["speed_mph"]))
        + "<wpml:waypointHeadingParam>"
        + _tag("waypointHeadingMode", _HEADING_MODES[heading["mode"]])
        + _tag("waypointHeadingAngle", _num(heading.get("angle", 0), 6))
        + _tag("waypointPoiPoint", poi_point)
        + _tag("waypointHeadingAngleEnable", 1 if ends else 0)
        + _tag("waypointHeadingPathMode", "followBadArc")
        + _tag("waypointHeadingPoiIndex", poi_index)
        + "</wpml:waypointHeadingParam>"
        + "<wpml:waypointTurnParam>"
        + _tag("waypointTurnMode", turn)
        + _tag("waypointTurnDampingDist", TURN_DAMPING_METRES)
        + "</wpml:waypointTurnParam>"
        + _tag("useStraightLine", 0)
        + _actions_xml(ids, index, waypoint, waypoints[index - 1]["tilt_deg"] if index else None)
        + "</Placemark>"
    )


def _waylines(flight, model):
    ids = _Ids()
    marks = "".join(_placemark(ids, flight, i) for i in range(len(flight["waypoints"])))
    folder = (
        "<Folder>"
        + _tag("templateId", 0)
        + _tag("executeHeightMode", "relativeToStartPoint")
        + _tag("waylineId", 0)
        + _tag("autoFlightSpeed", _metres_per_second(flight["speed_mph"]))
        + marks
        + "</Folder>"
    )
    return _document(folder, flight, model)


def _file_name(name):
    """Return the last part of `name`, made safe as one Windows file name."""
    last = re.split(r"[\\/]", str(name or ""))[-1]
    last = _BAD_NAME_CHARS.sub(" ", last).strip().rstrip(". ")
    return re.sub(r"\s+", " ", last)[:80] or "Flight"


def write_kmz(flight, folder, name):
    """Write the flight as `<name>.kmz` in `folder` and return the path.

    A flight with a problem, or for a drone with no model number, is refused with ValueError and
    nothing is written. A name already taken
    gets " (2)", " (3)" and so on added; an existing file is never opened for writing.
    """
    errors = fp.check_flight(flight)["errors"]
    if errors:
        raise ValueError(" ".join(errors))
    model = drone_model.code_for(flight, features.saved_config())
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("wpmz/template.kml", _document("", flight, model))
        archive.writestr("wpmz/waylines.wpml", _waylines(flight, model))
    os.makedirs(folder, exist_ok=True)
    stem = _file_name(name)
    number = 1
    while True:
        suffix = "" if number == 1 else f" ({number})"
        path = os.path.join(folder, f"{stem}{suffix}.kmz")
        try:
            with open(path, "xb") as out:
                out.write(buffer.getvalue())
            return path
        except FileExistsError:
            number += 1


def _text(element, path):
    return element.findtext(path, namespaces=NS)


def _read_waypoint(mark, index, pois, last_tilt=0):
    lon, lat = (float(x) for x in _text(mark, "kml:Point/kml:coordinates").split(","))
    head = mark.find("wpml:waypointHeadingParam", NS)
    mode = _text(head, "wpml:waypointHeadingMode")
    heading = {"mode": "follow"}
    if mode == "smoothTransition":
        heading = {"mode": "angle", "angle": float(_text(head, "wpml:waypointHeadingAngle"))}
    elif mode == "towardPOI":
        la, lo, alt = (float(x) for x in _text(head, "wpml:waypointPoiPoint").split(","))
        poi = {"lat": la, "lon": lo, "height_ft": round(alt * fp.FEET_PER_METRE, 2)}
        if poi not in pois:
            pois.append(poi)
        heading = {"mode": "poi", "poi": pois.index(poi)}
    waypoint = fp.new_waypoint(
        lat,
        lon,
        height_ft=round(float(_text(mark, "wpml:executeHeight")) * fp.FEET_PER_METRE, 1),
        speed_mph=round(float(_text(mark, "wpml:waypointSpeed")) * fp.MPH_PER_METRE_PER_SECOND, 1),
        heading=heading,
        turn="curve"
        if "Pass" in (_text(mark, "wpml:waypointTurnParam/wpml:waypointTurnMode") or "")
        else "stop",
        tilt_deg=last_tilt,  # no gimbal action here: the drone keeps the last tilt
    )
    funcs = {v: k for k, v in _CAMERA_FUNCS.items()}
    for action in mark.iterfind(".//wpml:action", NS):
        func = _text(action, "wpml:actionActuatorFunc")
        if func in funcs:
            waypoint["action"] = funcs[func]
        elif func == "hover":
            waypoint["stay_s"] = float(_text(action, ".//wpml:hoverTime"))
        elif func == "gimbalRotate":
            waypoint["tilt_deg"] = float(_text(action, ".//wpml:gimbalPitchRotateAngle"))
    return waypoint


def read_kmz(path):
    """Read a flight file made by `write_kmz` back into a flight (feet, miles, mph)."""
    with zipfile.ZipFile(path) as archive:
        root = ElementTree.fromstring(archive.read("wpmz/waylines.wpml"))
    config = root.find(".//wpml:missionConfig", NS)
    model = int(_text(config, "wpml:droneInfo/wpml:droneEnumValue"))
    flight = fp.new_flight(drone_model.name_for(model))
    finish = {v: k for k, v in _FINISH.items()}
    flight["end_action"] = finish[_text(config, "wpml:finishAction")]
    lost = _text(config, "wpml:exitOnRCLost")
    flight["signal_lost"] = "continue" if lost == "goContinue" else "go_back"
    speed = float(_text(config, "wpml:globalTransitionalSpeed"))
    flight["speed_mph"] = round(speed * fp.MPH_PER_METRE_PER_SECOND, 1)
    marks = root.findall(".//kml:Placemark", NS)
    tilt = 0
    for index, mark in enumerate(marks):
        waypoint = _read_waypoint(mark, index, flight["pois"], tilt)
        tilt = waypoint["tilt_deg"]
        flight["waypoints"].append(waypoint)
    return flight
