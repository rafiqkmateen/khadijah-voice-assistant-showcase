# Morning brief

Purpose: tell you what the morning brief is, when it comes, and how to send a test.
Owner: the owner. Version 0.3.6 (0.3.6: the name of the number box goes by the personal folder, 2027-01-01; 0.3.5: where to type the number, 2027-01-01; 0.3.4: empty recent notes are left out, 2026-12-30; 0.3.3: no weather warnings in the brief, CL-396, 2026-12-28; 0.3.2: the brief and the page's clock follow the clock your assistant uses, 2026-12-23; 0.3.1: the saved notes line brought up to date, 2026-11-26; 0.3.0: today's events also come from your other Google calendars, CL-207, not yet agreed, 2026-11-16; 0.2.0: agreed by the owner 2026-11-03, with times in military time and the test command fixed to curl.exe; 0.1.1: draft). Date: 2027-01-01.

Your assistant is built to send you, every morning, one WhatsApp message with your day and your city's news. It only reads. It needs WhatsApp paired (see the WhatsApp page) and a place to send to.

## What it holds

- **Today on your calendar:** up to five events, then "and N more". It includes your other Google calendars (see the Tasks and calendar page); one shared only as free or busy shows as Busy.
- **Open tasks:** up to five, then "and N more".
- **Your recent notes:** up to two saved notes from the last seven days.
- **Local alerts:** up to three, such as a water cut or a newspaper's headline about a storm. Your assistant makes no weather warnings of its own.
- **The exchange rate you chose at Setup, if any:** today's rate and how far it moved since the last reading.
- **Festivals and events:** up to two.

A part that could not be read is left out, and so are your recent notes when there are none. Any other part with nothing in it says so ("nothing scheduled", "none open", "none today").

## When it comes

1. At 0700.
2. If your assistant was off at 0700, it sends it when it starts before 1100.
3. Never twice in one day. If WhatsApp is off, that day counts as tried and your assistant does not send it later.
4. If the send fails your assistant tries again every minute, up to 15 times.

Times in the brief and the page's own clock follow the clock your assistant uses: `1805`, or `6:05 PM` on the 12-hour choice.

## Where it goes

Settings asks for the number. The box is **Your WhatsApp number**; if you made a personal folder, it is **The number the morning brief goes to**. Setup asks for the number too. Type it with the country code. Your settings file, `config.json`, holds it as `whatsapp_briefing_number` (digits only). To send the brief to a group instead, put the group's invite link there as `whatsapp_briefing_invite`. A group invite wins. Changes need a restart.

## Send a test

In a Terminal tab (PowerShell), from any folder. Type `curl.exe`, with the `.exe`. Plain `curl` is a different PowerShell command and it fails with "A parameter cannot be found that matches parameter name 'X'".

```powershell
curl.exe -X POST http://localhost:8340/wa/briefing/test
```

It answers `{"sent":true,"why":""}` when WhatsApp took it, or `sent` false with the reason. A test message has a "(test send)" line under the date. You can send one test a minute. It needs `whatsapp_enabled` to be `true`; otherwise it answers "WhatsApp is switched off." A test never uses up the day's brief.

If no brief comes, see **Problems and fixes**.
