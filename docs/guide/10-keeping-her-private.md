# Keeping your assistant private

Purpose: tell you what stops other people and other web pages from using your assistant, and how to see it working.
Owner: the owner. Version 0.1.2 (0.1.2: what the log keeps of your words and the answers, 2026-12-25; 0.1.1: a second tab now says it is paused, 2026-11-16; 0.1.0: agreed by the owner, 2026-11-02). Date: 2026-12-25.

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
- Your settings file, `data\config.json`, holds private details. Do not paste it into chats or emails.
- Your microphone is off every time the page opens. Only you turn it on.
- The log keeps what you say or type to your assistant, word for word. It also keeps the start of each answer the AI writes in the chat, up to 400 letters and spaces. It can also hold parts of your tasks and notes, what your assistant searches for on the web and in the news, and names and numbers from WhatsApp if you use it. It can hold other private details too.
- The log is a file on this laptop. Your assistant does not send it anywhere.
- Look through the log, and the older logs beside it, before you give them to anyone. **Where your assistant keeps things** says where the log is.

## How to see it working

Open your assistant's page at `http://localhost:8340`. It works.

Open `http://127.0.0.1:8340`. It also works.

Try the same address from another computer on your network. It does not connect.

## If a good request is refused

Open your assistant's page at `http://localhost:8340` and try again. If it still fails, read **Problems and fixes**.
