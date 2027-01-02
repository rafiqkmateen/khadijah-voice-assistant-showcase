# Keeping your assistant private

Purpose: tell you what stops other people and other web pages from using your assistant, and how to see it working.
Owner: the owner. Version 0.1.7 (0.1.7: the words under a WhatsApp photo, video or document, and ElevenLabs as the chosen voice, 2027-01-01; 0.1.6: what WhatsApp and the online voice send, 2027-01-01; 0.1.5: which part of a place counts, 2026-12-31; 0.1.4: what Brief me on a calendar event sends, 2026-12-31; 0.1.3: what the Ask button on the Flush card sends, 2026-12-31; 0.1.2: what the log keeps of your words and the answers, 2026-12-25; 0.1.1: a second tab now says it is paused, 2026-11-16; 0.1.0: agreed by the owner, 2026-11-02). Date: 2027-01-01.

Your assistant is built so that only this laptop can reach it.

## What protects your assistant

1. **Your assistant listens on this laptop only.** Other computers on your network cannot reach it.
2. **Your assistant answers only to two names.** These are `localhost` and `127.0.0.1`. A web page cannot reach your assistant under any other name.
3. **Your assistant refuses requests from other web pages.** Anything that changes something must come from its own page. If it does not, your assistant refuses it with "Forbidden: cross-origin request."
4. **Your assistant allows one live page at a time.** If you open a second tab, the first one pauses at once and says so. Use the newest tab.
5. **Your assistant's page cannot be put inside another site's page.**

These rules are on by default. Do not turn them off.

## Your private details

- Your keys are in the Windows credential store, not in a file.
- Your settings file (see **Settings you can change**) holds private details. Do not paste it into chats or emails.
- Your microphone is off every time the page opens. Only you turn it on.
- The **Ask** button on the Flush System Resources card sends the AI the program's name and a fixed instruction, and nothing else about your computer. It sends them only when you press it. Your assistant saves neither the question nor the answer.
- The **Brief me** button on a calendar event sends the AI that event's title, time, place and description, and a fixed instruction. With them go up to three of your notes and five of your open tasks, but only those that share at least two words with the event's title or the first part of its place. Of each note, the title and the first 700 characters go. It sends them only when you press it, and the card lists the notes and tasks that were sent. Your assistant saves neither what was sent nor the text that comes back.
- If you use WhatsApp, every text message in a one-to-one chat goes to the AI, in English or not. So do the words of a voice note or a sound file, and the words typed under a photo, video or document, with a document's file name. The name of a file, contact, poll, event or sticker pack goes even on its own if it has a ] in it. The AI finds out the language and puts the words into English. The picture, video, document or sound itself never goes. Your own reply goes too when it is sent in another language.
- Your assistant's own voice is made on this laptop. If you save an ElevenLabs key, ElevenLabs also speaks when that voice gives no sound, and those words go to ElevenLabs. If you choose ElevenLabs as the voice, everything your assistant says aloud goes there. With no such key saved, nothing does.
- The log keeps what you say or type to your assistant, word for word. It also keeps the start of each answer the AI writes in the chat, up to 400 letters and spaces. It can also hold parts of your tasks and notes, what your assistant searches for on the web and in the news, and names and numbers from WhatsApp if you use it. It can hold other private details too.
- The log is a file on this laptop. Your assistant does not send it anywhere.
- Look through the log, and the older logs beside it, before you give them to anyone. **Where your assistant keeps things** says where the log is.

## How to see it working

Open your assistant's page at `http://localhost:8340`. It works.

Open `http://127.0.0.1:8340`. It also works.

Try the same address from another computer on your network. It does not connect.

## If a good request is refused

Open your assistant's page at `http://localhost:8340` and try again. If it still fails, read **Problems and fixes**.
