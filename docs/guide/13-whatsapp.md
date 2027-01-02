# WhatsApp

Purpose: show you how to connect WhatsApp, read messages, and reply.
Owner: the owner. Version 0.8.2 (0.8.2: the words under a photo, video or document go to the AI too, and where the WhatsApp tick is with a personal folder, 2027-01-01; 0.8.1: which messages go to the AI, and turning WhatsApp on in Settings, 2027-01-01; 0.8.0: the code page opens in the browser picked at Setup, 2026-12-30; 0.7.7: waiting languages are tried again every 15 seconds or so, 2026-12-26; 0.7.6: a very long file name is cut on the event line, 2026-12-26; 0.7.5: a list that is gone, a leftover file in its place, and one more try at STOP and RESTART, 2026-12-26; 0.7.4: the letter or number must be in the first 40 characters, 2026-12-26; 0.7.3: accents are kept, and how long a contact name may be, 2026-12-25; 0.7.2: what a contact name needs, 2026-12-25; 0.7.1: a full disk has its own words, and languages learned meanwhile are saved once the list can be used, 2026-12-25; 0.7.0: what it means when a name or a language is not saved, and what to do, 2026-12-25; 0.6.2: the pointer to Problems and fixes uses that page's own heading, 2026-12-23; 0.6.1: linking at start brought up to date and out-of-date lines taken out, 2026-11-26; 0.6.0: Linking at start added, 2026-11-16; 0.5.0: WhatsApp is The City's own card: where it opens, 10 chats, the event line, a new picture, 2026-11-16; 0.4.0: agreed by the owner 2026-11-03; 0.3.1: more pictures added 2026-11-02). Date: 2027-01-01.

Your assistant shows your WhatsApp chats on one card. You read each message there and type your replies there. Your assistant never answers a message for you.

## Turn it on and connect your phone

You do this once.

1. Click **SETTINGS**, tick **WhatsApp** on the step **What it does** (if you made a personal folder, tick **WhatsApp on** on the step **Connect**), and press **Save** on the last step. Or open your settings file in Notepad (see **Settings you can change**), set `"whatsapp_enabled": true`, and save it.
2. After a change in the file, restart your assistant. After a Save in Settings it restarts by itself.
3. Open `http://localhost:8340/wa/pair` in Chrome. A code appears.
4. On your phone, open WhatsApp. Go to Linked devices, and scan the code.

**What you should see:** the health line says "Connected to WhatsApp."

Only one app should be connected to your WhatsApp at a time. If another app already uses your WhatsApp, turn its connection off while this one is on.

## Linking at start

Each time your assistant starts or restarts, it checks that WhatsApp is linked. If it is, your assistant leaves it alone.

If it is not, your assistant opens its code page in the browser you picked at Setup, or else in Chrome. When WhatsApp has logged the old link out, or the link is damaged, your assistant first sets that link aside (in a folder called `auth_state.dead-` with the date and time; your assistant never deletes it) and starts the link again. The health line says "Scan the code on your phone."

You do one thing: on your phone, open WhatsApp, go to Linked devices, and scan the code. When it works the health line says "Connected to WhatsApp."

Your assistant does not do this while it is stopping or restarting, or during a backup. If another app is holding the link, your assistant says so and changes nothing.

## Read a message

When a message comes in, a green glow pulses at the edge of the screen, unless that chat is already open. The gold light in your assistant's pill flashes. **WhatsApp** in the menu blinks and shows how many messages you have not read. Click **WhatsApp** in the menu, the last item on the left.

The WhatsApp card opens beside the menu. On a laptop it reaches near the right edge; on a very wide screen it stands in the middle, so that its lines stay easy to read. Before any message has arrived, it says "No conversation yet. A new WhatsApp message opens here."

- The chats are listed on the left. Each row shows the person, the last line, the time, and a green count of messages you have not read.
- Click a row to open that chat. The messages are on the right. Theirs are on the left side, yours on the right.

- Opening the WhatsApp card counts the chat you see as read. Other chats keep their counts until you click them.
- Your assistant holds the 10 newest chats. If an 11th person writes, the chat that has been quiet longest leaves the list. The chat you have open never leaves.
- The X at the top of a chat closes it.
- A reload of the page empties the list. A message that arrived while no page was open is shown when a page connects.

Your assistant does not read a message aloud. Every text message in a one-to-one chat goes to the AI, in English or not: the AI finds out its language and puts it into English. So do the words of a voice note or a sound file that was written out. Your own reply goes to the AI too when it is sent in another language. The words typed under a photo, video or document go too, and with them a document's file name. The name of a file, contact, poll, event or sticker pack goes even on its own if it has a ] in it. The picture, video or document itself never goes, nor does a photo with no words under it, nor a group post. If an Anthropic key is saved, the AI that gets these words is Claude, even when you picked another AI to answer first; without one, it is the AI that answers first.

## Send a reply

1. Click the chat.
2. Click the reply box under it. It says "Reply to" and the name.
3. Type your reply in English. Press Enter, or click Send.

**What you should see:** your words appear as a bubble on the right, and the event line at the lower left says "WhatsApp: reply sent".

- A small count by the box shows how many letters you used out of 4000.
- If the reply could not be sent, your text comes back into the box and the box turns red. Nothing you typed is lost.
- Only this box sends a message. The microphone and the main message box never do, so something said near your assistant cannot message anyone.

## Messages in another language

- A message that is not in English shows in English.
- When you reply, your assistant translates your English into the language that person writes in. Your bubble still shows your English.
- In the chat's header, after the name, a label says which language replies go out in, for example "Replies: Spanish (auto)". "Auto" means your assistant learned it from what the person wrote. It lasts 24 hours after their last message.
- To set it yourself, click the pencil by the label and type a language name. Type "English" for no translation. Type "Auto" to let their messages decide again. If it cannot be saved, a line under the card says why (see "If a name or a language is not saved").
- If a translation takes more than 8 seconds, your assistant shows the original words, or sends your English as typed. The words of a voice note get 20 seconds; after that this laptop tries the English itself. The message is never lost.

## Voice notes

A voice note shows as "[Voice note]" and then the words, in English. Your assistant writes the words out on this laptop, so the sound never leaves it. Only the words go to the translator.

- A short note takes a few seconds. Notes that arrive together are done one at a time.
- If nothing was said, it shows "[Voice note] (no speech heard)".
- If the words cannot be written, you see only "[Voice note]".
- A note longer than five minutes, or bigger than about 6 MB, is not written out.
- The first time, your assistant downloads the listening model. It is about 460 MB.
- To turn this off, set `"wa_voice_transcribe": false` in your settings file, and restart your assistant.

## Rename a contact

Click the pencil by the name at the top of the chat and type the name you want. It needs at least one letter or number, in any script. Accents are kept. Pictures and most signs are left out of the name, and a name longer than 40 characters is cut short. The letter or number must be in the part that is kept.

## If a name or a language is not saved

The card keeps the old name or language, and a line under the card says why for a few seconds. Your messages still come in and your replies still go out.

- **"Your list of names is damaged"** (or "list of languages"): the file that holds the list cannot be read. Your assistant leaves it as it is, so nothing in it is lost by trying again, but nothing new is saved until you mend it.
- **"In use or locked"**: another program has the file open, or the file may not be changed. Wait a moment and try again. If it keeps saying so, close the program that has the file open. Also right-click the file, choose Properties, and clear "Read-only" if it is ticked.
- **"The disk is full"**: make some room on the drive, then try again.
- **"Could not be saved"**: the file is gone, a leftover file lies in its place, or something else went wrong with the file. See "If a list is gone" below. Your assistant's log, `logs\assistant_server.log`, gives the reason.
- **"That is not a language name"**: type the name of a language, such as Spanish.
- **"It needs letters or numbers"**: the name had only signs or pictures in it, or more than 40 characters with only signs in the part that is kept.
- **"The server refused it"**: your assistant takes a new name or language only from its own page on this laptop. Open `http://localhost:8340` in Chrome and try again.
- **"May not be saved"**: your assistant did not answer, or had a fault. Check that it is running, then set the name or language again.

To mend a damaged list, stop your assistant first. The names are in `data\wa-contacts.json` and the languages in `data\wa-lang.json`. Your assistant's log, `logs\assistant_server.log`, gives the full path of the damaged one.

- **Names:** put the file back from your backup.
- **Languages:** put the file back from your backup. Or move the file out of the folder: the list fills again as messages come in, but the languages you set by hand are lost.

Then start your assistant again.

### If a list is gone

When one of the two files disappears while your assistant runs, it does not start a new list over it: put the file back, and it is used at once. If you took the file away on purpose, restart your assistant, and a new list is made when it is needed.

Your assistant does not start a new list either while a file with a name that begins the same way lies in the `data` folder, such as `wa-lang.json.bak-20260101` or `wa-contacts - Copy.json`, because that could be your list. It says so once: "WhatsApp cannot save your list of names. A leftover file is in the way. Its name is on the event line." If that file is your list, give it the list's own name. If not, move it to another folder; a new name in the same folder may not be enough. You do not need RESTART for that: you can set names again at once, and the languages that waited are saved at the next message. RESTART is only for a list that went missing while your assistant was running, when you want a new one in its place. If more than one such file lies there, the event line names the newest and says how many more there are. The log, `logs\assistant_server.log`, holds the same line, also when no page was open. A very long file name is cut in its middle on the event line, with three dots; the log has the whole name. Messages and replies go on meanwhile. A copy that lies beside a list that is there does no harm.

### While a list cannot be used

While the names cannot be read, a new message shows the sender's own WhatsApp name. Your names come back once the list is mended.

While the languages cannot be read, your replies go out in the language of each person's latest message, even if you had set another one. Someone who has not written since the trouble began gets your words as you typed them.

Once the list can be read again, your assistant adds the languages of those latest messages to it by itself. The rest of the list stays as it was, and so does every language you set by hand. While languages wait, your assistant tries again every 15 seconds or so, and once more when you press STOP or RESTART. Languages that still wait are also kept in a file of their own, `data\waiting-wa-lang.json`, so they are not lost when your assistant ends (also when its window is closed with the X, or Windows shuts down). After the next start your assistant takes them up again, if they are less than 24 hours old. Only when that file could not be saved, or the language is older, is it learned again from the person's next message.

## What your assistant will not do

- Your assistant sends only three things by itself: the morning brief at 0700, the weekly Security patch check when that check finds something, and a notice after the laptop stopped without warning (not in a Setup copy). All go to the number or group set for the brief. It does not answer for you.
- A reply goes only to a chat that has written to you since your assistant started.

## If something goes wrong

See **Problems and fixes**, under "Your assistant's health page says WhatsApp is waiting or down".
