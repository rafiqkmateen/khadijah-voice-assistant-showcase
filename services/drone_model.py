"""The drones a flight can be made for, and the DJI model number its file carries.

The number goes into a file a drone flies, so it is never guessed: the Mavic 4 Pro has its own,
and any other drone takes the one the person typed as config.json's "drone_model_code", or gets no
file. Saved flights hold the drone's name, so both names stay valid for good. This file reads no
config itself: the caller hands over the one it holds.
"""

from util.setup_kind import is_template

MAVIC = "Mavic 4 Pro"
OTHER = "Your DJI drone"
DRONES = {MAVIC: {"model_code": 68}, OTHER: {"model_code": None}}  # None: the person's own number
CODE_MISSING = (
    "Your drone's DJI model number is not set, so no flight file was made. Put it in config.json "
    'as "drone_model_code" (DJI\'s waypoint file guide lists the number for each model), then '
    "restart the program and export again."
)


def default_name(cfg):
    """Return the drone a new flight is for: any DJI drone in a copy made by Setup."""
    return OTHER if is_template(cfg) else MAVIC


def code_for(flight, cfg):
    """Return the DJI model number for the flight's drone; ValueError when there is none."""
    drone = DRONES.get(flight.get("drone"))
    if drone is None:
        raise ValueError("The drone is not one this planner knows.")
    code = drone["model_code"]
    if code is None:
        code = cfg.get("drone_model_code") if isinstance(cfg, dict) else None
    if isinstance(code, bool) or not isinstance(code, int) or code <= 0:
        raise ValueError(CODE_MISSING)
    return code


def name_for(code):
    """Return the drone a file with this model number was made for."""
    return next((name for name, drone in DRONES.items() if drone["model_code"] == code), OTHER)
