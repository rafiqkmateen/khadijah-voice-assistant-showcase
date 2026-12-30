"""Whether an everyday tool (calendar, tasks, WhatsApp, voice) is ticked, read in one place.

Setup saves its ticks as config.json's "tools_on": {"calendar": true, ...}. A tool is off only when
it is saved exactly false; an install without the ticks, and anything missing or odd, keeps the
tool. This file reads no config itself: the caller hands over the one it holds, so settings.py can
ask too.
"""


def tool_on(tool, cfg):
    """Return False only when the given config's "tools_on" block says false for this tool."""
    ticks = cfg.get("tools_on") if isinstance(cfg, dict) else None
    return not (isinstance(ticks, dict) and ticks.get(tool) is False)
