r"""Your folder first: the one place that knows about the personal folder (separation plan steps 6 to 9).

The switch is config\personal.json in the program folder, holding "personal_dir": an absolute
path. Nothing finds the personal folder by its name; only this file names it.

- No switch file (every public install): nothing changes.
- A switch file that cannot be read, has no usable absolute path, or names a folder that is
  missing: PersonalError. The folder is never made here.

Test runs: KHADIJAH_DATA_DIR and KHADIJAH_PERSONAL_DIR move the running program only, and test
mode never follows its switch file. Standard library only, so the settings helpers can load this
file by its path.
"""

import ast
import hashlib
import importlib.util
import json
import logging
import os
import re
import sys

SETTING = "personal_dir"
SWITCH_PARTS = ("config", "personal.json")
KEY_STORE_FILE = "key-store.json"
STORE_PREFIX = "PersonalAssistant-"  # the start of a store name made from a folder (derived_store)
ENV_PERSONAL_DIR = "KHADIJAH_PERSONAL_DIR"
ENV_DATA_DIR = "KHADIJAH_DATA_DIR"
ENV_TEST_MODE = "KHADIJAH_TEST_MODE"
_INSTALL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class PersonalError(RuntimeError):
    """The switch is on but cannot be followed: stop rather than use the wrong place."""


def _is_running_program(folder):
    return os.path.normcase(folder) == os.path.normcase(_INSTALL)


def _read_object(path):
    """Return the JSON object in `path`, or raise PersonalError naming the file, never its text."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError) as exc:
        raise PersonalError(f"{path} cannot be read: {exc.__class__.__name__}") from None
    if not isinstance(data, dict):
        raise PersonalError(f"{path} does not hold a settings object")
    return data


def _text(data, key):
    value = data.get(key)
    return value.strip() if isinstance(value, str) else ""


def tools_folder(folder):
    """Return your tools folder for the program in `folder`, or "" when you have none or it is refused."""
    try:
        mine = root(folder)
        return _tools_folder(os.path.abspath(str(folder)), mine) if mine else ""
    except PersonalError:
        return ""


def root(folder):
    """Return the personal folder of the program in `folder`, or "" when it has none."""
    folder = os.path.abspath(str(folder))
    if _is_running_program(folder):
        raw = os.environ.get(ENV_PERSONAL_DIR)
        if raw is not None:
            raw = raw.strip()
            if raw and not os.path.isabs(raw):
                raise PersonalError(f'{ENV_PERSONAL_DIR} must be an absolute folder, got "{raw}"')
            if raw and not os.path.isdir(raw):
                raise PersonalError(f"the personal folder is missing: {raw} (it is never made here)")
            return os.path.normpath(raw) if raw else ""
        if os.environ.get(ENV_TEST_MODE, "") == "1":
            return ""
    switch = os.path.join(folder, *SWITCH_PARTS)
    if not os.path.exists(switch):
        return ""
    value = _text(_read_object(switch), SETTING)
    if not value or not os.path.isabs(value):
        raise PersonalError(f'{switch} has no absolute "{SETTING}"')
    value = os.path.normpath(value)
    if not os.path.isdir(value):
        raise PersonalError(f"the personal folder is missing: {value} (it is never made here)")
    return value


def settings_path(folder):
    """Return the one settings file of the program in `folder`: every reader and writer asks here.

    A personal folder without the settings file, while data\\config.json still holds them, stops:
    anything saved there would hide the real settings.
    """
    folder = os.path.abspath(str(folder))
    if _is_running_program(folder):
        data = os.environ.get(ENV_DATA_DIR, "").strip()  # a test run's data folder wins
        if data:
            if not os.path.isabs(data):
                raise PersonalError(f'{ENV_DATA_DIR} must be an absolute folder, got "{data}"')
            return os.path.join(os.path.normpath(data), "config.json")
    today = os.path.join(folder, "data", "config.json")
    mine = root(folder)
    if not mine:
        return today
    path = os.path.join(mine, "config.json")
    if not os.path.isfile(path) and os.path.isfile(today):
        raise PersonalError(f"the settings are not in your folder yet: copy {today} to {path}")
    return path


def chosen_store(folder):
    """Return the key store name the personal folder chose for this program folder, else ""."""
    folder = os.path.abspath(str(folder))
    mine = root(folder)
    path = os.path.join(mine, KEY_STORE_FILE) if mine else ""
    if not path or not os.path.exists(path):
        return ""
    data = _read_object(path)
    owner = _text(data, "program_folder")
    if not owner or os.path.normcase(os.path.abspath(owner)) != os.path.normcase(folder):
        return ""  # a choice counts only for the program folder it names
    return _text(data, "service")


def derived_store(folder):
    """Return the credential store name made from a program folder, so two folders never share one.

    The folder's full path with A-Z made a-z, then the folder's own letters and digits (20 at most)
    and the first 12 hex digits of that path's SHA-256. Setup (settings_page\\helpers\\first_run.py)
    and the uninstaller make the same name the same way; a test holds Setup's copy to this one.
    """
    path = os.path.abspath(str(folder)).replace("/", "\\").rstrip("\\")
    path = "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in path)
    leaf = "".join(c for c in path.rsplit("\\", 1)[-1] if c.isascii() and c.isalnum())[:20]
    digest = hashlib.sha256(path.encode("utf-8")).hexdigest()[:12]
    return STORE_PREFIX + (leaf + "-" if leaf else "") + digest


def key_store_name(folder):
    """Return the credential store name of the program in `folder`: the one your folder chose for
    it, else the name made from the folder itself."""
    return chosen_store(folder) or derived_store(folder)


def _inside(base, relative):
    """Return the file `relative` inside `base`, or None when it is missing or outside `base`."""
    if not base or not relative:
        return None
    path = os.path.normpath(os.path.join(base, relative))
    try:
        real = os.path.normcase(os.path.realpath(base))
        target = os.path.normcase(os.path.realpath(path))
        if os.path.commonpath([real, target]) != real or not os.path.isfile(target):
            return None
    except (ValueError, OSError):  # another drive, a bad character
        return None
    return path


def resolve(folder, rel, default=None):
    """Return the first file there is: your folder's `rel`, then `default`, else None.

    `default` is a path inside the program folder.
    """
    folder = os.path.abspath(str(folder))
    for base, relative in ((root(folder), rel), (folder, default)):
        found = _inside(base, relative)
        if found:
            return found
    return None


# Your own tools (plan step 13, design line D6). Only your folder's tools\tools.json decides
# what loads: {"tools": ["name", ...]}, each from tools\<name>\tool.py. A tool may say which
# tools-interface number it was built for (TOOLS_INTERFACE = 1 at the top of tool.py); no
# number means this one. The setting "custom_tools_dir" (blank = "tools") may move the folder,
# but only to another place inside your folder.

TOOLS_INTERFACE = 1
TOOLS_SETTING = "custom_tools_dir"
TOOLS_DEFAULT = "tools"
TOOLS_LIST = "tools.json"
TOOL_FILE = "tool.py"
TOOL_MODULE_PREFIX = "personal_tool_"
_TOOL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\Z")
_tools_log = logging.getLogger("assistant.tools")


def _drive_is_remote(path):
    """True for a mapped network drive letter (Windows only)."""
    drive = os.path.splitdrive(path)[0]
    if os.name != "nt" or len(drive) != 2:
        return False
    try:
        import ctypes
        return ctypes.windll.kernel32.GetDriveTypeW(drive + "\\") == 4  # DRIVE_REMOTE
    except (AttributeError, OSError):
        return False


def _is_network(path):
    """True for a \\\\server\\share path or a mapped network drive; read from the text first."""
    text = str(path).replace("/", "\\")
    upper = text.upper()
    if upper.startswith("\\\\?\\") and not upper.startswith("\\\\?\\UNC\\"):
        return _drive_is_remote(text[4:])  # a long local path
    return text.startswith("\\\\") or _drive_is_remote(text)


def _tools_folder(folder, mine):
    """Return your tools folder, or raise PersonalError when the setting points somewhere refused."""
    value = ""
    config = settings_path(folder)
    if os.path.isfile(config):
        try:
            value = _text(_read_object(config), TOOLS_SETTING)
        except PersonalError:
            value = ""  # the program's own settings reader reports that file
    value = value or TOOLS_DEFAULT
    refused = f'"{TOOLS_SETTING}" names a network folder: tools load only from your own folder'
    if _is_network(value) or _is_network(mine):
        raise PersonalError(refused)
    path = os.path.normpath(os.path.join(mine, value))
    try:
        base = os.path.normcase(os.path.realpath(mine))
        real = os.path.normcase(os.path.realpath(path))
        inside = os.path.commonpath([base, real]) == base
    except (ValueError, OSError):
        inside = False
    if not inside:
        raise PersonalError(f'"{TOOLS_SETTING}" is outside your folder: tools load only from inside it')
    if _is_network(real):
        raise PersonalError(refused)
    return path


def _interface_of(source):
    """Return the TOOLS_INTERFACE a tool's source sets at its top, None when it sets none."""
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "TOOLS_INTERFACE" for t in node.targets):
            value = node.value
            return value.value if isinstance(value, ast.Constant) else "unreadable"
    return None


def _forget(module_name):
    for name in [n for n in sys.modules if n == module_name or n.startswith(module_name + ".")]:
        del sys.modules[name]


def _load_one(tools_dir, name):
    """Return (module, "") for a loaded tool, or (None, the reason it was skipped)."""
    if not isinstance(name, str) or not _TOOL_NAME.match(name):
        return None, f"refused: {name!r} is not a plain folder name inside the tools folder"
    path = _inside(tools_dir, os.path.join(name, TOOL_FILE))
    if not path:
        return None, f"refused: it has no {TOOL_FILE} inside the tools folder"
    try:
        with open(path, encoding="utf-8-sig") as f:
            number = _interface_of(f.read())
    except (OSError, ValueError, SyntaxError) as exc:
        return None, f"{TOOL_FILE} cannot be read: {exc.__class__.__name__}"
    if number is not None and number != TOOLS_INTERFACE:
        return None, (f"refused: built for tools-interface {number}, "
                      f"this program has tools-interface {TOOLS_INTERFACE}")
    module_name = TOOL_MODULE_PREFIX + name.replace("-", "_")
    spec = importlib.util.spec_from_file_location(
        module_name, path, submodule_search_locations=[os.path.dirname(path)])
    module = importlib.util.module_from_spec(spec)
    _forget(module_name)
    sys.modules[module_name] = module  # so the tool can import its own files: from .helper import x
    try:
        spec.loader.exec_module(module)
    except (Exception, SystemExit) as exc:
        _forget(module_name)
        return None, f"did not load: {exc.__class__.__name__}: {str(exc)[:200]}"
    return module, ""


def load_tools(folder):
    """Load the tools your folder lists for the program in `folder`.

    Returns (loaded, skipped): {name: module} and {name: why it was skipped}. No personal folder,
    no tools folder or no tools.json loads nothing, quietly. A tools folder that is refused is
    skipped under "custom_tools_dir", a tools.json that cannot be read under "tools.json".
    """
    loaded, skipped = {}, {}
    folder = os.path.abspath(str(folder))
    mine = root(folder)
    if not mine:
        return loaded, skipped
    try:
        tools_dir = _tools_folder(folder, mine)
    except PersonalError as exc:
        skipped[TOOLS_SETTING] = str(exc)
        _tools_log.warning("Your tools were not loaded: %s", exc)
        return loaded, skipped
    listing = os.path.join(tools_dir, TOOLS_LIST)
    if not os.path.isfile(listing):
        return loaded, skipped
    try:
        names = _read_object(listing).get("tools")
        if not isinstance(names, list):
            raise PersonalError(f'{listing} has no "tools" list')
    except PersonalError as exc:
        skipped[TOOLS_LIST] = str(exc)
        _tools_log.warning("Your tools were not loaded: %s", exc)
        return loaded, skipped
    for name in names:
        key = name if isinstance(name, str) else repr(name)
        if key in loaded or key in skipped:
            continue
        module, why = _load_one(tools_dir, name)
        if module is None:
            skipped[key] = why
            _tools_log.warning("Tool %s skipped: %s", key, why)
        else:
            loaded[key] = module
            _tools_log.info("Tool %s loaded from %s", key, module.__file__)
    return loaded, skipped


# Your own copies of program files (separation plan step 14). A listed tool may hold a copy of a
# program file at the same relative path: tools\cinema\services\cinema.py stands for
# services\cinema.py. Only tools.json decides, with load_tools' name and folder rules. A tool
# holding a .py file that does not compile is not used at all (its files import each other), and
# the program's own files are used. A copy whose bytes differ from the program's is still used,
# with a warning naming it. Nothing here raises: any problem means the program's own files.

_compiled = {}  # path -> (size, mtime, compiles)


def _compiles(path):
    try:
        stat = os.stat(path)
        key = (stat.st_size, stat.st_mtime_ns)
        if _compiled.get(path, (None, None, None))[:2] == key:
            return _compiled[path][2]
        with open(path, "rb") as f:
            compile(f.read(), path, "exec", dont_inherit=True)
        ok = True
    except (OSError, ValueError, SyntaxError):
        ok, key = False, None
    _compiled[path] = (*(key or (None, None)), ok)
    return ok


def _tool_is_sound(tool_dir, name):
    """True when every .py file of the tool compiles; else warn naming the first that does not."""
    for here, dirs, files in os.walk(tool_dir):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for file in files:
            path = os.path.join(here, file)
            if file.lower().endswith(".py") and not _compiles(path):
                _tools_log.warning("Tool %s is not used: %s does not compile, so the program's "
                                   "own files are used", name, path)
                return False
    return True


def _listed_tool_dirs(folder):
    """Return [(name, folder)] of the usable tools your folder lists, in their order."""
    mine = root(folder)
    if not mine:
        return []
    tools_dir = _tools_folder(folder, mine)
    listing = os.path.join(tools_dir, TOOLS_LIST)
    if not os.path.isfile(listing):
        return []
    names = _read_object(listing).get("tools")
    if not isinstance(names, list):
        raise PersonalError(f'{listing} has no "tools" list')
    found, seen = [], set()
    for name in names:
        if not isinstance(name, str) or not _TOOL_NAME.match(name) or name in seen:
            continue
        seen.add(name)
        path = _inside(tools_dir, os.path.join(name, TOOL_FILE))
        if not path:
            continue
        try:
            with open(path, encoding="utf-8-sig") as f:
                number = _interface_of(f.read())
        except (OSError, ValueError, SyntaxError):
            continue
        if number is not None and number != TOOLS_INTERFACE:
            continue
        tool_dir = os.path.dirname(path)
        if _tool_is_sound(tool_dir, name):
            found.append((name, tool_dir))
    return found


def _same_bytes(one, other):
    try:
        with open(one, "rb") as a, open(other, "rb") as b:
            return a.read() == b.read()
    except OSError:
        return False


def _usable_tools(folder):
    try:
        return _listed_tool_dirs(folder)
    except (PersonalError, OSError, ValueError) as exc:
        _tools_log.warning("Your tools' copies are not used, the program's own files are: %s", exc)
        return []


def usable_tool_dirs(folder):
    """Return [(name, folder)] of the usable tools your folder lists for the program in `folder`,
    in their order; [] when there are none or they cannot be read."""
    return _usable_tools(os.path.abspath(str(folder)))


def file_inside(base, relative):
    """Return the file `relative` inside the folder `base`, or None when missing or outside."""
    return _inside(base, relative)


def _warn_if_differs(name, copy, own, rel):
    """Warn, naming `rel` only, when the program has its own file and the copy's bytes differ."""
    if os.path.isfile(own) and not _same_bytes(copy, own):
        _tools_log.warning("Tool %s: its %s differs from the program's own; yours is used",
                           name, rel)


def tool_file(folder, rel):
    """Return the first listed tool's copy of the program file `rel` (relative to the program
    folder), or None: then the program's own file is used."""
    folder = os.path.abspath(str(folder))
    rel = os.path.normpath(str(rel))
    if os.path.isabs(rel) or rel.startswith(".."):
        return None
    for name, tool_dir in _usable_tools(folder):
        copy = _inside(tool_dir, rel)
        if not copy:
            continue
        _warn_if_differs(name, copy, os.path.join(folder, rel), rel)
        return copy
    return None


def tool_package_dirs(folder, package):
    """Return the listed tools' folders for the program package `package` (for example
    "services"), first tool first, warning for each copy whose bytes differ from the program's."""
    folder = os.path.abspath(str(folder))
    found = []
    for name, tool_dir in _usable_tools(folder):
        here = os.path.join(tool_dir, package)
        if not os.path.isdir(here):
            continue
        for file in sorted(os.listdir(here)):
            copy = os.path.join(here, file)
            if file.lower().endswith(".py") and os.path.isfile(copy):
                _warn_if_differs(name, copy, os.path.join(folder, package, file),
                                 os.path.join(package, file))
        found.append(here)
    return found


if __name__ == "__main__":
    # python -I util\personal.py --tool-file <program folder> <relative path>: prints the copy
    # that is used, or nothing (settings_page\open-settings.ps1 asks here, so the rule is one).
    if len(sys.argv) == 4 and sys.argv[1] == "--tool-file":
        print(tool_file(sys.argv[2], sys.argv[3]) or "")
        sys.exit(0)
    print("usage: personal.py --tool-file <program folder> <relative path>", file=sys.stderr)
    sys.exit(2)
