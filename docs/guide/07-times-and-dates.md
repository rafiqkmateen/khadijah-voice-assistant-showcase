# Change how times and dates are written

Purpose: show you how your assistant decides between 1430 and 2:30 PM, and between day first and month first.
Owner: the owner. Version 0.4.2 (0.4.2: more dates that do not follow Windows, 2027-01-01; 0.4.1: the Clock box in Settings, and the dates that do not follow Windows, 2027-01-01; 0.4.0: WhatsApp message times follow your choice, 2026-12-30; 0.3.2: the cinema times follow your choice, 2026-12-27; 0.3.1: the times that do not follow your choice are named, 2026-12-24; 0.3.0: agreed by the owner, 2026-11-04; no words changed; 0.1.0 was agreed by the owner, 2026-11-02; the start-up line was corrected after, not yet agreed). Date: 2027-01-01.

Setup asks which clock you want: 12-hour, 24-hour or Follow Windows (the typed Setup calls that one "computer"). On the 12-hour choice your assistant writes and says times that way in its answers, the clock at the top of the page, the calendar card and its form, the task list's calendar lines, the sports game times, the cinema times and the WhatsApp message times. Some times stay as they are, whatever you chose. The times in Network Doctor's alerts and notes, and "Read at" in Reverse Engineer's source and program reports, are always four digits. Network Doctor's "Last checked", Flush's "Last run" and the log lines on the Server Info card are always 24-hour with a colon. One reset line on the Claude Usage card, and now and then a reset time on the Gemini Usage card, is copied from the company's own page and reads the way that page writes it. The 24-hour choice, or no answer at all, gives the 24-hour clock. Follow Windows uses the clock setting in Windows: 12-hour when Windows uses the 12-hour clock, 24-hour otherwise.

The date order follows Windows on this computer. If you change Windows, your assistant's answers follow at once and the page follows the next time it opens. Some dates never follow, among them these. The sports cards always write the month first (10/28). The cinema cards, Google News stories a week or more old, the Storage cleaner's list of past cleans and the morning brief always write dates the American way.

You can also change either choice yourself.

## Follow Windows

1. Open Windows **Settings**.
2. Go to **Time and language**, then **Language and region**, then **Regional format**.
3. Change the format.

The date order follows. The clock follows only if you chose **Follow Windows** in Setup (**computer** in the typed Setup; `time_style` set to `"system"`); on the 12-hour or 24-hour choice it does not, so to change it set `time_style` below.

## Choose your own

The clock is easiest to change in Settings: click **SETTINGS**, go to the step **Your city**, and pick it in the **Clock** box. Settings does not show that box when you use a personal folder; then use the file.

Both choices are also in your settings file (see **Settings you can change** for where it is). Do not paste that file anywhere.

| Setting | Choices |
|---|---|
| `time_style` | `"12"`, `"24"` or `"system"` (follow the clock setting in Windows). No setting gives the 24-hour clock. |
| `date_order` | `"mdy"` (month first), `"dmy"` (day first), `"ymd"` (year first) or `"system"`. |

1. Open your settings file in Notepad.
2. Add or change the setting you want.
3. Save the file.
4. Restart your assistant. Your assistant reads this file only when it starts.

**What you should see:**
- A time reads `1430` on the 24-hour choice (four digits, no colon) and `2:30 PM` on the 12-hour choice.
- On the 12-hour choice the calendar form takes a time the way you would write it: `2:30 pm`, `230pm` or `1430` all mean 2:30 PM. Without AM or PM it needs all four digits, so `230` alone is refused rather than guessed.
- A day reads "Wednesday, 28 October" day first, "Wednesday, October 28" month first, or "Wednesday, 2026 October 28" year first.

## If it did not work

- If `config.json` has a typing mistake when your assistant starts, it does not start. The server log says "Setup is not finished" and names the line. Fix the mistake and start your assistant again.
- If the file cannot be read after your assistant has started, it uses the 24-hour clock and Windows decides the date order. Nothing breaks.
- If Windows itself cannot be read, your assistant puts the month first.
