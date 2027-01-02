# Tasks and calendar

Purpose: show you how to keep your task list and read your calendar.
Owner: the owner. Version 0.8.3 (0.8.3: what is behind Tasks and Calendar in a copy made by Setup, 2027-01-01; 0.8.2: where the tasks folder is, and connecting the calendar in Settings, 2027-01-01; 0.8.1: which part of a place counts, 2026-12-31; 0.8.0: Brief me on a saved event, CL-401, 2026-12-31; 0.7.9: what "undo that" brings back, 2026-12-30; 0.7.8: today a timed event goes before an all-day one, not yet agreed, 2026-12-27; 0.7.7: which event a busy day shows, not yet agreed, 2026-12-27; 0.7.6: a click on another event or day keeps the words you typed, not yet agreed, 2026-12-27; 0.7.5: what a line that names an event means, and where a long refusal is read, not yet agreed, 2026-12-25; 0.7.4: "+N more" keeps a form you were filling in, and what becomes of a correction, not yet agreed, 2026-12-25; 0.7.3: Save pressed again after no answer changes the same event, and how to add another one, not yet agreed, 2026-12-25; 0.7.2: the Undo bar stays in sight, what the card says while your calendar is read or a refresh fails, and what to do when no answer came, not yet agreed, 2026-12-24; 0.7.1: the card names an other calendar it could not read, not yet agreed, 2026-11-16; 0.7.0: your assistant also reads your other Google calendars, read only, and a calendar shared only as free or busy shows as Busy, CL-207, not yet agreed, 2026-11-16; 0.6.0: Tasks and Calendar are The City's own cards: where they open, what they show, a tick saved first, new pictures, 2026-11-16; 0.5.0: agreed by the owner, 2026-11-04; the seven days and six events were checked in the code; no words changed; 2026-11-03: a task may be 400 letters, CL-047, not yet agreed; 2026-11-03: reading tasks aloud added, not yet agreed; 2026-11-03: dates up to a year added, not yet agreed; pictures added 2026-11-02, not yet agreed; 0.1.0 was agreed by the owner, 2026-11-02; the calendar key part and the spoken part were added after, not yet agreed). Date: 2027-01-01.

## Your tasks

Your tasks live in one plain text file called `Tasks.md`. It is in the tasks folder you chose at Setup. If you chose none, that is the `user-tasks` folder inside your assistant's folder. Each open task is a line that starts with `- [ ]`.

Only your assistant's own page on this laptop can change it.

### Add a task

1. Click **Tasks** in the menu. The Tasks card opens as a wide list in the middle of the screen, over the photo or video you chose for it. With none chosen, a still picture of the open sea is behind it or, in a copy made by Setup, the place you were on.
2. Click the box that says "Add a task" at the bottom of the card.
3. Type the task and press Enter, or click **Add**.

**What you should see:** the task appears in the list, and the number in the title goes up.

A task longer than 400 letters is cut off at 400.

### Tick a task off

Click the tick box beside the task, or click the task's words.

**What you should see:** once the change is saved, the task is struck through, then leaves the list. In the file, it is now marked done. If the save fails, the task stays as it was and the card says why on its bottom line.

Calendar events in the list cannot be ticked. They are only there to show you what is coming.

### Change a task

1. Click the pencil mark beside the task.
2. Change the words and press Enter. Press Escape to cancel.

### Delete a task

Click the X beside the task.

**Made a mistake?** A bar under the list says "Deleted:" and the task. It stays in sight however long your list is. Click **Undo** within 10 seconds. The task comes back in its old place.

### When there are no tasks

The list says "No open tasks." The calendar items still show under it.

### By voice

You can also say "add task buy milk", "change task 2 to buy bread" and "delete task 2". "Undo that" brings back the last task you deleted with such a command, for 10 minutes. For one you deleted with the X, use the **Undo** button. Say "read my tasks" or "what are my tasks" and your assistant reads your open tasks aloud; your assistant lists them only when you ask. The steps are in **Spoken commands**.

## Your calendar

Your assistant reads your Google Calendar. The events show in two places:

- The **Tasks** screen lists up to six events from the next seven days, each with a small calendar mark.
- The **Calendar** screen shows the whole month.

### Read the calendar

1. Click **Calendar** in the menu. The Calendar card fills the screen beside the menu, over the photo or video you chose for it. With none chosen, a still picture of a bridge seen from above is behind it or, in a copy made by Setup, the place you were on.
2. Use the arrows to change month. Click **Today** to come back. **Refresh** reads your calendar again.

**What you should see:** the month, with each day's events written in its box (up to two; when a day has three or more, the next one that is not over yet and then "+N more"; today an event with a time goes before an all-day one; when all are over, the first). Today is marked, and past events are dimmed. Beside the month, "Coming up" lists the next events. Click "+N more" to see all of that day's events there. If you were filling in a form, it waits: click **Back** and your words are there again. The same happens when a click on an event that can only be read, or on a day of a month that could not be read, shows a day's list. Meanwhile the list is still brought up to date, about every five minutes or when you click **Refresh**. Clicking a day's number starts a new event on that day, when the calendar can be changed.

While a month is being read for the first time, the card says "Reading your calendar. Your events show here as soon as the server answers." If it cannot be read, the card says "The calendar could not be loaded." If it was read before and only a refresh fails, your events stay on the card, with the time they were last read, and the line at the bottom says "The refresh failed; these events are from the last good read." It tries again by itself; click **Refresh** to try at once. If only one of your other calendars cannot be read, the events of the rest still show and the line at the bottom of the card says "Could not read:" and names that calendar.

### Your other calendars

Your assistant reads your own calendar and any other Google calendars you list in `config.json` under `google_calendar_extras`. Your assistant only reads them: nothing is ever added, changed or deleted on them. Each one is an id, or an id with a name, for example `{"id": "calendar-id@group.calendar.google.com", "name": "Family"}`; the name is what shows on the event. The calendar must be shared with your assistant's Google account first (Google Calendar, Settings, "Share with specific people").

If the calendar is shared only as free or busy, Google sends no titles, so each event shows as **Busy** with the calendar's name beside it. That is all your assistant can show until the owner shares the details. Restart your assistant after you change `config.json`. These events are read only on the Calendar screen, so the edit buttons do not appear on them.

### Change the calendar

Click an empty part of a day's box, and the New event form opens for that day. Click an event, and the Change event form opens. If you have typed words that are not saved, a click on another event or day does not open another form: yours stays, and its heading says "Not saved: Save or Cancel". To delete an event, press **Delete**. It changes to "Press again to delete". Press it again. If the card says "No answer came. It may be saved", you can press Save again: the same event is changed, not added a second time. Still look at that day first. If you have opened another new form meanwhile, the line there names the event, for example "No answer came for "Lunch"": a Save there adds another event, so check the day before you press it. Once the card knows that a new event was added, it says so, for example "Lunch was added. Save now changes it to these words." To add another event, press Cancel first. If you corrected an event that you had just added and no answer came, the correction waits: click the event and your words are there. If you had left the form and the correction was refused, the reason shows at the lower left of the screen, a long one in two rows, and the form, opened again on that day, says what Save will change. This was tried with made-up answers only, not yet with your real calendar. If the line at the bottom says that the refresh failed, the day may be out of date: click **Refresh** and look again first.

This only works after you save a second key, the calendar's Google key, and share your calendar with it. The steps are in **Add, change or remove a key**; you can also connect it in Settings, on the **Connect** step. Until then the screen says "Google Calendar is not connected, so events can be read but not changed." and you change events in Google Calendar itself.

With your real key it has been tried on the screen: a test event was added, changed and deleted, and nothing was left in your calendar.

### Get a brief on an event

1. On the Calendar card, click an event. The Change event form opens.
2. Click **Brief me**, beside the heading.

**What you should see:** "Reading...", then the event's title, time and place, and a short text by an AI: what the event is, and what to bring, do or ask. Under it, "Also sent to the AI:" lists the notes and open tasks that went with it, or the card says "No matching notes or tasks." Click **Back** to return to the form. Words you had typed there are still in it.

The brief is about the event as it is saved in Google Calendar, not about words you have not saved yet. The AI can be wrong, so check the details.

A note or a task goes along only when it shares at least two words with the event's title or the first part of its place. Small words such as "the", "with" or "para", web addresses and email addresses do not count. Of the place, only what stands before the first comma counts, so the city and country after it send nothing. At most three notes and five tasks go. **Keeping your assistant private** lists what is sent.

Events that can only be read have no brief. Click one, and the list of its day says why. You can ask for 30 briefs an hour, counted together with the **Ask** button on the Flush System Resources card. If no text comes, read **Problems and fixes**, "Brief me gives no text".

### Ask about your calendar by voice

Say or type "what is on my calendar this week". You can ask about any dates up to a year ahead, for example "next month" or "this weekend". Your assistant reads your real calendar and tells you the events. This only reads. Changing events is done on the Calendar screen. See **Spoken commands**.

### If the calendar is empty

Read **Problems and fixes**, the entry about the calendar.
