# Backups and housekeeping

Purpose: show you how to back up the project, move your assistant to another laptop or take it off this one.
Owner: the owner. Version 0.11.7 (0.11.7: which safety copies go, what to carry and what the watcher skips, 2026-12-30). Date: 2026-12-30.

## Back up the project

The package makes no backups by itself. To keep a backup, copy your assistant's whole folder to another drive now and then, while it is stopped. Your own files in it are listed under **Carry your own files** below.

## The per-file safety copies

Your assistant's housekeeping script, `scripts\powershell\assistant_maintenance.ps1`, makes no zip. It thins the per-file safety copies and, only if asked, tidies the Screenshots folder.

The rule: keep each file's current version plus its 3 newest safety copies. The script thins two kinds of copy, sending older ones to the Recycle Bin:

- the copies in `backup` and `frontend\backup` (named like `cards.js.bak_20261104`). When the file they were copied from no longer exists, all of them go, the 3 newest too;
- the copies made beside a file (named like `notes.md.bak-20261117e` or `last.json.bak-2026-11-16-1500`), anywhere in your assistant's folder. The newest are told by the file's time; when two times are the same, by the name.

**It thins only when a dated backup zip of your assistant's folder, no older than two days, is in its zip folder.** The copies it retires are then inside a recent backup. The package makes no such zip, so until you keep dated zips there it says "thinning skipped" and thins nothing. Only a whole dated zip counts, never a `.broken` or `.partial` file. Two switches change the place and the age: `-ZipFolder` and `-ZipMaxAgeDays`.

There is no forced preview: a run by hand thins at once. Everything thinned goes to the Recycle Bin, so any of it can be put back. Add `-WhatIf` to list what would go without changing anything. `-SkipTidy` makes the script thin nothing.

Run it from your assistant's folder:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\powershell\assistant_maintenance.ps1 -WhatIf
```

It never touches `protected`, `.venv`, `.venv-voice`, `node_modules`, `.git`, `whisper-models`, `backup`, `logs`, `data` or `.claude` (the copies directly in `backup` are thinned by the first rule above, never the hyphen-style rule). Add `-IncludeScreenshots` to also send your Screenshots folder to the Recycle Bin; it is off unless you ask.

## Moving your assistant to another laptop

Most of your assistant rebuilds on the new laptop. Your own files do not, so you carry those. Two folders must never be carried, and your keys must be typed in again.

### Never copy these two

- **`.cache\chrome-profile`**, the hidden Chrome's sign-ins. Chrome locks saved sign-ins to the Windows account that made them. On another laptop they do not work.
- **`whatsapp-baileys\auth_state`**, your assistant's WhatsApp pairing. If two computers use one pairing, WhatsApp keeps pushing each one off. If you copy your assistant's whole folder, delete this one from the new copy before it first start there.

Instead, on the new laptop, sign the hidden Chrome in again and pair WhatsApp again (see **WhatsApp**). To sign in, run this from your assistant's folder. It opens the hidden Chrome on your screen; sign in to the sites you use there, then close the window:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\powershell\show-hidden-browser.ps1
```

### Carry your own files

Copy these from your assistant's folder on the old laptop; a backup copy of your assistant's folder holds them too, except the ones the table places outside it.

| What | Where, inside your assistant's folder unless it says so |
|---|---|
| Your settings | `data\config.json` |
| Your personal folder, if you made one (see **Add your own items**) | The folder itself, outside your assistant's folder, and `config\personal.json`, which holds its full path: change that if the folder's place is different on the new laptop. Your settings and city records are then in the personal folder, not in `data`. |
| Your own city records, if you have any | `data\city-records` |
| Your tasks | `user-tasks\Tasks.md` |
| Your notes | `data\notes` |
| Your names for WhatsApp contacts | `data\wa-contacts.json` |
| The reply language of each WhatsApp chat | `data\wa-lang.json` |
| Your trusted network devices | `C:\ProgramData\NetworkDoctor\known-devices.txt` (Network Doctor's own file, so copy it by hand) |
| What you follow in Google News | `data\google-news-follow.json` |
| Your mission list, if you chose Mission Planner | `data\missions.json` |
| Your drone photos and videos, if you chose Mission Planner | `Missions` |
| Your private small files, such as the cleaner rules | the `conf` folder |
| Your assistant's voice sample | `voice\personal-voice` |
| Your assistant's face photo | `sources` |
| The pictures behind the screens and on the nodes | `frontend\backgrounds`, `frontend\faces`, `frontend\logos` |
| Your backdrops for the home page | the `home-media` folder inside your assistant's folder. Copy it to the same place on the new laptop. |

Do not carry `.venv`, `.venv-voice`, `node_modules`, `data\whisper-models` or `logs`. They are built again, or start fresh.

### Type your keys in again

Your keys live in the Windows credential store, not in any file. They stay on the old laptop. A key written into `config.json` would be ignored.

1. On the new laptop, save each key again with the steps in **Add, change or remove a key**.
2. For the calendar, run the calendar key command again with your Google key file. Keep that file somewhere safe for this.
3. The two Webull keys are saved the same way.

### Check the folder names

`data\config.json` holds one full folder name: `obsidian_inbox_path` (your tasks folder). If your Windows user name or your assistant's folder is different on the new laptop, change it to match. Then start your assistant.

The Windows tasks and the Desktop shortcut do not move. To clear them from the old laptop, follow **Taking your assistant off the laptop**.

## Taking your assistant off the laptop

Uninstall your assistant the Windows way: open Windows **Settings**, then **Apps**, then **Installed apps**, find the personal assistant and choose **Uninstall**. It stops your assistant running parts first, then removes its program files and the icons Setup made.

It asks once whether to delete your own data too. **No**, the default, keeps the `data` and `config` folders and your saved keys, so installing your assistant again into the same folder (the same name) picks them up. Your assistant's keys are saved under a name made from its folder, so a new name or folder means typing the keys again. **Yes** deletes them and takes your assistant's keys out of the Windows credential store: only its own, never another assistant's on this computer.

## The file watcher

The file watcher is a small program that guards your files. It starts by itself, out of sight, when you start your assistant. It looks at every file in your assistant's folder every 20 seconds and writes one line to a log for each file that was made, changed or deleted.

It has one special job. If a file goes back to what it held a little while ago, the watcher writes a line with `!!! REVERT DETECTED !!!`, shows a Windows warning and beeps. That is how you catch a saved change that quietly disappears.

It skips the places that change all day or that it does not need to guard: backups, caches, the Python and voice programs (`.venv`, `.venv-voice`), the speech models, your assistant's WhatsApp login, the Chrome profile, logs, its own folder `data\tripwire`, and every folder named `tests`, `docs`, `Missions`, `.git`, `.claude`, `node_modules`, `dist`, `build`, `originals` or `protected`. It also skips log files, temporary files, shortcuts and safety copies with `.bak_` in the name.

Stop closes its window. When it starts again, it says what changed while it was off.

**Read the end of the log.** This works from any folder:

```powershell
Get-Content <your assistant's folder>\data\tripwire\file_revert_watch_log.txt -Tail 20
```

**Find every revert it has caught.** It may print lines. A line for one of your own files is worth a look:

```powershell
Select-String -Path <your assistant's folder>\data\tripwire\file_revert_watch_log.txt -SimpleMatch 'REVERT DETECTED'
```

**Check it is alive.** It writes a line that says `watcher alive` every 15 minutes. The newest one should be less than 15 minutes old.

## Not set up yet

- The file watcher's beep was not confirmed.

If a tool does not run, see **Problems and fixes**.
