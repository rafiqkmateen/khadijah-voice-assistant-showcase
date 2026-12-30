r"""The Node.js update helper (CL-062): a separate program that her server starts and leaves alone.

The Node.js installer closes the programs that use Node.js, and her server shares a console
with the WhatsApp bridge, so the installer stops her. This helper runs outside her server. It
stops her cleanly, installs Node.js, loads the bridge under the new version, puts the earlier
version back if that fails, keeps a notice for the next page, and always starts her again.

Run it by hand (from the install folder) only to repeat an update:
    .venv\Scripts\python.exe scripts\python\node_update_helper.py ^
        --installed 24.22.1 --available 26.13.0
"""

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main(argv=None):
    """Read the two versions and run the helper's whole job."""
    parser = argparse.ArgumentParser(description="Install a newer Node.js outside her server.")
    parser.add_argument("--installed", required=True, help="the Node.js version installed now")
    parser.add_argument("--available", required=True, help="the Node.js version to install")
    args = parser.parse_args(argv)
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    os.chdir(ROOT)
    from services import patch_node_helper

    patch_node_helper.run_node_helper(args.installed, args.available)


if __name__ == "__main__":
    main()
