"""The question table: every question Setup asks, in order, and the groups they switch on.

Each question is a dict (section, id, kind, prompt, why, optional, target, ...); `target`
is its dotted config.json key. The typed run and the answers file both read this table.
"""

import companion_setup  # beside this file: DRS Companion's notice (R-INS-78)
from setup_sports_lists import HIGHLIGHTLY_KEY

SECTIONS = [
    "Software and folders",
    "Keys",
    "Voice and listening",
    "You and your assistant",
    "WhatsApp and the morning brief",
    "Calendar and tasks",
    "Place and interests",
]

# the feature groups features.py reads (features.GROUPS); each is written true or false
FEATURE_GROUPS = ("money", "market_research", "system", "sports", "claude", "google",
                  "local_digest", "cinema", "video")


def _q(section, qid, kind, prompt, why, optional=True, target=None, **extra):
    """One question; `target` is its dotted config.json key (None: kept in the state file)."""
    item = {"section": section, "id": qid, "kind": kind, "prompt": prompt, "why": why,
            "optional": optional, "target": target}
    item.update(extra)
    return item


S = SECTIONS
QUESTIONS = [
    # Not asked in the normal run: the moving face is not part of the setup, so nobody is
    # asked where it is. An answers file can still set it (advanced=True hides it from typing).
    _q(S[0], "face_live_root", "path", "Folder of the live-face software (optional)",
       "The moving face is optional; everyone starts on a small turning globe in a circle.",
       target="face_live_root", advanced=True),
    _q(S[1], "anthropic_api_key", "secret", "Anthropic key",
       "Lets Claude answer you. Looking at your screen needs it, and so do the city news "
       "summaries and some cinema pages. It goes to the Windows credential store only."),
    _q(S[1], "gemini_api_key", "secret", "Gemini key",
       "Lets Gemini answer you (optional). Looking at your screen still needs the Anthropic key."),
    # Setup 1.1.0: four more AIs, each with the person's own key (optional, so a skip is never
    # listed under "Keys still missing"); how to get each one is in the install guide
    _q(S[1], "openai_api_key", "secret", "OpenAI key (for ChatGPT)",
       "Lets ChatGPT answer you (optional). Get it at platform.openai.com; using it is paid.",
       never_missing=True),
    _q(S[1], "xai_api_key", "secret", "xAI key (for Grok)",
       "Lets Grok answer you (optional). Get it at console.x.ai; using it is paid.",
       never_missing=True),
    _q(S[1], "deepseek_api_key", "secret", "DeepSeek key",
       "Lets DeepSeek answer you (optional). Get it at platform.deepseek.com; using it is paid.",
       never_missing=True),
    _q(S[1], "meta_api_key", "secret", "Meta key (for Muse)",
       "Lets Muse, Meta's AI, answer you (optional). Get it at dev.meta.ai; using it is paid.",
       never_missing=True),
    # never_missing: optional (without it searches open DuckDuckGo), so a skip is not listed
    # under "Keys still missing" (R-INS-41), as on the page
    _q(S[1], "tavily_api_key", "secret", "Tavily key", "Used for web searches.",
       never_missing=True),
    # config.json "ai_service": which AI answers first. after_key: a person is asked only when
    # one of those keys was typed in this run; an answers file may give it outright.
    _q(S[1], "ai_service", "choice", "Which AI should answer you",
       "The AI you pick answers your questions first; it needs the key you typed for it. "
       "Looking at your screen, city news summaries and some cinema pages still need a "
       "Claude key.",
       choices=["claude", "gemini", "chatgpt", "grok", "deepseek", "muse"],
       target="ai_service",
       after_key=["gemini_api_key", "openai_api_key", "xai_api_key", "deepseek_api_key",
                  "meta_api_key"]),
    # The Webull keys are asked last, and only after a yes to the Financial Engines section
    # (money_wanted). An install that already has the money cards keeps them.
    # The four everyday tools (calendar_wanted, voice_wanted, tasks_wanted and whatsapp_enabled)
    # are saved as config.json "tools_on", as the page saves its ticks: a typed run asks each, a
    # skip on a first install leaves it off (the page starts all four unticked), Enter on a rerun
    # keeps the saved tick, and what a tool needs is asked only after a yes (typed_when).
    _q(S[1], "calendar_wanted", "yesno", "Turn on Calendar",
       "Your month in the app: what is coming up, and new events if you want. Skip it to leave "
       "Calendar off.", target="tools_on.calendar"),
    # A long line is saved in pieces (store_calendar_links); the first piece keeps the name.
    _q(S[1], "google_calendar_urls", "secret",
       "Google Calendar secret address (commas between, for more than one)",
       "Lets the assistant read your calendar. In Google Calendar: Settings, your calendar, "
       "Integrate calendar, copy 'Secret address in iCal format'. For more than one, put "
       "commas between.", typed_when="calendar_wanted"),
    # "local" is stored as "omni", the value the app reads (settings.py). "windows" was once
    # offered but the app has no such voice, so it is not a choice.
    _q(S[2], "voice_wanted", "yesno", "Turn on Voice, so it speaks its answers out loud",
       "With Voice off, the answers are written, not spoken. Skip it to leave Voice off.",
       target="tools_on.voice"),
    _q(S[2], "voice_engine", "choice", "Voice",
       "Picks how the assistant speaks. 'local' makes the voice on your own computer from a "
       "sample recording you provide (it needs the voice program, a large download Setup "
       "installs by itself when Voice is on and 'local' is picked; it is not a second voice). "
       "'elevenlabs' uses "
       "the online ElevenLabs service and needs its key.",
       choices=["local", "elevenlabs"], values={"local": "omni"}, target="voice_engine",
       typed_when="voice_wanted"),
    # voice_is: asked (or listed as missing) only when this run's voice is that one. An answers
    # file's voice id is saved as before. backup_for: with that voice instead, a typed run asks
    # it in the backup's words and never lists it as missing (R-INS-39); the voice id only
    # after the backup key was typed in this run.
    _q(S[2], "elevenlabs_api_key", "secret", "ElevenLabs key",
       "The ElevenLabs voice needs it.", voice_is="elevenlabs", backup_for="omni",
       typed_when="voice_wanted",
       backup_prompt="ElevenLabs key for a backup voice (optional)",
       backup_why="Optional: a backup for your own voice. It speaks only if your own voice "
                  "gives no sound (not installed or failed; while it loads it is "
                  "waited for), and those words are "
                  "then sent to ElevenLabs. Skip it to keep every word on this computer; but "
                  "an ElevenLabs key saved before stays and is used as the backup."),
    _q(S[2], "elevenlabs_voice_id", "text", "ElevenLabs voice id (not a key)",
       "Which ElevenLabs voice to use.", target="elevenlabs_voice_id", typed_when="voice_wanted",
       voice_is="elevenlabs", backup_for="omni",
       backup_prompt="ElevenLabs voice id for the backup (not a key)",
       backup_why="Which ElevenLabs voice the backup uses; skip it for a standard voice."),
    # Typed only, after the local voice is picked: both files are copied into
    # voice\personal-voice as sample.wav and sample.txt (settings.PERSONAL_VOICE_SAMPLE).
    _q(S[2], "voice_sample", "voicefile", "Your voice recording (a .wav file)",
       "The local voice copies the voice in a short recording of someone speaking clearly, "
       "10 to 30 seconds long, saved as a .wav file. Type the file's full path; Setup copies "
       "it into the app's folder and leaves the file where it is.",
       typed_only=True, voice_is="omni", copy_as="sample.wav", typed_when="voice_wanted"),
    _q(S[2], "voice_words", "voicefile",
       "The words spoken in that recording (a .txt file)",
       "A plain text file holding exactly the words said in the recording. Type the file's "
       "full path; Setup copies it in beside the recording.",
       typed_only=True, voice_is="omni", copy_as="sample.txt", typed_when="voice_wanted"),
    _q(S[2], "extra_wake_words", "list",
       "Other names the assistant answers to (commas between)",
       "Spoken commands may start with these.", target="extra_wake_words"),
    _q(S[2], "name_spellings", "list",
       "Other ways speech may spell the assistant's name (commas between, optional)",
       "Helps it wake when its name is misheard.", target="name_spellings"),
    _q(S[3], "assistant_name", "text", "Your assistant's name",
       "It introduces itself by this name.", target="assistant_name"),
    _q(S[3], "user_name", "text", "Your name", "It uses your name when it talks to you.",
       target="user_name"),
    _q(S[3], "user_address", "text",
       "How the assistant should address you (for example sir, or a name)",
       "Ends its spoken replies.", target="user_address"),
    _q(S[3], "user_languages", "list", "Languages you speak (commas between)",
       "It replies and translates in these.", target="user_languages"),
    _q(S[3], "user_units", "choice", "Units", "Weather and distances use these.",
       choices=["imperial", "metric"], target="user_units"),
    # Saved as "12", "24" or "system", the values config.json "time_style" has always held.
    # "system" is the answer "computer": the clock follows Windows. A skip keeps "24" (the
    # package's example settings start there), so only a person who chose "computer" follows
    # Windows.
    _q(S[3], "time_style", "choice", "Clock style for times",
       "12-hour writes times with AM or PM; 24-hour writes four digits, such as 1430; computer "
       "follows the clock setting in Windows. Skip for 24-hour.",
       choices=["12-hour", "24-hour", "computer"],
       values={"12-hour": "12", "24-hour": "24", "computer": "system"}, target="time_style",
       shown={"system": "computer"}),
    _q(S[3], "screens", "screens", "How many screens do you use",
       "The pages fit the screens you have; nothing is fixed to one size.", target="screens"),
    # config.json "screen_words": extra words for each screen. No longer asked (the owner's
    # word, 2026-11-25: the screen names given above name the screens); an answers file, and
    # words an earlier Setup saved, still work (R-INS-07).
    _q(S[3], "screen_words_laptop", "list",
       "Words you use for the laptop's own screen (commas between)",
       "When the assistant asks which screen it may look at, these words name that screen, "
       "for example small, built-in.", target="screen_words.laptop", advanced=True),
    _q(S[3], "screen_words_external", "list",
       "Words you use for your other screen (commas between)",
       "The same for a second screen plugged into the laptop, for example big, monitor.",
       target="screen_words.external", advanced=True),
    _q(S[3], "group_labels", "labels",
       "Your own names for the page groups (group=name, commas between)",
       "Lets you rename the page groups, for example money=Wallet.", target="group_labels",
       advanced=True),  # a person is never shown the groups, so only an answers file sets it
    # config.json "github_url": the GitHub link in System Applications opens this page. Only
    # https://github.com/<name> or .../<name>/<repo> is taken; a skip leaves no GitHub link.
    _q(S[3], "github_url", "url", "Your GitHub page address (optional)",
       "Adds a GitHub link to System Applications that opens your own page, for example "
       "https://github.com/your-name. Skip it if you have none.", target="github_url",
       github=True),
    _q(S[4], "whatsapp_enabled", "yesno", "Use WhatsApp with the assistant",
       "It can read and send WhatsApp messages once you link your phone.",
       target="whatsapp_enabled"),
    # typed_when: a person is asked only after a yes to the named question; an answers file's
    # value is saved as before.
    _q(S[4], "whatsapp_briefing_number", "text", "WhatsApp number for the morning brief",
       "Where the morning brief is sent.", target="whatsapp_briefing_number",
       typed_when="whatsapp_enabled"),
    _q(S[4], "wa_voice_transcribe", "yesno", "Turn WhatsApp voice notes into text",
       "Uses a speech model that downloads on first use.", target="wa_voice_transcribe",
       typed_when="whatsapp_enabled"),
    # The Google section (features.py group "google", the Google News card) follows this tick
    # alone; the calendar answers below never switch it on or off.
    _q(S[5], "google_wanted", "yesno", "Show the Google section with Google News",
       "Adds the Google section to the pages, with headlines from Google News."),
    _q(S[5], "google_key_file", "keyfile", "Path to your Google service-account key file",
       "A file from Google that lets the assistant add, change and delete events. You make it "
       "once in Google Cloud; the install guide shows the steps. Setup then shows an email "
       "address: share your calendar with it and choose 'Make changes to events'. The file "
       "stays where it is; its text goes to the Windows credential store only.",
       store_as="google_service_account", typed_when="calendar_wanted"),
    _q(S[5], "google_calendar_id", "text",
       "Your Google calendar's name, written like an email address",
       "For your main calendar, type your Gmail address. For another calendar: in Google "
       "Calendar, Settings, click that calendar, Integrate calendar, Calendar ID.",
       target="google_calendar_id", typed_when="calendar_wanted"),
    # settings.TASKS_DIR: the folder of Tasks.md. Skipped with none saved, it is user-tasks
    # inside the app's folder (TASKS_FOLDER), so tasks are never switched off by a skip.
    _q(S[5], "tasks_wanted", "yesno", "Turn on Tasks (your to-do list)",
       "Your list of things to do, saved on this computer. Skip it to leave Tasks off.",
       target="tools_on.tasks"),
    _q(S[5], "obsidian_inbox_path", "path", "Folder for your to-do list",
       "Your tasks are written in one file, Tasks.md, in this folder. Skip it to use the "
       "user-tasks folder inside the app's folder.", target="obsidian_inbox_path",
       typed_when="tasks_wanted"),
    _q(S[6], "city", "text", "Your city",
       "Weather, news and local cards use it. The setup then looks up where it is.",
       target="location.city", lookup=True),
    _q(S[6], "latitude", "float", "Your city's latitude (for example 51.5)",
       "The weather line needs your city's position.", target="location.latitude",
       limit=90.0, found="latitude"),
    _q(S[6], "longitude", "float", "Your city's longitude (for example -0.12)",
       "The weather line needs your city's position.", target="location.longitude",
       limit=180.0, found="longitude"),
    _q(S[6], "timezone", "text", "Your city's time zone (for example Europe/London)",
       "Times and the morning brief use it.", target="timezone", found="timezone"),
    _q(S[6], "country", "text", "Your country", "Weather, news and money use it.",
       target="location.country", found="country"),
    _q(S[6], "country_code", "code2", "Your country's two-letter code (for example GB)",
       "Picks the news edition for your country.", target="location.country_code",
       found="country_code"),
    _q(S[6], "exchange_wanted", "yesno", "Show an exchange rate on the news card",
       "Shows one exchange rate and how it moved over the past days.",
       target="exchange_rate"),
    _q(S[6], "currency_base", "currency", "The currency to convert from (3 letters, for "
       "example USD)", "The rate line reads: 1 of this currency = so much of the next one.",
       target="location.currency_base", when="exchange_wanted"),
    _q(S[6], "currency", "currency", "The currency to show it in (3 letters, for example EUR)",
       "The second currency of the rate line.", target="location.currency",
       when="exchange_wanted"),
    _q(S[6], "newspapers", "papers", "How many local newspapers (0 to 3)",
       "Up to three local newspapers show their own headlines on the news card. Each one "
       "needs its name and its web address.",
       advanced=True),  # never asked: Setup finds them from the city; an answers file may set them
    _q(S[6], "utility_alerts_url", "url", "Water, power and gas alert page (web address)",
       "The news card shows the water, power and gas notices it finds on this page. Type none to "
       "take a saved page out.", target="utility_alerts_url", can_be_none=True,
       shown={"": "none"}, advanced=True),  # set in Settings; the typed Setup never asks it
    _q(S[6], "activities_wanted", "yesno", "Show an activities page on the news card",
       "Lists things to do in your area from one web page you choose.",
       advanced=True),  # never asked: Setup finds a page for the city
    _q(S[6], "activities_url", "url", "Activities page web address",
       "The page the list is read from.", target="activities_source.url",
       when="activities_wanted"),
    _q(S[6], "activities_words", "list", "A few words that mark an activity (commas between)",
       "Only lines holding one of these words are listed, for example kayak, hike.",
       target="activities_source.keywords", when="activities_wanted"),
    _q(S[6], "sports_wanted", "yesno", "Show the sports card",
       "Adds the sports card to the pages."),
    _q(S[6], "sports_home", "text", "What should the sports card be called",
       "The sports card's title.", target="sports_home", when="sports_wanted"),
    _q(S[6], "sports_in_city", "yesno", "Do you root for your own city's teams",
       "Yes puts the sports card in the section named after your city; no keeps it in "
       "Personal Core.", target="sports_in_city", when="sports_wanted"),
    # R-VLC-13: each person's own free key, asked before the team lists (optional)
    _q(S[6], HIGHLIGHTLY_KEY, "secret", "Highlightly key (for the sports card)",
       "The sports card reads scores from Highlightly with your own key. Get one free at "
       "highlightly.net; the free plan allows 100 requests a day. The WNBA and soccer team "
       "lists are read with it. It goes to the Windows credential store only.",
       when="sports_wanted"),
    _q(S[6], "sports_leagues", "leagues",
       "Which leagues should the sports card follow (up to six; numbers or names, commas "
       "between)",
       "The sports card follows one team in each league you pick, six leagues at most. NFL, "
       "MLB, NBA and NHL teams come from a list built into Setup; WNBA and soccer teams are "
       "read from the league's table with your Highlightly key.",
       target="sports_leagues", when="sports_wanted"),
    _q(S[6], "sports_teams", "teams", "Which teams should the sports card follow (one a league)",
       "The card shows each team's last game, next game, live score and standings.",
       target="sports_teams", when="sports_wanted"),
    _q(S[6], "cinema_wanted", "yesno", "Show cinema showtimes",
       "Adds the In Theaters and Coming Soon cards."),
    # Typed only: the setup lists the cinemas near the city from free map data and the person
    # picks one, all of them, or types their own (it writes cinema.mode, theater_name,
    # theater_url or theaters, and city). An answers file uses the four items below instead.
    _q(S[6], "cinema_choice", "cinema", "Your cinema",
       "The In Theaters card reads today's showings from your cinema's own web page. The "
       "setup lists the cinemas near your city from free map data (OpenStreetMap, no account "
       "or key).", when="cinema_wanted", typed_only=True),
    _q(S[6], "cinema_mode", "choice", "One cinema, or every listed cinema in your city",
       "Picks which showtimes it reads.", choices=["single_theater", "city"],
       target="cinema.mode", when="cinema_wanted", advanced=True),
    _q(S[6], "cinema_name", "text", "Your cinema's name", "The In Theaters card uses it.",
       target="cinema.theater_name", when="cinema_wanted", advanced=True),
    _q(S[6], "cinema_theater_url", "url", "Your cinema's showtimes web address",
       "Where it reads the showtimes.", target="cinema.theater_url", when="cinema_wanted",
       advanced=True),
    _q(S[6], "cinema_theaters", "cinemas", "Every cinema to read (up to five)",
       "Each cinema's name and showtimes web address.", target="cinema.theaters",
       when="cinema_wanted", advanced=True),
    _q(S[6], "cinema_coming_soon_url", "url",
       "Your cinema's Coming Soon page web address (optional)",
       "The Coming Soon card lists the films your cinema's own Coming Soon page names.",
       target="cinema.coming_soon_url", when="cinema_chosen"),
    # The three sections the setup page ticks by node (features.py groups money,
    # market_research and claude). Kept last, so earlier answers keep their places.
    _q(S[6], "money_wanted", "yesno", "Show the Financial Engines section",
       "Your investment accounts and portfolio in one place. It only reads: it never buys, "
       "sells or changes an order."),
    _q(S[6], "research_wanted", "yesno", "Show the Market Research section",
       "Tools for digging into a question: a website explained, a two-voice debate, an AI "
       "model on this computer."),
    _q(S[6], "ai_wanted", "yesno", "Show the AI section",
       "What your AI use costs, with a link to your plan limits."),
    # Drone Ops & Editing (setup 1.0.14): three separate choices, each its own node (_drone_nodes).
    _q(S[6], "mission_planner_wanted", "yesno", "Add Mission Planner (Drone Ops & Editing)",
       "Plans a drone flight on a map and saves it for the controller. The flight file is made "
       "for DJI drones."),
    _q(S[6], "drs_companion_wanted", "yesno", "Add DRS Companion (Drone Ops & Editing)",
       companion_setup.notice_text()),
    _q(S[6], "premiere_wanted", "yesno", "Add Adobe Premiere Pro (Drone Ops & Editing)",
       "Opens Adobe Premiere Pro, a paid program, on this computer."),
    # Every section is a choice, System Applications too (the owner's rule, 2026-11-25). Unlike
    # the three above it stays on unless the answer is no, so an older answers file, which never
    # held it, keeps it on as before; a no turns it off on a rerun too.
    _q(S[6], "system_wanted", "yesno", "Show the System Applications section",
       "Tools for this computer: server information, storage, Network Doctor "
       "and freeing memory. Skip it to keep it on."),
    # The money cards read Webull with these two; asked only after a yes to money_wanted.
    _q(S[6], "webull_app_key", "secret", "Webull app key",
       "The Webull cards read your account with it. It goes to the Windows credential store "
       "only.", when="money_wanted"),
    _q(S[6], "webull_app_secret", "secret", "Webull app secret",
       "The other half of the Webull app key. It goes to the Windows credential store only.",
       when="money_wanted"),
]
# The yes/no questions that switch on a features.py group, and that group
WANTED_GROUPS = {"money_wanted": "money", "research_wanted": "market_research",
                 "ai_wanted": "claude"}
# Answers an older answers file may hold for a question Setup no longer asks: read, then unused
# "user_role" and "user_about" (your job, about you) are no longer asked (1.0.5, the owner's
# word): a value saved earlier stays in config.json untouched, and the app still reads it.
# The pictures folder is no longer asked and its loops are no longer made (1.0.6, the owner's
# order): a folder saved earlier stays in config.json untouched; nothing reads it.
RETIRED_ANSWERS = ("drone_wanted", "user_role", "user_about", "media_folder")
RETIRED_GROUPS = ()  # groups with no section in the package (none since 1.0.14)
# The Drone Ops & Editing questions and the node each one ticks (features.py group "video")
DRONE_QUESTIONS = {"mission_planner_wanted": "mission-planner",
                   "drs_companion_wanted": "drs-companion", "premiere_wanted": "premiere-pro"}
DRONE_GROUP = "video"
# Questions whose help is a notice, framed in the typed questions so it stands out (ask)
FRAMED_HELP = {"drs_companion_wanted"}
NOTICE_RULE = "=" * 60
SECRET_IDS = {q["id"] for q in QUESTIONS if q["kind"] == "secret"}
# The typed questions' tool questions (the page has its own ticks, so it never sends these)
TOOL_QUESTIONS = ("calendar_wanted", "tasks_wanted", "voice_wanted")
