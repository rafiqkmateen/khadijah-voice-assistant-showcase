## 22. Builder traps and safe changes

Purpose: the hazards that still bite whoever changes her code, and the habits that keep a change safe, each with the reason.
Owner: the owner. Version 0.2.8 (0.2.8: when the hooks cannot be installed, 2026-12-30; 0.2.7: the shared backup job is retired, CL-390, 2026-12-27; 0.2.6: `window.open` throws on an address it cannot read, and what it returns says nothing, 2026-12-27; 0.2.5: the folder-move test's list of files is shared, and it fails when git gives none, 2026-12-23; 0.2.4: the microphone trap rewritten for her own ear, change A7, 2026-12-23; 0.2.3: the folder-move test opens only files git tracks, and where it may be run, 2026-12-23; 0.2.2: what the folder-move test leaves out, and that it may not be run yet, 2026-12-23; 0.2.1: the sports trap names Highlightly's errors and the key in request errors, CL-343, 2026-12-03; 0.2.0: draft, not yet agreed; 0.1.1: the voice and face Python rule no longer rests on Smart App Control, which is off on this laptop, 2026-11-26; 0.1.0: first version, carried forward from the earlier guides' traps page and checked against today's code, 2026-11-16). Date: 2026-12-30.

Every item that names a file was checked against that file on 2026-11-16 (moving her folder, the Playwright import line and git's checks on 2026-11-26; the microphone item was rewritten on 2026-12-23), and the file is named in backticks at the end of the item. Items marked habit or browser behaviour name no project file and are carried forward as practice. Values that live in `settings.py` are owned by page 20 and are named here, not repeated.

### The laptop and her Pythons

- **Never run `taskkill /im python.exe`.** It ends every Python program on the laptop, not only hers: other tools, a test run, her voice server. End one process by its number instead, with its children, the way her own off switch does (`taskkill /F /T /PID <number>`). `services\processes.py` (`kill_tree`)
- **Never run `pip install --upgrade` in her voice Python or her face Python.** Her voice Python (`.venv-voice`, named by `OMNIVOICE_PYTHON`) and the face Python (named by `FACE_LIVE_PYTHON`, in the face tool's own folder) hold package versions that work together. A newer build can break them, and then she goes silent or loses her face. The same holds for any other voice or face Python built by hand. The weekly patch check only looks (in a copy made by Setup it also upgrades, but only Node.js and the main server's Python), so it does not touch them. `settings.py`, `services\patch_python.py`

### Moving her folder

- **A copied folder keeps pointing at the old one.** The starter programs in the `Scripts` folder of both environments (`.venv`, `.venv-voice`) and their activate files hold the full path of the folder they were made in, so a copy can run the old folder's Python without saying so. Stop her, copy the folder, then run this from the new folder: `.venv\Scripts\python.exe scripts\python\move_paths.py --old <old folder> --new <new folder>` (add `--dry-run` to list the changes first). It rewrites her own text files and the starters, and leaves history as written (the archive, the changelog, the change list, logs, backup copies). `scripts\python\move_paths.py`
- **Her files may name only the folder she is in.** A test fails when one of her files names another Khadijah folder by full path, or an environment's starter points at another folder. It opens only files git tracks; closed files (private settings, the switch file, saved reports) are left out by name and place (`closed` in `tests\_tracked_files.py`) even if tracked. A folder with no `.git` is skipped; a git folder where git gives no list, or nothing to read, fails. A new file is checked once it is added to git. Run it with `KHADIJAH_DATA_DIR` and `KHADIJAH_PERSONAL_DIR` both set to empty scratch folders, and never in a copy or branch without commit a8541a06: the older version opens private files. `tests\test_folder_move.py`
- **Things outside the folder keep the old path.** The script does not reach them: the Desktop shortcuts and scheduled tasks that run her files, and Claude's notes, which sit in a folder named after the project's path. Point each at the new folder. (habit, no project file)

### Models

- **Haiku must be called with thinking switched off.** Haiku thinks before it answers unless told not to, and the thinking is paid out of the reply budget. When the thinking uses it all, the reply comes back with no text. The project's own model client adds the switch to every Haiku call (`_without_thinking` in `llm\client.py`). So every Anthropic call goes through that client; a call made on a raw `anthropic` client does not get the switch. `llm\client.py`
- **Pass plain numbers as time limits to the Anthropic library.** The library used here rejects a timeout object, so the client passes seconds as a number. A stand-in client in a test hides this, and the server then fails at start. Before asking for a restart, import the real client once. `llm\client.py`

### The microphone while she speaks

- **Three parts keep the microphone deaf while she speaks. Remove none of them.** Without all three she hears her own voice and answers it.
  1. Her ear does not listen, and drops every piece of sound, while a reply is playing (`replySpeaking()` in `speech-input.js`).
  2. When a piece of her reply starts, her ear is paused (`stopListening()`, called in `playNext()` of `audio-player.js`). A pause throws away the sound held so far, so a half-heard word of her own voice is never sent. Pausing must never fail: an error there once left her silent.
  3. After she finishes, the microphone stays deaf for 600 milliseconds (`listenBlockedUntil`, set in `finishPlayback()`, and in `rearm()` of `bridge-mic.js` when her voice is cut), so the tail of her voice and the room's echo are not taken as speech.

  The City loads these three files through its microphone bridge. `frontend\city\home\parts\mic-ear.js`, `frontend\city\home\parts\speech-input.js`, `frontend\city\home\parts\audio-player.js`, `frontend\city\bridge-mic.js`

### Python traps

- **Two threads must never swap standard output at once.** `contextlib.redirect_stdout` swaps it for the whole process. Two overlapping swaps can leave it stuck on a throwaway buffer, and a report then prints into nothing while still claiming success. The Webull report takes `_trade_lock` around its swap for this reason. `market\webull_card_report.py`
- **The Webull library prints its client and token set-up to standard output.** A process that captures standard output as its report gets those lines mixed in, unless that block is silenced. The Webull report silences only that block. `market\webull_card_report.py`
- **The log mirror must answer `isatty()`.** The server copies everything it prints into the log through `_Tee`. The web server asks that stream whether it is a terminal when it starts; a wrapper without `isatty()` crashes it at start. `util\logging_setup.py`
- **Two different socket-closed errors.** Newer Starlette raises `WebSocketDisconnected` when a send follows a close, and it is not a `WebSocketDisconnect`. The shared family `WS_CLOSED` names both; catch that, not one class. `util\errors.py`
- **A file in your own tools folder wins over the program's copy.** When `tools\` in your personal folder holds a copy of a reader, a page-read script or the Settings page, that copy is what runs, so a change to the program's file alone changes nothing there. Change both. `util\personal.py`
- **An outer time limit needs room for the inner loop.** When `asyncio.wait_for` wraps work that has its own polling loop or deadline, size the outer limit as the inner worst case plus set-up plus a margin. Recheck both after editing either. A tool's card run gives its own limit to `card_runs.add`: the script's inner deadline plus a margin.
- **Read settings filled at start as `settings.NAME`.** Some values in `settings.py` hold placeholders until `settings.load()` runs at start (the keys, the user's name and address, the tasks folder, the face paths and others). `from settings import NAME` copies the placeholder and never sees the real value. The comment above those values in `settings.py` says which they are; the plain constants may be imported by name. `settings.py`
- **Read `appstate.TASKS_INFO` and `appstate.active_conn` through `appstate.`.** These two names are replaced while she runs, so a copy imported by name goes stale. The rest of that file is changed in place. `appstate.py`
- **The stop button is a hard kill.** STOP KHADIJAH ends the process tree and exits at once (`os._exit`), so the app's shutdown hook never runs from it. Anything that needs a clean stop from the button goes in the stop routine (`kill_channels()`), the way the WhatsApp bridge's `bridge_graceful_stop()` does. `services\killswitch.py`
- **A byte-order mark makes `ast.parse` report a false syntax error.** This happens when the file is read as text with plain `utf-8`, which keeps the mark. Use `python -m py_compile` on such a file, or read it as bytes or as `utf-8-sig`. Checked by test on 2026-11-16: the text with the mark fails, the same bytes pass. `.venv` Python's own `ast` module
- **A script run by hand can fail on Unicode.** From a plain console, printing some characters raises an encoding error. The server sets `PYTHONIOENCODING` to `utf-8` when it starts a script, so this bites only a hand test; set the same in your console. `market\runner.py`
- **The sports calls catch their own error family and never log a request error's text.** They catch `_ERRORS` and `httpx.HTTPError`, not the shared family, because a bad answer from Highlightly raises different errors. The text of a request error can quote the key header, so only its type and the status code are logged. `services\sports.py`
- **`psutil` is optional in the code.** Import it through `util\psutil_opt` and test for `None`; without it the machine readout shows dashes instead of crashing. `util\psutil_opt.py`
- **Do not tidy the Playwright imports.** They load the module (`from playwright import async_api`, or `import playwright.async_api as pw_api`) and reach `async_playwright` through it. The one-line form that imports `async_playwright` by name from `playwright.async_api` matches a fingerprint in the starter check, which then fails. `scripts\python\check_no_template.py`, `services\browser_tools.py`

### Browser traps

- **`window.open` works only from a real click.** Browsers block it from a scripted or dispatched event, and there is no way round this on the page. A link node opens its page from the click itself. `window.open` throws on an address it cannot read, and with `noopener` it returns null even when the tab opened: ask `linkOpens` first and never judge by what it returns. `frontend\city\home\app-click-and-talk.js`
- **Sound resumes only after a real gesture.** The page's audio can start only after the user has clicked or pressed a key on it, so the first reply on an untouched page can be silent. Every gesture asks the audio to resume. `frontend\city\home\parts\sound-meter.js`
- **Reload after changing the reduced-motion setting.** Most of The City reads the Windows setting live, but the opening intro reads it once when the page loads. `frontend\city\home\app-loop-and-start.js`

### Phrase-matching traps

- **A reply that promises a lookup is searched anyway.** When a reply announces or offers a search without the search tag, `promises_lookup` spots the wording and a search runs on the user's own words. A wrong match costs one search, so widen `SEARCH_PROMISE_PATTERN` when a new wording slips through. `actions\execute.py`
- **A question about the last answer must match the whole message.** `asks_about_last_answer` uses a whole-message match. So "are you sure about that" is answered from the last answer, while a longer question with new facts is a new question and searches. Widen it too far and a wanted search is lost. `actions\execute.py`
- **A spoken portfolio check needs a trigger phrase and a timeframe.** `MARKET_KEYWORD_RE` holds the trigger phrases. What guards against an accidental long script run is the timeframe rule, not the narrow phrase, so widening the phrase is cheap. Anything it misses goes to ordinary chat, which has no portfolio data. `market\intent.py`

### Reports

- **The report frame keeps `allow-same-origin` and never `allow-scripts`.** Same-origin lets the page read the frame's real height after it loads. Scripts stay off so a report page cannot run code. Adding scripts to a same-origin frame would let the report reach out of its box. `frontend\city\home\parts\cards-market.js`

### Line endings and the byte-order mark

- **Line endings are set per file, not per project.** Read a file's endings off the file before writing it: `git ls-files --eol <file>`. The `w/` column is what is on disk now, and that is what a scripted write must keep. `.gitattributes` fixes endings only for `.bat` files (Windows ones) and the git hooks in `scripts/githooks` (Unix ones). `.gitattributes`
- **Write with `newline=''`.** Open the file with `newline=''` for both reading and writing, so Python does not convert the endings. (habit, no project file)
- **Keep the byte-order mark on `bridge.mjs`.** The WhatsApp bridge file starts with a byte-order mark and has Windows line endings; a rewrite must keep both. `whatsapp-baileys\bridge.mjs`
- **Check the byte count rises after a scripted insert.** A file that shrinks after an insert had its line endings converted. A byte count that moves the wrong way is a failed write, not a small one. (habit, no project file)

### The scripted-edit routine

Use this for every change made by a script rather than by hand.

1. Back up the file first.
2. Check that each anchor (the text the script looks for) matches exactly once. No match or two matches means stop.
3. Write the result to a temporary file, not over the real one.
4. Syntax-check the temporary file: `node --check` for page scripts, `python -m py_compile` for Python.
5. Only then swap it in, and check the byte count moved the way you expected.

Why: a half-applied or doubled edit, or a converted file, is caught before it reaches her. (habit, no project file)

### The checks git runs

- **A commit can be refused by a file you did not touch.** Before a commit the hook runs the document check over the documents on disk, and `ruff` over the Python files in the commit. A staged file that differs from its copy on disk is judged by the copy on disk. Git runs this hook for a plain commit only, not for a merge, cherry-pick, rebase or revert. `scripts\python\git_hook_checks.py`, `scripts\python\check_docs.py`
- **A clone has no hooks.** Write them with `.venv\Scripts\python.exe scripts\python\git_hook_checks.py install`. When git is set to take its hooks from another folder, it writes nothing, says which folder that is and ends with code 1, because hooks in `.git\hooks` would never run. `scripts\python\git_hook_checks.py`
- **A push is checked too.** The hook lets only `main` go, only to the exact GitHub address (web, with or without `.git`, or SSH) of the private repository, whose name the script builds by adding `-private` to the name written in it, and only when the document check and the secret scan are clean. `scripts\python\git_hook_checks.py`
### Checking a change from a browser Claude drives

- **The check takes her page slot.** Her server keeps one live page. The newest connection takes the slot and the older page is told it was replaced and closed. The owner's own window then stops. When done, close Claude's tab and reload his window. `routes\ws.py`
- **Never type into the page's boxes; send through the socket.** Use `wsSend(...)` on the page. A scripted submit of a box once messaged two real WhatsApp contacts. Read what a control's handler does before automating it. `frontend\city\home\her-seams.js`
- **Wait out the boot reload after a restart.** When the socket reconnects and the server's start id has changed, the page reloads itself 1.5 seconds later. On load it only records the start id, after 3 seconds. A probe sent around a reconnect is cancelled, and a script running when the reload fires loses its result. `frontend\city\bridge-frame.js`
- **Do not time anything on a hidden tab.** A hidden tab slows animation frames and does not move transitions on, so timings read wrong. (browser behaviour, no project file)
- **A top-level `const` or `let` is not on `window`.** Probe it by its bare name; function declarations do land on `window`. (browser behaviour, no project file)
- **A long probe script dies after about 45 seconds.** Start the work, store the result on `window`, and read it in a later call. (browser tool behaviour, no project file)
- **Confirm the served file is the file on disk.** After a write, read the file back from the server with the cache off before trusting what the page shows. A new server route answers "not found" until the server restarts. (habit, no project file)

### Known gaps

- The earlier guides' traps for her old screen are not carried here; that screen was removed on 2026-11-19.
- This page is a draft, not yet agreed.
