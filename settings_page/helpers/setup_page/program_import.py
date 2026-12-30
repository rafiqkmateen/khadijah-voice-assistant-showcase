r"""The one way to load a file of the installed program, by its folder.

The page reads some rules from the program it serves, never from a copy of them. Loading such a
file needs the program's own `util` or `services` for a moment, and the page may hold others of
the same names: here they are set aside, the file is loaded, and everything is put back.

The program's services\__init__.py is never run: it asks for the person's own tools, which opens
the switch file, the settings and the tools' own files. A bare stand-in takes its place.

Standard library only: this file can be loaded by its path alone.
"""

import importlib
import os
import sys
import threading
import types

PACKAGES = ("util", "services")
_lock = threading.Lock()  # the page's server answers on several threads; the import path is shared


def load(folder, name, needs):
    """Return the module `name` (such as "util.home_media") of the program in `folder`, or None.

    needs: the files that must be there, from the folder, or another folder's could be taken.
    None when one is missing, does not load or comes from elsewhere. The import path, the loaded
    modules and the bytecode setting are put back as they were, so nothing of the program stands
    in for another and no __pycache__ is left in it.
    """
    folder = os.path.abspath(folder)
    if not all(os.path.isfile(os.path.join(folder, file)) for file in needs):
        return None
    with _lock:
        path, bytecode, before = list(sys.path), sys.dont_write_bytecode, _loaded()
        for loaded in before:
            del sys.modules[loaded]
        if name.startswith("services."):
            sys.modules["services"] = _bare_services(folder)
        sys.path.insert(0, folder)
        sys.dont_write_bytecode = True
        importlib.invalidate_caches()
        try:
            module = importlib.import_module(name)
            return module if _all_from(folder) else None
        except Exception:  # boundary: a broken file costs only its own use, never the page
            return None
        finally:
            sys.path[:] = path
            sys.dont_write_bytecode = bytecode
            for here in (folder, *(os.path.join(folder, package) for package in PACKAGES)):
                sys.path_importer_cache.pop(here, None)
            for loaded in _loaded():
                del sys.modules[loaded]
            sys.modules.update(before)


def _loaded():
    """Return the loaded modules of the packages every program has, by name."""
    return {name: module for name, module in list(sys.modules.items())
            if name.split(".")[0] in PACKAGES}


def _bare_services(folder):
    package = types.ModuleType("services")
    package.__path__ = [os.path.join(folder, "services")]
    return package


def _all_from(folder):
    """Tell whether every util and services file loaded now is the program's own."""
    own = {os.path.normcase(os.path.join(folder, package)) for package in PACKAGES}
    return all(os.path.normcase(os.path.dirname(os.path.abspath(module.__file__))) in own
               for module in _loaded().values() if getattr(module, "__file__", None))
