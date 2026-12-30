# Khadijah

A voice assistant for one Windows laptop, built from scratch. You talk to her, and she answers in
a voice, shows what she is doing on a screen in your browser, and runs a set of cards: a calendar,
tasks, WhatsApp, news, a market view, a drone mission planner and a video-editing helper.

Khadijah is designed and directed by Rafiq, built with Claude.

## Watch the demo

[![Khadijah demo video](https://img.youtube.com/vi/nnUDRgRcPVg/maxresdefault.jpg)](https://youtu.be/nnUDRgRcPVg)

About six and a half minutes: she answers in English, Spanish and Portuguese, reads the weather,
calendar and tasks, checks the internet connection and takes a website apart. The Spanish and
Portuguese parts have English subtitles.

This is a showcase copy. It is for reading. See the licence: you may look, but you may not copy
or reuse it.

## What is here

- **The program.** A Python server, a web page, and a WhatsApp bridge written in JavaScript.
- **The guide** (`docs/guide`). Written for the person who uses her, in plain English.
- **Problems and fixes** (`docs/troubleshooting`). Starts from what you see on the screen.
- **The Developer Guide** (`docs/developer-guide`). How each part works, for whoever builds on her.
## What is not here

Her face, her voice, the keys that connect her to other services, the tests, and the owner's
personal settings and files are not part of this copy. The program will not run fully without
them.

## How she is built

- One owner, one laptop. She listens on the laptop only and refuses requests from other pages.
- She never places a trade, never buys anything, and never stores a website password.
- Requirements are written first, each with a test, and nothing is called done until its test has
  run. The standards followed include ISO/IEC/IEEE 12207, 29148, 42010, 25010 and 29119, the
  Python style guides PEP 8 and PEP 257, Semantic Versioning, Keep a Changelog and Conventional
  Commits.
