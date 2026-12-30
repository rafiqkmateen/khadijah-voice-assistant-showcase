r"""The program's services. Your own tools come first (separation plan step 14): a tool listed in
your folder's tools\tools.json that holds a services\ folder (for example tools\cinema\services\
cinema.py) is put at the front of this package's path, so `from services.cinema import ...` gets
your copy under the same name, and every other service stays the program's. No personal folder,
or nothing listed: nothing changes. This file never imports settings (settings imports it).
"""

import logging as _logging
import os as _os

from util import personal as _personal

try:
    __path__[:0] = _personal.tool_package_dirs(  # noqa: F821  (set by the import system)
        _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "services")
except Exception as _exc:  # kept on purpose: your tools must never stop the program; its own files are used
    _logging.getLogger("assistant.tools").warning("Your tools' services are not used: %s: %s",
                                                  type(_exc).__name__, _exc)
