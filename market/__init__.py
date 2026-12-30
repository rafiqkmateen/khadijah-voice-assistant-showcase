r"""The program's market modules. Your own tools come first, as in services\__init__.py: a tool
listed in your folder's tools\tools.json that holds a market\ folder (for example
tools\<tool name>\market\report_data.py) is put at the front of this package's path, so
`from market import report_data` gets that copy, in the server and in a script the report route
starts (it finds the program from ASSISTANT_PROJECT_ROOT). Every other market module stays the
program's. No personal folder, or nothing listed: nothing changes. This file never imports
settings.
"""

import logging as _logging
import os as _os

from util import personal as _personal

try:
    __path__[:0] = _personal.tool_package_dirs(  # noqa: F821  (set by the import system)
        _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "market")
except Exception as _exc:  # your tools never stop the program: its own files are used
    _logging.getLogger("assistant.tools").warning("Your tools' market files are not used: %s: %s",
                                                  type(_exc).__name__, _exc)
