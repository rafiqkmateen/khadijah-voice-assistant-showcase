"""What the setup page offers, how each choice is checked, and how the choices are saved.

One source of truth: the node ids are the app's own (features.py NODE_GROUP), without
Restart Claude (a button on its card now), with drs-companion (DRS
Companion, setup 1.0.14) in place of resolve-studio and premiere-pro in the drone section. The
answers are first_run.py's own questions, each passed through first_run.check, and they are
saved by first_run's own answers-file run, so the page writes the same settings file the
typed questions write. Only the keys in NEW_CONFIG_KEYS (and location.region) are added.

Keys never reach a file: they go to Windows' password safe through first_run's own store, under
the service name first_run.py uses, and the Google key file's text through the app's own
big-secret store (only when that store is this install's own).

After the answers-file run, save does what that run skips (2026-11-25): it records the screens
(the person's corrections from choices["screens"], else what first_run.screen_detect finds,
named against the saved ones without asking; saved screens not plugged in are kept), looks up
the city's newspapers and activities page through first_run.city_finders when none are saved
(a finder that fails never fails the save; the reply's notes say what was found), saves
"ai_service" (the AI that answers first) and "ai_services" (every AI ticked, 1.0.3), and
writes a recorded voice (save's voice=) as voice/personal-voice/sample.wav and sample.txt
when the local voice is picked. Every module is looked up on first_run when
used, so a stand-in put there is the one used.

One copy for both ways in (installer item 26): the owner's Settings saves through
k2_save.save, which writes only what the owner changed; save() below is the first-time
setup's. Every settings path comes from personal_path, which is the data folder's
config.json on a plain install.

This file is the one name the page, the server files and first_run reach (`choices`); the work is
split by job into the choices_*.py files beside it, each a layer above the ones it imports, and
none imports this one:

- choices_catalog: what the page offers (limits, sections, nodes, tools, AIs, the catalog)
- choices_text: plain words, key shapes, the key names and their check
- choices_words: the small words under nodes and menu entries
- choices_media: backdrops, the photo, the icon and the voice recording
- choices_computer: Windows' own settings and the screens this computer reports
- choices_check: the check of a sent choice set, and its answers for first_run
- choices_saved: what is saved, handed back to the page
- choices_save: the first-time setup's save
- choices_progress: the progress file and the typed questions' hand-over

The public names the callers read are re-exported here. A stand-in for the screen or Windows
readers goes on choices_computer, which owns found_screens and found_about with the code that
calls them (they are not re-exported, so a stand-in put here would fail loudly, not miss).
"""

import sys

import first_run
import setup_page  # noqa: F401  (puts first_run's folder on the import path)

first_run.PAGE_CHOICES = sys.modules[__name__]  # first_run's one copy of this page

from .choices_catalog import (  # noqa: E402,F401  (read as choices.NAME by the callers and the tests)
    ACCOUNT_NODES,
    AI_KEY_NAMES,
    AI_SERVICES,
    APP_ICON_FILE,
    APP_ICONS,
    BACKDROP_CHOICES,
    BACKDROP_NAME_MAX,
    BACKDROP_TITLE_MAX,
    BACKDROP_TOOLS,
    CALENDAR_CHOICES,
    KEY_FILE_MAX,
    KEY_FILE_NAME,
    KEY_FILE_QUESTION,
    KEY_TEXT_MAX,
    NAME_MAX,
    NEW_CONFIG_KEYS,
    NEW_SPORTS_KEY_NOTE,
    NODE_WORD_MAX,
    NODES_PER_SECTION,
    PHOTO_CHOICES,
    PLACE_TEXT_MAX,
    PROGRESS_FILE,
    SCREEN_KEYS,
    SCREENS_MAX,
    SECTION_NAME_MAX,
    SECTIONS,
    SETTINGS_ANSWERS,
    SETTINGS_LISTS,
    STORED_KEYS,
    TOOLS,
    URL_MAX,
    USAGE_NODES,
    VOICE_B64_MAX,
    VOICE_FOLDER,
    VOICE_MAX,
    VOICE_WORDS_MAX,
    WEBULL_KEYS,
    WEBULL_NODES,
    catalog,
)
from .choices_check import (  # noqa: E402,F401  (read as choices.NAME by the callers and the tests)
    no_ai_key_words,
    to_answers,
    validate,
)
from .choices_media import (  # noqa: E402,F401  (read as choices.NAME by the callers and the tests)
    backdrop_key_ok,
    backdrop_title,
    check_voice,
    keep_icon,
    saved_backdrops,
    saved_icon,
    saved_photo,
    saved_voice,
    section_names,
)
from .choices_progress import (  # noqa: E402,F401  (read as choices.NAME by the callers and the tests)
    apply_page_picks,
    keep_page_backdrops,
    save_progress,
    typed_defaults,
)
from .choices_save import (  # noqa: E402,F401  (read as choices.NAME by the callers and the tests)
    save,
)
from .choices_saved import (  # noqa: E402,F401  (read as choices.NAME by the callers and the tests)
    saved_cinema,
    saved_marks_state,
    saved_progress,
)
from .choices_text import (  # noqa: E402,F401  (read as choices.NAME by the callers and the tests)
    KEY_LOOKS,
    clean_text,
)
from .choices_words import (  # noqa: E402,F401  (read as choices.NAME by the callers and the tests)
    node_word,
    saved_menu_places,
    saved_node_words,
)
