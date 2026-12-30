r"""Make the OBS profile and scene collection ``NetworkDoctorDemo`` for the plain demo video.

Purpose: a profile that records only the throwaway page window or the demo terminal window,
on a plain dark background, with no audio source at all.
Owner: maintainer. Version 0.1.0 (0.1.0: first version, 2026-11-18).

Run it (OBS must be closed; the OBS folder is backed up first by the caller)::

    python scripts\python\netdoctor_demo_obs.py [--page-crop TOP BOTTOM] [--term-crop TOP BOTTOM]

The profile is copied from ``KhadijahDemo`` and renamed; ``KhadijahDemo`` is not touched. The
collection has two scenes, ``Page`` (the throwaway window renamed ``NDDemoPage``, class
``Chrome_WidgetWin_1``) and ``Terminal`` (the window titled ``NDTerm``, class
``ConsoleWindowClass``). Each window is scaled to fit inside the 2560 by 1440 canvas after the
crop, so a crop of the bottom of the page keeps the cards below the top part out of the file.
"""

from __future__ import annotations

import argparse
import copy
import json
import shutil
import uuid
from pathlib import Path

OBS = Path.home() / "AppData" / "Roaming" / "obs-studio" / "basic"
NAME = "NetworkDoctorDemo"
RECORD_TO = "C:/Users/you/Videos/NetworkDoctorDemo"
CANVAS = (2560, 1440)
BOUNDS = (2360, 1100)  # leaves the bottom 300 pixels for the captions
FIT_CENTRE_Y = 590
BACKGROUND = 0xFF20160B  # alpha, blue, green, red: a dark navy
WINDOWS = {
    "Page": ("NDDemoPage:Chrome_WidgetWin_1:chrome.exe", 1),
    "Terminal": ("NDTerm:ConsoleWindowClass:conhost.exe", 1),
}
NO_AUDIO_KEYS = (
    "DesktopAudioDevice1",
    "DesktopAudioDevice2",
    "AuxAudioDevice1",
    "AuxAudioDevice2",
)


def make_profile() -> None:
    """Copy the KhadijahDemo profile, rename it, and point it at the new video folder."""
    src, dst = OBS / "profiles" / "KhadijahDemo", OBS / "profiles" / NAME
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    ini = dst / "basic.ini"
    text = ini.read_text(encoding="utf-8-sig")
    text = text.replace("Name=KhadijahDemo", "Name=" + NAME)
    text = text.replace(
        "RecFilePath=C:/Users/you/Videos/KhadijahDemo", "RecFilePath=" + RECORD_TO
    )
    ini.write_text("\ufeff" + text, encoding="utf-8", newline="")


def item(source: dict, scene_id: int, crop: tuple[int, int], fit: bool, canvas_uuid: str) -> dict:
    """Return one scene item for a source: centred, scaled to fit inside BOUNDS after the crop."""
    cx, cy = CANVAS[0] / 2, (FIT_CENTRE_Y if fit else CANVAS[1] / 2)
    return {
        "name": source["name"],
        "source_uuid": source["uuid"],
        "visible": True,
        "locked": False,
        "rot": 0.0,
        "scale_ref": {"x": 2560.0, "y": 1440.0},
        "align": 0,
        "bounds_type": 2 if fit else 0,
        "bounds_align": 0,
        "bounds_crop": False,
        "crop_left": 0,
        "crop_top": crop[0] if fit else 0,
        "crop_right": 0,
        "crop_bottom": crop[1] if fit else 0,
        "id": scene_id,
        "group_item_backup": False,
        "pos": {"x": cx, "y": cy},
        "pos_rel": {"x": 0.0, "y": (cy - CANVAS[1] / 2) / (CANVAS[1] / 2)},
        "scale": {"x": 1.0, "y": 1.0},
        "scale_rel": {"x": 1.0, "y": 1.0},
        "bounds": {
            "x": float(BOUNDS[0] if fit else CANVAS[0]),
            "y": float(BOUNDS[1] if fit else CANVAS[1]),
        },
        "bounds_rel": {
            "x": (BOUNDS[0] if fit else CANVAS[0]) / (CANVAS[1] / 2),
            "y": (BOUNDS[1] if fit else CANVAS[1]) / (CANVAS[1] / 2),
        },
        "scale_filter": "disable",
        "blend_method": "default",
        "blend_type": "normal",
        "show_transition": {"duration": 300},
        "hide_transition": {"duration": 300},
        "private_settings": {},
    }


def make_collection(crops: dict[str, tuple[int, int]]) -> None:
    """Write the NetworkDoctorDemo collection from the KhadijahDemo one, without audio."""
    template = json.loads((OBS / "scenes" / "KhadijahDemo.json").read_text(encoding="utf-8"))
    base_window = next(s for s in template["sources"] if s["id"] == "window_capture")
    base_scene = next(s for s in template["sources"] if s["id"] == "scene")
    canvas_uuid = base_scene["canvas_uuid"]
    out = copy.deepcopy(template)
    for key in NO_AUDIO_KEYS:
        out.pop(key, None)
    out["name"] = NAME
    sources: list[dict] = []
    background = copy.deepcopy(base_window)
    background.update(
        {
            "name": "Background",
            "uuid": str(uuid.uuid4()),
            "id": "color_source",
            "versioned_id": "color_source_v3",
            "settings": {"color": BACKGROUND, "width": CANVAS[0], "height": CANVAS[1]},
        }
    )
    sources.append(background)
    scenes: list[dict] = []
    for scene_name, (window, priority) in WINDOWS.items():
        win = copy.deepcopy(base_window)
        win.update({"name": scene_name + " window", "uuid": str(uuid.uuid4())})
        win["settings"] = {
            "capture_audio": False,
            "client_area": True,
            "method": 2,
            "priority": priority,
            "window": window,
            "cursor": False,
        }
        sources.append(win)
        scene = copy.deepcopy(base_scene)
        scene.update({"name": scene_name, "uuid": str(uuid.uuid4())})
        scene["settings"] = {
            "custom_size": False,
            "id_counter": 2,
            "items": [
                item(background, 1, (0, 0), False, canvas_uuid),
                item(win, 2, crops[scene_name], True, canvas_uuid),
            ],
        }
        scenes.append(scene)
    out["sources"] = sources + scenes
    out["scene_order"] = [{"name": s["name"]} for s in scenes]
    out["current_scene"] = out["current_program_scene"] = "Page"
    target = OBS / "scenes" / (NAME + ".json")
    target.write_text(json.dumps(out, indent=4), encoding="utf-8")


def main() -> int:
    """Build the profile and the collection."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--page-crop", nargs=2, type=int, default=[45, 624], metavar=("TOP", "BOTTOM"))
    ap.add_argument("--term-crop", nargs=2, type=int, default=[0, 0], metavar=("TOP", "BOTTOM"))
    args = ap.parse_args()
    make_profile()
    make_collection({"Page": tuple(args.page_crop), "Terminal": tuple(args.term_crop)})
    print("wrote profile and collection", NAME)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
