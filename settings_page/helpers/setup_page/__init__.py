"""The installer's setup page in the browser (docs/project/setup-page-build.md).

A small server on this computer only serves the page, checks each choice and saves the same
settings file first_run.py writes. It imports first_run.py from the folder beside it, so that
folder is put on the import path here, whichever way the page is started.
"""

import os
import sys

_INSTALLER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _INSTALLER not in sys.path:
    sys.path.insert(0, _INSTALLER)


def __getattr__(name):
    r"""Give `from setup_page import choices` (or keys) this folder's page, whatever it runs as.

    The page lives in settings_page\page and runs as the package k2_setup_page; first_run.py (also
    run for the typed Setup) asks for its files as setup_page.choices and setup_page.keys. One
    copy of each answers both, so there is no keys.py in this folder.
    """
    if name not in ("choices", "keys"):
        raise AttributeError(name)
    import importlib
    import importlib.util

    loaded = getattr(sys.modules.get("first_run"), "PAGE_CHOICES", None)
    if loaded is not None:  # the page is already loaded, under whatever name: never a second copy
        return importlib.import_module(loaded.__name__.rpartition(".")[0] + "." + name)
    if "k2_setup_page" not in sys.modules:
        page = os.path.join(os.path.dirname(_INSTALLER), "page")
        spec = importlib.util.spec_from_file_location(
            "k2_setup_page", os.path.join(page, "__init__.py"), submodule_search_locations=[page])
        package = importlib.util.module_from_spec(spec)
        sys.modules["k2_setup_page"] = package
        spec.loader.exec_module(package)
    return importlib.import_module("k2_setup_page." + name)
