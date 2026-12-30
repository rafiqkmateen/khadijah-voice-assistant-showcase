"""Whether Setup made this install: config.json's "template", read in one place.

Setup writes "template": true for a person's copy. A config written by hand has no such key, and
such an install keeps every behaviour it had. This file reads no config itself: the caller hands
over the one it holds, so any module can ask without importing features.py or settings.py.
"""


def is_template(cfg):
    """Return True only when the given config says "template": true (a JSON true, nothing else)."""
    return isinstance(cfg, dict) and cfg.get("template") is True
