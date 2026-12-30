"""The wording of the persona part of the prompt (and of the live local context, context.json): one default file, the
owner's own file over it.

defaults\\prompts\\persona.json holds every piece of text with {placeholders}. When the personal
folder has prompts\\persona.json, each piece it names replaces the default piece; a piece it leaves
out, or a file that cannot be used, falls back to the default (a warning names the problem).
"""

import json
import logging
import os

from util import personal

log = logging.getLogger("assistant.persona")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_FILE = os.path.join(_ROOT, "defaults", "prompts", "persona.json")


def _read(path):
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    if not isinstance(data, dict) or not all(isinstance(v, str) for v in data.values()):
        raise ValueError("it must be one object of texts")
    return data


def default_templates(name="persona.json"):
    """Return the texts of one default prompts file, with nothing of the owner's over them."""
    return _read(os.path.join(os.path.dirname(DEFAULT_FILE), name))


def templates(name="persona.json"):
    """Return the texts of one prompts file (persona.json, or context.json for the live local context, step 10): the
    default file, with the personal file's pieces laid over it."""
    texts = default_templates(name)
    kind = os.path.splitext(name)[0]
    folder = personal.root(_ROOT)
    mine = os.path.join(folder, "prompts", name) if folder else ""
    if mine and os.path.isfile(mine):
        try:
            own = _read(mine)
        except (OSError, ValueError) as exc:
            log.warning("personal %s file ignored (%s): %s", kind, exc.__class__.__name__, mine)
            return texts
        unknown = sorted(set(own) - set(texts))
        if unknown:
            log.warning("personal %s file names unknown pieces, ignored: %s", kind, ", ".join(unknown))
        texts.update({k: v for k, v in own.items() if k in texts})
    return texts
