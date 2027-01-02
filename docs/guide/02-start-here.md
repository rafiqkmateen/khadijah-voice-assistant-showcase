# Start here

Purpose: walk you from a switched-off laptop program to asking your assistant a question, and then shutting it down.
Owner: the owner. Version 0.6.1 (0.6.1: the Desktop and Start menu icons come first, 2027-01-01; 0.6.0: your page opens in the browser picked at Setup, and the restart wait, 2026-12-30; 0.5.3: Home is not named after your city, the event line does not show your question, and SETTINGS sits beside RESTART and STOP, 2026-12-23; 0.5.2: an out-of-date line about ports taken out, 2026-11-26; 0.5.1: the restart button reads RESTART and your assistant's name; the picture of the box is unchanged, not yet agreed, 2026-11-16; 0.5.0: written for The City, your assistant's new home screen: the opening title, its written answer line, the event line, the restart steps and new pictures, 2026-11-16; 0.4.0: agreed by the owner, 2026-11-04; Escape now says it stops your assistant's reply, and the restart wait is about ten seconds; 0.2.0 was agreed by the owner, 2026-11-02). Date: 2027-01-01.

Do these steps in order the first time. It takes about five minutes.

## Before you start

- Your AI key must be saved. Without one your assistant does not start, and the reason is written only in the server log, `logs\assistant_server.log`. The page "Add, change or remove a key" shows how.

## 1. Start your assistant

1. In a copy made by Setup, double-click your assistant's icon on the Desktop, or click its name in the Start menu. That is all: go to "What you should see".
2. With no icon, open your assistant's folder, `<your assistant's folder>`, and double-click `start-assistant.bat`.

A black window may flash up for a few seconds and go down again. That means the start worked. Your assistant's working rooms (the server and the file watcher) run out of sight, so there is nothing to leave open. After a short wait, your assistant's page opens at `http://localhost:8340`, in the browser you picked at Setup, or else in Chrome.

**What you should see:** your assistant's screen, **The City**. First a short title shows your assistant's name, "Your personal assistant" and your city over the picture. When your assistant's server is ready, the title fades and you see Home, with the menu on the left and its card names on the picture. Your assistant's pill in the upper right corner says STANDBY and MIC OFF. A click or any key skips the title.

**If it does not:** open the server log, `logs\assistant_server.log` in your assistant's folder. It says what went wrong. Then read **Problems and fixes**.

## 2. Wait until your assistant is ready

Give your assistant about a minute. Your assistant's voice needs time to load. If you ask a question too early, your assistant's answer may be silent, and its pill may say "VOICE NOT READY".

## 3. Ask a question

1. Click the message box at the bottom of the page.
2. Type a question, for example: `What is two plus two?`
3. Press Enter.

**What you should see:** your assistant's pill says THINKING, then TALKING. Your assistant's answer is written just above the message box. **What you should hear:** your assistant's answer, spoken, for example "Two plus two is four, sir."

If you hear nothing, check the speaker button in the message bar. It turns your assistant's voice on and off. If it is on and you still hear nothing, your assistant's voice is not ready yet.

## 4. Look around

- The **menu** on the left opens Home, your assistant's places, and Calendar, Tasks and WhatsApp.
- The **strip** across the top shows the laptop's load, memory, graphics and temperature, then the date and clock.
- **Your assistant's pill** in the upper right corner shows its face, its name, what it is doing and which AI is answering.
- The **event line** at the lower left lists the newest things that happened.
- The **message bar** at the bottom has the Mic button, the message box, the speaker button and the Send arrow. **RESTART**, **STOP** and **SETTINGS** sit beside it; the first two also show your assistant's name.

**What you see on the screen** explains each part.

Two keys are worth knowing:

- **M** or **Space** turns the microphone on and off. It is off every time the page opens.
- **Escape** stops your assistant's reply, and closes an open card.

## 5. Stop your assistant

1. Click **STOP**, right of the message bar.
2. A box asks whether to stop your assistant. Click **OK**.

The button says "Shutting down…". Your assistant's page stops working and its programs end. This is the normal way to shut your assistant down.

## 6. Restart your assistant

1. Click **RESTART**, right of the message bar.
2. A box asks whether to restart your assistant. Click **OK**.

The button says "Restarting…". The old tab dims. It closes if it is the tab your assistant's start-up opened; any other tab goes blank, and you can close it. After about six seconds your assistant starts again, and a little later its page opens again by itself. The new page always loads fresh, with the opening title.

If your assistant's start file is missing, the restart does not start. A box says so, and nothing is stopped.

You can also type "stop" or "restart" followed by your assistant's name in the message box and press Enter. These two act at once, with no box asking you to confirm.

## Where to go next

- **Problems and fixes** if a step did not work.
- The contents page for everything else.
