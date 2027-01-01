"""Request bodies for the JSON routes (stage 6). Every field is optional and untyped on purpose: the routes always
coerced with str(... or "") and decided for themselves, so a body that used to be accepted still is. Unknown keys
are ignored, as before. What is new is that, on a route that takes the model as a parameter, something that is not a
JSON object is a 422 instead of a 500; routes that parse the body themselves answer 400."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class _Body(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class WaIncoming(_Body):
    """From whatsapp-baileys/bridge.mjs."""

    chatId: Any = None
    body: Any = None
    pushName: Any = None
    sender: Any = Field(default=None, alias="from")  # "from" is a Python keyword
    audio: Any = None  # voice note: base64 of the raw audio bytes (held in memory only)
    audioMime: Any = None
    audioSeconds: Any = None


class WaRename(_Body):
    chatId: Any = None
    label: Any = None


class WaLanguage(_Body):
    chatId: Any = None
    language: Any = None


class NetTrust(_Body):
    mac: Any = None
    label: Any = None


class OracleDebate(_Body):
    text: Any = None


class MissionCreate(_Body):
    name: Any = None
    date: Any = None
    lat: Any = None
    lon: Any = None


class MissionPath(_Body):
    """A mission's flight path: an ordered list of {lat, lon} waypoints, replacing whatever path it had before
    (the card always sends the whole accumulated path, never a partial append — see services/missions.py
    set_path())."""

    points: Any = None


class MissionFlights(_Body):
    """A mission's planned flights, replacing whatever it had before (services/missions.py set_flights())."""

    flights: Any = None


class MissionFlightReport(_Body):
    """One flight to report on, without saving it."""

    flight: Any = None


class MissionImportFolder(_Body):
    folder: Any = None


class MissionImport(_Body):
    mission_id: Any = None
    folder: Any = None


class MissionImportConfirm(_Body):
    mission_id: Any = None
    folder: Any = None
    files: Any = None


class CleanerClean(_Body):
    """From the Storage card: the preview's id and the ids of the previewed items to delete. Never a path."""

    scan: Any = None
    items: Any = None


class ReaRun(_Body):
    """From the Reverse Engineer card: the target to tear down, and whether to go stack-only or full."""

    url: Any = None
    scope: Any = None


class CalEvent(_Body):
    """The Calendar screen's event form. `id` is set only when changing an event. `new_id` is the id the page made for a
    new event, so that the same event sent twice is not added twice."""

    id: Any = None
    new_id: Any = None
    title: Any = None
    all_day: Any = None
    start_date: Any = None
    start_time: Any = None
    end_date: Any = None
    end_time: Any = None
    location: Any = None
    description: Any = None


class CalDelete(_Body):
    id: Any = None


class CalBrief(_Body):
    """From "Brief me" on an event: its id and nothing else."""

    id: Any = None
