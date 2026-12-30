"""Khadijah's Settings page: the regular setup page with its private pieces (CL-368).

First built by the old add-on's builder; since the folder layout job (step E, Tier 3) it is
Khadijah's own, kept by hand in settings_page/page/. It runs under its own package name,
k2_setup_page, and imports its own modules only relatively. The set-up helpers it uses that
write nothing (first_run's read-only parts, process_media's names and FFmpeg command,
companion_setup's notice, setup_page's key checks) are its own copies in settings_page/helpers/,
put first on the import path here, so nothing outside settings_page is borrowed.
"""

import os
import sys

_HELPERS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "helpers")

if _HELPERS not in sys.path:
    sys.path.insert(0, _HELPERS)
