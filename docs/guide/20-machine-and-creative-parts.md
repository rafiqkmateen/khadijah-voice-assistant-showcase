# The machine and creative parts

Purpose: tell you what the Server Info, Storage, Network, battery, patch, screen, Reverse Engineer, Flush System Resources, Restart Claude, Mission Planner, DRS Companion, Adobe Premiere Pro, LLM and Great Debate parts do, and what each one will not do without you.
Owner: the owner. Version 0.9.3 (0.9.3: Restart Claude uses the installed program when there is one, 2027-01-01; 0.9.2: the Flush card has an Ask button beside each program, 2026-12-31; 0.9.1: the Storage card keeps a record of what was cleaned, 2026-12-30; 0.9.0: a WhatsApp warning that did not go is tried again, 2026-12-30; 0.8.30: the LLM card's title is its name on the page, 2026-12-27; 0.8.29: Mission Planner asks you to save your flights first, 2026-12-27; 0.8.28: Reverse Engineer asks when it cannot tell which page you mean, 2026-12-25; 0.8.27: only a copy made by Setup installs updates itself, 2026-12-22; 0.8.23: group and place names and the patch check line brought up to date, 2026-11-26; 0.8.22: the Week tab's drops and unknown-devices rows show their label and number with no sentence under them, CL-302, 2026-11-20; 0.8.21: the Network Doctor card has a Today tab and a Week tab, each with its own verdict, and opens on Today, CL-301, 2026-11-20; 0.8.20: a Bad verdict names its cause and the check's finding is headed "Right now:", CL-300, 2026-11-20; 0.8.19: the notes are the sign-in, clock and place-changed notes (there is no VPN line), the plan speed, the advice lines and the Undo blocks are described as the card does them, the card's own words are named, audit of 2026-11-17; 0.8.18: Network Doctor is documented as part of your assistant: Windows only, its own verdict, linked to the old device scanner, all three parts shown, the place-changed picture added, CL-264 and CL-265, 2026-11-17; 0.8.17: the card says where the internet leaves from, 2026-11-17; 0.8.16: the Network Doctor card picture retaken, a new picture of the card offering fixes, and a paragraph on the background alerts job, 2026-11-17; 0.8.15: the Network Doctor card shows the sign-in, clock and VPN notes and the second speed test, and has six fixes, CL-257, 2026-11-17; 0.8.14: the card reads the Wi-Fi when the cable is out and says when Windows hides the Wi-Fi signal, Network Doctor change list 32 and 33, 2026-11-17; 0.8.13: the Network Doctor card lists only alerts from the last minute of the check, CL-255, 2026-11-17; 0.8.12: the Network Doctor alerts and unknown devices follow the old device scanner's trusted list, and its folder, CL-254, 2026-11-17; 0.8.11: when the Network Doctor Undo comes back after you change the setting yourself, made exact, 2026-11-17; 0.8.10: the Network Doctor Undo stays after the card closes, CL-251, 2026-11-17; 0.8.9: the Network Doctor card has fix buttons, CL-247, 2026-11-17; 0.8.8: a low battery shows on your assistant's pill in The City, its new home screen, 2026-11-16; 0.8.7: System Subsystems is now called System Applications, the owner's order, 2026-11-15; 0.8.6: the Network Doctor part says the card only looks and the fix commands are typed, CL-108, 2026-11-12; 0.8.5: 0.8.5: the Network Doctor part describes the labelled parts, the chosen weekly check and alerts, the tool line and the hold, with a new picture, 2026-11-12; 0.8.4: Flush shows each step and a result panel, 2026-11-11; 0.8.3: pictures for Server Info, Reverse Engineer, Flush System Resources, Restart Claude, Great Debate and Local LLM, 2026-11-09; 0.8.2: Reverse Engineer reads programs and apps; Flush System Resources and Restart Claude added, 2026-11-09; 0.8.1: the WhatsApp patch message is on, the Local LLM tile name, 2026-11-05; 0.8.0: the Node.js rules and the first real runs, 2026-11-04; 0.7.0: the update path built by CL-051, agreed by the owner 2026-11-03; 0.6.0 agreed 2026-11-03; 0.6.0: Server Info added to the purpose line, Local LLM added to a heading, Security patches now says your assistant installs nothing and nothing tells you, a render note dropped from Not tried yet; 0.5.2 to 0.5.0: parts the package does not have, 2026-11-03; 0.4.1: Server Info section added; 0.4.0: the Local LLM node added, 2026-11-03; 0.3.0: steps added after a real run). Date: 2026-12-31.

Most of these only read. The few that can change something ask you first.

## Server Info

Open **System Applications**, then **Server Info**. The card shows the end of your assistant's server's log: one line for each thing the server did, each with the date and time. Use it to see that your assistant is working, or to see what happened just before a fault. You can also say "open server info". The same lines are kept in the log file. See **Where your assistant keeps things**.

## Storage

Open **System Applications**, then **Local Storage Auditor**. The top shows the disk used and free, and your Screenshots folder. Nothing else is listed.

Press **Scan for junk** to see what could go. A scan only looks and deletes nothing. Each item shows its size.

- **Ticked at the start:** in Windows junk, the shader cache, the internet cache, thumbnail and icon caches, error reports and Temp files untouched for 24 hours; every folder from the rules file in App and developer caches; and every broken Desktop or Start Menu shortcut (a shortcut whose target is gone) in Broken shortcuts.
- **Not ticked:** the Recycle Bin, crash dumps, your Screenshots and the Resolve cache. You tick those yourself.
- **App caches:** only folders named in `conf\cleaner-rules.json` are offered, and never a browser's sign-ins, settings or the hidden browser's profile.
- **Resolve cache:** offered only while Resolve is closed, and only when the rules file names a folder called `CacheClip` as `resolve_cache`.

**Nothing else is needed to approve a clean.** Tick the items you want, press **Clean ticked items**, then press **Delete n items permanently**. Your ticks and that press are the approval. A clean is permanent: it does not go to the Recycle Bin.

When it finishes, the card says how much space it freed and lists what it removed from each item. On 2026-11-02 the first real clean freed 403 MB.

**What was cleaned.** Press this button on the Storage card to see your last twenty cleans, newest first: the day and time, the space freed, and for each kind of item how many went and how many stayed. It is a record only. Cleaned items are gone for good and cannot be brought back. It never holds a file name or a folder location: crash dumps and broken shortcuts are listed only as "Crash dump" and "Broken shortcut". A folder from the rules file counts as one item, and so does the Resolve cache. In Error reports, Shader cache, Internet cache and Screenshots, each thing directly inside the folder counts as one. "Partly removed" means that only some of it could go. The record starts with the first clean after this button was added, and keeps the last 1,000 items.

## Network

**Network Doctor** checks your connection and tells you in plain words what is wrong and what to check first. The card is part of your assistant; Network Doctor itself is a separate program that must be installed on this laptop. It works only on Windows. Click **Network Doctor** and wait about 35 seconds. The card has three tabs, **Today**, **Week** and **Devices**; Today and Week each have their own verdict, Good, Watch or Bad, with one plain sentence. Today is the tab you see when the card opens. Each verdict is your assistant's own: Network Doctor's check program only measures and gives no verdict, so it works them out from what it measured.

- **Today** judges this check alone: whether the internet answers, the speed down and up against the speed you pay for (only when that plan speed is set in the check program's settings file, `config.json`, as `plan_mbps`; it is not set on this laptop, so the speed is shown with the plain line "This is how fast data comes in on this line" and is not judged), the reply time and the lost packets. When it is Bad, its sentence names the first thing wrong, for example "Too much data is getting lost". When the program itself found a problem, its finding shows under the verdict in its own words, with "Check first:" and the first thing to try. The Today tab also holds the notes, the fix and Undo blocks and the "On demand: right now" part.
- **Week** judges the past week alone: the drops and the devices it does not know. Its sentence says what it found, for example "Dropped 12 times this week.", or "No drops and no unknown devices this week." If the drops tend to start at the same time each day, a note right under the Week verdict says so, for example "Drops often start around 2000". The Week tab also holds the drops and unknown-devices rows, each only its label and number with no sentence under it, since the Week sentence already says them. It also holds the advice lines and the "Weekly check" and "Alerts" parts.

Neither verdict speaks of the other's cause, so a bad week and a healthy check today never read as two answers to the same question. Press **Week** to see the week, or use the Left and Right arrow keys to move between the tabs.

Under the Today verdict the card can also show up to three notes from the program, each a headline and a reason in the program's own words: the sign-in note, the clock note and the place-changed note. The sign-in note says the Wi-Fi wants you to sign in through a web browser, as at a hotel or a coffee shop; the verdict is then Watch, because the line works once you sign in. The clock note says this laptop's clock is wrong, which makes websites and sign-ins fail while the network is fine. A dim line under the speed also says where your internet leaves from; if that place is not where you are, a VPN is likely. When that place changes from the last reading, the place-changed note names both places for two weeks and says a VPN, on this computer or on your router, or a change at your provider can cause it; it never claims you are on a VPN. With nothing to say, no note shows.

The card has three parts, and all three parts show on this laptop, each with its own label:

- **On demand: right now**, on the Today tab, is always there. It shows your speed down and up, the reply time to the internet and how many packets were lost, each with one plain sentence. A line under the speed says which tool measured it, Ookla Speedtest or Cloudflare. If the speed test could not run, the speed says Not measured and gives the reason. If the first download number looks wrong, the program runs a second speed test with Cloudflare, and the card shows the program's headline that says so and both results, down and up, each with the tool that gave it. If the second test could not finish, the card shows the headline and no second numbers, never 0 Mbps. The card reads the link you are really using, so with the cable unplugged and the laptop on Wi-Fi it reads the Wi-Fi. If the cable and the Wi-Fi are both down it says so in one message. On Wi-Fi, Windows hides the signal, band and channel from programs while its Location setting is off. When that happens the card shows one note that says so, and tells you nothing to change. The speed, drops and devices are not affected.
- **Weekly check**, on the Week tab, shows the last weekly speed checks (date, speed down and up, reply time). A Windows task saves one reading a week, so the part fills up as the weeks go by; until the first one it says there is no weekly record yet.
- **Alerts**, on the Week tab, shows only the alerts the program wrote within a minute of your check, newest first, so it is mostly empty and says "No alerts in the last minute." The program's own alerts file keeps every alert. The alerts come from the background job described below.

On the Week tab it also shows how many times the connection dropped and how many devices it does not know, and then any short advice lines the program gives, for example "No program is using much of the line." Press **Check again**, under all three tabs, to run it again; the card then opens on Today again. A speed test is not repeated for a couple of minutes (2 minutes with Ookla, 10 with Cloudflare): if you press too soon, the card says "Too soon to test again", how old the last reading is and when to come back. The card looks, and it changes a setting only when you press a fix button. The program has six small fixes: clearing the saved list of website addresses (the name cache), turning off the web proxy, turning off power saving on the network adapter, using Cloudflare's public name servers (1.1.1.1 and 1.0.0.1), asking the router for a new address, and switching the network adapter off and on. When the check finds something one of them can solve, a block under "Check first" shows the program's own title for the fix, the setting now, what it would become and a **Do this fix** button. The words are the program's own; the card adds only the labels "Now:", "After:" and "After undo:", the sentence that Windows will ask for permission and, after a fix, the line "Done. It was: ... Now: ...", with the setting before and after. For the public name servers the program's block says that all website lookups then go to a third party, Cloudflare. Pressing the button is your yes for that one fix, and nothing runs without a press. For power saving, the public name servers, a new address and switching the adapter off and on, the block says before you press that Windows will ask for permission, and Windows asks itself. The program offers power saving only when it can promise the change will not drop your connection, which it cannot yet, so you will not see that button today. If a fix fails, for example when Windows is not given permission or the change cannot be read back, the block says so in the program's words and never says Done. After a fix the same button becomes **Undo**, for the proxy and the public name servers only. Power saving gets no Undo button. Clearing the saved list, a new address and switching the adapter off and on have nothing to put back, so they never show Undo. The Undo does not vanish when the card closes: each later check also shows an Undo block for the proxy or the public name servers when the program can still put it back, with "Now:" (the setting today) and "After undo:" (what it puts back), and an **Undo** button. Pressing it is your yes for that one undo; the card then says "Put back as it was. Press Check again to see the new result." The block shows only while the setting is still what the fix left. If you changed the setting yourself since, the Undo block goes away; it comes back only if the setting is again exactly what the fix left. The program refuses an old Undo press, so it never puts back an old value over your change. A fix is never offered both ways at once: if you turn the proxy back on yourself, the next check offers the fix again and no Undo. A fix is saved and logged by the program, and your assistant never asks for or keeps administrator rights.

The card is part of your assistant; Network Doctor is a separate program. It is installed in `C:\Program Files\Network Doctor`, and your assistant's Setup does not put it there, so it must be installed first. The card runs its check program from there, and the Windows tasks for the weekly check and the alerts run it from there too. For the card, a path written in the one-line file `network-doctor.txt` in your assistant's `conf` folder is used first when that file names a program that is there; when the installed program is missing too, the card uses one that Windows finds on its PATH. If the check program cannot be found on this laptop, the card says so and nothing else happens; a copy made by Setup does not show the card at all.

**Devices** is the card's third tab. It shows every device on your network the way Network Doctor last saved the list (it looks every 30 minutes by itself): your router at the top, every other device under it, and this computer marked. A new device you have not trusted is red. Press **Trust** (type a name first, if you like) to mark it as known, **Copy MAC** to copy its hardware address (when copying is refused, the address shows chosen in a box, ready to copy), or **Rescan** to look again now; none of them runs a speed test. A phone that uses a private Wi-Fi address looks new until you trust it. While a list 2 hours old or newer holds a red device, the **System Applications** entry in the menu, Network Doctor's pin and name tag on Home and its tile on the System Applications page (which also says how many, such as "2 unrecognized") all blink bright red, and they keep blinking until every red device is trusted or ignored. Opening the page or the card does not stop it. If Windows is set to reduce motion, they stay solid red instead of blinking. A list older than 2 hours says when it was last checked and blinks nothing, and **Trust** then asks you to press **Rescan** first. Your router is never red. Network Doctor keeps its own list of known devices, so a device you trusted is not counted on the Week tab either, and its alerts watcher gives no alert for it. If you trusted devices in the old device scanner before this version, they show red here until you press **Trust** on each once more. If Network Doctor is older than version 0.5.0, the Week tab says "Update Network Doctor" instead of counting devices, and if its warnings about new devices are off, it says "Warnings off".

The alerts part is a job that watches in the background after you sign in to Windows; you do not need to open the card or your assistant for it. When it sees a drop, a slow speed or a new device, it saves the alert to the program's alerts file and also shows a Windows pop-up on your screen. It follows Network Doctor's own list of known devices, so a device you trusted gives no alert. The card lists only the alerts from the last minute of your check; the file keeps them all.

## Batteries

A little after your assistant starts, then every 30 seconds, and when you ask about them, it asks Windows for the battery of your connected Bluetooth devices. The strip across the top shows each one that reports a level, by name and percentage, so a device you connect or disconnect appears or drops off within about a minute. A device at 20 percent or lower shows in red there, and also puts a red ring round your assistant's face in the pill, with a short red label under it, such as KEYBOARD 20%. A device that is not connected, or gives Windows no percentage, is left out, and no list of device names is kept. If a read fails, no battery is shown rather than an old number.

## Security patches

Once a week your assistant checks Node.js and your Python packages for security updates. A copy made by Setup also installs the safe ones itself; any other copy only tells you what it found. Here is what your assistant does.

- **Node.js:** your assistant asks Windows' package tool (winget) which version you have and which is newest.
- **Python packages:** your assistant runs a tool called pip-audit. It compares your packages with public lists of known security holes and names the version that fixes each one.

You can also ask your assistant out loud or by typing: "Check for security patches". Every check is saved in `data\patch-check-history.json` (the last 20).

**When a Python fix is found, a copy made by Setup does this, in order:**

1. Your assistant saves the list of every package and its version, in `data\patch-snapshots`.
2. Your assistant picks the smallest version that fixes the problem.
3. Your assistant checks every other package that needs it. If any of them forbids the new version, your assistant leaves out that one update, tells you which package forbids it, and goes on with the others.
4. Your assistant installs it, checks that all the packages still agree with each other, and runs all of its own tests. A copy that came without the tests checks instead that its own program files still load.
5. If anything fails, your assistant puts every saved version back and tells you it did.

**Node.js:** in a copy made by Setup, your assistant installs a newer version, even a big jump (24 to 26), unless a part it depends on says it cannot work with it. If a part says that, your assistant installs nothing and tells you which part. Windows' Node.js installer shuts your assistant down while it works, so it hands the job to a small helper program. The helper turns your assistant off, installs, checks that WhatsApp still works, and turns it back on by itself. Your assistant's page opens again. On 2026-11-04 this took about six minutes, almost all of it Windows' installer. If WhatsApp stops working with the new Node.js, the helper takes it off, puts your old one back, and tells you.

**How you find out:** a check you ask for answers you right away and sends nothing. Every result is also in the saved results. Only after a copy made by Setup has tried to install an update does your assistant say aloud how it went and write it in the event log, the next time it is quiet, or the next time you open it if it was closed. When the weekly check finds something, your assistant sends it by WhatsApp, to the same place as the morning brief. If it surely did not go, your assistant tries again about every hour. That message has not been seen yet.

**What has run for real, and what has not.** On 2026-11-04 a real Python update (`pip`) and a real Node.js update (24.22.1 to 26.13.0) ran, and the helper turned your assistant off and on again by itself. Not run for real: putting the old Node.js back after a failed update (it would take Node.js off your laptop), and your assistant's saying the update news aloud. To stop a copy made by Setup from installing updates, set `SETUP_COPY_AUTO_UPDATE` to `False` in `settings.py`, then restart your assistant. In any other copy that line changes nothing: no update is installed there.

## Looking at your screen

Your assistant never looks without asking. If you ask what is on your screen, your assistant asks which screen first. Say the screen, "all", or "no". A "no" captures nothing. Only your own words count as an answer. A look sends a picture of that screen to the AI, so close anything private first. **Never let your assistant look while your broker or Claude Usage pages are open.**

## Reverse Engineer


Open the Reverse Engineer card, type a website address or the name of a program or app, and press Read. You can also say "Reverse engineer" and then the name. A website address is read as a website. A name or a file is read as a program or app. When your assistant cannot tell which page you mean, for example from an email address, it asks.

**A website.** Your assistant reads the page in its own Chrome window, lists how it is built, and also lists the scripts the page loads. Your assistant saves a note in `data\notes\teardowns`. Your assistant cannot see the backend, and says so.

**A program or app.** Your assistant looks for the file on this laptop (Downloads, Desktop, the tools folder, Documents, `AppData\Local\Programs` in your user folder, and Program Files) and tells you which file it picked. A full path also works. The real Reverse Engineer tool then reads it. It lists the size, what the program asks Windows for, and its start routine. Your assistant never runs the program. A read takes about a minute. The first program read downloads the tool itself (a small free package, through Node.js), so it needs the internet once. Decompiling the start routine needs two more free programs, Ghidra 12.1.4 and a Java 21 JDK, in the `tools` folder in your user folder: Setup downloads them from their makers when Reverse Engineer is ticked (about 775 MB), and opening Settings and pressing Save tries again. Without them the read still works, and its report says in plain words that the start routine was not decompiled and why. A website read needs neither. The full report is saved in `C:\Users\<you>\Claude finished work\Reverse Engineer reports` (in a copy made by Setup, `C:\Users\<you>\Downloads\Reverse Engineer reports`).

**Your own apps.** A name is also looked for in the Desktop and Start menu shortcuts and among the folders in your `projects` folder, so the name on a shortcut is enough. A folder's path works too. An app made of Python, PowerShell, batch, JavaScript or VBScript files is read from those files, without the real tool: the report says what kind of app it is, how it starts, what its files are, how its start file begins and, for Python, what it relies on from outside. The app is never run, and settings, saved data, logs and backups are left out. A password or key that is recognised is hidden, but look through a report before you pass it on.

Your assistant reads one thing at a time. If your assistant cannot find a program by name, it says so and asks for the path.

## Flush System Resources


Open the Flush System Resources card, or say "Flush system resources". Your assistant first lists what it would close and how much memory that frees. Your assistant closes nothing yet. The list comes from `conf\flush-programs.txt`, one name per line, and you can edit it. Your assistant never closes Claude, its own server, its WhatsApp bridge or its Chrome window, even if they are on the list.

**Ask.** Each program it would close has its own row on the card, with how many copies are running, the memory they use and an **Ask** button. Press Ask to have the AI say, in two or three sentences, what a program of that name usually is and what closing it stops. The AI gets only the name. It has not looked at your computer, it can be wrong, and a bad program can use a good name. Asking closes nothing. You can ask 30 times an hour. The browser helpers have no Ask button, and after you press Go the buttons are off.

Press Go on the card, or say "go". Windows then asks for permission. Press Yes on the screen. Your assistant waits up to 5 minutes for you. If you do not press Yes, or you press No, nothing is closed. When it is done your assistant tells you what closed and your free memory before and after. Your assistant will not run while it is reading a page.



The card also tells you what is going on. Before Go it lists the four steps a run takes: close the listed programs, close the browser helpers, clear the name lookup cache, and trim the memory of your other open programs. It adds one note: trimmed memory is taken back as you use your programs, and browsers start new helpers within seconds, so a list made right after a flush can show some again. That is normal. After a run, press **How much came back?** to see your free memory now next to the numbers from before and right after the run. The top of the card shows the last run, and each run is also written to your assistant's log (`Flush run:`).

You can watch a run as it goes. After you press Go, the card first says it is waiting for you to press Yes. Then each step gets a check mark as it finishes, with what it did, and the next step shows three dots. When the run ends, a panel called **What this run did** appears. Its top line says whether it worked and how much more memory is free. Below it are the four steps and what each one did, then your free memory before, after, and gained. If free memory did not go up, the line says it finished and does not say it worked. If the page loses its connection during the run, the card finds the saved result and shows the same panel. The panel is also kept as part of the last run.

## Restart Claude

Say "Restart Claude". In a copy made by Setup the **Claude Usage** card also has a **Restart Claude** button to press, when Claude's desktop app and its restart script are installed on this computer. Your assistant asks first: this closes every Claude window, including any that is working. Press Go, or say "go". Your assistant closes Claude and opens it again. On the card, about a minute later, a line says whether Claude is open again. After a spoken "go" nothing more is said: if Claude does not come back, open it from the Start menu. If the separate Restart Claude program is installed on this computer, your assistant uses it; if not, it uses its own copy. If that program is damaged, it uses its own copy and says so. Every Claude session stays saved. Open one again from the sidebar.

## Missions, DRS Companion, Premiere Pro, LLM and the Great Debate

- **Mission Planner** (Drone Ops & Editing group, if you chose it) plans a flight ahead of time and makes the flight file for the controller. It also moves drone footage into one folder per mission. Nothing is deleted. It never writes to the controller. See "Mission Planner, step by step" below.
- **DRS Companion** (Drone Ops & Editing group, if you chose it) is its own card. Opening it starts DRS Companion, its own app for editing drone videos in DaVinci Resolve Studio. See "DRS Companion" below.
- **Adobe Premiere Pro** (Drone Ops & Editing group, if you chose it) only opens the program, for now. See "Adobe Premiere Pro" below.
- Each of these three is its own choice at Setup. The Drone Ops & Editing place shows only when at least one of them was chosen, and it holds only the ones chosen. Its map starts on the whole world, not on any place.
- **LLM** (Market Research group) is a short report on running an AI model on your own laptop, with a button that looks for new items on eight public sites. See "The LLM card" below.
- **Great Debate** (Market Research group) has two voices argue a strategy until they agree, or for eight turns at most. It uses the AI and costs a few calls each time.


## The LLM card

This is a short report on running an AI model on your own laptop instead of in the cloud. The top part is written by hand and does not change. Each fact has a "source" link to the page it came from. It was checked on 2026-11-03. The sizes in it are the ones that fit your 12 GB of video memory.

To see what is new:

1. Open the **LLM** card.
2. Scroll to the bottom and press **Check for new items**.
3. Wait a few seconds. Your assistant reads eight public sites: Interconnects, the Hugging Face blog, the Ollama blog, Ollama releases, llama.cpp releases, Mistral news, OpenJarvis releases and r/LocalLLaMA.
4. Each site shows its three newest items with the date. Click a title to open it in a new tab.

Your assistant looks only when you press the button. If you press it again within 15 minutes, your assistant shows the last result. If one site is down, that site shows a note and the others still show. The button never changes the report above it, and your assistant sends nothing about you.

## Mission Planner, step by step

This part is for you if you chose Mission Planner at Setup. Mission Planner is for your drone. It has nothing to do with DRS Companion.

**Plan a flight**

1. Open **Drone Ops & Editing**, then **Mission Planner**.
2. Type a mission name. Check the date. Click the map where you will fly. The point is optional. Press **Create mission**. The mission appears in the list, open.
3. In the **Flight planner**, press **Add waypoints: OFF** so it reads ON. Click the map once for each waypoint, in order. Drag a numbered dot to move it.
4. To change many waypoints at once, select them (hold Shift or Ctrl to pick more than one). Fill in what you want to change: height in feet, speed in mph, heading, turn, camera tilt, camera action, or stay in seconds. A blank box is left alone. Press **Apply to selected**.
5. Under **This flight**, choose what happens at the end, and what happens if the signal is lost.
6. Read the **Report**. It shows the distance in miles, the time, and every problem it found. It fixes nothing by itself. A height over 400 feet is a warning, not a refusal.
7. Press **Save flights**. Nothing is kept until you do. If you create a mission, open another one or close this one before you save, the card asks you to save first.
8. Press **Export files**. It writes one file for each flight in `Missions\<date>\<mission name>\Flights`. It never overwrites a file. A name already taken gets a number added. The file is made for your own drone, so it needs your drone's DJI model number first: add it to `config.json` as `"drone_model_code": <number>` (DJI's guide to its waypoint files lists the number for each model), then restart the program. Without it, Export says so and writes nothing.

**The limits.** A flight holds at most 50 waypoints. If your path is longer, press **Split into flights of 50**. Each new flight starts where the last one ended. Speed is from 0.2 to 33 mph. Waypoints are 2 feet to 6,558 feet apart. If a flight breaks a rule, Save refuses it and tells you why. The flight planner card names the drone its files are made for; check that it is yours before you fly.

**Put the file on your controller.** Your assistant never writes to the controller. You do it yourself. After Export the card lists the steps. In short: back up the controller's mission folder first, make a throwaway waypoint mission in the controller's app, copy the new file over it using the same name, then open it there and check every waypoint on the map before you fly.

**File your photos and videos**

1. Type the folder that holds your photos and videos. Press **Import**. This only looks. A photo with a place matches when it was taken within 31 miles of your point and within three days of the mission date. A photo with no place, and every video, matches on the date alone.
2. Read the list. Press **Confirm: move matched files** twice. The files move into `Missions\<date>\<mission name>`, in `Photos` and `Video`. A name already taken gets a number added. Files that did not match stay where they were. If the card says that the missions list could not be read, the list was left as it is, and files that had already moved stay in the mission's folder: try again, or, if it says the file is damaged, copy your backup over that file, and do not delete it first.

**Not tried yet.** Moving a waypoint by dragging, points of interest, Insert after, splitting a long path, exporting more than one flight, and putting a file on a controller.

## DRS Companion

This part is for you if you chose DRS Companion at Setup. DRS Companion is its own app, for editing your drone videos in DaVinci Resolve Studio 21.2 or newer (the paid version). It has its own guide. When you chose it, Setup downloaded Companion 0.4.11 and ran its setup, unless a Companion of the same or a newer version was already installed.

Open the **DRS Companion** card in Drone Ops & Editing. It starts Companion through its shortcut on the Desktop Windows reports (a moved Desktop included), or, when that one is gone, through Companion's Start menu shortcut. Companion runs in its own window. You do your editing there.

Your assistant does nothing in DaVinci Resolve Studio itself. Turning your assistant off leaves Companion open. Opening the card twice starts Companion twice, as the shortcut does. Removing your assistant leaves Companion installed: remove it from Installed apps on its own.

If the card says the DRS Companion shortcut was not found (a copy made by Setup does not show the card then), open Settings, keep DRS Companion ticked and press Save. If Setup or Settings said Companion is installed without its shortcuts, or without ffmpeg, run Companion's own setup file again from its release page; the message names the page.

## Adobe Premiere Pro

This part is for you if you chose Adobe Premiere Pro at Setup. For now this node only opens the program. Click **Adobe Premiere Pro** in Drone Ops & Editing, or say "open Premiere Pro". If Premiere Pro is installed on this computer and not already open, it starts; the card says so. Nothing in Premiere Pro is read or changed, and it is never closed for you. If Premiere Pro is not installed, the card says so and nothing opens.

If something here does not work, see **Problems and fixes**.
