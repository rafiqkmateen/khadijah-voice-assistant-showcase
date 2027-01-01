## 20. Settings

Purpose: every value in `settings.py` that you may change by hand, every key in `data\config.example.json`, and the page's own timing values, in plain words.
Owner: the owner. Version 0.9.34 (0.9.34: the newspapers and exchange rate of Setup count on this digest too, CL-402, 2026-12-31; 0.9.33: Brief me shares `ASK_MAX_PER_HOUR`, CL-401, 2026-12-31; 0.9.32: `ASK_MAX_PER_HOUR`, CL-400, 2026-12-31; 0.9.31: the exchange rate settings added, and what the headline limit and `voice_speak_as` cover, 2026-12-30; 0.9.30: an ElevenLabs key written in the file is ignored like every other key, 2026-12-30; 0.9.29: which setting names the clips folder, the rate history for each currency, how long the whole test suite takes, removing a link on the private Settings page, and the settings that were missing here, 2026-12-30; 0.9.28: a first list of nodes keeps the System nodes and an installed DRS Companion, 2026-12-29; 0.9.27: a first list of nodes leaves DRS Companion out, 2026-12-29; 0.9.26: the private Settings page changes `nodes_on` and `tools_on` in a copy made by Setup, 2026-12-29; 0.9.25: the address of the water, power and gas alert page, 2026-12-27; 0.9.24: a link of your own that cannot be opened and is already in the file stays, 2026-12-27; 0.9.23: which links of your own a Save takes out of the settings, and what it says of the others, 2026-12-26; 0.9.22: the position box of the Settings page and Setup, 2026-12-25; 0.9.21: a latitude or longitude that is not a finite number, in Setup and on the Settings page, 2026-12-25; 0.9.20: what happens to a hidden mark in the address or the name of a link of your own, to an address no browser can read and to the picture of a section that is gone, 2026-12-25; 0.9.19: the choices saved about films, `CINEMA_CITY_CHOICE`, 2026-12-24; 0.9.18: what the page takes from `/api/features`, the cinema and sports names it shows, and a latitude or longitude that is not finite, 2026-12-25; 0.9.17: all eight models and their keys, `MORE_AI_KEYS` and `ai_service`, the clock on every install, and Setup is built, 2026-12-24; 0.9.16: Sonnet 5.6 and Opus in the models' rows, CL-387, 2026-12-24; 0.9.15: `MARKET_PAGE_READ`, and `COMPANION_SHORTCUT` removed, 2026-12-23; 0.9.14: what a city record gives Local News, 2026-12-22; 0.9.13: Coming Soon's address as Setup saves it, `cinema.coming_soon_url`, and what a city record fills for that card, 2026-12-22; 0.9.12: the city record, `CITY_RECORD_ID`, `CINEMA_TIME_ZONE` and `CINEMA_PARTS_RECORD`, 2026-12-22; 0.9.11: what the page does with `tools_on` and `menu_places` in a copy made by Setup, 2026-12-22; 0.9.10: the notes folder by kind of install and long calendar lines, 2026-12-22; 0.9.9: Setup's everyday-tool ticks, the reports folder and automatic updates by kind of install, 2026-12-22; 0.9.8: which nodes are on in a copy made by Setup, 2026-12-22; 0.9.7: `VERSION` is 1.1.0, 2026-12-20; 0.9.6: `VERSION` is 1.0.0, the first numbered release, 2026-12-19; 0.9.5: the DaVinci Resolve Studio node is now DRS Companion, CL-348, 2026-12-03; 0.9.4: the sports card's key `highlightly_api_key`, CL-343, 2026-12-03; 0.9.3: `SORTER_SHADOW` is `False`, CL-339, 2026-12-03; 0.9.2: five missing settings added, the cinema page, the settings not read today and `config.example.json` brought up to date, and two menu sections renamed to AI and Drone Ops & Editing, 2026-11-26; 0.9.1: `THESIS_MODEL`, 2026-11-25; 0.9.0: every key in `config.example.json` and the page's timing values added from the earlier guides, each checked against today's code, 2026-11-16; 0.8.8: The City's WhatsApp card's limits named, 2026-11-16; 0.8.7: System Subsystems is now called System Applications, the owner's order, 2026-11-15; 0.8.6: a reply's patch check installs only when his own words asked, CL-125, 2026-11-13; earlier-app wording removed, 2026-11-12; 0.8.4: the two Thesis limits raised by CL-102, 2026-11-12; 0.8.3: the real Reverse Engineer tool settings, 2026-11-09; 0.8.2: the sorter's two settings added, 2026-11-07; 0.8.1: checked against `settings.py` again, the face, voice and Missions rows corrected, one repeated row merged; 0.8.0: the update path settings added by CL-051, agreed by the owner 2026-11-03; 0.7.1: the folder holds the finished render only; 0.7.0: Resolve's renders always go in `Media to work on\Davinci`, and the render result entered, agreed by the owner 2026-11-03; 0.6.0: the F5 rows removed with the F5 code; 0.5.1 agreed by the owner 2026-11-03; 0.5.1: the render preset entered; 0.5.0: one local voice and the online backup, miles, the owner's render preset, plain words, Known gaps replaced). Date: 2026-12-31. Checked against `settings.py` by script (see Open items): every name in the `settings.py` tables exists in it, and every name in it is listed.

`settings.py`, in the install folder, holds every value you may want to change by hand: names, model routing, search,
the helper scripts, the local-only rules and the file paths. The tables below list every assignment in it, grouped by
area, in plain words. `<install>` means the install folder (the folder that holds `server.py`); `~` means your own user
folder (`C:\Users\you`). Your own answers from setup are not here: they live in `data\config.json`, or in `config.json` in your personal folder when `config\personal.json` names one (`util\personal.py`; where this guide says `data\config.json`, it means that file). Keys and passwords are not in that file at all:
they live in the Windows credential store (see "Keys" below).

Two kinds of value are here. Most are plain values, used as written. The last table's values are filled in from
`config.json` when the server starts (by `settings.load()`), so editing them in `settings.py` changes nothing; change them
by changing `data\config.json`; a key is changed with `scripts\python\set_key.py` (see "Keys" below). Any other change: back up the file, change only the value after `=`, check it with `.venv\Scripts\python.exe -m py_compile settings.py`, and restart. A change takes effect after a restart.

### Name and wake phrase

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| The name used when `config.json` gives none | `DEFAULT_ASSISTANT_NAME` | `Assistant` | The real name is set in `data\config.json` (`assistant_name`); Setup asks for it. |
| The longest name kept | `ASSISTANT_NAME_MAX_CHARS` | `40` | Characters. Longer names are cut. |
| Other short messages that wake the assistant like "Hey <name>" | `EXTRA_ACTIVATION_PHRASES` | `activate` | Add more inside the brackets, each in quotes. |
| The assistant's name, on the page in capitals and in its instructions | `ASSISTANT_NAME` | filled from `config.json` at start | `Assistant` until then. |
| Other spellings of her name that speech recognition makes | `NAME_VARIANTS` | empty | Filled at start from `config.json`'s `name_spellings`; each wakes her ("Hey Kadija") and may lead a command. |
| Every phrase that wakes it | `ACTIVATION_PHRASES` | "Hey <name>", then `activate` | Built at start from the three rows above. |
| The one wake phrase its instructions expect | `CANONICAL_ACTIVATION` | "Hey <name>" | Built at start. |
| Other names a spoken command may start with, besides the assistant's own | `EXTRA_WAKE_WORDS` | empty | Filled at start from `config.json`'s `extra_wake_words`; they lead a command, they do not wake it. |
| The longest such name kept | `WAKE_WORD_MAX_CHARS` | `40` | Characters. |
| The longest message that can count as a wake phrase | `ACTIVATION_MAX_WORDS` | `6` | Words. |
| How close a message must be to a wake phrase (0 to 1) | `ACTIVATION_SIMILARITY` | `0.75` | Higher is stricter. Letters keep their accents when they are compared; only this closeness lets an accented spelling through. |
| The file listing the different ways a wake phrase was heard | `ACTIVATION_LOG` | `<install>\data\activation-heard.txt` | Section 21. |
| How many lines that file keeps | `ACTIVATION_LOG_MAX_LINES` | `200` | The newest are kept. |
| The assistant's version number | `VERSION` | `1.1.0` | The new app's own number. It follows Semantic Versioning; 1.0.0 was the first numbered release. |
| The day the build was started | `BUILD_START_DATE` | `2026-11-01` | The day the new build started. |

### Opening a node by voice (only with nodes)

A node answers by voice only when `config.json` has `"nodes": true` and its group under `"features"` is `true` (`features.node_enabled`, `NODE_GROUP` in `features.py`). When Setup saved single ticks (`"nodes_on"`, a list of node ids), only the nodes in that list are on, whatever their groups say; an empty list means none. In a copy made by Setup the private Settings page changes that list, one tick at a time, and turns on the group of a node it ticks (`_node_ticks` in `settings_page\page\k2_save.py`); with no list saved it first writes every node that is on, and the System nodes, which Home shows with System off too (`nodes_to_start` in `settings_page\page\k2_page.py`). DRS Companion is written only where it is already installed or he ticks it, since its program is downloaded once the list names it; a Save after that checks it and updates an older copy. Adobe Premiere Pro is on only by its tick or, with no list, in a copy made by Setup (`"template": true`) with the `video` group on (`SETUP_ONLY_NODES`). With `nodes` false every node is silent and the model answers "open ..." with its refusal; this was the state of the new app's `data\config.json` until 2026-11-02, when the owner's laptop was set to `true` for `nodes` and all nine groups. The server reads `config.json` once, so a change needs a Restart. How the commands work: page 11.6.

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| How close a spoken name must be to a node's name when the letters do not match exactly (0 to 1) | `OPEN_NODE_FUZZY_MIN` | `0.80` | Compared both by spelling and by sound. |
| How far the best match must beat the next best | `OPEN_NODE_FUZZY_MARGIN` | `0.10` | Closer than this opens nothing. |
| The lowest score at which she asks "Did you mean ...?" instead of staying quiet | `OPEN_NODE_ASK_MIN` | `0.72` | Below it, the message goes to the model. |
| How far ahead of the runner-up one node must be for her to ask about that node alone | `OPEN_NODE_ASK_LEAD` | `0.15` | A race closer than `OPEN_NODE_FUZZY_MARGIN` (`0.10`) offers the closest two or three; a lead from there up to `0.15` offers none, and the message goes to the model. |
| How long her "Did you mean ...?" waits for your answer | `ASK_BACK_SECONDS` | `120` | Seconds. After that your next message is a normal one. |

### Models and routing (18.5, 18.6)

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| The only models the assistant can use | `MODELS` | `haiku` = `claude-haiku-5-5`, `sonnet` = `claude-sonnet-5-6`, `opus` = `claude-opus-5-6`, `gemini` = `gemini-3.8-flash`; and `chatgpt`, `grok`, `deepseek` and `muse`, with their ids in `llm\openai_style.py` | Written once, with their prices: the first four in `llm\client.py`, the others in `llm\openai_style.py`; this is the same list. |
| The model used when nothing else is picked | `DEFAULT_MODEL_KEY` | `haiku` | While Claude answers first; which AI does is said in 18.5. |
| How hard Sonnet and Opus are asked to think | `SONNET_EFFORT` | `medium` | |
| The longest Sonnet or Opus reply | `SONNET_MAX_TOKENS` | `1500` | Tokens (a token is a small piece of a word); their thinking comes out of it too. Raise it only if the log shows "Model stopped early" for one of them. |
| How many times an hour model routing may lift a message to Sonnet | `AUTO_HEAVY_MAX_PER_HOUR` | `10` | |
| How many Great Debates may start in an hour | `ORACLE_MAX_PER_HOUR` | `6` | Only with Market Research. Each debate is up to nine Haiku calls. |
| How many small questions the cards may ask an AI in an hour | `ASK_MAX_PER_HOUR` | `30` | Ask on the Flush card and Brief me on a calendar event. All cards that ask this way share it, and a question that got no answer counts too. |
| How many routing checks may be made in an hour | `CLASSIFIER_MAX_PER_HOUR` | `60` | Over the limit, a message counts as easy. |
| How long a routing check may take | `CLASSIFIER_TIMEOUT_SECONDS` | `4` | Seconds. Longer counts as easy. |
| How long a picked model lasts with no messages | `MODEL_IDLE_RESET_SECONDS` | `300` | Seconds (5 minutes); then back to the one that answers first. |
| The models that stay once picked: all but Haiku | `MANUAL_MODEL_KEYS` | `sonnet`, `opus`, `gemini`, `chatgpt`, `grok`, `deepseek`, `muse` | Model routing never changes a picked one. Of these it chooses only Sonnet, for a hard message. |
| The longest Gemini reply | `GEMINI_MAX_TOKENS` | `1024` | Tokens. Gemini's thinking is counted in it too. |
| How much Gemini thinks | `GEMINI_THINKING_LEVEL` | `low` | `low`, `medium` or `high`. |
| An optional version header sent to Gemini | `GEMINI_API_REVISION` | empty | Empty sends none. |
| The longest Haiku reply | `DEFAULT_MAX_TOKENS` | `300` | Tokens. |
| Words that make a message hard | `HEAVY_TRIGGERS` | `outline`, `draft`, `write a`, `script`, `analyze`, `compare`, `plan`, `strategy`, `brainstorm`, `step by step`, `in detail`, `explain how`, `rewrite`, `summarize this` | Also with an `s`, `es` or `ing` ending. Over 40 words also counts as hard. |
| Patterns that make a message easy | `EASY_PATTERNS` | eight: a greeting at the start; thanks, thank you or cheers; "what time" or "what is the time"; weather or temperature; task or tasks; what, who, when or where followed by is, are, was or were at the start; how many, much, old, far or tall; yes, no, ok, okay, sure, stop or cancel at the start | A hard word (the row above) or a length over 40 words wins over these, except in a message that says task or tasks, or one under 8 words that matches one of these: those are easy. Any other message under 8 words with no hard word is easy too. |
| The phrase that sends one reply to Sonnet (Opus when it is picked) | `THINK_HARD_PATTERN` | "think hard", as a whole phrase, any capitals | |

### The server log (21)

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| How many characters of each model reply and summary the server log keeps | `REPLY_LOG_CHARS` | `400` | `0` keeps only the length. |
| The server log file | `ASSISTANT_LOG` | `<install>\logs\assistant_server.log` | |

### Web search (18.7)

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| Which search service is tried first | `SEARCH_PROVIDER` | `tavily` | Any other value means DuckDuckGo only. |
| How many results Tavily returns | `TAVILY_MAX_RESULTS` | `5` | |
| How long a Tavily search may take | `TAVILY_TIMEOUT_SECONDS` | `8` | Seconds. |
| Tavily searches allowed an hour | `TAVILY_MAX_PER_HOUR` | `30` | Over it, DuckDuckGo. |
| Tavily searches allowed a calendar month | `TAVILY_MONTHLY_LIMIT` | `900` | Over it, DuckDuckGo until next month, said once. |
| Tavily's address | `TAVILY_URL` | `https://api.tavily.com/search` | |
| The file that counts this month's Tavily searches | `TAVILY_USAGE_FILE` | `<install>\data\tavily-usage.json` | Section 21. |

### The voice (18.1)

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| Which engine speaks | `VOICE_ENGINE` | `omni` | `omni` is OmniVoice, the one local voice; `elevenlabs` is the online voice, the only backup. The older names `f5` and `personal` become `omni`. Filled from `config.json`'s `voice_engine` at start. |
| The folder that holds the voice sample | `PERSONAL_VOICE_DIR` | `<install>\voice\personal-voice` | Holds her voice sample; never packaged. |
| The voice sample | `PERSONAL_VOICE_SAMPLE` | `<voice folder>\sample.wav` | The words spoken in it are `sample.txt` beside it. OmniVoice uses it. |
| The speech server's port | `PERSONAL_VOICE_PORT` | `3102` | Loopback only. OmniVoice's speech server uses it. |
| Longest wait for one piece of a local voice | `PERSONAL_VOICE_TIMEOUT_SECONDS` | `30` | Seconds. |
| OmniVoice's folder | `OMNIVOICE_DIR` | `<install>\voice` | The speech server runs from here. The sample is the one above. |
| OmniVoice's own Python | `OMNIVOICE_PYTHON` | `<install>\.venv-voice\Scripts\python.exe` | |
| OmniVoice's pace | `OMNIVOICE_SPEED` | `0.65` | Below 1 is slower. |
| Spelling a name or word the way it should be said | `VOICE_SPEAK_AS` | a short list of word and spoken-spelling pairs | Used while `config.json` `voice_speak_as` is empty. For a name she says wrongly, add a pair there, such as `"Edinburgh": "ED-in-bur-ah"`. `_CODE_SPEAK_AS` is the copy of this list that comes back when the setting is emptied; do not change it. |

### Her live face (11.19)

The face software is not part of the project (about 10 GB, hand-built). The six paths marked "from `face_live_root`" are empty until `data\config.json` names that folder (see the last table), and the live face is off while they are empty.

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| The face service's port, on this PC only | `FACE_LIVE_PORT` | `3104` | |
| The picture of her loop she rests on | `FACE_LIVE_REST_FRAME` | `225` | Second 9.0 at 25 pictures a second. |
| The slowest speed that still counts as live | `FACE_LIVE_MIN_FPS` | `23` | Pictures a second. Slower, and the loop plays for a while. |
| The face service's program | `FACE_LIVE_SCRIPT` | `<install>\voice\face_live_server.py` | |
| The face software's folder | `FACE_LIVE_DIR` | from `face_live_root`: `<root>\voice\face-live` | Holds its own Python and the models. |
| Its Python | `FACE_LIVE_PYTHON` | from `face_live_root`: `<face folder>\.venv\Scripts\python.exe` | |
| The mouth-model code | `FACE_LIVE_MUSETALK_DIR` | from `face_live_root`: `<face folder>\repo` | |
| Her prepared face | `FACE_LIVE_AVATAR_DIR` | from `face_live_root`: `<repo>\results\v15\avatars\her_face` | Her loop, prepared once. |
| The cut-out of her loop | `FACE_LIVE_MATTE` | from `face_live_root`: `<root>\sources\face\face_alpha_b.mkv` | A `face_alpha_b.mkv` in the home page's clips folder (`HOME_MEDIA_DIR`) is used instead when there is one. |
| The script that gives the look's size, edge and shirt colour | `FACE_LIVE_MAKE_WEBM` | from `face_live_root`: `<root>\sources\face\make_face_webm.py` | |

### Folders

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| The install folder | `PROJECT_ROOT` | `<install>` | Wherever `server.py` is. |
| The page's files | `FRONTEND_DIR` | `<install>\frontend` | |
| The folder that holds everything she writes | `LIVE_DATA_ROOT` | `<install>` | Always the install folder. While the old file `live-data.json` is in the `config` folder she stops at start and says why (`util\live_data.py`). |
| The home page's clips folder when no setting names one | `DEFAULT_HOME_MEDIA_DIR` | `<install>\home-media` | The folder need not exist. |
| The home page's clips folder in use | `HOME_MEDIA_DIR` | `config.json` `home_media_live_dir`, else the row above | Page 11.0. The older `KHADIJAH_HOME_MEDIA_DIR` variable is not read. |
| Everything the server writes while it runs | `DATA_DIR` | `<install>\data` | Made when first needed; never packaged, apart from the blank `config.example.json` in it. |
| The only folder of notes the assistant may read | `NOTES_DIR` | `<install>\data\notes` | Made when missing: empty in a copy made by Setup, with three sample notes in any other install. |

### Task list

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| Whether the tasks from `Tasks.md` are hidden | `HIDE_TASKS` | `False` | `True` hides them. The folder itself comes from setup. |

### Financial Engines: the portfolio reports (only with Financial Engines)

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| The helper script that answers Interactive Brokers and the combined check | `MARKET_SCRIPT_NAME` | `claude_market_query.py` | Not used while `MARKET_PAGE_READ` is `False`. |
| Its full path | `MARKET_SCRIPT` | `<install>\market\claude_market_query.py` | A copy held by a listed tool of your own (`custom_tools_dir`) is used instead when there is one. |
| The script that answers the two Webull nodes | `WEBULL_CARD_SCRIPT_NAME` | `webull_card_report.py` | Uses the Webull keys from setup; read-only. It answers the combined check too while `MARKET_PAGE_READ` is `False`. |
| Its full path | `WEBULL_CARD_SCRIPT` | `<install>\market\webull_card_report.py` | |
| How long a script may run before it is stopped | `MARKET_TIMEOUT_SECONDS` | `190` | Seconds. |
| The longest plain-text report shown | `MARKET_MAX_OUTPUT_CHARS` | `4000` | Characters. |
| The most script output kept before it is read | `MARKET_MAX_RAW_CHARS` | `240000` | Characters. |
| The largest report shown as a formatted page | `MARKET_MAX_HTML_CHARS` | `60000` | Characters; larger is shown as plain text. |
| The shortest gap between two script runs | `MARKET_MIN_INTERVAL_SECONDS` | `20` | Seconds. |
| How long a result is shown again instead of running the script | `MARKET_CACHE_SECONDS` | `300` | Seconds. |
| How many results are kept in memory | `MARKET_CACHE_MAX_ENTRIES` | `10` | Never written to a file. |
| How long to wait for the page to say the report is drawn | `MARKET_RENDER_WAIT_SECONDS` | `5` | Seconds. |
| The line spoken once the report is on screen | `market_completion_line()` | `Analysis completed. I have rendered the updated tracking layout directly onto your screen` plus the form of address, if one is set | `user_address` |
| Whether the hidden browser is started for a report when it is not running | `MARKET_AUTO_START_DEBUG_CHROME` | `True` | `False` only says it is not running. |
| How long a report waits for the hidden browser after starting it | `MARKET_DEBUG_WAIT_SECONDS` | `15` | Seconds (taken from `chrome_debug.py`). |
| Whether a portfolio report may read a page in the hidden browser | `MARKET_PAGE_READ` | `True`; `False` in a copy made by Setup | Set by `settings.load()` from `template`, so a value written here does not last. `False`: only the Webull accounts are read, the combined check adds up those two and says that Interactive Brokers is not included, and the hidden browser is not started for a report. A card of your own tools that asks for the browser still gets it. |
| Output beginnings that mark a run as failed | `MARKET_ERROR_MARKERS` | `error:`, `traceback`, `could not locate`, `could not connect`, `not logged in`, `login required`, `timed out`, `failed to` | Any capitals. |
| The shortest output that counts as a result | `MARKET_MIN_OUTPUT_CHARS` | `40` | Characters. |
| The longest failure note | `MARKET_ERROR_NOTE_CHARS` | `200` | Characters. |

### Market Research: Reverse Engineer (only with Market Research)

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| How long a read waits for the target page to finish loading | `REA_NAV_TIMEOUT_MS` | `30000` | Milliseconds. |
| The shortest gap between two teardowns | `REA_MIN_INTERVAL_SECONDS` | `15` | Seconds. |
| The most network requests one teardown inspects | `REA_MAX_REQUESTS` | `300` | A safety cap, not a usual count. |
| The pinned version of the real Reverse Engineer tool | `REA_TOOL_VERSION` | `6.8.0` | It reads only Ghidra 12.1.x. |
| Where its Ghidra is | `REA_GHIDRA_DIR` | `tools\ghidra_12.1.4_PUBLIC` | In the user's folder. |
| Where its Java is | `REA_JAVA_HOME` | `tools\jdk-21.0.13+9` | In the user's folder. |
| How long one command of the tool may run | `REA_TOOL_TIMEOUT_SECONDS` | `300` | Seconds; then it is stopped with its children. |
| Where program reports are saved | `REA_REPORTS_DIR` | `Claude finished work\Reverse Engineer reports`; in a copy made by Setup, `Downloads\Reverse Engineer reports` | Set by `settings.load()` from `template`; change `_reports_dir()` to move it. |

The programs Flush System Resources may close are not in `settings.py`: they are in `conf\flush-programs.txt`, one name per line, edited by hand.

### Cinema (only with Local, and its Cinema step answered)

The cinema page is `CINEMA_URL`, below: `cinema_site.showings_url` in `config.json`, or `cinema.theater_url` when that names one; `cinema_site.format_word` and `cinema_site.genres`, with `cinema.format_word` and `cinema.genres` over them, likewise give `CINEMA_FORMAT_WORD` and `COMING_SOON_GENRES`. All empty: no cinema page is read, every showing counts and Coming Soon keeps every film. A choice saved on the Settings page (`city_record`, below) stands over the format word.

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| How long a result is shown again | `CINEMA_CACHE_SECONDS` | `1800` | Seconds; also ends when its first showing starts. |
| The shortest gap between two reads | `CINEMA_MIN_INTERVAL_SECONDS` | `20` | Seconds. |
| How long a whole read may take | `CINEMA_TIMEOUT_SECONDS` | `90` | Seconds. |
| How long the Haiku call that puts film summaries or titles into English may take | `CINEMA_TRANSLATE_TIMEOUT_SECONDS` | `25` | Seconds. |
| How long a result with an untranslated summary is shown before it is read again | `CINEMA_RETRY_SECONDS` | `120` | Seconds. |
| Where cinema add-ons are looked for | `CINEMA_PROVIDERS_DIR` | `services\providers\` in the install folder | Not read today. |
| How long a Coming Soon result is shown again | `COMING_SOON_CACHE_SECONDS` | `3600` | Seconds. |
| How long a whole Coming Soon read may take | `COMING_SOON_TIMEOUT_SECONDS` | `150` | Seconds. The one retry is inside this time. |
| How long to wait before the one retry of a failed Coming Soon read | `COMING_SOON_RETRY_PAUSE_SECONDS` | `3` | Seconds. |

### Local: the extra sources for the local digest (only with Local)

The extra sources are read only when `config.json` names them: the first `local_rss` feed, `local_digest_papers` and `local_digest_activities` (in a copy made by Setup, `local_sources` and `activities_source`). With none of `local_digest_point`, `local_digest_searches`, `local_digest_papers`, `local_digest_activities` and `local_digest_edition` saved (the five older names), the newspapers are those of `local_rss` and `local_sources`.

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| How long the extra news sections are kept before they are read again | `LOCAL_EXTRAS_CACHE_SECONDS` | `3600` | Seconds. |
| Half the longest wait for the extra news lists, which are read together | `LOCAL_EXTRAS_TIMEOUT_SECONDS` | `60` | Seconds. All the lists share twice this, 120 seconds (in a copy made by Setup, each page has 60 of its own). |
| How long the things-to-do list is kept | `LOCAL_ACTIVITIES_CACHE_SECONDS` | `604800` | Seconds: a week. |
| How soon a failed or empty things-to-do read is tried again | `LOCAL_ACTIVITIES_RETRY_SECONDS` | `600` | Seconds. An extra news read that found nothing at all does not wait for this: it is tried again the next time the card is asked for. |
| The digest card's newspaper pages, read in the hidden browser, and the pattern a link on each must match to be kept | `LOCAL_DIGEST_PAPERS` | empty | `config.json` `local_digest_papers`: one entry for each page, `{"url", "href_regex"}`, under any name in small letters, digits and `_`. Card only, in the order saved. Empty: no page is read. |
| Headlines kept from each of those pages, before translation, and places kept from the things-to-do list | `CARTAGENA_EXTRAS_LIMIT` | `8` | A number. |
| Whether the digest card has a things-to-do list, and a guide page of your own choice for it | `LOCAL_DIGEST_ACTIVITIES_URL` | empty | `config.json` `local_digest_activities.url`. With any address the list is made, about once a week, from the city's page in the Wikivoyage travel guide (`services\travel_guide.py`); only an address on `en.wikivoyage.org` is itself read. Empty: no list. |
| Longest wait for that list | `CARTAGENA_ACTIVITIES_TIMEOUT_SECONDS` | `60` | Seconds. |
| Words for the things-to-do list | `LOCAL_DIGEST_ACTIVITIES_KEYWORDS` | empty | `config.json` `local_digest_activities.keywords`. Not used any more. |
| The point the live local block's weather is read for | `LOCAL_DIGEST_POINT` | none | `config.json` `local_digest_point`. None: the `location` point. |
| The Google News edition the live local block's searches use | `LOCAL_DIGEST_EDITION`, `LOCAL_DIGEST_EDITION_DEFAULT` | US English | `config.json` `local_digest_edition`, when all three of its parts are there; else the default. |
| The live local block's three Google News searches | `LOCAL_DIGEST_SEARCHES` | empty | `config.json` `local_digest_searches`: `news`, `festivals` and `dollar`. An empty one is not run. |
| The language the AI is told the local headlines are often in | `LOCAL_DIGEST_PRESS_LANGUAGE` | empty | `config.json` `local_digest_press_language`. Empty: "another language". |
| The cinema page whose showings are read, in the hidden browser | `CINEMA_URL` | empty | `config.json` `cinema_site.showings_url` (or `cinema.theater_url`). Empty: the card says no cinema page is set up. |
| Links kept on a showing | `CINEMA_ORDER_URL_PREFIX` | empty | `config.json` `cinema_site.order_url_prefix`. A link that does not start so is dropped; empty, no showing has a link. A time links to its showing's seat page (`<film>/funciones/<number>`, CL-083), or to its film's page when the number is unknown (CL-082); `frontend\city\home\parts\cards-cinema.js` gets the same start from `/api/features`. |
| The format word a showing must carry to count | `CINEMA_FORMAT_WORD` | empty | `config.json` `cinema_site.format_word` (or `cinema.format_word`); matched in lower case, e.g. `subtitulad` matches "Subtitulado". Empty: every showing counts. A kind of showing chosen on the Settings page is used instead of it. |
| Hours from UTC of your own zone | `CINEMA_UTC_OFFSET_HOURS` | `0` | Worked out at start-up from `config.json` `timezone`, else `location.timezone`; `0` (UTC) when none is named. Kept for an older cinema reader; In Theaters now goes by the zone's name. |
| The zone of the cinema's clock when its city record names none | `CINEMA_TIME_ZONE` | empty | The name in `config.json` `timezone`, else `location.timezone`. Empty, or a name that is no zone: UTC. In Theaters sends the zone it used with its answer when it is not this one, and the card draws by it. |
| The city record the cinema cards and Local News use | `CITY_RECORD_ID` | empty | `config.json` `city_record.id`. It counts for all three cards. Empty: each cinema card's record is found by the host of its own page, `CINEMA_URL` or `COMING_SOON_URL` (page 13.8), and Local News uses the one on `CINEMA_URL`'s host (page 13.7). A cinema card whose own page is on another site than this record's opens no page and says so; Local News is not held to that. |
| What was chosen about films | `CINEMA_CITY_CHOICE` | none | `config.json` `city_record`, as it was saved. `services\cinema.py` `choice_for()` says what of it is in force (page 13.8). |
| The shipped record whose page part names are tried on a page no record is for | `CINEMA_PARTS_RECORD` | `cine-colombia` | A file in `city-records`, without its ending. |
| The chain's name in the cinema notes, and the format word the card shows | `CINEMA_CHAIN_NAME`, `CINEMA_FORMAT_LABEL` | empty | `config.json` `cinema_site.chain_name` and `cinema_site.format_label`. Empty: the notes say "cinema" and the card shows no format word. A kind of showing chosen on the Settings page brings its own word. |
| Date tabs tried, starting with today, before giving up | `CINEMA_MAX_DAYS` | `6` | A number. |
| Reads of a date's list before the last one is taken as it is | `CINEMA_SETTLE_TRIES` | `20` | A number. |
| Pause between those reads | `CINEMA_SETTLE_MS` | `500` | Milliseconds. |
| The page that lists films coming soon | `COMING_SOON_URL` | empty | `config.json` `cinema_site.coming_soon_url`, else `cinema.coming_soon_url` (where Setup saves it), else the one in the record `city_record.id` names; one page. Empty: Coming Soon says no page is set up. |
| The start a Coming Soon film link must have | `COMING_SOON_PAGE_PREFIX` | empty | `config.json` `cinema_site.coming_soon_page_prefix`, else, with a record named by `city_record.id`, the site of `COMING_SOON_URL` and the record's film path. `services\cinema_engine.py` makes each film's address by the record; `frontend\city\home\parts\cards-cinema.js` gets this start from `/api/features` and links only a film whose address starts so (empty: no link). A test checks it against the shipped record. |
| The genres Coming Soon is filtered to | `COMING_SOON_GENRES` | empty | `config.json` `cinema_site.genres` (or `cinema.genres`): the site's own names. A film stays only when its own page names one of them; empty, every film stays. |
| Film pages opened together while reading Coming Soon | `COMING_SOON_PAGES_AT_ONCE` | `4` | A number. |
| Your own hand-edited local events file | `LOCAL_ACTIVITIES_FILE` | `<install>\data\local-activities.json` | Not read today. |
| Daily dollar-to-local-money readings for the trend line | `FX_HISTORY_FILE` | `<install>\data\fx-history.json` | One row a day for each currency; the oldest are dropped. Never shipped. |
| The topics Google News follows | `GOOGLE_NEWS_FOLLOW_FILE` | `<install>\data\google-news-follow.json` | A topic is a name, or a name and the id from its `news.google.com/topics/` address. Read on every request. |

### The sorter's side-by-side run (13.17, only with Local)

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| Whether the sorter runs beside the digest's alert word list and records both answers | `SORTER_SHADOW` | `False` | Off since 2026-12-03. `True` turns the run on. It changes nothing she shows either way. |
| The file those records are written to | `SORTER_SHADOW_LOG` | `<install>\data\sorter\shadow.jsonl` | One line per headline. Section 21. |

### Website shortcuts

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| The websites the assistant may open in your browser, by exact spoken name | `OPEN_SHORTCUTS` | `claude` = `https://claude.ai`; `anthropic console` = `https://platform.claude.com/dashboard` | Every address must start with `https://`, or the server will not start. |

### The local-only rules

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| The port the server listens on, on this PC only | `SERVER_PORT` | `8340` | The page is `http://localhost:8340`. |
| The addresses the server answers to | `LOCAL_HOSTS` | `localhost:8340`, `127.0.0.1:8340` | Built from the port. |
| The pages allowed to talk to the server | `LOCAL_ORIGINS` | `http://localhost:8340`, `http://127.0.0.1:8340` | Built from the above. |
| The page's content rules: where its scripts, pictures and connections may come from | `PAGE_CSP` | `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://a.tile.openstreetmap.org https://b.tile.openstreetmap.org https://c.tile.openstreetmap.org; media-src 'self' data: blob:; font-src 'self'; connect-src 'self' ws://localhost:8340 ws://127.0.0.1:8340; frame-src 'self'; worker-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'` | Built from the port. The three `img-src` hosts are OpenStreetMap's own map-tile servers: without them, Mission Planner's map shows no tiles, since its Leaflet library (vendored same-origin, so `script-src` needed no change) draws them as plain raster images from those hosts. |

### Google Calendar

The assistant's Google key (a service account) is not a setting. It is held in the Windows credential store under the name `google_service_account`, in pieces, and saved with `set_key.py --calendar-file` (page 11.6).

### Report cards from your tools

A tool may add its own report card run: `card_runs.add(account, script, timeout_seconds, uses_chrome, needs_file)` in `market\card_runs.py`, called from the tool's `setup(app)`. The script's settings belong to the tool; the program holds none for it.

### Security patch check

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| Whether the weekly check runs at all | `PATCH_CHECK_ENABLED` | `True` | Set to `False` to turn it off. |
| Whether a finding is sent by WhatsApp | `PATCH_CHECK_NOTIFY` | `True` | On since 2026-11-04. |
| How often it checks | `PATCH_CHECK_INTERVAL_DAYS` | `7` | Days. |
| When it last ran | `PATCH_CHECK_STATE` | `<install>\data\patch-check-state.json` | |
| Past results | `PATCH_CHECK_HISTORY` | `<install>\data\patch-check-history.json` | Newest last. |
| How many past results are kept | `PATCH_CHECK_HISTORY_MAX` | `20` | Oldest entries are dropped past this. |
| Whether she installs a found fix herself | `PATCH_AUTO_UPDATE` | `False`; `True` in a copy made by Setup | Set by `settings.load()` from `template`, so a value written here does not last. In a copy made by Setup, set `SETUP_COPY_AUTO_UPDATE` to `False` and the check only looks. From a reply, the install starts only when his own message asked for security patches or an install (CL-125); the weekly check installs on its own. Python fixes are installed only after every dependent package is checked and her whole test suite passes; any failure puts every saved version back. Node.js is installed whatever the major version, unless a dependent forbids it (CL-061), by a separate helper that stops her, installs, checks the bridge and starts her again (CL-062). |
| Where the Node.js helper's lock is | `PATCH_NODE_LOCK` | `<install>\data\node-update.lock` | Present while the helper runs, so two never run at once. A lock older than 30 minutes is ignored. |
| Where the saved package lists go | `PATCH_SNAPSHOT_DIR` | `<install>\data\patch-snapshots` | One list is saved before each install. It is what a put-back installs. |
| What she has to tell you | `PATCH_NOTICE` | `<install>\data\patch-update-notice.json` | Kept until a page has shown and spoken it, then removed. |
| How long her tests may run after an install | `PATCH_TEST_TIMEOUT_SECONDS` | `1800` | Seconds. The whole suite took 26 minutes when it was last measured (2026-11-25, page 11.1). A copy made by Setup has no tests; there a short check that her own modules load is run instead (`run_tests` in `services\patch_python.py`). |

### WhatsApp and the morning brief (14.4, 19)

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| The bridge's port, on this PC only | `WA_SIDECAR_PORT` | `3101` | |
| The longest WhatsApp text taken in or sent | `WA_MAX_CHARS` | `4000` | Characters. |
| Your own names for WhatsApp contacts | `WA_CONTACTS` | `<install>\data\wa-contacts.json` | |
| Each contact's reply language, for translation | `WA_LANG` | `<install>\data\wa-lang.json` | |
| Where the speech model for voice notes is kept | `WHISPER_DIR` | `<install>\data\whisper-models` | Downloaded the first time it is needed. |
| The longest voice note turned into words | `WA_VOICE_MAX_SECONDS` | `300` | Seconds. A longer one shows as `[Voice note]` alone. |
| Whether the shutdown notice also goes by WhatsApp | `SHUTDOWN_NOTICE_WHATSAPP` | `True` | This laptop only (`services\shutdown_send.py`). Nothing goes while WhatsApp is off. |
| The biggest voice note turned into words | `WA_VOICE_MAX_BYTES` | `6000000` | Bytes (about 6 MB). |
| The day the morning brief was last attempted | `BRIEFING_STATE` | `<install>\data\briefing_state.json` | The hour is in `services\briefing.py`. |
| Daily readings of each exchange pair the brief shows | `BRIEF_RATES_FILE` | `<install>\data\brief-rates.json` | Not read today. |

### AI and System Applications (only with AI or System Applications)

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| The Claude-plan snapshot the Claude Usage card reads | `LIMITS_FILE` | `<install>\data\claude-limits.json` | Written by the helper script below. |
| The helper script that reads your Claude plan's limits | `USAGE_SCRAPE_SCRIPT` | `<install>\services\claude_usage_scrape.py` | A copy held by a listed tool of your own (`custom_tools_dir`) is used instead when there is one. |
| The Gemini plan snapshot the Gemini Usage card reads | `GEMINI_LIMITS_FILE` | `<install>\data\gemini-limits.json` | Written by the helper script below. |
| The helper script that reads your Gemini plan's limits from Google's page | `GEMINI_USAGE_SCRAPE_SCRIPT` | `<install>\services\gemini_usage_scrape.py` | A copy held by a listed tool of your own (`custom_tools_dir`) is used instead when there is one. |
| Whether Google's usage page is read | `GEMINI_PAGE_READ` | `True` | `False` starts no read; saved numbers still show. |
| The storage cleaner's folders to offer and paths to protect | `CLEANER_RULES` | `<install>\conf\cleaner-rules.json` | In `conf\`, which Git ignores; this laptop's copy names the Resolve cache. |
| How long the cleaner's scan may take | `CLEANER_SCAN_SECONDS` | `150` | Seconds; a part still running is shown as partial. |
| How long a scan's results can be deleted from | `CLEANER_PREVIEW_SECONDS` | `600` | Seconds; then a new scan is needed. |
| Temporary files changed more recently than this are kept | `CLEANER_TEMP_MAX_AGE_SECONDS` | `86400` | Seconds (24 hours). |

### The RESTART button (5)

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| The start script the RESTART button opens again | `RESTART_SCRIPT_CANDIDATES` | `start-assistant.bat` in the install folder | The first one found is used; when none is found the button stops nothing. |
| How long RESTART waits before it opens the start script | `RESTART_DELAY_SECONDS` | `6` | Seconds. |

### Drone Ops & Editing: DRS Companion (only with Drone Ops & Editing)

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| The shortcut the DRS Companion card starts | none: `SHORTCUT_NAME` in `services\companion.py` | `DRS Companion.lnk` | Looked for on the Desktop Windows reports, then in the Start menu's `DRS Companion` folder. If it is in neither the card says so. |

### Drone Ops & Editing: Mission Planner (only with Drone Ops & Editing)

| What it controls | Name | Value | Note |
| --- | --- | --- | --- |
| Where organized mission folders are written | `MISSIONS_ROOT` | `<install>\Missions` | |
| Missions and the remembered import folder | `MISSIONS_STATE_FILE` | `<install>\data\missions.json` | |
| The import folder before you have used one | `MISSIONS_DEFAULT_IMPORT_FOLDER` | `~\Media to work on` | First run only; after that, the last folder actually used. |
| Longest mission name | `MISSIONS_NAME_MAX` | `120` | Characters. |
| Photo types read for a GPS tag and a capture time | `MISSIONS_PHOTO_EXTENSIONS` | `.jpg`, `.jpeg`, `.png`, `.heic`, `.dng` | Read with Pillow. |
| Video types matched by date only | `MISSIONS_VIDEO_EXTENSIONS` | `.mp4`, `.mov`, `.mxf`, `.m4v`, `.mkv`, `.avi`, `.mts`, `.m2ts` | No EXIF reader for video is a project dependency. |
| Safety cap on one import scan | `MISSIONS_MAX_SCAN_FILES` | `5000` | Files; subfolders are scanned too. |
| How close a GPS point must be to the mission's point | `MISSIONS_GPS_MAX_KM` | `50` | Kilometres, about 31 miles. |
| How many days a GPS match may sit from the mission's date | `MISSIONS_DATE_WINDOW_DAYS_GPS` | `3` | Days; only checked when both have a date. |

### Keys

Keys are not settings. A key is never written in `settings.py` or in `config.json`, and a key found in `config.json` is ignored. Each key is held in the Windows credential store and read from there when the server starts. To add or replace one, open your own terminal and run:

`cd $env:USERPROFILE\projects\khadijah; .venv\Scripts\python.exe scripts\python\set_key.py anthropic_api_key`

Type the key at the hidden prompt; nothing shows as you type. The names include `anthropic_api_key`, `gemini_api_key`, `openai_api_key`, `xai_api_key`, `deepseek_api_key` and `meta_api_key` for the AIs, `tavily_api_key`, and `highlightly_api_key` for the sports card. Restart the server afterwards.

### Filled in from config.json at start

Change these in `data\config.json` (or, for keys, with `set_key.py`), not here; the ones marked "by hand" are set in `config.json` itself.

| What it controls | Name | Before start, or when not set | Comes from |
| --- | --- | --- | --- |
| The whole of `config.json` | `config` | empty | the file |
| The Anthropic key | `ANTHROPIC_API_KEY` | empty; the server starts only with this or the key of another AI (19.2) | the Windows credential store, name `anthropic_api_key`; a key written in `config.json` is ignored |
| What the assistant calls you when no name is given | `DEFAULT_USER_NAME` | `the user` | a plain value |
| Your name | `USER_NAME` | `the user` | `user_name` |
| What you do | `USER_ROLE` | empty: not mentioned | `user_role` |
| A form of address at the end of spoken lines, such as "sir" | `USER_ADDRESS` | empty: none | `user_address` |
| A short personal tag at the end of her "who are you" answer | `ASSISTANT_TAGLINE` | empty: none | `assistant_tagline` (for example "your favorite Golden Child") |
| Your languages | `USER_LANGUAGES` | none | `user_languages`: a list of names, or one text; asked for on the setup and Settings pages. The first one counts for films: when the city record in use says that the cinema's site is in that language, they are not translated. |
| A few words about you | `USER_ABOUT` | empty | `user_about` |
| The longest "about you" kept | `USER_ABOUT_MAX_CHARS` | `500` | a plain value |
| The folder that holds `Tasks.md` | `TASKS_DIR` | empty: no task list | `obsidian_inbox_path`; empty too while `tools_on` has Tasks off |
| The same folder, ticked or not, which the cleaner always protects | `TASKS_SAVED_DIR` | empty | `obsidian_inbox_path` |
| The Tavily key | `TAVILY_API_KEY` | empty: DuckDuckGo only | the credential store, `tavily_api_key` |
| The Gemini key | `GEMINI_API_KEY` | empty: Gemini not set up | the credential store, `gemini_api_key` |
| The keys of ChatGPT, Grok, DeepSeek and Muse | `MORE_AI_KEYS` | empty: those four not set up | the credential store: `openai_api_key`, `xai_api_key`, `deepseek_api_key`, `meta_api_key` |
| Which voice speaks | `VOICE_ENGINE` | `omni` | `voice_engine`: `omni` or `elevenlabs`. `f5` and `personal` are no longer accepted: they become `omni` |
| Other names a command may start with | `EXTRA_WAKE_WORDS` | empty | `extra_wake_words` (by hand) |
| Other spellings of her name | `NAME_VARIANTS` | empty | `name_spellings` (by hand) |
| Where the face software is | the six live-face paths above | empty: the live face is off | `face_live_root`: the folder that holds the face software |
| Whether the live face is used | none: read by `services\face_live.py` | on where the software is found | `face_live`: `false` turns it off. It is `false` on this laptop: the live face is off. |

`settings.py` also holds `log` (where its own warnings go) and `_warned` (so each bad `config.json` value is warned
about once); they are not settings.

The ElevenLabs values (used when `voice_engine` is `elevenlabs`, and as the backup when the local voice gives no sound and an ElevenLabs key is saved) are in `voice\tts.py` (18.1), The City's WhatsApp card's limits (`WA_MAX`, `WA_MAX_CHARS`) in `frontend\city\home\app-tool-panels.js` (page 11.1),
the morning brief's hour in `services\briefing.py`, and the hidden Chrome window's port and idle close in
`chrome_debug.py`; page 21 names them.

### Every key in config.json

`data\config.example.json` lists most keys, mostly blank, with a few holding their default (`voice_engine`, `whisper_model`, `face_style` and others); some, such as `mic_whisper`, `github_url` and `sports_in_city`, are not in it. Copy it to `data\config.json` and fill in what you
need. The file is read once when the server starts, so restart after a change. A missing key, an empty text, an empty
list and `null` all mean "not set". A key of the wrong type is ignored, mostly with one warning in the server log
(`features.py`, `settings.py`); some, such as `name_spellings` and `map_center`, are ignored without one. Keys and tokens are not read from this
file: a value written there is replaced by the one in the Windows credential store (`util\config_loader.py`).

Some keys are read by `features.py` and sent to the page on `GET /api/features`, the page's start-up settings. The
City asks for them once, when it loads (`frontend\city\home\parts\page-settings.js`), and uses the cinema's name, the
link starts and words of `cinema_site`, the time zone and `map_center`. It does nothing with the other keys in that
answer: the table says "page settings only" where a key is used for nothing else. "Not read today" means no code reads
the key at all.

| Key | What it is for | When it is empty or missing |
| --- | --- | --- |
| `first_run_done` | Meant to record that Setup has run. | Not read today. |
| `anthropic_api_key`, `gemini_api_key`, `tavily_api_key` | The three keys. | Ignored here: they come from the credential store ("Keys" above). |
| `elevenlabs_api_key` | The online voice's key, from the credential store. | The online voice is silent. |
| `openai_api_key`, `deepseek_api_key`, `xai_api_key`, `meta_api_key` | Filled in from the credential store. | ChatGPT, DeepSeek, Grok and Muse answer with them (`llm/openai_style.py`); any one of them, or the Anthropic or Gemini key, is enough to start. |
| `copilot_api_key`, `perplexity_api_key`, `other_ai_api_key` | Filled in from the credential store. | No feature uses them today. |
| `other_ai_name` | Meant to name the extra model above. | Not read today. |
| `ai_service` | The AI that answers first, saved by Setup: `claude`, `gemini`, `chatgpt`, `grok`, `deepseek` or `muse`. | The first AI with a key answers first (18.5). |
| `webull_app_key`, `webull_app_secret` | The Webull report's two keys, from the credential store (`market\webull_card_report.py`). | The Webull report has no keys to sign in with. |
| `highlightly_api_key` | The sports card's Highlightly key, from the credential store (`services\sports.py`). | The card sends nothing and shows its saved answers, or "Schedule unavailable." when none are saved. |
| `voice_engine` | Which voice speaks. | Becomes `VOICE_ENGINE`; see the table above. |
| `elevenlabs_voice_id` | The online voice to speak with (`voice\tts.py`). | The voice the ElevenLabs agent is set to, when `agent_id` is set; otherwise ElevenLabs' stock voice. |
| `elevenlabs_model_id` | The online voice's model. | `eleven_flash_v2_5`, the fast one. |
| `agent_id`, `branch_id` | An ElevenLabs agent, and its branch, whose voice is looked up once and used. | No lookup. Both are ignored when `elevenlabs_voice_id` is set. |
| `assistant_name` | Her name. | `Assistant`, cut to 40 letters (`settings.assistant_name_from`). |
| `user_name`, `user_address`, `assistant_tagline`, `user_role`, `user_languages`, `user_about` | About you. | See the table above (`USER_NAME` and the rest). |
| `user_units` | `imperial` or `metric`, for every reply and search summary. | Imperial when `location.country_code` is `US`, `LR` or `MM`; metric for any other country or none. |
| `google_news_authuser` | The Google account the "Open Google News" button opens under. Sent in the server's hello message. | Google's default account. |
| `timezone` | A time zone name such as `America/Lima`. It wins over `location.timezone`. | `location.timezone`; with neither, the computer's own zone. A name that is not a real zone gives the computer's own zone too; `location.timezone` is not tried then. |
| `time_style` | `"24"`, `"12"` or `"system"` (Windows' clock setting): the clock she writes and says (`util\clock_style.py` `is_hour24`). The page follows it on every install (`CITY_TEMPLATE.hour24` on a template install, else `CITY_SETUP.hour24`). | Missing, blank or not understood: 24-hour, four digits, no colon. `"system"` where Windows cannot be read: 24-hour. |
| `date_order` | `mdy`, `dmy` or `ymd`. | `system`, or missing: Windows' regional setting. Month first where Windows cannot be read. |
| `location.city` | Your city. Names the local news card in the page settings, the cinema in `city` mode, and the city in her rule for the live local block and that block's heading (`REAL-TIME <CITY> CONTEXT`). The digest's weather names it with `location.country`. | Empty: "Local News" on the page; "local" in her rule and the heading (`REAL-TIME LOCAL CONTEXT`). |
| `location.region` | Your region. | Read, but not used today. |
| `location.country` | Your country. With `location.city` it is the place the digest searches and is written for when `local_digest_place` is empty, and the place named with the digest's weather. | The city alone is used. |
| `location.country_code` | Two letters, made upper case. Sets the default units (`user_units`). | Metric units. |
| `location.latitude`, `location.longitude` | Your position. Day and night on Home follow it. Both are needed; one alone counts as neither. One that is not a finite number (`1e999`, `NaN`) counts as not set. Setup and the Settings page count it the same way, and Setup's next save takes it out. On the page, emptying the position box takes the position out; a box left alone changes nothing; two whole numbers without a decimal point (`51,5`) are not taken. | Page settings, and the local digest's weather when `local_digest_point` is empty (with neither, no weather line). |
| `location.timezone` | Your time zone, used when the top-level `timezone` is empty. Calendar times follow it. | The computer's own zone. |
| `exchange_rate` | `true` when an exchange rate was chosen at Setup. `services\city_digest.py` shows one only then, and only when both codes are three letters. `services\cartagena_digest.py` then shows that pair; with `false` it shows none, unless one of the five older names is saved (`local_digest_point`, `local_digest_searches`, `local_digest_papers`, `local_digest_activities`, `local_digest_edition`). | No rate from the first; US dollars to `location.currency` from the second. |
| `location.currency_base` | Three letters, made upper case: the currency the rate converts from, when `exchange_rate` is `true`. | No rate from `services\city_digest.py`; US dollars from `services\cartagena_digest.py`. |
| `location.currency` | Three letters, made upper case. | Page settings, and the local digest's exchange rate: US dollars, or the currency chosen at Setup, to this currency (`services\cartagena_digest.py`). A city record's `currency_words` count only when their code is this one. Blank or USD: no rate line. |
| `location.water_utility` | Your water company's name, used in her rule for local emergencies and in the live local block. | Empty: "city" in her rule ("major city water shutdown") and "the water company" in the block. |
| `screens` | A list of your screens. Each entry may hold `label` (cut to 40 letters), `inches` (5 to 200), `width_px` and `height_px` (whole numbers from 320 to 20000, both or neither) and `scale` (0.7 to 1.5). A bad value is left out; an entry with nothing valid is dropped. | Page settings only. Empty: no screens. |
| `readout_title` | The heading over the machine readout, at most 40 letters. | Page settings only. Empty: `SYSTEM STATUS`. |
| `own_face_planned` | Meant to say a face of your own is planned. | Not read today. |
| `group_labels` | Your own menu words for the groups: `{"<group id, name or menu word>": "<text>"}`, each at most 40 letters. The names are compared without case. | Page settings only. Empty: each group keeps its own word. |
| `narrate_default` | `on` or `off`: what the Narrate switch starts as. | Page settings only. Empty: `off`. |
| `face_rest_seconds` | The second of the face video held while she is not talking, 0 to 600. | Page settings only. Empty: `0`. |
| `face_style` | `glow` (a glow in the mood color under the face) or `cutout` (nothing under it). | Page settings only. Empty: `glow`. |
| `face_live_root` | Where the live face software is. | See the table above. |
| `extra_wake_words`, `name_spellings` | Other words a command may start with, and other spellings of her name. | See the table above. |
| `screen_words` | Your own words for each screen, `{"laptop": [...], "external": [...]}`, understood beside the usual ones when you answer which screen she may look at (`actions\screen_choice.py`). A word given for both screens, or one that already means something in that answer, is left out. | Only the usual words are understood. |
| `nodes` | `true` turns the node groups on. | No group is on, and the server does no work for any of them. |
| `features` | One switch per group: `money`, `market_research`, `system`, `sports`, `claude`, `google`, `local_digest`, `cinema`, `video`. With `nodes` on, a group is on only when it is `true` here. | That group is off. |
| `sports_teams` | Setup's list of your teams. The sports card reads it only when `sports_card_teams` is empty. | With `sports_card_teams` empty too, the card says that no teams are chosen yet. |
| `sports_card_teams` | The sports card's teams: `name`, `path`, `id`, `league` (Highlightly's), and optional `league_id` and `soft` (hide quietly when there is nothing to show). | The card reads `sports_teams` instead (`SPORTS_CARD_TEAMS` in `settings.py`, filled at start-up, is then empty). |
| `sports_card_divisions` | Each team's division table, by team name: `{"<name>": {"division", "members", "short_names"}}`. `members` is a list of Highlightly's abbreviations, or `{"<abbreviation, or the club's name for MLB and MLS>": "<label shown>"}`; `short_names` gives MLS opponents' short names. An MLS table keeps every club of the conference, listed or not. | That team has no table, and none is asked for. |
| `sports_in_city` | Not in the example file. `true` puts the sports node in the city section instead of Personal Core, when sports are on and a city is saved (`services\city_template.py`). Read only in a copy made by Setup. | The sports node stays in Personal Core. |
| `sports_home` | The sports card's name. Used as written when it holds the word "sport"; otherwise "Sports Teams" is added after it. | Shown in a copy made by Setup; page settings only in any other install. Empty: "Sports Teams". |
| `cinema.mode` | `single_theater` or `city`: which cinema the In Theaters card names (its title too). | Empty: no cinema named; the card's title names `page_words.theater_title`, else just "In Theaters". |
| `cinema.theater_name` | The cinema's name, in `single_theater` mode. | Empty: no cinema named; the card's title names `page_words.theater_title`, else just "In Theaters". |
| `cinema.city` | The city, in `city` mode; shown as "(all theaters)". | Empty: `location.city`. |
| `cinema.theater_url` | The cinema's web page (an `http` or `https` address) the In Theaters card reads. | `cinema_site.showings_url`; with neither, no page is read and the card says so. |
| `cinema.coming_soon_url` | The web page (an `http` or `https` address) that lists the cinema's films coming soon, as typed in Setup. Used when `cinema_site.coming_soon_url` is empty. | The page in the city record `city_record.id` names; with none, Coming Soon says no page is set up. |
| `cinema.format_word`, `cinema.genres` | The format word a showing must carry, and the genres Coming Soon keeps. A kind of showing chosen on the Settings page wins over the word. | `cinema_site.format_word` and `cinema_site.genres`; with neither, every showing counts and every film stays. |
| `cinema.provider` | Meant for a cinema add-on. | Not read today. |
| `city_record.id` | The city record of your cinema: a file `<id>.record` in the `city-records` folder that ships with the app, or in one of your own beside the settings file (yours wins). It fills the cinema's page, link start, format word, format label and chain name, and Coming Soon's page and link start, where they are empty here; the cinema's page only when the record names a city. The cinema cards use it only for a page on its own site. Local News takes two more names from it: `alert_word = <word>`, one line for each word that makes a headline an alert (three characters or more), and `currency_words = <code> \| <words>`, one line with what your currency is called (page 13.7). | Each cinema card's record is found by the host of its own saved page, and fills nothing; Local News uses the one on the showings page's host. An id that is not there, or a record that cannot be used: both cinema cards say so and open no page, and Local News says so and works as without a record. |
| `city_record.translate`, `city_record.filter`, `city_record.from`, `city_record.to` | What was chosen about films on the Settings page: `false` for no translation; the site's word for a kind of showing, or `{every}` for every showing; and the first and last start time by the cinema's own clock, such as `18:30`. A `false` for translation always counts; the others count only while the cinema's address has a usable record, or one is named by id. | Blank or missing: films are translated unless the record in use says that the site is in your first language; the format word above; any time. |
| `cinema_site` | The cinema chain's own site: `order_url_prefix`, `coming_soon_url`, `coming_soon_page_prefix` (web addresses), `chain_name`, `format_label` (the word the card shows, such as Subtitled), `showings_url`, `format_word` and `genres` (the page whose showings are read, the format word a showing must carry and the genres Coming Soon keeps; the `cinema` block's own ones win). | See the cinema rows above; what neither the `cinema` block nor a record named by `city_record.id` gives stays empty: no links, no Coming Soon read, the word "cinema", no format word, no showings page. |
| `map_center` | `lat` and `lon`: where the drone maps open before a mission has a point. | The whole world. |
| `local_digest_place` | The place the daily digest searches and is written for, such as "City, Region, Country". | `location.city` and `location.country` (`LOCAL_DIGEST_PLACE` in `settings.py` holds it); nothing searched when both are empty. |
| `local_digest_point` | `lat` and `lon`: the point the live local block's weather is read for. | `location.latitude` and `location.longitude`; with neither, no weather line. |
| `local_digest_edition` | `hl`, `gl`, `ceid`: the Google News edition the live local block's searches use. Not the Google News card's (`google_news.edition`). | US English. |
| `local_digest_searches` | `news`, `festivals`, `dollar`: the Google News searches for local alerts, festivals and the dollar outlook. | That search is not run: no headlines, "No upcoming major festivals this month", no outlook word. |
| `local_digest_press_language` | The language the AI is told the local headlines are often in. | "another language". |
| `local_digest_papers` | The digest card's newspaper pages: `{"<name>": {"url", "href_regex"}}`, any name in small letters, digits and `_`. Not `local_sources`. | No newspaper page is read. |
| `local_digest_activities` | The digest card's weekly things-to-do list: with a `url` it is made from the Wikivoyage travel guide; `keywords` are not used any more. Not `activities_source`. | No list. |
| `voice_speak_as` | Words and how the voice should say them, such as `{"Edinburgh": "ED-in-bur-ah"}`. It replaces the built-in list, it does not add to it. Only the sound changes. | `VOICE_SPEAK_AS` in `settings.py`. |
| `page_words` | The home page's words for your own footage and places, handed to the page as `window.PAGE_WORDS` by `template-config.js` (`routes\city.py` `_page_words()`, read at each load): `clip_captions` (`{"<clip id>": {"place", "sub"}}`, the name and line under each clip, `app.js` VIEWS and HOME), `node_replies` (`{"<node id, or drone>": "<words>"}`, what she says when she opens a card), `node_excerpts` (`{"<node id>": "<text>"}`), `node_labels` (`{"<node id>": "<name>"}`, a node's name and its card's title), `home_place` (the place beside Home) and `title_line` (the line under her name; a copy made by Setup uses neither of these two), `sports_empty` (what the sports card says when no team has a game), `city_section` (the city section's name), `menu_places` (`{"<view id, or home>": "<word>"}`, the small word under each menu entry; in a copy made by Setup by its place id, the city's being `city`, at most 30 letters shown, and Home shows its picture's name instead), `local_source_labels` (`{"<source key>": "<heading>"}`, the local news card's paper headings, in order), `theater_title` and `coming_soon_title` (the word after "In Theaters ·" when no cinema is set up, and after "Coming Soon ·"). A name saved over a place (`backdrops.<place>.title`, `sub`) still wins over the caption. | Plain words: a clip shows its section's name and no line under; a card says its own name; the plain excerpt; the section is called City; no menu word; each node keeps its own name; nothing beside Home or under her name; the sports card's own sentence; the first newspaper feed headed "Local news" and each other paper by its key; "In Theaters" and "Coming Soon" alone. |
| `home_media_live_dir` | The folder of the home page's clips, as a full path (`util\home_media.py`). | `home-media` in the install folder. A path that is not a full one counts as not set. |
| `master_clips_dir` | The folder of the master clips the private Settings page offers, as a full path (`settings_page\page\k2_page.py`). | `Home media\Home clips` in your user folder. |
| `node_words` | The small word under a node, by node id: `{"<node id>": "<word>"}` (`services\city_template.py`). The Settings page changes them. | Each node keeps its own word. |
| `github_url` | Not in the example file. The GitHub page the GitHub link opens: `https://github.com/<name>`, or one repository of it (`services\city_template.py`). | No GitHub link is shown. |
| `resolve_project_name`, `resolve_render_dir`, `resolve_lut_file_name`, `resolve_render_preset` | Meant for the DaVinci Resolve work: the project, the render folder, the color file and the render preset. | No code in this folder reads them. |
| `clip_slots` | Khadijah 2's Settings page: the master clip file each place starts from, `{"<place>": {"day", "night"}}` (`settings_page\page\k2_page.py` `slots()`, read from this program's own settings file). A plain video file name only. | `backdrop-<place>-day.mp4` and `backdrop-<place>-night.mp4` (the tool places' night shows the day video). |
| `google_news` | The Google News answers from setup: `enabled`, `edition` (`hl`, `gl`, `ceid`), `topics`, `local`, `sources`, `searches`. With `enabled` true and something to follow, `data\google-news-follow.json` is written at start when it is missing or the answers changed (`services\news_follow.py`). | No follow file is written; the card's Following page is empty. An `edition` without all three valid parts gives the US English edition. |
| `local_rss` | RSS feeds for the local digest: `name`, `url`, `limit` (1 to 10, default 8), `on_card`. A copy made by Setup follows `limit`, up to 5. On this digest (`services\cartagena_digest.py`), with one of the five older names saved (see `exchange_rate`), the first fills the card's first paper section and the alerts, the second the alerts only, and `limit` and `on_card` have no effect; with none saved, the first three join the alerts, and each with `on_card` has its own section, by its name, of up to `limit` headlines read (8 at most). Stories over seven days old are left out. | No newspaper feed is read; the card and the brief are as without them. |
| `local_sources` | Extra news pages: `name`, `url`, `href_regex`, `limit`. This digest reads them only when none of the five older names is saved (see `exchange_rate`), in the places that `local_rss` leaves of three; the card of a copy made by Setup reads them in the hidden Chrome (`services\city_extras.py`). | No extra news page is read there. |
| `activities_source` | One listings page: `title`, `url`, `keywords`, `limit`. It needs a `url` and some `keywords`. This digest does not read it, it reads `local_digest_activities`; the card of a copy made by Setup reads it about once a week (`services\city_extras.py`). | No activities list there. |
| `utility_alerts_url` | One web page or news feed where a company lists its water, power and gas cuts, saved in Settings. `services\utility_alerts.py` reads it for both Local News cards and keeps the answer 15 minutes (a failed read, one minute; the installer's card keeps it with its other news for 15). Setup removes it when the city changes. | Nothing is asked. |
| `brief_sections` | Meant to choose the brief's parts. | Not read today. |
| `brief_rate_pairs` | Meant to choose the brief's exchange rates. | Not read today. |
| `google_calendar_id` | The Google calendar she reads and writes (`services\google_calendar.py`). | The first calendar in `google_calendar_urls` her Google account can see; with none, a calendar request says "No calendar to use". |
| `google_calendar_urls` | Calendar feed addresses for the agenda. A list held in the credential store (set with `set_key.py`; a line over 1,000 characters is kept in pieces, page 11.6); a value written in this file is replaced. | No feeds. |
| `google_calendar_extras` | Your other Google calendars, read only. Each entry is an id, or `{"id": ..., "name": ...}`. | None. |
| `obsidian_inbox_path` | The folder that holds `Tasks.md`. | See the table above (`TASKS_DIR`). |
| `tools_on` | Setup's ticks for the everyday tools: `{"calendar", "tasks", "whatsapp", "voice": true or false}`. The server reads every tick through `util\tool_ticks.py` (WhatsApp's only for the menu; `whatsapp_enabled` starts the bridge); a tool is off only at `false`, and what was saved for it stays saved. The private Settings page of a copy made by Setup changes them, WhatsApp's together with `whatsapp_enabled`. In a copy made by Setup the page leaves an unticked Calendar, Tasks or WhatsApp out of the menu, the suggestions and talk. | Every tool is on. |
| `drone_model_code` | The DJI model number written in a flight file for "Your DJI drone" (`services\drone_model.py`): a whole number from DJI's waypoint file guide. | Such a flight is not exported, and the reply says what to set. A Mavic 4 Pro flight always gets 68. |
| `own_nodes`, `own_sections` | Setup's own links: `{"<section>": [{"name", "url"}]}` and `[{"name", "nodes": [{"name", "url"}]}]` (`services\own_links.py`; http and https only; a hidden mark in an address is taken out, and a joiner (U+200C, U+200D) is written out as a browser writes it; a name of which nothing is left once it is cleaned gives way to the site's name; an address no browser can read is refused at Finish by the link's name; one already in the file stays there until you take it away, and a click on it says that it cannot be opened). A link goes out of the file only when you take it away on the page: the page sends those with the save as `own_gone`, and `keep_own` in `settings_page\page\choices_saved.py` believes it only for a link the page can show. Every other link stays, as it is written and where it stands: one whose site has no dot (`http://localhost:8123`), one without `https://` or of another kind, one without a usable name, one in a section the page cannot show, and one past the 6 items of a section. The Save names them, says why, and says how to take them out. The private Settings page of a copy made by Setup takes a link out the same way (`settings_page\page\k2_save.py`). Read only in a copy made by Setup. | No own links. |
| `assistant_photo` | The photo in the media folder for the face circle: `{"file": "assistant-photo.<ext>"}` (`services\place_media.py`). Read only in a copy made by Setup. | The turning planet. |
| `backdrops` | Each place's picture. Setup saves `{"<place>": {"kind", "file", "title"}}` (`services\place_media.py`); the Settings page saves a day and a night loop, a name and a line (`routes\city.py`). The picture of a section of your own goes by the section's saved name; when that section is gone, the entry stays in the file and is not shown. | Each place keeps its usual loop. |
| `whatsapp_enabled` | `true` starts the WhatsApp bridge, its link check, the WhatsApp brief and the patch message, and the WhatsApp health line (page 14.4). | None of these run. |
| `wa_voice_transcribe` | Turns WhatsApp voice notes into words on this laptop. | Missing: on. `null` or an empty text turns it off, as `false` does. |
| `whisper_model` | The Whisper model size used for voice notes and the microphone. | `small`. |
| `mic_whisper` | Not in the example file. Sends the microphone's clips to Whisper (`/api/stt`). | Missing: on. `false`, `null` or an empty text turns it off: the server answers "speech to text is switched off". |
| `whatsapp_briefing_invite`, `whatsapp_briefing_number` | Where the morning brief and the patch message go: the group invite first, else the number. | Neither set: nothing is sent, and the log asks for one. |
| `broker_keys` | A list held in the credential store. | No feature uses it today. |
| `broker_names` | Meant to name the brokers. | Not read today. |
| `custom_tools_dir` | The folder your own tools load from, inside the personal folder (`util\personal.py`, `load_tools`). It may not point outside that folder or to a network folder. | `tools` inside the personal folder; with no personal folder no tools load. |

### The page's own timing values

These live in the page's script files under `frontend\`, not in `settings.py`. Change them there and restart. After
editing a `.js` page file, run `node --check <file>` before you restart, so a typing mistake cannot stop the page.

| What it does | Name | Value | File |
| --- | --- | --- | --- |
| How long an ordinary card stays before it closes itself | `CARD_MS` | 60000 (1 minute) | `frontend\city\home\parts\card-system.js` |
| The same for a broker report card, read at length | `REPORT_CARD_MS` | 10 minutes | `frontend\city\home\parts\card-system.js` |
| The same for the cinema cards | `CINEMA_CARD_MS` | 3 minutes | `frontend\city\home\parts\card-system.js` |
| The same for the Network Doctor card | `NETDOCTOR_CARD_MS` | 3 minutes | `frontend\city\home\parts\card-system.js` |
| The same for the Great Debate panel, which is typed into | `DEBATE_CARD_MS` | 5 minutes | `frontend\city\home\parts\card-system.js` |
| The same as `CARD_MS` for the Mission Planner card | `MISSION_CARD_MS` | 5 minutes | `frontend\city\home\parts\mission-planner-card.js` |
| How often the page asks whether Claude Usage is at its limit (`/api/claude-limit-flag`) | `CLAUDE_LIMIT_EVERY_MS` | 5 minutes | `frontend\city\home\parts\cards-claude-usage.js` |
| While the server refreshes Claude Usage, how often the open card looks again (up to 24 times, 2 minutes) | `CLAUDE_REFRESH_LOOK_MS` | 5 seconds | `frontend\city\home\parts\cards-claude-usage.js` |
| How often the page reads Network Doctor's saved device list for the red alert (it scans nothing) | `DEVICES_ALERT_EVERY_MS` | 5 minutes | `frontend\city\home\parts\cards-ready-refreshes.js` |
| How often the two live log cards read the log again | `LOG_POLL_MS` | 3 seconds | `frontend\city\home\parts\cards-server-log.js` |

## Open items

- The F5 voice code was removed on 2026-11-03. One local voice (OmniVoice) and the online voice as the only backup is the decision.
- Checked by script on 2026-12-30: every name in capitals that `settings.py` assigns is on this page, apart from `_SITE_ADDRESSES` and `_SITE_WORDS`, two short lists that say which setting fills which name. Every top-level key of `config.example.json` is here too. Not every capitalised name here comes from `settings.py`: the page's timing values, `NODE_GROUP`, `WA_MAX` and `SPORTS_TEAMS` belong to other files, which this page names, and `PROGRAMDATA` is a Windows variable. The `config.json` keys and the page's timing values in the last two tables were checked by hand against the code on 2026-11-16.
- The keys marked "page settings only" do nothing on The City today, and the keys marked "not read today" do nothing at all. Whether to wire them up or drop them from `config.example.json` is not decided.
