# Problems and fixes

Purpose: help you fix a problem with your assistant, starting from what you see.
Owner: the owner. Version 0.46.2. Date: 2027-01-01.

Every problem below has the same four parts: **What you see**, **Why it happens**, **What to do**, and **How you know it worked**. The commands are for your own terminal. They work from any folder. Your assistant's page is The City, at `http://localhost:8340` (the address takes you to `/city/home/`).

Builder detail, such as file names and tests, is in the Developer Guide.

## Find your problem

| What you see | Go to |
|---|---|
| Your assistant will not start, or nothing seems to happen | "Your assistant stops at start and says No AI key yet", "The start script cannot find Python" |
| Your assistant started but no page appears | "The page does not open in Chrome" |
| A bookmark of your assistant's says Not Found | "An old bookmark says Not Found" |
| A box says Chrome has updated since it was started, or the page is blank | "A box says Chrome has updated since it was started" |
| The page opens but stays unconnected, or says Forbidden or Invalid host | "The page will not connect, or a change is refused" |
| One tab stopped working | "One tab goes quiet" |
| Your assistant's name stays over the city and the menu never comes in | "Your assistant's name stays over the city and the menu never comes in" |
| Pictures or the Home video are missing, or your assistant's face circle shows the turning globe | "Pictures or the Home video are missing" |
| A button does nothing | "A button does nothing" |
| The LLM card says a source could not be read | "The LLM card says a source could not be read" |
| A cinema card says a check is already running | "In Theaters or Coming Soon says a check is already running" |
| Restart does nothing | "Restart does nothing" |
| Your assistant says "I'm afraid I had nothing to say" | "Your assistant says it had nothing to say" |
| Your assistant says "Sonnet was unavailable" | "Your assistant says a model was unavailable" |
| Your assistant says "I'm afraid that failed" | "Your assistant says that failed" |
| A search says Tavily was unavailable | "A search says Tavily was unavailable" |
| Your assistant does not call you "sir" | "Your assistant does not call me sir" |
| No sound, or VOICE NOT READY | "Your assistant does not speak" |
| Your assistant's mouth does not move | "Your assistant's mouth does not move" |
| The microphone hears nothing or the wrong words | "The microphone hears nothing or the wrong words" |
| The calendar is empty or not connected | "The calendar is empty or not connected" |
| "I'm afraid I couldn't save that", or your assistant cannot find a note | "A note was not saved, or your assistant cannot find one" |
| The Tasks card says it could not update Tasks.md, or is empty | "A task will not save, or the Tasks card is empty" |
| I say "open ..." and your assistant answers with the AI instead | "A spoken command goes to the AI instead" |
| Your assistant's health page says WhatsApp is waiting or down | "Your assistant's health page says WhatsApp is waiting or down" |
| A WhatsApp reply comes back into the box, which turns red | "A WhatsApp reply comes back into the box and turns red" |
| The server log is full of ConnectionResetError lines | "The log is full of ConnectionResetError lines" |
| A tip says to run taskkill on python.exe or to upgrade packages | "Two things never to do" |
| A Webull report says data unavailable | "A Webull report says data unavailable" |
| The Google News card is empty | "The Google News card is empty" |
| The local news card is empty | "The local news card is empty or says local news is unavailable" |
| A sports team is missing | "The sports card is empty or missing a team" |
| A cinema card says it could not read the page | "In Theaters or Coming Soon could not read the cinema's page" |
| A cinema card says the city record is for another site, or shows an amber line | "In Theaters or Coming Soon says a choice cannot be used" |
| Your assistant uses the wrong units | "Your assistant answers the weather in the wrong units" |
| No morning brief came | "No morning brief came" |
| Cards say the hidden browser could not be started, also after a restart | "Cards cannot use the hidden browser" |
| The Storage cleaner will not clean | "The Storage cleaner will not clean" |
| The Storage card says a clean could not all be added to the record, or the record could not be read | "The record of what was cleaned could not be saved or read" |
| Flush System Resources closed nothing | "Flush System Resources closed nothing" |
| Ask on the Flush System Resources card gives no answer | "Ask gives no answer" |
| Brief me on a calendar event gives no text | "Brief me gives no text" |
| Restart Claude did not open Claude again | "Restart Claude did not open Claude again" |
| The Reverse Engineer cannot find my program | "The Reverse Engineer cannot find my program" |
| The Network Doctor card says not installed, blocked, not measured or too soon | "The Network Doctor card says it is not installed, blocked, not measured or too soon" |
| The Server Info card shows no log | "The Server Info card shows no log" |
| Network Doctor's Devices tab shows a note, misses a device or will not trust one | "Network Doctor's Devices tab shows a note, misses a device or will not trust one" |
| A battery warning does not show, or will not go away | "A battery warning does not show, or will not go away" |
| A security patch check could not finish, or your assistant could not install a fix | "A security patch check could not finish, or your assistant says it could not install a fix" |
| Your assistant asks which screen and then does not look | "Your assistant asks which screen and then does not look" |
| Your assistant's pill says OFFLINE and nobody pressed STOP | "Your assistant stopped by itself" |
| The cleaner does not offer the Resolve cache | "The Storage cleaner will not clean" |
| The DRS Companion card says it could not start, or Setup did not set it up | "DRS Companion will not open" |
| A mission import leaves a photo behind | "A mission import leaves a photo behind" |
| Export makes no flight file | "Export makes no flight file" |
| Adobe Premiere Pro does not open | "Adobe Premiere Pro does not open" |

## Starting

### Your assistant stops at start and says No AI key yet

**What you see.** The server log says "Setup is not finished: No AI key yet" and stops. Your assistant does not start.

**Why it happens.** Your assistant thinks with a key for one AI (Anthropic, Gemini, OpenAI, xAI, DeepSeek or Meta), and none is saved in the Windows credential store. A key typed into `data\config.json` does not count. It is ignored on purpose.

**What to do.** Save the key. Use the steps in **Add, change or remove a key**. Then start your assistant again. Delete any key you typed into `config.json`.

**How you know it worked.** The command prints "Saved ... in the Windows credential store." and your assistant starts.

### The start script cannot find Python

**What you see.** Starting prints "The program's Python environment was not found" and waits for a key.

**Why it happens.** Your assistant runs from its own Python folder, called `.venv`, inside your assistant's folder. That folder is missing or broken.

**What to do.** Build it once, then start your assistant again:

```powershell
cd <your assistant's folder>; py -3.14 -m venv .venv; .venv\Scripts\python.exe -m pip install -r requirements.txt
```

**How you know it worked.** The server log (`logs\assistant_server.log`) says the server started, and the page answers.

### The page does not open in Chrome

**What you see.** Your assistant has started, but Chrome shows no page. This has happened once and has not been reproduced. The cause is not known.

**Why it happens.** Not known for certain. Two ideas: the page opened in a Chrome window you were not looking at, or a second page replaced the first (your assistant allows one page at a time).

**What to do.**
1. Open Chrome yourself and go to `http://localhost:8340`.
2. If it still does not open, look at the server log for a reason.
3. If it happens again, write down the time, and look at `logs\assistant_server.log` near that time for the words "Session replaced".

**How you know it worked.** Your assistant's page opens: its name shows over the city first, then the menu comes in.

### An old bookmark says Not Found

**What you see.** A bookmark of your assistant's, such as `http://localhost:8340/static/index.html`, shows "Not Found".

**Why it happens.** Your assistant's old home page was removed on 2026-11-19. Every address that starts with `/static/` now answers Not Found. The City is your assistant's only page.

**What to do.**
1. Open `http://localhost:8340/` and make a new bookmark of it.

**How you know it worked.** The page opens on The City: your assistant's name shows over the city first, then the menu comes in.

### A box says Chrome has updated since it was started

**What you see.** When you start your assistant, a small box says: "Chrome has updated since it was started. Close all Chrome windows and restart it, or your assistant may open as a blank page." The server log may say the same, with two times in it. Or your assistant's page opens blank, with the tab titled "Untitled".

**Why it happens.** Chrome updates itself in the background. A Chrome window that was already open before the update can no longer draw new pages. Your assistant's start script checks for this, unless you picked another browser at Setup. It only warns you. It never closes Chrome for you.

**What to do.**
1. Save anything you need in Chrome.
2. Close all Chrome windows. Check the tray near the clock too: if a Chrome icon is there, close it.
3. Open Chrome again and go to `http://localhost:8340`.

**How you know it worked.** Your assistant's page opens, the tab is titled with your assistant's name, its name shows over the city, and then the menu comes in.

**Not seen yet.** The warning was tested, but the box has not been seen in a real start with an out-of-date Chrome. If it does not appear when it should, or appears when Chrome is fine, write down the time.

### The page will not connect, or a change is refused

**What you see.** One of these:
- The page loads but stays disconnected, and the server log says "Refused WebSocket".
- A button gets "Forbidden: cross-origin request".
- A browser shows "Invalid host header".

**Why it happens.** Your assistant answers only a page that comes from this laptop at `http://localhost:8340` or `http://127.0.0.1:8340`. A different name, a different port, or another website is refused on purpose. This keeps other sites from using your assistant.

**What to do.** Open your assistant's page at `http://localhost:8340` and try again. Do not turn this rule off.

**How you know it worked.** The server log says "Client connected", and the action works.

### One tab goes quiet

**What you see.** One browser tab stops working and says "This assistant is open in another tab, so this one is paused. You can close it." The server log says "Session replaced" or "Older page refused: a newer one is open".

**Why it happens.** Only one page can be live. When you open a second page, the first stops.

**What to do.** Use the newest tab and close the old one, or press F5 in this one when that tab has gone.

**How you know it worked.** The tab you use answers.

### Restart does nothing

**What you see.** You press RESTART and nothing changes. A box titled RESTART (with your assistant's name) says "The file that starts the assistant was not found in its folder, so nothing was stopped."

**Why it happens.** RESTART opens `start-assistant.bat` from your assistant's folder. If the file is missing, nothing is stopped, on purpose.

**What to do.** Put `start-assistant.bat` back in `<your assistant's folder>`. It is kept in Git, so this brings it back:

```powershell
cd <your assistant's folder>; git checkout start-assistant.bat
```

**How you know it worked.** RESTART closes your assistant and opens it again about six seconds later.

## What you see on the screen

### Your assistant's name stays over the city and the menu never comes in

**What you see.** The City opens with your assistant's name, "your assistant", over the city, and it stays there. The menu, your assistant's pill, the message bar and the STOP and RESTART buttons never come in.

**Why it happens.** The City holds its opening title until your assistant's server says it is ready. It asks `http://localhost:8340/api/ready` every 0.7 seconds. If the server answers but never says it is ready, the title stays. The server needs one page file, `frontend\city\home\parts\graph-nodes.js`, to be there. If the server cannot be reached at all, the page stops waiting after three tries and shows everything anyway. A broken `routes\graph.py` is a different fault: the server then does not start at all.

**What to do.**
1. Click anywhere on the page or press any key. That ends the title at once and everything comes in.
2. Open `http://localhost:8340/api/ready`. If nothing answers there, the server is not running: read the server log, and tell the builder if it names `routes\graph.py`. If it says `graph files not available`, restore the page file:

```powershell
cd <your assistant's folder>; git checkout frontend\city\home\parts\graph-nodes.js
```

**How you know it worked.** After a reload your assistant's name shows over the city for about six seconds, then fades, and the menu comes in by itself.

### Pictures or the Home video are missing

**What you see.** No picture moves behind Home or another place, and the page is plain dark.

**Why it happens.** A picture moves behind a place only when a photo or video was picked for it on the setup page's Backdrops step (on Connect before setup 1.0.4). Setup keeps each one as `backdrop-...mp4` in the `home-media` folder inside your assistant's folder; a place with none stays plain dark. Loops an earlier setup made from your own pictures (`media-01.mp4` and on, in `home-media`) are kept and take turns behind the places with no backdrop of their own. The package brings no face clip and no card logos, so the pill's face circle shows the small turning globe, or the photo added on the Backdrops step (G swaps the two), and the card headers show no logo. Both are normal.

A place set to **Plain** stays plain dark on purpose. A picked backdrop waits, and the place keeps what it had, when FFmpeg was missing: the setup window then says so.

**What to do.**
1. To give a place its own backdrop, open Settings (or run Setup again) and pick a photo or video for it on the Backdrops step. If the setup window said FFmpeg was missing, install it (`winget install --source winget Gyan.FFmpeg`) and run Setup again.

**How you know it worked.** After a reload with Ctrl+F5 your own pictures or videos play behind each place.

### The LLM card says a source could not be read

**What you see.** You press **Check for new items** and one source shows "Could not be read right now" or "The answer was not a feed". The other sources still show.

**Why it happens.** That site was busy or down, or it moved its feed. Reddit sometimes turns a request away. The other seven are fine.

**What to do.** Wait, then press the button again after 15 minutes (your assistant keeps a result for that long, so an earlier press shows the same answer), or restart it. If the same source fails every time for days, its feed address has probably moved: tell the owner, and it is changed in `services\llm_watch.py`.

**How you know it worked.** The source shows its three newest items with dates.

### A button does nothing

**What you see.** You click a place in the menu, a tag on Home, WhatsApp or the microphone and nothing happens, or the card that opens is empty.

**Why it happens.** Every part is built, but a few have not been tried for real yet (the guide's Welcome page lists them). Or the part's group is switched off in `data\config.json` (`features`), and your assistant says so. Or a card that reads outside sources is empty because a source failed (see its own entry). A card opens only once its place's footage has faded in, or after about three and a half seconds if the footage is slow, so a click can seem to wait.

**What to do.** Wait a few seconds. Check the guide's Welcome page. Then find the card's own entry in the table above. If the card says a group is "switched off", set it to `true` under `features` and restart your assistant.

**How you know it worked.** Home, the machine readout at the top, typed questions, Tasks, Calendar, STOP and RESTART all work.

## Your assistant's answers

### Your assistant says it had nothing to say

**What you see.** Your assistant's answer is "I'm afraid I had nothing to say to that, sir. Do ask again."

**Why it happens.** The AI sent back no text. This often happens when it ran out of its length limit before it wrote anything.

**What to do.** Ask again in fewer words. If it keeps happening, read the server log for a line that starts "Model stopped early".

**How you know it worked.** Your assistant answers aloud.

### Your assistant says a model was unavailable

**What you see.** A reply begins "Sonnet was unavailable, sir." (or Opus, Gemini, ChatGPT, Grok, DeepSeek or Muse) and is short.

**Why it happens.** You picked Sonnet or another AI, the call failed, and the quick model (Haiku) answered instead; with no Anthropic key, nothing answers and the reply says so. Your assistant never switches silently to another paid model.

**What to do.** Ask again. If it repeats, check the key and the internet connection.

**How you know it worked.** The reply no longer starts with that line.

### Your assistant says that failed

**What you see.** "I'm afraid that failed, sir." with a short error name in brackets.

**Why it happens.** Something broke while your assistant made the reply. The short name goes to the page. The full details go to the log.

**What to do.** Look in the server log (`logs\assistant_server.log`) for "Reply error:".

**How you know it worked.** The next question gets an answer.

### A search says Tavily was unavailable

**What you see.** A web search starts with "Tavily was unavailable, so I'm using DuckDuckGo" and a browser window opens.

**Why it happens.** Your assistant's first search service could not be used. It has no key, the hourly limit of 30 was reached, or the call failed. Your assistant says this once a session. At the monthly limit of 900 your assistant says so once and uses DuckDuckGo until next month.

**What to do.** DuckDuckGo is the spare. It needs its own browser, which Setup downloads. If Setup said it could not be downloaded, the cause is usually not your internet: the download tool tries the IPv6 address first, and on a network where IPv6 does not work it gives up after 5 seconds, while the same file downloads normally in Windows. Setup already retries with IPv4 only, and the assistant's patch check does the same, so running Setup again will not change anything. Web search still works without this browser as long as a Tavily key is saved, so you can leave it. If you want Tavily, save its key:

```powershell
cd <your assistant's folder>; .venv\Scripts\python.exe scripts\python\set_key.py tavily_api_key
```

**How you know it worked.** A search no longer says that line.

### Your assistant does not call me sir

**What you see.** Your assistant's answers carry no form of address, or the wrong one.

**Why it happens.** The form of address comes from the `user_address` setting. Without it your assistant uses none.

**What to do.** Set `"user_address": "sir"` in `data\config.json`, then restart your assistant. See **Settings you can change**.

**How you know it worked.** Saying "Think hard" alone gets the answer "Think hard about what, sir?"

## Your assistant's voice and ears

### Your assistant does not speak

**What you see.** You ask a question and hear nothing, or your assistant's pill says VOICE NOT READY under its state word. Your assistant's answer is still written on the reply line above the message bar, so you can read it with no sound.

**Why it happens.** The speaker button in the message bar, just left of the send arrow, may be off. It is on unless you turned it off, and the page remembers your choice. Or your assistant's speech program is still loading, was not started, or stopped. It needs the `.venv-voice` folder and your assistant's sample, `voice\personal-voice\sample.wav` with `sample.txt` beside it. If you chose the online voice and have no key for it, your assistant stays silent on purpose and the log says so once.

**What to do.**
1. Look at the speaker button. If it is dim, click it once to turn spoken replies on.
2. Wait a minute after your assistant starts and ask again.
3. If the server log names a missing file, copy `sample.wav` and `sample.txt` back into the same folder here from wherever you keep a copy of them.
4. If the speech program stopped, your assistant restarts it by itself.

**How you know it worked.** `http://localhost:8340/api/health` shows `"voice_ready": true`, and the next reply has sound.

### Your assistant's mouth does not move

**What you see.** Your assistant speaks, but its face in the pill's face circle only plays its recorded clip. With the live face on, the server log says "Face: this reply plays the loop" and gives a reason. With it off, the log says nothing about it.

**Why it happens.** The live face is off, not ready, or paused. It is off by choice for now.

**What to do.** Look for that line in the server log.
- *No such line:* most often the live face is switched off, or its software is not on this computer. See **Settings you can change**.
- *"not ready":* wait a minute.
- *"switched off for a while":* it is paused, and comes back by itself after one to five minutes.

**How you know it worked.** Your assistant's mouth moves to its words.

### The microphone hears nothing or the wrong words

**What you see.** You press Space or M, or click the microphone button, and nothing you say arrives, or the words are not what you said.

**Why it happens.**
- Windows may have the master switch off: Settings, Privacy, Microphone, "Let desktop apps access your microphone". It is one switch for every desktop app (Chrome, OBS and the rest), so check it first. After a refusal your assistant's page turns the microphone off by itself and does not retry.
- Chrome may have blocked the microphone for the page.
- The listening model may still be loading. It is about 460 MB and downloads the first time.
- Listening may be turned off with `"mic_whisper": false`. Your assistant then says that listening is switched off in its settings file.
- A clip longer than 8 MB, or a wait longer than 45 seconds, is refused.

**What to do.** Turn the Windows switch on if it is off. Allow the microphone for `localhost` in Chrome. Wait for the model the first time. Remove `"mic_whisper": false` to turn it back on. To see what your assistant heard, read the `Heard:` lines in the server log. The file `data\activation-heard.txt` keeps only the wake phrases it heard.

**How you know it worked.** You press Space, say "hey" and your assistant's name, and it answers.

## Your calendar

### The calendar is empty or not connected

**What you see.** The Calendar card is empty, or its note says "Google Calendar is not connected, so events can be read but not changed." or "Google Calendar could not be reached." Or a save, change or delete says "Google Calendar is not connected." Or the server log says "[Calendar] Google Calendar unavailable" or "[Calendar] Error parsing feed".

**Why it happens.** Reading needs your calendar's private addresses saved as `google_calendar_urls`. Changing events needs a different key, the calendar's Google key. It is saved with its own command, not from a file in the project.

**What to do.**
- To read: save the addresses again, on one line. Use the steps in **Add, change or remove a key**.
- To change events: save the calendar's Google key with the steps under **Save the calendar's Google key** on that same page. Then share your calendar with the email address the command printed, and restart your assistant. If the command says "Google did not accept the key", nothing was saved: check it is the right file.

**How you know it worked.** After a restart the Calendar card shows this month's events.

## Your notes and tasks

### A note was not saved, or your assistant cannot find one

**What you see.** One of these:
- You say or type "remember that ..." and your assistant answers "I'm afraid I couldn't save that, sir."
- You say "remember to ..." or "remember this ..." and no note is saved. Your assistant answers it like any other question.
- You ask about a note and your assistant says its notes do not cover it, or it answers without them.

**Why it happens.**
- A note is saved as a new file in `data\notes\captures`. If Windows will not let your assistant write there (the disk is full, or the folder cannot be written to), the save fails, and the server log has a line with "Capture error:" and the reason.
- Only a message that starts with "remember that" (or "remember, that") is saved as a note.
- Your assistant reads its notes only when your question holds one of these words: note, notes, wrote, written, noted, saved, captured, brain or vault. The words "what did I say", "what did I write" and "what did I note" also count. Your assistant skips the notes when your message is short and holds its wake phrase.
- Your assistant reads only files that end in `.md` and are 200 KB or smaller, in `data\notes` and the folders inside it. A file saved as `.txt`, which is what Notepad saves by default, is skipped.
- Your assistant takes the five notes that share the most words with your question and reads only the first 700 letters of each. A fact further down a long note is never seen. Words of one or two letters, little words such as "the" and "what", your first name and your assistant's name do not count as matches.

**What to do.**
1. If your assistant could not save: open `logs\assistant_server.log` and find "Capture error:". Check that the disk has room (the Storage cleaner shows it) and that `data\notes\captures` is not read-only. Then say it again.
2. Start with "remember that", for example "remember that the plumber comes on Friday".
3. Ask with one of the words above and a word that is in the note, for example "What did I write about the plumber?"
4. Keep your own notes as `.md` files in `<your assistant's folder>\data\notes`, with the fact near the top. Your assistant reads the folder fresh each time, so no restart is needed.

**How you know it worked.** Your assistant answers "Noted:" and the note's title, and a new `.md` file is in `data\notes\captures`. Or your assistant answers your question from the note.

### A task will not save, or the Tasks card is empty

**What you see.** One of these:
- The note line on the Tasks card, just above the Add box, says "Could not update Tasks.md.", "Could not add the task to Tasks.md." or "Could not restore the task to Tasks.md."
- A tick says "That task is not in Tasks.md (calendar items cannot be ticked)." A change or a delete says "That task is no longer in Tasks.md."
- By voice your assistant says "Tasks are switched off, sir." or "I couldn't change the task list, sir."
- The card says "No open tasks." although `Tasks.md` holds tasks.

**Why it happens.**
- Your tasks are one file, `Tasks.md`, in the folder named by `obsidian_inbox_path` in `data\config.json`. Here that is `<your assistant's folder>\user-tasks`. If the setting is empty your assistant can neither read nor change tasks: the card answers "Could not ..." with no line in the log, and a spoken task command says "Tasks are switched off, sir."
- If Windows will not let your assistant write the file (it is marked read-only, or its folder cannot be written to), the change fails. The server log has a line "Tasks file error:" with the error's name. A file your assistant cannot read is logged once as "reading Tasks.md failed" with the error's name.
- The card shows a copy of the list that your assistant sent when the page connected or after its last reply. If you changed `Tasks.md` yourself since, the task on the card may no longer be in the file, and a tick, change or delete is refused.
- Only a line that starts with `- [ ]` is an open task. A finished task is `- [x]`. A line written another way, such as `* [ ]` or `-[ ]`, is not seen.

**What to do.**
1. Open `data\config.json` in Notepad and check that `obsidian_inbox_path` is `<your assistant's folder>\\user-tasks` (each backslash doubled, as the file needs). If you change it, restart your assistant.
2. Check that `<your assistant's folder>\user-tasks\Tasks.md` is not marked Read-only in its Properties.
3. If you edited `Tasks.md` by hand, reload your assistant's page with Ctrl+F5. The list comes again when the page connects.
4. Write each open task as a line like `- [ ] buy milk`.

**How you know it worked.** The task shows in the list and the number in the title changes. In `Tasks.md` the line reads `- [ ]`, or `- [x]` after a tick.

## If your problem is not here

This page covers the problems seen so far, not every part. These parts have no entry of their own: the Great Debate, your GitHub link, and the IBKR Tracker card, Stock Portfolio Status and the Claude Usage card (see the end of the Webull entry). For any problem not on this page, note the time and read `logs\assistant_server.log` around it.

## Spoken commands

### A spoken command goes to the AI instead

**What you see.** You say or type "open Network Doctor" and your assistant answers "I'm afraid I can only open: claude, anthropic console." The server log shows a line with the AI model name, not `Model: none (Python reply)`.

**Why it happens.** A node opens by name only when `nodes` and its group under `features` are `true` in `data\config.json`. If they are `false`, every node is silent. This happened on this laptop until 2026-11-02. Less often, your assistant heard different words than you said, or the name was too far from any node's name.

**What to do.**
1. Read the server log's `Heard:` line to see the words your assistant heard.
2. Open `data\config.json` in Notepad. Make sure `"nodes"` is `true` and the group of that node (for example `"system"`) is `true` under `"features"`. Save it.
3. Restart your assistant. Your assistant reads this file once, at the start.
4. Say it again, a little slower.

**How you know it worked.** The City goes to that node's place and opens its card, and the server log shows `Model: none (Python reply); open_node=...`.

## WhatsApp

### Your assistant's health page says WhatsApp is waiting or down

**What you see.** The City itself does not show the bridge's state. Your assistant's health page, `http://localhost:8340/api/health`, has a part for the WhatsApp bridge. It says "waiting" ("Scan the code on your phone.", "The bridge is up and waiting for WhatsApp (pairing or reconnecting)." or "The bridge is starting.") or "down" ("The bridge is not running." or "The bridge process is running but not answering."). With WhatsApp off it says "Turned off in settings."

**Why it happens.** "Turned off" means `whatsapp_enabled` is not `true` in `data\config.json`. "Waiting" means the bridge is running but no phone is paired, or it is reconnecting. "Down" means the bridge is not running. It also says "down" if the `whatsapp-baileys\node_modules` folder is missing. WhatsApp can also log a device out on its own. The bridge does not restart after that, because you must pair again. The earlier assistant was logged out twice on 2026-11-02, and the cause is not known.

**What to do.**
1. If it says "Turned off in settings.", set `"whatsapp_enabled": true` in `data\config.json` and restart your assistant.
2. If it says "waiting" and no phone is paired, or the app was logged out, pair again. Restart your assistant. As it starts, it checks the link and opens its code page in your browser when it needs scanning. If WhatsApp has logged the old link out, or the link is damaged, your assistant first sets its folder aside; it never deletes it. Scan the code in WhatsApp under Linked devices. If no tab opens within about a minute, open `http://localhost:8340/wa/pair`. See **WhatsApp** in the guide.
3. If it says "down" with WhatsApp on, look in the server log for lines with `WhatsApp` in them. Most carry the tag `[WhatsApp]`, but the ones that say why the bridge did not start ("WhatsApp enabled but not installed" or "WhatsApp bridge not started") do not.
4. Keep only one assistant paired to your WhatsApp at a time.

**How you know it worked.** The WhatsApp part of the health page says "Connected to WhatsApp."

### A WhatsApp reply comes back into the box and turns red

**What you see.** You send a reply from the WhatsApp card. Your text comes back into the reply box, and the box turns red. The reply did not go. Your assistant puts it back so it is never lost.

**Why it happens.** The server log says why, in a line that has `WhatsApp` in it. Each line has its own cause:

| The line in the server log | What it means |
|---|---|
| `Bridge returned error 503: {"error":"not connected"}` | The bridge is running, but no phone is paired, or it is reconnecting. |
| `Bridge returned error 404: {"error":"not on whatsapp"}` | That number is not on WhatsApp. Nothing was sent. |
| `Bridge returned error 503:` with other words after it | The bridge could not look the contact up just now. Nothing was sent. Try again. |
| `Bridge returned error 502:` | The send failed inside WhatsApp, after the contact was found. Look on your phone before you send again. |
| `Bridge returned error 504:` | The bridge waited 20 seconds and gave up. The reply may still arrive. |
| `Bridge returned error 403:` with nothing after it | An old bridge from an earlier start still holds port 3101. It knows only the old start's secret, so it turns your assistant away. |
| `WhatsApp send failed (ConnectError); repeats of this error are not logged` | The bridge is not running, so nothing answered. The line is written only the first time in each run. Later failures of the same kind leave no line. |
| `Rejected outbound send to '...': not an active conversation this session.` | Your assistant replies only to the last 20 chats that wrote to it since it started. This chat is from before your assistant's last restart, or it dropped off that list. |

**What to do.**
1. For "not connected", check your assistant's health page. See **Your assistant's health page says WhatsApp is waiting or down**.
2. For error 403, close your assistant and start it again with `start-assistant.bat`. The start script ends an old bridge of this same assistant, and a new one starts with the new secret. If the error stays, another program or another copy of the assistant holds port 3101: close that one first.
3. For "WhatsApp send failed", restart your assistant. If it comes back, read the lines above it in the log.
4. For error 504, look in WhatsApp on your phone first. If the message is not there, send the same words again within 10 minutes: your assistant then knows it is the same reply and does not send it twice. After 10 minutes a resend goes out as a new message.
5. For "not an active conversation", wait until that person writes again. Then you can reply.

**How you know it worked.** The reply leaves the box, and the log says `Reply delivered successfully`.

## Google News

### The Google News card is empty

**What you see.** The Google News card shows no stories, or a short line instead.

**Why it happens.** Your assistant reads Google's public news feeds. If the laptop is offline or Google does not answer, your assistant shows a line instead of stories. A followed topic that Google has no stories for is skipped, and your assistant searches its name instead. On 2026-11-02 the server log said "Google News topic feed for ... had no stories" for six followed topics, and the For you tab still showed stories.

**What to do.**
1. Check the laptop is online, then click the tab again after a minute. Answers are kept five minutes.
2. If only Following looks wrong, open `data\google-news-follow.json` in Notepad and check each topic has a name.
3. If the file is gone, copy your own saved copy of `google-news-follow.json` back into `data` here. It is private, so Git does not keep it.

**How you know it worked.** The Home tab shows Top stories with a source and an age on each.

Not tried yet: what the card says offline.

### The local news card is empty or says local news is unavailable

**What you see.** The card says "Digest unavailable." or "No data sources reachable right now." (in a copy made by Setup, "Local news is unavailable right now." or "Nothing could be read right now; try again in a few minutes."). Or a part of it is missing: a newspaper's headlines (a copy made by Setup says the newspaper "could not be read right now"), the weather or the exchange rate. In a copy made by Setup, a card that is not set up says what is missing, such as "The local news card is not set up: no city is saved."

**Why it happens.** The card reads several free outside sources, and each can fail on its own: the weather, the Google News headlines for your city, the exchange rate you chose and up to three newspapers. A newspaper with a feed is read from it; one without is read in your assistant's hidden Chrome window, which opens by itself and can take up to a minute. A source that failed is left out and the rest still shows. The short Today list is written by an AI: Anthropic's when its key is saved, else the other AI your assistant uses. If that fails, the card shows the exchange rate, festivals and headlines themselves (in a copy made by Setup the Today list needs your Anthropic key, and only that list is left out).

**What to do.**
1. Wait a minute and click **<your city> News** again. The facts are kept 15 minutes.
2. If the Today list only repeats headlines, or is missing, check the key of the AI your assistant uses (in a copy made by Setup, the Anthropic key) and the internet connection (see **Add, change or remove a key**).
3. If only one newspaper is missing, check that its site opens in your own Chrome, or run Setup again to change it.

**How you know it worked.** The card shows the weather line and the headlines.

Not tried yet: each of these failures.

### Your assistant answers the weather in the wrong units

**What you see.** Your assistant says Celsius and km/h when you want Fahrenheit and mph, or the other way round.

**Why it happens.** The units come from `"user_units"` in `data\config.json`. When it is empty and no city is set, your assistant uses metric. This happened on this laptop on 2026-11-02, and the setting is now `"imperial"`.

**What to do.** Set `"user_units": "imperial"` (or `"metric"`) in `data\config.json`, then restart your assistant. See **Settings you can change**.

**How you know it worked.** Ask for the weather in your city. Your assistant answers in the units you chose. (Imperial: not heard yet.)

### The sports card is empty or missing a team

**What you see.** The card shows fewer teams than you expected, or says there is nothing to show, or one team shows a short error line.

**Why it happens.** A team shows only while a game is on or its next game is within 14 days, so a team in its off season is hidden on purpose. A team that cannot be read shows "Schedule unavailable." or "Could not load this team." The card reads Highlightly with the key `highlightly_api_key` and saves every answer on the laptop. With no key, after the day's 90 requests, or for an hour after Highlightly says its limit is near, it shows the saved answer, and "Schedule unavailable." when nothing is saved.

**What to do.**
1. If a team is out of season, nothing is wrong.
2. If a team that has a game soon is missing or shows an error, wait a minute and open the card again. The answer is kept one minute.
3. Check the internet connection, and that the key `highlightly_api_key` is saved (**Add, change or remove a key**). The day's 90 requests start again at midnight UTC.
4. If every team says "Schedule unavailable.", the card has nothing saved for them and cannot ask Highlightly just now. If the card says the sports key is not added, or that Highlightly refused it, open Settings and add or replace your Highlightly key on the Connect step, then open the card again.

**How you know it worked.** The team shows its last game, its next game and its division table.

Not tried yet: a real error line, and a game in progress.

### In Theaters or Coming Soon could not read the cinema's page

**What you see.** In Theaters or Coming Soon says "Could not read the cinema page." or "The cinema page took too long to read.", with the cinema chain's name in place of "cinema" when one is set. Either card can also say "The cinema site is asking for a robot check, so its page cannot be read right now." or "The cinema site answered with an empty page, so nothing can be read right now." A copy made by Setup words these a little differently, such as "Could not read this cinema's page just now."

**Why it happens.** Both cards read the website of the cinema you picked at Setup, in your assistant's hidden Chrome window. A site can be slow, send a blank page, or show its own robot check, which lets your assistant's window through at some times and not at others. Your assistant never tries to get past it: it opens a browser window on your screen and waits up to 5 minutes for you to click the check. In a copy made by Setup, a page that gives no showtimes in a form your assistant can read by itself needs an Anthropic key, and the card says so.

**What to do.**
1. Wait a minute and click **Coming Soon** again. It can take up to two minutes.
2. If it keeps failing, check the internet connection and that the cinema's site opens in your own Chrome.
3. If a card says no cinema or no Coming Soon page is set up, run Setup again to choose a cinema or add its Coming Soon page address.
4. If a card says "The server returned HTTP" and a number, "Could not reach the server." or "The server does not know this node yet.", restart your assistant.

**How you know it worked.** In Theaters lists the showings with their times, and Coming Soon says "N films coming soon" above its list.

Not tried yet: each of these notes on a real cinema site (tests cover them with a stand-in), and whether a restart helps in point 4.

### In Theaters or Coming Soon says a choice cannot be used

**What you see.** The card says "The city record picked in Settings is for another site", and lists no films. Or an amber line stands above the films, about the kind of showing, the times or the translation you chose earlier.

**Why it happens.** A city record tells your assistant how to read one cinema's website, so it is used only there. The other choices can stop fitting when you change cinema, or when the settings file was changed by hand.

**What to do.**
1. Open Settings and go to the step **Your city**, the part **Films and local news**.
2. For another site: pick the record of your own cinema, or "Not chosen".
3. For an amber line: make the choice it names again. If it is grey there, it cannot be set for now, and the usual one stays in use.
4. Save. The Settings window starts your assistant again when it is running.

**How you know it worked.** Click the card again: the films are listed with no amber line. If the choice is grey in Settings, the amber line stays for now.

Not tried yet: either message on a real cinema site (tests cover them with a stand-in).

### In Theaters or Coming Soon says a check is already running

**What you see.** "A check is already running." or "Please wait a moment before checking again."

**Why it happens.** Only one read runs at a time, and a new one starts at least 20 seconds after the last. This is on purpose.

**What to do.** Wait half a minute and click again.

**How you know it worked.** The card shows the films.

Not tried yet: seeing either message on the page.

## Reports

### A Webull report says data unavailable

**What you see.** The Webull Main or Webull Crypto card says "Webull Main data unavailable" (or Crypto), with a short reason such as "Webull API error". Or the card says "A check is already running." or "Please wait a moment before checking again."

**Why it happens.** The Webull keys are missing or wrong, Webull could not be reached, or no account matched. The two waiting messages are on purpose: only one report runs at a time, and a new one starts at least twenty seconds after the last. The first report after your assistant starts can take about a minute and a half.

**What to do.**
1. If it says "Please wait" or "already running", wait half a minute and click again.
2. If it says "could not reach Webull, the laptop's internet name lookup failed", the laptop's internet blinked. Your assistant already tried the router's lookup, then an encrypted lookup through Cloudflare (1.1.1.1), then once more. If you still see this, both were blocked: check the laptop's internet, wait a minute and click again. The keys are fine.
3. If it says "Webull API error", check the keys. Save them again with the steps in **Add, change or remove a key**. The names are `webull_app_key` and `webull_app_secret`. Then restart your assistant.
4. If it says "timed out", try once more. A report is stopped after three minutes.

**How you know it worked.** The card is titled "Portfolio Check (Webull Main)" and shows your balances.

IBKR Tracker reads a summary of your IBKR account through Claude's website in a hidden browser, which must be signed in to Claude. Stock Portfolio Status uses the Webull keys, like Webull Main and Webull Crypto, and includes IBKR the same way. In a copy made by Setup IBKR is not read, and Stock Portfolio Status says it is not included. Claude Usage counts your assistant's own calls on this computer, and reads your plan's numbers from Claude's own usage page in a hidden browser, which must be signed in to Claude. When it is not, the card keeps its last saved numbers, or says there is no usage data yet. Not tried yet: a failure of the Webull keys on this laptop. An entry for each is written when it has been seen.

### No morning brief came

**What you see.** It is past 0700 and no WhatsApp message with your day arrived.

**Why it happens.** Your assistant sends it once a day, at 0700 or when it starts before 1100. It is skipped for the whole day if your assistant was not running before 1100, if WhatsApp was switched off when the time came (the day then counts as tried), or if the place to send to is not set. If WhatsApp is not paired, or the message surely did not go, your assistant tries again every minute, up to 15 times, and only then counts the day as tried.

**What to do.**
1. Check that `http://localhost:8340/api/health` says "Connected to WhatsApp." See **Your assistant's health page says WhatsApp is waiting or down**.
2. Check `data\config.json` has `whatsapp_briefing_number` (digits only) or `whatsapp_briefing_invite`, and `whatsapp_enabled` is `true`. Restart your assistant after a change.
3. Send a test: `curl.exe -X POST http://localhost:8340/wa/briefing/test` (with the `.exe`, in PowerShell). The answer says why if it did not go.

**How you know it worked.** The test answers `{"sent":true,"why":""}` and the message arrives with a "(test send)" line.

### Cards cannot use the hidden browser

**What you see.** A card or report says "Another program has taken the place of my hidden browser (port 9322). Close that program, then ask again. If you see no such program, restart the laptop.", "I couldn't start the hidden browser." or "The browser is open on your screen. Close that window, then ask again." It says so again after you press RESTART.

**Why it happens.** Your assistant reads some websites in a Chrome window of its own that you do not see. If another program on your laptop has opened a Chrome of its own in the same place, your assistant cannot use it. Your assistant does not close that one, not even when you press STOP or RESTART, because it is not your assistant's. When it is certain that another program has the place, your assistant says so and reads nothing in it. The health check names it too. When it cannot tell, you get one of the other messages.

**What to do.**
1. If a Chrome window you did not open yourself is on your screen, close it and ask again. If the message says that the window is open for another read, do not close it: do what its page asks (a robot check or a sign-in), let it close by itself, and ask again.
2. Close any other program that opens Chrome by itself, such as a tool that tests or reads websites, and ask again.
3. If you cannot tell which program it is, restart the laptop and ask your assistant before you open anything else.

**How you know it worked.** The card shows its answer instead of the message.

Not tried yet: this with a real Chrome of another program (tests cover it with a stand-in).

### The Storage cleaner will not clean

**What you see.** You pressed **Clean ticked items** and an item was not deleted. Or you expected the Resolve cache and it is not listed.

**Why it happens.** Your ticks and the press on the delete button are the only approval. The cleaner checks each ticked item again just before deleting, and skips one that is no longer in `conf\cleaner-rules.json`. The Resolve cache is left out while Resolve is running, and unless the rules file names a folder called `CacheClip` as `resolve_cache`. A preview also goes stale after ten minutes.

**What to do.**
1. If you use Resolve, close it so its cache can be offered, then scan again.
2. If the card says the preview is out of date, scan again and clean from the new list.

**How you know it worked.** The scan shows the item, and after you press the delete button the card reports the space freed.

### The record of what was cleaned could not be saved or read

**What you see.** After a clean the Storage card says "The clean worked, but it could not all be added to the record." Or **What was cleaned** says "The record could not be read."

**Why it happens.** The record is one small file, `data\cleaner-history.json` in your assistant's folder. Another program had it open, the disk was full, or the file is damaged. The clean itself is not affected.

**What to do.**
1. Close any program that has the file open, such as an editor, and check that the disk has room.
2. Clean again when you next need to. If the file was damaged, your assistant then renames it, with `damaged` and the date and time in its name, and starts a new record. It does not delete the old one.

**How you know it worked.** The next clean shows no such line, and **What was cleaned** lists it. What could not be added stays missing: that earlier clean may be listed with only a part of what went, or not at all.

### DRS Companion will not open

This entry is for you if you chose DRS Companion at Setup.

**What you see.** The DRS Companion card says the shortcut was not found, or that Companion could not be started. Or Setup or Settings said DRS Companion was not set up.

**Why it happens.** The card starts Companion through its shortcut on your Desktop, else through its Start menu shortcut, and both are missing, renamed or broken. Or Setup could not set Companion up: the download failed or did not match, Companion was open while Setup ran, or Companion's own setup stopped.

**What to do.**
1. Double-click the DRS Companion shortcut yourself. If Companion shows a message, read it.
2. If Setup or Settings said Companion was not set up, close Companion if it is open. Then open Settings, keep DRS Companion ticked and press Save to try again. Companion's setup writes its log to `data\companion-setup.log` in your assistant's folder.
3. If Companion is installed but its shortcuts are gone, or the message said ffmpeg is missing, run Companion's own setup file again from its release page; the message names the page.

**How you know it worked.** Open the card again: Companion's window comes up.

### A mission import leaves a photo behind

This entry and the next are for you if you chose Mission Planner at Setup.

**What you see.** Import lists a photo as "did not match". The reason is either a distance, such as "60.2 km from the mission's point." (the page shows kilometers), or a date, such as "The place fits, but the file date is too far from the mission date."

**Why it happens.** A photo with a place must be within 50 km (about 31 miles) of the mission's point and taken within three days of the mission date. The reason names the one that failed.

**What to do.** Check the photo's date or place against the mission. Create a new mission with the right date and import again.

**How you know it worked.** The photo shows under "matched" after the next Import.

### Export makes no flight file

**What you see.** Export files says "Your drone's DJI model number is not set, so no flight file was made."

**Why it happens.** A flight file names the drone it is for by DJI's model number, and that number is your own drone's. The package does not know your drone.

**What to do.** Add your drone's number to `config.json` as `"drone_model_code": <number>`. DJI's guide to its waypoint files lists the number for each model. Then restart the program and press Export files again.

**How you know it worked.** Export lists the files it wrote in the mission's Flights folder.

### Adobe Premiere Pro does not open

This entry is for you if you chose Adobe Premiere Pro at Setup.

**What you see.** The Adobe Premiere Pro card says "Adobe Premiere Pro is not installed on this computer, so nothing was opened." or "Adobe Premiere Pro would not start."

**Why it happens.** For now the node only opens the program. It looks for Premiere Pro where Adobe installs it, in the Adobe folder under Program Files. A copy installed somewhere else is not found, and a copy that Windows or Adobe will not start stays closed.

**What to do.**
1. Open Premiere Pro once yourself from the Start menu, to check that it starts and is signed in.
2. If it was installed in another folder, install it again in Adobe's usual place with the Adobe Creative Cloud app.

**How you know it worked.** The card says "Adobe Premiere Pro is opening." and Premiere Pro comes up.

### Flush System Resources closed nothing

**What you see.** You pressed Go, or said "go", and the card says nothing was closed.

**Why it happens.** Windows asked for permission and you did not press Yes within 5 minutes, or you pressed No. Your assistant also refuses while it is reading a page, and it needs the list first and your go second.

**What to do.**
1. Open the card again so your assistant lists first.
2. Press Go, and press Yes on the Windows box when it appears.

**How you know it worked.** Your assistant says what closed and your free memory before and after.

### Ask gives no answer

**What you see.** You pressed **Ask** beside a program on the Flush System Resources card, and one line shows in place of an answer.

**Why it happens.** The line says which it is:
- "The AI did not answer. Try again in a minute." The AI was busy, the internet was down, or no answer came within 20 seconds. A wrong key, or an AI account with no credit, shows the same line: if it keeps coming back, check both.
- "Too many questions this hour. Try again later." You can ask 30 times an hour. A question that got no answer counts too.
- "No AI is set up." Your assistant has no key for any AI.
- "That program is not on the current list. Open the card again." The list was made again since this card opened.
- "Could not reach the server." The page got no answer from your assistant's server.
- "Ask is not available." The page is newer than the server that is running.

**What to do.**
1. Did not answer: check that the internet works, wait a minute and press Ask again.
2. Too many questions: wait. Each question stops counting an hour after you asked it.
3. No AI: save a key with the steps in **Add, change or remove a key**, then restart your assistant.
4. Not on the list: close the card and open it again.
5. Server not reached, or Ask not available: restart your assistant, then open the card again.

**How you know it worked.** Two or three sentences show under the program, then a line that says it is an AI's answer from the name only.

### Brief me gives no text

**What you see.** You pressed **Brief me** on a calendar event, and one line shows in place of the text. Or the event has no Brief me button.

**Why it happens.** The line says which it is:
- "The AI did not answer. Try again in a minute." The AI was busy, the internet was down, or no answer came within 20 seconds. The event, and the notes and tasks that the card lists, may have been sent all the same. A wrong key, or an AI account with no credit, shows the same line: if it keeps coming back, check both.
- "Too many questions this hour. Try again later." You can ask 30 times an hour, counted together with **Ask** on the Flush System Resources card. Nothing was sent.
- "No AI is set up." Your assistant has no key for any AI. Nothing was sent.
- "That event is no longer on the calendar." It was deleted meanwhile, on your phone for example.
- "Google Calendar could not be reached.", or another line about Google or the calendar. The event could not be read, so nothing was sent to the AI.
- "The brief did not come back. Try again." The page got no answer from your assistant's server within a minute.
- No button: the event can only be read. The list of its day says why.

**What to do.**
1. Did not answer, or did not come back: check that the internet works, wait a minute, click **Back** and press Brief me again. If it still does not come back, restart your assistant.
2. Too many questions: wait. Each question stops counting an hour after you asked it.
3. No AI: save a key with the steps in **Add, change or remove a key**, then restart your assistant.
4. No longer on the calendar: click **Back**, press **Cancel**, then **Refresh**.
5. A line about Google or the calendar: read "The calendar is empty or not connected" on this page.

**How you know it worked.** A few sentences show under the event's title, time and place, then "From the saved event. Written by an AI: check the details."

### Restart Claude did not open Claude again

**What you see.** About a minute after your go, your assistant says Claude did not open again.

**Why it happens.** The helper that opens Claude again did not start, or Claude was slow to close.

**What to do.**
1. Open Claude from the Start menu. Every session stays saved; open one again from the sidebar.
2. Look for the line `Claude restart result` in `logs\assistant_server.log`. It says `back`, `not_back` (Claude closed but did not open again) or `not_closed` (Claude never closed, so it did not restart), with the time.
3. If your assistant said that the installed Restart Claude could not be trusted, install that program again. Until then your assistant uses its own copy.

**How you know it worked.** Claude is open and the sessions are in its sidebar.

### The Reverse Engineer cannot find my program

**What you see.** You typed a program name and your assistant says it could not find it.

**Why it happens.** Your assistant looks for the name in your Desktop and Start menu shortcuts, then for the program file in Downloads, Desktop, the tools folder, Documents and the program folders, a few folders deep, then for a folder of that name in your projects folder. Something anywhere else is not found. Your assistant also reads only files inside your own folders and Program Files.

**What to do.**
1. Type the full path to the file, such as `C:\Users\<you>\Downloads\GHelper.exe`.
2. A program read takes about a minute. Wait for the card to answer.

**How you know it worked.** Your assistant names the file it read and saves the report in the Reverse Engineer reports folder in "Claude finished work" in your user folder (in Downloads in a copy made by Setup).

### The Network Doctor card says it is not installed, blocked, not measured or too soon

**What you see.** The card says "Network Doctor is not installed here", or "Windows blocked Network Doctor's program file", or the speed says "Not measured", or a box says "Too soon to test again".

**Why it happens.** Network Doctor is part of your assistant; its check program is installed in `C:\Program Files\Network Doctor`, and your assistant's Setup does not put it there. The card finds its check program, `netdoctor.exe`, at the path written in a one-line file, `network-doctor.txt` in its `conf` folder, if that file exists (today it does not), else in `C:\Program Files\Network Doctor`, else on the PATH; if none is there, it says so. "Not measured" means the speed test could not finish, usually because the speed server refused a repeat test; it is never shown as 0. "Too soon" is on purpose: the tool does not test again for 2 minutes after Ookla's test or 10 minutes after the other one, and the box says when to come back. "Windows blocked" means Windows refused to start `netdoctor.exe`; the server log says "An Application Control policy has blocked this file". Trying again will not help.

**What to do.**
1. Not installed: tell Claude; Network Doctor's check program must be installed in `C:\Program Files\Network Doctor`, and your assistant's Setup does not carry it. If a one-line file `network-doctor.txt` is in its `conf` folder, the path in it is used first, so take that file out if it names an old copy.
2. Blocked: Windows refused to start the file. Your assistant never changes a Windows setting itself; tell Claude and give it the line from the server log.
3. Not measured or too soon: wait until the time the box gives, then press Check again.

**How you know it worked.** The card shows a verdict and a speed, with a line naming the tool that measured it.

### Your assistant stopped by itself

**What you see.** Your assistant's pill says OFFLINE and nobody pressed STOP, and its log has no shutdown line.

**Why it happens.** Not known yet. A small watcher, `scripts\python\watch_her.py`, writes one line to `logs\her_stops.log` the moment your assistant stops answering. It records what started your assistant, which of those programs still exist, its last log lines, the Windows events around that time and whether the internet answered; when your assistant answers again it writes how long it was down. It only looks. It stops when the laptop restarts and your assistant does not start it.

**What to do.**
1. Open `logs\her_stops.log` and read the newest line first.
2. Start your assistant again with `start-assistant.bat`.
3. To start the watcher again after a restart, run `pythonw scripts\python\watch_her.py` from your assistant's folder.

**How you know it worked.** Your assistant is back, the page connects, and the log says how long it was down.

## The machine and your screen

### The Server Info card shows no log

**What you see.** The card says your assistant's name followed by "server log not found yet.", "Could not reach the server." or "The System Applications cards are switched off." Or it shows lines, but they stop changing.

**Why it happens.**
- The card shows the last 20 lines of `logs\assistant_server.log`. "Not found yet" means that file is not there or cannot be read.
- "Could not reach the server" means the page got no answer from your assistant's server within 8 seconds: it has stopped, or the link broke.
- "Switched off" means `system` under `features` in `data\config.json` is `false`. That one setting also switches off the Storage, Flush System Resources and Network Doctor cards and your GitHub link. The same note also shows when `nodes` in that file is not `true`.
- The card asks again every 3 seconds, but not while its tab is hidden.

**What to do.**
1. "Not found yet": open the card again after a minute. If the file is still missing from `<your assistant's folder>\logs`, start it again with `start-assistant.bat`. Your assistant makes the file when it starts.
2. "Could not reach the server": open `http://localhost:8340/api/health`. If nothing answers, start your assistant again with `start-assistant.bat`, and see **Your assistant stopped by itself**.
3. "Switched off": set `"system": true` under `"features"`, and `"nodes": true`, in `data\config.json`, then restart your assistant.
4. If the lines are old, bring the tab to the front and wait 3 seconds.

**How you know it worked.** The card shows 20 lines, each with its date and time, the newest at the bottom, and new lines come in every few seconds.

### Network Doctor's Devices tab shows a note, misses a device or will not trust one

**What you see.** One of these:
- The Devices tab says "No saved device list yet.", "The saved device list could not be read." or "Network Doctor could not look at the network just now; this is the last saved list."
- It says "Last checked" with a time, and nothing blinks.
- A device you know is on your network is not listed.
- You press **Trust** and the device stays red, or the tab says "That device is not in the saved list, so it was not trusted."

**Why it happens.**
- The tab shows the device list Network Doctor saves by itself every 30 minutes (`devices-last.json` in `C:\ProgramData\NetworkDoctor`). It is read when the card opens and every 5 minutes for the blink. A list older than 2 hours is shown with its time and never blinks.
- **Rescan** asks Network Doctor to look at the network now (`netdoctor devices --json`); it runs no speed test. When that look fails, the last saved list stays on the tab with a note.
- A device that is switched off, asleep or on another network, such as a guest network, does not answer, so it is not listed.
- **Trust** works only for a device in the saved list. Network Doctor keeps the trusted devices in its own `known-devices.txt`. A phone that uses a private (randomized) Wi-Fi address looks new until you trust it, and looks new again if its private address changes.

**What to do.**
1. "No saved device list yet" or "Last checked": check that Network Doctor's alerts task is running (it saves the list), then press **Rescan**.
2. A missing device: wake it, then press **Rescan**.
3. Trust refused: press **Rescan** so the device is in the saved list, then press **Trust** again.
4. The tab only looks. It cannot remove a device from your network: that is done at the router, with the link on the tab.

The rest of the card has its own entry above: **The Network Doctor card says it is not installed, blocked, not measured or too soon**.

**How you know it worked.** The tab lists the device, and after Trust it is no longer red.

### System Applications and Network Doctor keep blinking red

**What you see.** The **System Applications** entry in the menu is bright red and blinking, Network Doctor's pin on Home is red with a wide ring and its name tag is red, and its tile on the System Applications page is solid red, blinking, with white text that says how many devices are unrecognized (such as "2 unrecognized").

**Why it happens.** Network Doctor's saved device list, 2 hours old or newer, holds at least one new device that is not trusted or ignored. The blink lasts as long as any such device is in a fresh list. Opening the page or the card does not stop it; the page reads the list again every 5 minutes. A phone that uses a private (randomized) Wi-Fi address counts as new until you trust it.

**What to do.**
1. Open **Network Doctor** and choose the **Devices** tab. Each red device has a name box, a **Trust** button and a **Copy MAC** button.
2. If you know the device, type a name and press **Trust**.
3. If you do not know it, open the router with the link on the tab and block its address, or change the Wi-Fi password. The tab only looks; it cannot remove a device.

**How you know it worked.** The tab shows no red device, and the menu entry, the pin and the tile stop blinking at once.

### A battery warning does not show, or will not go away

**What you see.** A Bluetooth keyboard or mouse is low, but no red ring goes round your assistant's face and no label shows under its pill. Or a ring and a label such as KEYBOARD 20% stay after you changed the battery. Or a connected device is missing from the strip across the top.

**Why it happens.** Your assistant asks Windows for the battery level of your Bluetooth devices about 20 seconds after it starts, then every 30 seconds, and when you ask about them. Only a device that is connected and gives Windows a battery level is counted. A device at 20 percent or lower brings the ring. The page can be up to about a minute behind. If a read fails, no battery shows, rather than an old number, until a read works again. If Windows gives no level for a device, it is left out.

**What to do.**
1. After you change a battery, or connect a device, wait about a minute. No restart is needed.
2. To see what Windows reports now, run this in PowerShell. It only reads. A device missing from its answer gives Windows no battery level, so your assistant cannot show it. The answer can include a paired device that is not connected; your assistant leaves that one out:

```powershell
$k='{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2'; Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like 'BTH*' -or $_.Class -eq 'Bluetooth' } | ForEach-Object { $p = Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName $k -ErrorAction SilentlyContinue; if ($p -and $null -ne $p.Data) { "$($_.FriendlyName): $($p.Data) percent" } }
```

3. To see what your assistant holds, open `http://localhost:8340/api/health`. Its `batteries` part lists each connected device that reports a level, and `low_batteries` those at 20 percent or lower.

**How you know it worked.** Within about a minute the strip shows the right devices and numbers, and the ring and label are gone, or show the right device and number.

On 2026-11-02 the keyboard was at 20 percent.

### A security patch check could not finish, or your assistant says it could not install a fix

**What you see.** One of these:
- The WhatsApp message headed "Security patch check" has the line "Node.js: could not check (...)" or "Python packages: could not check (...)", with a reason in the brackets. That message is sent only when a check finds something that needs attention, so a clean check, or one that only failed, sends none. When you ask for a check yourself, your assistant says a short summary of the same result.
- Your assistant says "I could not install 1 security fix safely." (or "2 security fixes").
- Your assistant says "A security update failed its tests, so I put everything back."
- Your assistant says "A helper is installing Node.js ... I will be off for about a minute." and then does not come back.
- Your assistant says "I have security update news. It is on the screen." This is the short line your assistant says when the full news is too long to speak.

The four update lines are spoken on the page, shown on the event line and kept in `data\patch-update-notice.json` until a page has shown them. Every check and every update is also kept in `data\patch-check-history.json`, newest last.

**Why it happens.**
- Your assistant checks once a week, and when you ask. Your assistant reads your Node.js version from Node.js itself and asks Windows' package tool, winget, whether a newer one exists. If Node.js cannot run, the check says it could not check. If only winget fails, your assistant cannot see a newer version, so the answer can say your Node.js is up to date when it is not. Python packages are checked with pip-audit, which needs the internet. If it cannot run, the check says so and gives a reason.
- Your assistant installs a Python fix only when every other package that needs that package allows the new version. If one forbids it, your assistant installs nothing for that package and says which one. On 2026-11-04 and 2026-11-09 the Webull program needed the older `cryptography`, so that fix was held back.
- After an install your assistant checks that the packages still agree and runs all of its own tests, stopping at the first one that fails (a copy made by Setup comes without the tests, so it checks instead that its program files still load). If anything fails, your assistant puts every saved version back from the list it saved first in `data\patch-snapshots`.
- The Windows Node.js installer stops your assistant, so a small helper does the job: it stops it, installs, checks that the WhatsApp bridge still loads, and always starts it again. A newer Node.js is not installed if a part your assistant depends on forbids it.
- A new Node.js update is refused while the file `data\node-update.lock` is less than 30 minutes old, because a helper is still working. Your assistant then says "The Node.js update did not finish." and the detail on the screen says "a Node.js update is already running". A lock older than that is ignored.

**What to do.**
1. "Could not check": check the internet and ask again: "Check for security patches". In a copy made by Setup, asking also installs the safe fixes it finds. The reason is in the `detail` of the newest check in `data\patch-check-history.json`.
2. "Could not install safely": nothing is wrong. That package was left as it was, though other fixes found in the same run are still installed. The reason is in the newest `python_update` entry of `data\patch-check-history.json`. The fix waits until the part that needs the older version allows the new one.
3. "Put everything back": your packages are as they were. When a reason was recorded, with the last test line if the tests ran, it is in the newest `python_update` entry in `data\patch-check-history.json`. Tell Claude and give it that.
4. Your assistant does not come back after a Node.js update: the update can take about six minutes. If your assistant is still off after that, start it with `start-assistant.bat`, then read the newest `node_update` entry in `data\patch-check-history.json`.
5. Only a copy made by Setup installs fixes itself. To stop it, set `SETUP_COPY_AUTO_UPDATE` to `False` in `settings.py`, then restart your assistant. The checks still run.

**How you know it worked.** A new check is at the end of `data\patch-check-history.json` with nothing in its `detail` and no `findings`, and your assistant's spoken summary says nothing needs updating.

Seen on the real laptop: the held-back `cryptography` fix (2026-11-04, 2026-11-09), a real Python update on 2026-11-04 with all tests passing, and real Node.js updates on 2026-11-04 and 2026-11-16 (about 2133 to 2136), where your assistant came back by itself. Not seen: a put-back after a failed update.

### Your assistant asks which screen and then does not look

**What you see.** One of these:
- You ask what is on your screen. With several screens your assistant asks "Which screen may I look at, sir:" and names them. You answer, and your assistant asks again with "Which one, sir:". With one screen your assistant asks "May I look at your screen, sir?"
- You answer, and your assistant goes on to something else and never looks.
- Your assistant says "Understood, sir. I won't look at the screen."
- Your assistant says "Starting a look at the screen." and then "I'm afraid that didn't work, sir."

**Why it happens.**
- Your assistant never looks without asking, and only your own words count as the answer. Your assistant's question lapses after 2 minutes, so a late answer is an ordinary message.
- A "no" word counts as a refusal: no, not, don't, never, cancel, stop, skip, and also words such as "but" and "instead".
- Every word of your answer must be one your assistant can read as an answer: a screen's name, "all", "both", "yes", "left" or "right" beside a screen word, a number beside a screen word, or a little filler such as "the", "please" or "look at". "The laptop screen please" works. A word that does not fit makes the message an ordinary one, and your assistant drops the question.
- With more than one screen, a bare "yes", or words that fit only some of the screens, get "Which one, sir:" again. The built-in panel is "the laptop screen". Another monitor is called what Windows calls it. If a monitor is plugged in or taken out between your assistant's question and your answer, it asks again.
- The look needs your Anthropic key. Without it your assistant says "Looking at the screen needs a Claude key, sir." and does not ask which screen. If the picture cannot be taken or read, your assistant says "I'm afraid that didn't work, sir." The server log then has "Result: ok=False" or a line "Action error:".

**What to do.**
1. Ask again, then answer in a few words, using a name from your assistant's question: "laptop screen", or "all". Answer within 2 minutes.
2. If your assistant says that looking at the screen needs a Claude key, save your Anthropic key. Use the steps in **Add, change or remove a key**. The server log then says "a screen look needs a Claude key" and has no "Result:" line.
3. Close anything private first. A look sends a picture of that screen to the AI. Never let your assistant look while your broker or Claude Usage pages are open.

**How you know it worked.** Your assistant describes the screen in a few sentences. The server log has "Screen approved:" and then "Result: ok=True".

Seen on 2026-11-02: your assistant asked which screen, the answer "laptop screen" worked, and it described the desktop. A "No" answer was also seen that day, and nothing was captured.

## The server log and the laptop

### The log is full of ConnectionResetError lines

**What you see.** Older parts of the server log, `logs\assistant_server.log`, have blocks like this one, often many times a day. Your assistant now leaves them out, so new ones should not appear:

```
ERROR asyncio: Exception in callback _ProactorBasePipeTransport._call_connection_lost()
...
ConnectionResetError: [WinError 10054] An existing connection was forcibly closed by the remote host
```

**Why it happens.** A browser tab or another program closed its link to your assistant without saying goodbye. This happens when you close a tab, or when the laptop goes to sleep and wakes. Python on Windows writes it down as an error, but nothing is wrong. Your assistant carries on.

**What to do.** Nothing. You can skip these blocks when you read the log. Only this kind is left out: a ConnectionResetError without `_call_connection_lost` in its block is still written, and can be a real fault.

**How you know it worked.** Your assistant keeps answering, and the page stays connected.

### Two things never to do

**What you see.** A web page or an old note tells you to run one of these commands to fix a problem.

**Why it happens.** Both are common tips, and both do harm here.

- `taskkill /im python.exe` ends every Python program on the laptop, not only your assistant's. Other tools stop with no warning. Your assistant's own start script closes only its server and its bridge.
- `pip install --upgrade` inside your assistant's voice Python, the `.venv-voice` folder, swaps the voice engine's packages for newer builds. Windows' Smart App Control can block a newer build, and the voice then stops. Upgrades broke things on this laptop before.

**What to do.**
1. To stop your assistant, press STOP on its page, or start it again with `start-assistant.bat`, which closes the old copy first.
2. Leave the packages in `.venv-voice` as they are. The weekly patch check never touches that folder.

**How you know it worked.** Your other Python tools keep running, and your assistant's voice still speaks.
