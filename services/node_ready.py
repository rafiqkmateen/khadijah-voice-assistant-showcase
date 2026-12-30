"""Presence checks: the start page shows only the nodes that have what they need.

CHECKS maps a node id to check(cfg) -> bool: a saved key, saved teams, an installed program or a
file. Each check only looks: it makes no call and starts no program. lacking(cfg) lists the
nodes whose check is False; a check that cannot be made counts as fine, so it never hides a node.
"""

import logging
import os

import settings

log = logging.getLogger("assistant.node_ready")


def _saved(cfg, name):
    """Say whether config.json (or the key store) holds a non-empty text under name."""
    value = cfg.get(name) if isinstance(cfg, dict) else None
    return isinstance(value, str) and bool(value.strip())


# The public build's settings name no reader script, so there a usage card goes by its key alone.
def _claude_usage(cfg):
    return _saved(cfg, "anthropic_api_key") or os.path.isfile(
        getattr(settings, "USAGE_SCRAPE_SCRIPT", ""))


def _gemini_usage(cfg):
    return _saved(cfg, "gemini_api_key") or os.path.isfile(
        getattr(settings, "GEMINI_USAGE_SCRAPE_SCRIPT", ""))


def _restart_claude(cfg):
    from services import claude_app

    return claude_app.restart_offered()


def _drs_companion(cfg):
    from services import companion

    return any(os.path.isfile(p) for p in (companion.shortcut_path(), companion.start_menu_path()))


def _network_doctor(cfg):
    from services import network_doctor

    return network_doctor.find_tool() is not None


def _webull(cfg):
    return _saved(cfg, "webull_app_key") and _saved(cfg, "webull_app_secret")


def _sports_teams(cfg):
    """Say whether a team list is saved, by services/sports.py's rule for which one it reads."""
    if not isinstance(cfg, dict):
        return False
    teams = cfg.get("sports_teams")
    return bool(cfg.get("sports_card_teams")) or (isinstance(teams, list) and bool(teams))


CHECKS = {
    "claude-usage": _claude_usage,
    "gemini-usage": _gemini_usage,
    "restart-claude": _restart_claude,
    "drs-companion": _drs_companion,
    "network-doctor": _network_doctor,
    "webull-main": _webull,
    "webull-crypto": _webull,
    "portfolio-status": _webull,
    "sports-teams": _sports_teams,
}


def lacking(cfg):
    """Return the node ids whose check says something they need is missing."""
    out = []
    for node, check in CHECKS.items():
        try:
            if not check(cfg):
                out.append(node)
        except Exception as exc:  # noqa: BLE001  a check that cannot be made never hides a node
            log.warning("Presence check for %s could not be made (%s)", node,
                        exc.__class__.__name__)
    return out
