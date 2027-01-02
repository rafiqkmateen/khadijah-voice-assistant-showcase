# Where your assistant keeps things

Purpose: tell you which files your assistant writes, where they are, and which you may delete.
Owner: the owner. Version 0.1.7 (0.1.7: where the settings, keys, tasks and pictures are, 2027-01-01; 0.1.6: the record of what was cleaned, 2026-12-30; 0.1.5: more files listed, and what is saved outside the folder, 2026-12-30; 0.1.4: a `.part` file that can stay in the media folder, 2026-12-26; 0.1.2: the folder list brought up to date, 2026-11-26; 0.1.1: agreed by the owner, 2026-11-02). Date: 2027-01-01.

Nearly everything is inside your assistant's folder, `<your assistant's folder>`. The reports Reverse Engineer makes about programs are saved outside it, in `Claude finished work\Reverse Engineer reports` in your user folder (in a Setup copy, `Downloads\Reverse Engineer reports`). Your saved keys are outside it too, in the Windows credential store. So is your tasks folder, if you chose one somewhere else at Setup. If you made a personal folder (see **Add your own items**), your settings file is in that folder.

The videos and pictures the home screen plays are in the `home-media` folder inside your assistant's folder. The setting `home_media_live_dir` in your settings file (see **Settings you can change**) can point it at another folder instead; to go back, remove that line and restart your assistant. If Settings or Setup is closed while a backdrop is being made, a file with `.part` in its name can stay in that folder. It is never played. You can delete it once Settings is closed.

When your assistant saves over one of its main files, such as your tasks or missions, it writes a temporary file first and then swaps it in, so a crash cannot leave half a file. A few small files are written directly, such as `activation-heard.txt`.

## What is where

| What | Where | Notes |
|---|---|---|
| Your assistant's settings | `data\config.json`, or `config.json` in your personal folder if you made one | Yours. Do not paste it anywhere. |
| Your tasks | `Tasks.md` in the tasks folder you chose at Setup, or in `user-tasks` if you chose none | Yours. |
| Your notes | `data\notes` | Yours. Notes saved with "remember that" are in `captures`. |
| What your assistant heard when you wake it | `data\activation-heard.txt` | Keeps the newest 200 lines. Shows how your assistant mishears you. |
| Web search count | `data\tavily-usage.json` | Holds only the month and the count. |
| Your assistant's listening model | `data\whisper-models` | About 460 MB. Loaded when your assistant starts, if turning your speech into words or WhatsApp voice notes is on; downloaded the first time. |
| Your assistant's voice sample | `voice\personal-voice` | `sample.wav` and `sample.txt`. Kept out of Git. |
| Your assistant's pictures, videos, photo and face video | `home-media` | Yours. |
| Your WhatsApp names and reply languages | `data\wa-contacts.json`, `data\wa-lang.json` | Yours. Do not delete the names. |
| Your trusted network devices | `C:\ProgramData\NetworkDoctor\known-devices.txt` | Network Doctor's own file. Without it every device looks new. |
| Your WhatsApp login | `whatsapp-baileys\auth_state` | Private. Do not open, share or delete it. If the login stops working, your assistant renames the folder and you scan a new code. |
| The WhatsApp log | `whatsapp-baileys\bridge.log` | At 1 MB it is renamed `bridge.log.1` and a new one starts. |
| The hidden browser's sign-ins | `.cache\chrome-profile` | Private. Without it you sign in again. |
| Your saved missions | `data\missions.json` | Yours. |
| Your missions' photos and videos | `Missions` | Yours. One folder for each date, then each mission. |
| What your AI services used and cost | `logs\claude_usage.json` | The running totals, for every AI. Keep it: without it they start again. Uninstalling a copy made by Setup removes it, so copy it first if you want the totals. |
| The last limits read for Claude and Gemini | `data\claude-limits.json`, `data\gemini-limits.json` | Made again at the next read. |
| The last IBKR report | `ibkr_last_report.json` in `market` | Private: it holds your positions. A Setup copy makes none. |
| The sports card's saved answers and request count | `data\sports-cache.json`, `data\sports-usage.json` | Made again if deleted. |
| The last flush | `data\flush-last.json` | Made again at the next flush. |
| The record of what the Storage cleaner removed | `data\cleaner-history.json` | Kinds, counts, sizes and times, never a file name. If you delete it, the list starts again. |
| What you follow in Google News | `data\google-news-follow.json` | Yours. |
| The exchange-rate history (the pair you chose at Setup, if any) | `data\fx-history.json` | Built again if deleted. |
| The morning brief and patch check records | `data\briefing_state.json`, `data\patch-check-state.json`, `data\patch-check-history.json`, `data\patch-snapshots`, `data\patch-update-notice.json` | Built again if deleted. |
| Your assistant's log | `logs\assistant_server.log` | See below. |

## The log

The log keeps a copy of everything the server prints. It helps you find out what went wrong after a restart.

- When it reaches 5 MB, it is renamed and a new one starts.
- Three older logs are kept. The oldest is dropped.

**Safe to delete:** yes. Stop your assistant first. Your assistant makes a new one.

## Do not delete

Do not delete your notes, your tasks file, your settings, your assistant's voice sample or its pictures, unless you mean to. They are yours, and some cannot be remade from the project.
