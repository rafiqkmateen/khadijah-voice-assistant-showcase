# What your assistant can do

Purpose: list everything your assistant can do today, how you start each thing, and which page explains it.
Version 1.1.14 (1.1.14: how long the voice recording should be, and how the morning brief starts, 2027-01-01; 1.1.13: when ElevenLabs speaks, the face in both kinds of copy, and the voice recording, 2027-01-01; 1.1.12: Brief me on a calendar event, CL-401, 2026-12-31; 1.1.11: the Ask button on the Flush card, CL-400, 2026-12-31; 1.1.10: rows brought up to date with the program, among them IBKR, Restart Claude and the update news, 2026-12-30; 1.1.9: no weather warnings in the morning brief, CL-396, 2026-12-28; 1.1.8: the words under your assistant's face when no AI answers, 2026-12-27; 1.1.7: which films show, a choice in Settings, 2026-12-27; 1.1.6: a low battery stands on a dark chip with a red edge, 2026-12-26; 1.1.5: the browser of a web search is a window on your screen, 2026-12-24; 1.1.4: Claude Opus can be picked by name, CL-387, 2026-12-24; 1.1.3: Claude Usage and Gemini Usage read the plan pages and show how much is used, 2026-12-23; 1.1.2: MIC also shows for a missing or muted microphone and a lost voice detector, 2026-12-23; 1.1.1: only a copy made by Setup installs security updates itself, 2026-12-22; 1.1.0: ChatGPT, Grok, DeepSeek and Muse; what WhatsApp sends by itself; the screen look needs a Claude key, setup 1.1.0).

Only things that work today are here. Nothing planned, parked or switched off is listed. A part you did not choose at Setup is not on your screen, even when its row is here. When a feature changes, its row changes in the same piece of work.

**Talk to your assistant**

| What it does | How you start it | See |
|---|---|---|
| Answers a question in its own voice. The answer is also written just above the message box. | type in the message box and press Enter, or turn the microphone on and speak | [Start here](02-start-here.md) |
| Searches the web when a question needs current facts, and speaks a short summary. A follow-up such as "are you sure" or "where did you get that" is answered from that summary without a new search. When a page has to be read, it opens a browser window on your screen; the page closes after the search, and the browser when your assistant stops. | ask anything that needs today's facts | [Start here](02-start-here.md) |
| Answers fixed short phrases at once, without calling the AI, such as "which model", "which version" and "how many features do you have". | say or type the phrase | [Spoken commands](12-spoken-commands.md) |
| Says how its own parts are doing, from its live health check: the server, the WhatsApp bridge, the voice, its debug Chrome and the batteries of your connected Bluetooth devices. | say or type "system status", or ask about one part | [Spoken commands](12-spoken-commands.md) |
| Names five or six of the things it can do when you ask, a different handful each time, and says there is much more. No web search. | say or type "what can you do" | [Spoken commands](12-spoken-commands.md) |
| Selects the AI model (Claude Sonnet, Claude Opus, Claude Haiku, Google Gemini, ChatGPT, Grok, DeepSeek or Muse; the three Claude models share one key, each of the others has its own) and turns automatic routing on or off. With routing on, it moves a hard question from Haiku to Sonnet by itself, at most ten times an hour. It uses Opus only when you ask for it by name. "Think hard" sends one reply to Sonnet, or keeps it with Opus if you have picked Opus. If the AI you picked fails, it falls back to Haiku and says so (with no Anthropic key, it says the AI was unavailable). After five minutes without a message, an AI you picked goes back to the usual one. "Which model" reports the current model and whether routing is on. | say "switch to Sonnet", "switch to Opus", "switch to Gemini", "switch to ChatGPT", "model routing off" or "think hard" | [Spoken commands](12-spoken-commands.md) |
| Opens the Claude website or the Anthropic console in your browser. | say "open Claude" or "open Anthropic console" | [Spoken commands](12-spoken-commands.md) |
| Opens a card or a place by voice. When a name is close but not exact, it asks back. | say "open Calendar" or "show me Tasks" | [Spoken commands](12-spoken-commands.md) |
| Speaks every reply in its own voice, OmniVoice. It runs on this computer and is made from a short recording of a voice, so the words stay here. An online voice from ElevenLabs can be chosen instead and needs its own key. If you save an ElevenLabs key, it also speaks when your assistant's own voice gives no sound, and those words go to ElevenLabs. | happens on every reply; the choice is one setting | [Settings you can change](08-settings.md) |
| Makes a voice from a short recording of any speaker, 10 to 30 seconds long. | give it a short recording of the voice | [Settings you can change](08-settings.md) |
| Speaks a cloned voice in any of the 646 languages, not only the language of the recording. | speak or type in the language you want | [Settings you can change](08-settings.md) |
| Understands your speech in any language, with Whisper detecting the language from your voice. It answers in the language of your last message and speaks it in its own voice. | speak or type in your language | [Settings you can change](08-settings.md) |
| Says a word or sentence in another language when you ask how to say it, and speaks it back. | ask "how do you say thank you in Swahili" | [Settings you can change](08-settings.md) |
| Turns the microphone on or off, and stops a reply in the middle. The microphone is off every time the page opens. | press M or Space, or click the Mic button, to turn the microphone on or off; press Escape to stop a reply | [What you see on the screen](03-what-you-see.md) |
| Says one short line about a part of the screen when you open it from the menu. | on from the start; click the Narrate switch on the event line, at the lower left, to turn it off or on | [What you see on the screen](03-what-you-see.md) |
| Suggests spellings and lets you add a word to the dictionary, in the message box and the WhatsApp reply box. | right-click a misspelled word, or press Shift+F10 | [What you see on the screen](03-what-you-see.md) |

**Your own things**

| What it does | How you start it | See |
|---|---|---|
| Keeps your tasks: add, tick off, edit and delete, with an Undo bar on the Tasks screen. It reads the open tasks aloud when you ask. | open Tasks in the menu, or say "add task buy milk" or "read my tasks" | [Tasks and calendar](04-tasks-and-calendar.md) |
| Asks what you mean when you start a task command without the details. Say "can you add a task" and it asks "What is the task?"; your next words are the answer. Changing or deleting works the same, naming the task by its number or some of its words. "Cancel" or "never mind" drops its question, and it forgets it after two minutes. | say "can you add a task" | [Spoken commands](12-spoken-commands.md) |
| Brings back a task you just deleted by voice. | say "undo that" within 10 minutes | [Spoken commands](12-spoken-commands.md) |
| Shows your Google Calendar as a month grid and lets you add, change and delete events with an event form. **Brief me** on a saved event has an AI write a short text on it, with your matching notes and tasks. | open Calendar in the menu | [Tasks and calendar](04-tasks-and-calendar.md) |
| Answers questions about your calendar for any dates up to a year ahead. | ask "what is on my calendar this week", "next month" or "this weekend" | [Tasks and calendar](04-tasks-and-calendar.md) |
| Saves a note, and answers questions from your notes. | say "remember that" and the note, or ask about your notes | [Your notes](05-notes.md) |
| Writes times and dates the way you choose. | change the setting, or follow Windows | [Change how times and dates are written](07-times-and-dates.md) |

**WhatsApp**

| What it does | How you start it | See |
|---|---|---|
| Shows an incoming message in its chat on the WhatsApp screen, silently. WhatsApp in the menu blinks and shows how many messages you have not read, and a green glow pulses at the edge of the screen. Up to the 10 most recent messages that arrive while no page is open, from any contacts, are shown in order as soon as a page connects; if more than ten arrive, the oldest are lost. | arrives by itself | [WhatsApp](13-whatsapp.md) |
| Holds up to ten chats at once. Each chat has its own unread count and its own unsent reply. When an 11th person writes, the chat that has been quiet longest leaves the list, never the one you have open. | click a chat's row | [WhatsApp](13-whatsapp.md) |
| Sends your typed reply to the open chat only. If a reply does not go, your text comes back into the box and the box turns red, so nothing you typed is lost. A count shows the letters used out of 4000. | type in the open chat's own box, then press Enter or click Send | [WhatsApp](13-whatsapp.md) |
| Shows a message that is not in English in English. | arrives by itself | [WhatsApp](13-whatsapp.md) |
| Sends your reply in the contact's language while the chat still shows your English. The language is taken from their latest message and lasts 24 hours. If a translation takes more than 8 seconds, your English goes as typed. | type your reply in English and send it as normal | [WhatsApp](13-whatsapp.md) |
| Shows the language your replies go out in, in the chat header (for example "Replies: Spanish (auto)"). You can set it by hand, set English for no translation, or give it back to Auto. | click the pencil beside the "Replies" label | [WhatsApp](13-whatsapp.md) |
| Saves your own name for a contact. | click the pencil beside the contact's name at the top of the chat | [WhatsApp](13-whatsapp.md) |
| Writes an incoming voice note out as words on this computer and shows it in English as "[Voice note]" followed by the words. The sound never leaves the computer, and only the words go to the translator. Notes longer than five minutes are not written out. | arrives by itself | [WhatsApp](13-whatsapp.md) |
| Connects to your phone once, and restarts its own connection if it stops. | open the pairing address and scan the code with WhatsApp on your phone, under Linked devices | [WhatsApp](13-whatsapp.md) |
| Sends you the morning brief at 0700, or when it starts before 1100 if the computer was off at 0700. It holds today's calendar (up to five events), open tasks (up to five), your recent saved notes (up to two), local alerts, the exchange rate you chose at Setup, if any, with its move since the last reading, and festivals. | automatic, once WhatsApp is linked and a number or a group is saved for it | [Morning brief](19-morning-brief.md) |
| Sends the morning brief once on request as a test, marked "(test send)". A second test inside one minute is refused. | run the test command shown on the Morning brief page | [Morning brief](19-morning-brief.md) |

**Money reports (it only reads, it never trades)**

| What it does | How you start it | See |
|---|---|---|
| Shows a report of your Interactive Brokers (IBKR) account, read through Claude's website in a hidden browser. In a copy made by Setup the click opens Interactive Brokers' own website in a new tab; nothing is read, and no figures are shown. | click IBKR Tracker | [Webull reports](14-webull-reports.md) |
| Shows your Webull stock balances and positions. | click Webull Main | [Webull reports](14-webull-reports.md) |
| Shows your Webull crypto balances. | click Webull Crypto | [Webull reports](14-webull-reports.md) |
| Shows every Webull account, stocks and crypto, and Interactive Brokers (IBKR) in one report, and for a longer time frame by voice. In a copy made by Setup IBKR is not included, and the report says so. | click Stock Portfolio Status, or say "portfolio status this week" | [Webull reports](14-webull-reports.md) |
| Shows what your assistant's own Claude calls cost and how many there were, and how much of your Claude plan is used. For the plan it reads Claude's own usage page in a hidden browser, which must be signed in to Claude. Saying "Restart Claude" closes every Claude window and opens the app again after you say go. In a copy made by Setup the card also has a Restart Claude button for this, when Claude's desktop app and its restart script are installed on this computer. | click Claude Usage, or say "Restart Claude" | [Webull reports](14-webull-reports.md) |
| Shows how many Gemini calls your assistant made, what they cost, and how much of your Gemini plan is used, with buttons to Google's own pages for your plan limits and your API use. For the plan it reads Google's usage page in a hidden browser, and may ask you to sign in to Google. | click Gemini Usage, or say "open Gemini Usage" | [Webull reports](14-webull-reports.md) |

**News, sports and the movies**

| What it does | How you start it | See |
|---|---|---|
| Shows the top stories, your topics and what you follow. | click Google News | [Google News](15-google-news.md) |
| Shows your city's weather, alerts when there are any, headlines, local events and an exchange rate. | click your city's News card (**Local News** when no city is saved) | [Local News](16-local-news.md) |
| Shows your teams' last and next games and their standings. | click your Sports Teams card | [Sports teams](17-sports-teams.md) |
| Shows what is playing at your cinema. | click In Theaters | [In Theaters and Coming Soon](18-the-cinema.md) |
| Shows the films that are coming soon. | click Coming Soon | [In Theaters and Coming Soon](18-the-cinema.md) |
| Lets you choose which films show: subtitled, dubbed or every showing, between which times, and translated or not. | Settings, the step "Your city", **Films and local news** | [In Theaters and Coming Soon](18-the-cinema.md) |

**The laptop**

| What it does | How you start it | See |
|---|---|---|
| Shows a live view of what the server is doing. | click Server Info | [The machine and creative parts](20-machine-and-creative-parts.md) |
| Shows the disk, and cleans only what you tick, asking twice first. **What was cleaned** lists your last twenty cleans. | click Local Storage Auditor | [The machine and creative parts](20-machine-and-creative-parts.md) |
| A part that works only on Windows. Network Doctor is a separate program, which you install yourself. It checks your wired or Wi-Fi connection and says in plain words what is wrong and what to check first. It starts with its own Good, Watch or Bad verdict, then shows speed (and which tool measured it), reply time, lost packets, drops this week, devices it does not know, the place your internet leaves from and any short advice lines (the devices it does not know are the ones you have not trusted; the alerts follow the same list), a Devices tab with every device on your network under the router (Trust, Copy MAC and Rescan), plus the weekly check and the alerts. The alerts part lists only what happened in the last minute of the check, so it is mostly empty; the alerts file keeps everything. A speed test is not repeated for 2 to 10 minutes. It also shows the program's sign-in, clock and place-changed notes, and both results when a second speed test was run. The card looks, and when the check finds something one of the program's six small fixes can solve, it shows a fix button; pressing it is your yes, and an undo button puts it back where the program can, also from a later check while the setting is still what the fix left. | click Network Doctor | [The machine and creative parts](20-machine-and-creative-parts.md) |
| Lists the background programs it would close and the memory that frees, then closes them after you say go. Windows asks you for permission and you press Yes. It shows each step as it finishes, then a panel with what closed and the memory before, after and gained. Each listed program has an Ask button: an AI says what a program of that name usually is and what closing it stops. | click Flush System Resources, or say "flush system resources" and then "go" | [The machine and creative parts](20-machine-and-creative-parts.md) |
| Opens your own GitHub page, the address you gave at Setup, in a new browser tab, straight away: no card, and nothing is sent to the server. Without an address there is no GitHub link. | click Your GitHub, or say or type "open GitHub" | [The machine and creative parts](20-machine-and-creative-parts.md) |
| Checks for security updates each week and sends you a WhatsApp message when it finds something. A copy made by Setup also installs the safe ones itself, puts everything back if a check fails, and then tells you on the screen and aloud how it went. | automatic; ask it to check for security patches at any time | [The machine and creative parts](20-machine-and-creative-parts.md) |
| Looks at your screen and describes it, only after you say yes. With more than one screen, say which one, or "all": a plain "yes" only makes it ask again. It needs a Claude key. | ask it to look at your screen | [The machine and creative parts](20-machine-and-creative-parts.md) |
| Reads a website, a program or an app. For a website it lists how it is built and what scripts it loads. For a program or app it lists its size, what it asks Windows for and its start routine, and saves the full report in the Reverse Engineer reports folder in "Claude finished work" in your user folder (in Downloads in a copy made by Setup). It never runs the program. Decompiling a program's start routine needs two free programs (Ghidra and a Java JDK), which Setup downloads when Reverse Engineer is ticked; without them the report says so. | click Reverse Engineer and type a website address or a program name, or say "reverse engineer" and the name | [The machine and creative parts](20-machine-and-creative-parts.md) |
| Watches the files in its folder and logs every change. Warns you with a message and a beep when a file goes back to older content. | automatic when you start it | [Backups and housekeeping](21-backups-and-housekeeping.md) |

**Drone, video and ideas**

| What it does | How you start it | See |
|---|---|---|
| Plans a drone flight on a map and saves it as a file for the drone. Files your photos and videos by mission. Only if you chose Mission Planner at Setup. | click Mission Planner in Drone Ops & Editing | [The machine and creative parts](20-machine-and-creative-parts.md) |
| Opens DRS Companion, its own app for editing drone videos in DaVinci Resolve Studio, by its Desktop shortcut. Only if you chose DRS Companion at Setup. | click DRS Companion in Drone Ops & Editing | [The machine and creative parts](20-machine-and-creative-parts.md) |
| Opens Adobe Premiere Pro. For now it only opens the program. Only if you chose Adobe Premiere Pro at Setup. | click Adobe Premiere Pro in Drone Ops & Editing, or say "open Premiere Pro" | [The machine and creative parts](20-machine-and-creative-parts.md) |
| Has two voices argue your plan until they agree, or for eight turns at most. | click Great Debate | [The machine and creative parts](20-machine-and-creative-parts.md) |
| Shows a written report about running an AI model on this computer, with a source link on each fact, and looks for new items on eight public sites when you press Check for new items. | click LLM | [The machine and creative parts](20-machine-and-creative-parts.md) |

**Stop, restart and connection**

| What it does | How you start it | See |
|---|---|---|
| Stops your assistant completely. | press the STOP button, or type "stop" followed by its name | [Start here](02-start-here.md) |
| Restarts your assistant. | press the RESTART button, or type "restart" followed by its name | [Start here](02-start-here.md) |
| Keeps one live page. A second browser tab pauses the first. | automatic | [Keeping it private](10-keeping-her-private.md) |
| Reconnects by itself when the link to its server drops. The pill shows OFFLINE until it returns, and the event line says "Link lost" and then "Link restored". | automatic | [What you see on the screen](03-what-you-see.md) |

**Warnings**

| What it does | How you start it | See |
|---|---|---|
| Turns the glow round the edges of the screen red when the link to its server is lost, or for a few seconds when a reply fails. A green pulse means a WhatsApp message came in. | automatic | [What you see on the screen](03-what-you-see.md) |
| Turns a number in the strip across the top amber and then red when it stays high. | automatic | [What you see on the screen](03-what-you-see.md) |
| Shows six readings in the strip across the top: processor, memory, graphics, graphics memory, graphics temperature and free space on drive C. | automatic | [What you see on the screen](03-what-you-see.md) |
| Shows in the strip across the top each connected Bluetooth device that reports its battery, by name and percentage, on a dark chip with a red edge at 20 percent or lower. | automatic | [What you see on the screen](03-what-you-see.md) |
| Puts a red ring round its face, with a short red label under the pill (for example KEYBOARD 20%), when a connected Bluetooth device's battery is at 20 percent or lower. The same ring shows MIC when the microphone is refused, missing or muted, or its voice detector cannot be reached, and NO AI ANSWERING when it cannot tell which AI it is using or its server stopped answering. | automatic | [The machine and creative parts](20-machine-and-creative-parts.md) |

**Safety**

| What it does | How you start it | See |
|---|---|---|
| Lets only this computer reach it. Other computers and other web pages are refused. | always on | [Keeping it private](10-keeping-her-private.md) |
| Sends a WhatsApp message by itself only for the morning brief, the weekly Security patch check when it finds something, and a notice after the laptop stopped without warning (not in a copy made by Setup), all to the number or group set for the brief. A reply goes only from the chat's own reply box. The microphone and the main message box never send to WhatsApp, and a reply goes only to a chat that has written to you since it started. | always on | [WhatsApp](13-whatsapp.md) |

**The screen**

| What it does | How you start it | See |
|---|---|---|
| Shows its screen, The City: a moving picture for each part, made from your own videos and pictures (plain dark when there are none), which follows the time of day by itself, with the menu, the strip across the top with the date and clock, the pill, the event line and the message bar on top. One layout fits a large monitor and a laptop screen. | open the page | [What you see on the screen](03-what-you-see.md) |
| Shows every card as a name on Home, over the picture, in colored groups, one for each place you chose. Pointing at a name lights it and its place in the menu. Click one and the screen moves to its place and opens its card. | open Home | [What you see on the screen](03-what-you-see.md) |
| Shows a place on its own picture, with its cards listed at the right. Goes back to Home after about a minute with no card open. | click a place in the menu, or say "open" and its name, such as "open Google" | [What you see on the screen](03-what-you-see.md) |
| Closes a card with the X, with Escape, or by itself after a minute (longer for the money reports, the cinema, Network Doctor, Mission Planner and the Great Debate, and in a copy made by Setup also for Reverse Engineer). | click the X or press Escape | [What you see on the screen](03-what-you-see.md) |
| Shows the pill with its face, its name, its state (STANDBY, LISTENING, THINKING or TALKING) and the AI in use. In a copy made by Setup the face is your own photo, or the globe when you gave none; in the full program it is a recorded face video, still at rest, which moves only while it talks. Two small lights beside its name flash gold when something comes in and show when it is listening. | automatic | [What you see on the screen](03-what-you-see.md) |
| Lists the newest four events with their times on the event line at the lower left, such as "Mic on" or "Tasks updated". | automatic | [What you see on the screen](03-what-you-see.md) |
| Keeps a soft calm glow round the edge of the screen, dimmer while the microphone is off, and turns it red as a warning. | automatic | [What you see on the screen](03-what-you-see.md) |
| Lets you change the keys it needs, and the settings in its file. | open the Keys and Settings pages and follow the steps | [Add, change or remove a key](06-keys.md) |
