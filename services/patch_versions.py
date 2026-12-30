"""Read a version number, for every part of the security patch check."""

from packaging.version import InvalidVersion, Version


def parse_version(text):
    try:
        return Version(str(text))
    except InvalidVersion:
        return None
