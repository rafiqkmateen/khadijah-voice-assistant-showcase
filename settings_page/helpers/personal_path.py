r"""The settings helpers' way to util\personal.py, loaded by its path.

Loading by path puts no `util` package into sys.modules, so a later import of another folder's
util.config_loader (first_run's key file step) still gets that folder's own.
"""

import importlib.util
import os

# The program folder: the one the launcher names (ASSISTANT_PROJECT_ROOT, so a copy run from your
# tools folder still saves to the program's settings and key store), else three folders up.
PROGRAM_ROOT = os.path.abspath(os.environ.get("ASSISTANT_PROJECT_ROOT") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
def load_util(name, file):
    """Load one file of the program's util folder by its path, under `name`."""
    spec = importlib.util.spec_from_file_location(name, os.path.join(PROGRAM_ROOT, "util", file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_personal = load_util("assistant_personal", "personal.py")
_run_mode = load_util("assistant_run_mode", "run_mode.py")

PersonalError = _personal.PersonalError
chosen_store = _personal.chosen_store
key_store_name = _personal.key_store_name
settings_path = _personal.settings_path
# a store name as used: test mode puts its prefix in front (once; never the real store)
key_service = _run_mode.key_service
