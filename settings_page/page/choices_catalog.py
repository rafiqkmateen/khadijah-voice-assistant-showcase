"""What the setup page offers: its limits, sections, nodes, everyday tools and AIs.

The node ids are the app's own (features.py NODE_GROUP); the wording is from the approved
preview. The answers the page asks are first_run.py's own questions (typed_questions). This file
imports nothing of the page, so every other file of it can read these.
"""

import os

import companion_setup
import first_run

NODES_PER_SECTION = 6  # own nodes included
# No limit on sections (1.0.3, the owner's word): the installed menu scrolls when they are more
# than the screen holds.
NEW_CONFIG_KEYS = ("features", "nodes_on", "own_nodes", "own_sections", "calendar_mode",
                   "ai_services", "backdrops", "tools_on", "city_record")
PROGRESS_FILE = "setup-progress.json"  # in the install's data folder; choices only, no keys

NAME_MAX = 40  # letters of the assistant's or a node's name
SECTION_NAME_MAX = 19  # letters of an own section's name (the preview's box)
PLACE_TEXT_MAX = 60
URL_MAX = 300
KEY_TEXT_MAX = 4000  # characters of one key or one line of calendar links
KEY_FILE_MAX = 20000  # characters of the Google key file's text

# What Stock Portfolio Status adds up: the two Webull accounts. IBKR Tracker is only a link to
# the Client Portal and shows no figures, so it does not count.
ACCOUNT_NODES = ("webull-main", "webull-crypto")
# Setup 1.1.2 (R3): a usage card item needs its AI ticked. Only these two have an item; the app
# draws the other AIs' cards by their saved key (R-INS-87)
USAGE_NODES = {"claude-usage": "claude", "gemini-usage": "gemini"}
WEBULL_NODES = ("webull-main", "webull-crypto")
WEBULL_KEYS = ("webull_app_key", "webull_app_secret")
KEY_FILE_NAME = "google_service_account"  # the app's big secret (util/config_loader.py)
KEY_FILE_QUESTION = "google_key_file"  # first_run's question for it; the page sends its text
# Every key the page can store; Settings names the saved ones (never their values), R-INS-46
STORED_KEYS = ("anthropic_api_key", "gemini_api_key", "openai_api_key", "xai_api_key",
               "deepseek_api_key", "meta_api_key", "tavily_api_key", "elevenlabs_api_key",
               "google_calendar_urls", KEY_FILE_NAME) + WEBULL_KEYS + (first_run.HIGHLIGHTLY_KEY,)
# Left in the data folder by a Save with a new sports key: open-settings.ps1 clears the refused
# mark again once the running app, which still holds the old key, has stopped (R-VLC-14)
NEW_SPORTS_KEY_NOTE = "sports-key-new.note"
# The answers the page leaves for Settings (things given a default at setup), read back by name
# (your job and about you are no longer asked, 1.0.5: their saved values are never read or touched)
# (the pictures folder is no longer asked, 1.0.6: a saved one is never read or touched)
SETTINGS_ANSWERS = ("user_address", "obsidian_inbox_path", "utility_alerts_url")
SETTINGS_LISTS = ("extra_wake_words", "name_spellings")
CALENDAR_CHOICES = ("no", "read", "add")
SCREENS_MAX = 8  # screens at most, as the typed question takes
SCREEN_KEYS = ("label", "inches", "width_px", "height_px", "scale")
VOICE_MAX = 15 * 1024 * 1024  # bytes of one voice recording (about 8 minutes at 16 kHz mono)
VOICE_B64_MAX = 4 * ((VOICE_MAX + 2) // 3)  # the same recording written as base64 text
VOICE_WORDS_MAX = 2000  # characters of the words spoken in it
VOICE_FOLDER = os.path.join("voice", "personal-voice")  # settings.PERSONAL_VOICE_SAMPLE's folder
# Backdrops (1.0.3): Home, each ticked section ("own:<name>" for an own section) and the three
# tool screens. "new" = the file sent to /api/backdrop; "keep" (or no entry) leaves it as it is.
BACKDROP_TOOLS = ("calendar", "tasks", "whatsapp")
BACKDROP_CHOICES = ("plain", "new", "keep")
BACKDROP_NAME_MAX = 120  # letters of a picked file's name shown back on the page
PHOTO_CHOICES = ("new", "remove")  # the assistant's photo (1.0.6): a new one, or none
APP_ICONS = ("head", "robot")  # R-INS-88: the icon pictures; "head" is the default
APP_ICON_FILE = "app_icon.txt"  # in the install's data folder: the pick, one word
BACKDROP_TITLE_MAX = 60  # letters of a backdrop's own name, shown on the installed page (1.0.6)
NODE_WORD_MAX = 30  # letters of the small word under a node (1.2.0, R-INS-90)


def _node(node_id, group, name, what, needs, **extra):
    item = {"id": node_id, "group": group, "name": name, "what": what, "needs": needs}
    item.update(extra)
    return item


# Menu order, wording from the approved preview. "{A}" is the assistant's name, "{C}" the city.
SECTIONS = [
    {"id": "financial", "name": "Financial Engines",
     "sub": "Your accounts and portfolio in one place. It only reads: it never buys, sells or "
            "changes an order.",
     "nodes": [
         _node("ibkr-tracker", "money", "IBKR Tracker",
               "Opens your Interactive Brokers page (the Client Portal) in a new tab. It shows "
               "no figures.", "An Interactive Brokers account"),
         _node("webull-main", "money", "Webull Main",
               "Shows your main Webull account: balances and positions.",
               "Your Webull app key and secret, asked on this page", account=True),
         _node("webull-crypto", "money", "Webull Crypto", "Shows your Webull crypto account.",
               "Your Webull app key and secret, asked on this page", account=True),
         _node("portfolio-status", "money", "Stock Portfolio Status",
               "Adds up your two Webull accounts into one view. Interactive Brokers is not "
               "included.",
               "Webull Main and Webull Crypto both ticked in this section", needs_accounts=2),
     ]},
    {"id": "research", "name": "Market Research", "sub": "Tools for digging into a question.",
     "nodes": [
         _node("reverse-engineer", "market_research", "Reverse Engineer",
               "Looks at a website, a program or an app and explains how it is built. It never "
               "runs the program. Use it only on programs and websites you own or have the "
               "right to study.",
               "Google Chrome. Reading a program needs the internet once. Taking a program "
               "apart also needs Ghidra and Java, both free: Setup downloads them from their "
               "makers after this page (about 775 MB)"),
         _node("great-debate", "market_research", "Great Debate",
               "Two voices, a builder and a skeptic, argue your plan until they agree, or a "
               "turn limit is reached.",
               "Your AI key"),
         _node("local-llm", "market_research", "LLM Research",
               "A written assessment of running an AI model on your own computer, with a "
               "button that checks public news feeds for new releases. It runs no model "
               "itself.", "Nothing extra"),
     ]},
    {"id": "system", "name": "System Applications",
     "sub": "Checks and fixes for this computer and the network.",
     "nodes": [
         _node("server-info", "system", "{A} Server Info",
               "A live list of what the assistant is doing: replies, voice and connections.",
               "Nothing extra"),
         _node("your-github", "system", "GitHub",
               "Opens your own GitHub page in a new tab.", "Your GitHub address"),
         _node("storage-auditor", "system", "Local Storage Auditor",
               "Shows what fills your disk and what could be cleaned.", "Nothing extra"),
         _node("network-doctor", "system", "Network Doctor",
               "Checks your wired or Wi-Fi connection and says in plain words what is wrong.",
               "Network Doctor installed"),
         _node("flush-resources", "system", "Flush System Resources",
               "Lists background programs it could close and the memory that frees, then "
               "closes them after you say go.", "Nothing extra"),
     ]},
    {"id": "personal", "name": "Personal Core", "sub": "Your teams and what matters to you.",
     "nodes": [
         _node("sports-teams", "sports", "Sports Teams",
               "Scores and schedules for your teams, wherever you live.",
               "Your leagues and teams, asked in the next step"),
     ]},
    {"id": "claude", "name": "AI",
     "sub": "What your AI use costs, and a link to your plan limits.",
     "nodes": [
         _node("claude-usage", "claude", "Claude Usage",
               "How much the assistant has used Claude and what it cost, with a link to "
               "Claude's page for your plan limits. A Restart button shows if the Claude app "
               "is on this computer.", "Nothing extra"),
         _node("gemini-usage", "claude", "Gemini Usage",
               "How much the assistant has used Gemini and what it cost, with a link to "
               "Google's page for your plan limits.", "Nothing extra"),
     ]},
    {"id": "google", "name": "Google", "sub": "Top stories from Google News.",
     "nodes": [
         _node("google-news", "google", "Google News",
               "Top stories; each headline opens its article in a new tab.", "Nothing extra"),
     ]},
    {"id": "city", "name": "{C}", "sub": "News and films from {C}.",
     "nodes": [
         _node("local-news", "local_digest", "{C} News",
               "Local weather, alerts and headlines, and an exchange rate if you want one. "
               "With a Claude key, headlines in another language are put into English and "
               "the day's news is summed up.",
               "Nothing extra; a Claude key adds the translation and summary"),
         _node("in-theaters", "cinema", "In Theaters", "Films showing now at your cinema.",
               "Your cinema and Google Chrome. A cinema page with no film list built in "
               "is read only with a Claude key"),
         _node("coming-soon", "cinema", "Coming Soon",
               "Films coming soon to your cinema, by release date.",
               "Your cinema's Coming Soon page and Google Chrome. A page with no film list "
               "built in is read only with a Claude key"),
     ]},
    {"id": "drone", "name": "Drone Ops & Editing",
     "sub": "Plan drone flights and edit the video. Each part is its own choice.",
     "nodes": [
         _node("mission-planner", "video", "Mission Planner",
               "Plans a drone flight on a map and saves it for the controller.",
               "A DJI drone (the flight file is made for DJI)"),
         _node("drs-companion", "video", "DRS Companion",
               "Opens DRS Companion, its own app for editing drone footage in DaVinci Resolve "
               "Studio, by its Desktop icon.",
               "DaVinci Resolve Studio 21.2 or newer (paid); Setup downloads Companion"),
         _node("premiere-pro", "video", "Adobe Premiere Pro",
               "Opens Adobe Premiere Pro. More control comes later.",
               "Adobe Premiere Pro, a paid program, on this computer"),
     ]},
]

TOOLS = [
    {"id": "calendar", "name": "Calendar",
     "what": "Your month: what is coming up, and new events if you want."},
    {"id": "tasks", "name": "Tasks", "what": "Your list: things to do, kept on this computer."},
    {"id": "whatsapp", "name": "WhatsApp",
     "what": "Your chats: read and send messages, and a morning brief. Your phone is linked "
             "when the assistant first starts."},
    {"id": "voice", "name": "Voice",
     "what": "Speaks its answers out loud. Your own voice needs the voice program (a large "
             "download; it is not a second voice). When Voice is ticked and your own voice is "
             "picked, Setup installs it by itself if it is not installed yet; Settings does not "
             "install it."},
]

# Setup 1.1.0: ChatGPT, Grok, DeepSeek and Muse (Meta) answer through the installed copy's one
# shared client (llm/openai_style.py). Copilot and Perplexity are no longer offered; a saved
# choice naming either is left out when it is read back.
AI_SERVICES = [
    {"id": "claude", "name": "Claude", "ready": True},
    {"id": "gemini", "name": "Gemini", "ready": True},
    {"id": "chatgpt", "name": "ChatGPT", "ready": True},
    {"id": "grok", "name": "Grok", "ready": True},
    {"id": "deepseek", "name": "DeepSeek", "ready": True},
    {"id": "muse", "name": "Muse", "ready": True},
]

AI_KEY_NAMES = {"claude": "anthropic_api_key", "gemini": "gemini_api_key",
                "chatgpt": "openai_api_key", "grok": "xai_api_key",
                "deepseek": "deepseek_api_key", "muse": "meta_api_key"}  # keys.KEY_NAMES

BY_ID = {s["id"]: s for s in SECTIONS}

# The GitHub node's id as this copy names it (the package renames it). An earlier build saved it
# under another <word>-github id; saved choices read that as today's node (R-INS-80).
_GITHUB_ID = next(n["id"] for s in SECTIONS for n in s["nodes"] if n["id"].endswith("-github"))


def current_node(node):
    """Return a saved node id as this copy names it (any <word>-github is today's GitHub)."""
    if isinstance(node, str) and node.endswith("-github"):
        return _GITHUB_ID
    return node


NODE_GROUP = {n["id"]: n["group"] for s in SECTIONS for n in s["nodes"]}

TOOL_IDS = tuple(t["id"] for t in TOOLS)


def typed_questions():
    """Return first_run's questions by id: the answers the page checks and first_run reads."""
    return {q["id"]: q for q in first_run.QUESTIONS}


def catalog(city="", assistant_name=""):
    """Sections and nodes, everyday tools, AI services, limits and leagues, for the page."""
    city = " ".join(str(city or "").split())[:PLACE_TEXT_MAX]
    name = " ".join(str(assistant_name or "").split())[:NAME_MAX]

    def fill(text):  # a name or city not known yet stays as {A} or {C}: the page fills it in
        if city:
            text = text.replace("{C}", city)
        return text.replace("{A}", name) if name else text

    sections = []
    for section in SECTIONS:
        nodes = []
        for node in section["nodes"]:
            item = {k: v for k, v in node.items() if k != "group"}
            item["name"] = fill(node["name"])
            nodes.append(item)
        sections.append({"id": section["id"], "name": fill(section["name"]),
                         "sub": fill(section["sub"]), "nodes": nodes})
    return {
        "sections": sections,
        # DRS Companion's published notice, shown standing out wherever it can be ticked (R-INS-78)
        "companion_notice": companion_setup.NOTICE,
        "tools": [dict(t) for t in TOOLS],
        "ai_services": [dict(a) for a in AI_SERVICES],
        "limits": {"nodes_per_section": NODES_PER_SECTION},
        "leagues": [{"key": lg["key"], "name": lg["name"]} for lg in first_run.SPORTS_LEAGUES],
        # the shared league list (R-VLC-17): "builtin" leagues list their teams with no key;
        # "sport" and "league" are the words the page saves with each team it picks (R-VLC-19)
        "sports_leagues": [{"key": lg["key"], "name": lg["name"], "sport": lg["sport"],
                            "league": lg["league"], "builtin": bool(lg["builtin"])}
                           for lg in first_run.SPORTS_LEAGUES],
    }
