# Settings you can change

Purpose: show you where to change your settings, and list the ones in the settings file in plain words.
Owner: the owner. Version 0.4.4 (0.4.4: saved ticks go before the group switches, and which wrong values give a warning, 2026-12-30; 0.4.3: the Settings page comes first, then the file, 2026-12-27, not yet agreed; 0.4.2: the choices about films, 2026-12-24; 0.4.1: `face_live_root` is empty on this laptop, 2026-11-05; 0.4.0: agreed by the owner, 2026-11-04; no words changed; 0.3.2: the F5 voice is gone, 2026-11-03; 0.3.1: 0.1.0 was agreed by the owner, 2026-11-02; "Opening things by voice" and the corrections of 2026-11-02 were added after, not yet agreed). Date: 2026-12-30.

Start with the Settings page. Click **SETTINGS** beside the message bar. On an assistant made by Setup, you can also open it from the Start menu: look for your assistant's name followed by **Settings**. The page opens in your browser. Change what you want, then press **Save** on the last step. What you do not touch stays as it is.

There you can change, among other things, your name, how your assistant addresses you, your units and languages, which voice speaks, the folder of your tasks, and the choices about films.

Some settings are not on that page, such as the listening model. To change one of those, open the settings file in Notepad: `config.json`, in the `data` folder inside your assistant's folder. If you made a personal folder (see **Add your own items**), it is in that folder instead. Never paste the file anywhere, because it holds private details. The tables below give each setting's name in the file.

Keys and passwords are not in this file. Read **Add, change or remove a key** for those.

A change takes effect after your assistant restarts. After a Save on the Settings page it restarts by itself, if it is running. After a change in the file, restart it yourself.

## About you

| Setting | What it does | Example |
|---|---|---|
| `user_name` | The name your assistant uses for you. Without it your assistant says "the user". | `"Alex"` |
| `user_address` | How your assistant addresses you at the end of a spoken line. Without it your assistant uses none. | `"sir"` |
| `user_role` | What you do. Your assistant adds it to its instructions. | |
| `user_about` | A few words about you, in your own words. Up to 500 letters. | |
| `user_languages` | Your languages. Your assistant answers in the language of your last message either way. When the first one is the language of your cinema's website and a city record is in use, films are shown in the website's own words. | |
| `user_units` | `"metric"` or `"imperial"`. Without it, your assistant uses the custom of your country, and that needs your country set in `location` (`country_code`, such as `"US"`). With no country your assistant uses metric. | |

## Your assistant's voice and ears

| Setting | What it does |
|---|---|
| `voice_engine` | Which voice speaks. `"omni"` is your assistant's own voice, made on this laptop. This is the one in use. `"elevenlabs"` is an online voice and needs its own key. A name your assistant does not know, including the old `"f5"`, becomes `"omni"` without a warning. |
| `mic_whisper` | Set to `false` to turn off turning your speech into words. |
| `whisper_model` | Which listening model to use. The default is `"small"`. |

## Times and dates

`time_style` and `date_order`. See **Change how times and dates are written**.

## Your assistant's face

| Setting | What it does |
|---|---|
| `face_live` | Set to `false` to stop your assistant's mouth following its words. It is off on this laptop for now. |
| `face_live_root` | Where the face software is. It is empty on this laptop, because your assistant's live mouth is off. If you install the face software, put its folder here. |

## Opening things by voice

| Setting | What it does |
|---|---|
| `nodes` | Set to `true` so your assistant can open a node by name ("open Network Doctor"). With `false` your assistant opens none, and says it can only open the Claude and Anthropic console websites (its wording varies). |
| `features` | One switch for each group of nodes, such as `system` or `money`. When your ticks for single cards are saved (`nodes_on`, written by Setup or Settings), those decide which nodes answer to their names, whatever the groups say. With no ticks saved, a node answers only when its group is `true`. |

See **Spoken commands**.

## Your tasks

`obsidian_inbox_path` names the folder that holds `Tasks.md`. For this project it is the `user-tasks` folder.

## Films

Which showings, between which times, and whether films are translated: these are chosen on the Settings page. See **In Theaters and Coming Soon**.

## Settings you should leave alone

Many other values, such as time limits and the list of words that make a question "hard", are in the file `settings.py`. They are for builders. The Developer Guide lists them all.

## If a change did nothing

- You changed the file and did not restart your assistant. Restart your assistant.
- The file has a typing mistake. A missing quote mark or comma stops your assistant from starting. The server log says "Setup is not finished" and names the line. Fix it and start your assistant again.
- A value is the wrong kind. For most of the settings above your assistant prints a warning in the server log and uses the usual value. For `voice_engine` and `face_live_root` the warning comes only when the value is not text, such as a number; a misspelled one gives no warning. For `time_style`, `date_order`, `mic_whisper`, `whisper_model` and `face_live` your assistant says nothing and uses the usual value, so check your spelling.
