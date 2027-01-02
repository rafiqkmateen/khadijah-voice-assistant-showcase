# Words used here

Purpose: explain the words this guide uses, in plain terms.
Owner: the owner. Version 0.2.4 (0.2.4: which AI answers first, and the face in both kinds of copy, 2027-01-01; 0.2.3: which AI answers with no Anthropic key, 2026-12-30; 0.2.2: Claude Opus can be picked by name, CL-387, 2026-12-24; 0.2.1: a place name brought up to date and an out-of-date row taken out, 2026-11-26; 0.2.0: words for The City, your assistant's new home screen, 2026-11-16; 0.1.0: agreed by the owner, 2026-11-02). Date: 2027-01-01.

| Word | What it means |
|---|---|
| **The server** | The program that does all the work behind your assistant's page. It runs out of sight, in a window that is hidden on purpose. |
| **The page** | What you see in the browser you picked at Setup, or else in Chrome. It shows your assistant and talks to the server. |
| **The City** | Your assistant's screen: a moving picture for each part of it, made from your own videos and pictures (a part with none stays plain dark), with the menu, the strip, its pill, the event line and the message bar on top. |
| **The server log** | The file `logs\assistant_server.log`. It keeps what the server prints, so you can read it when something goes wrong. |
| **A key** | A long password that lets your assistant use an online service. See **Add, change or remove a key**. |
| **The credential store** | The place in Windows where keys are kept safe. |
| **Wake phrase** | "Hey" and your assistant's name. It tells your assistant you are talking to it. |
| **The model** | The AI that writes your assistant's answers. The AI you picked at Setup answers first, when its key is saved. With Claude, your assistant uses Haiku (the quick one) and Sonnet (the deeper one), and Opus only if you pick it. If the AI you picked at Setup has no key, your assistant starts on the first one that has, Claude first and Gemini next. You can switch to another at any time. Opus works with the same key as Haiku and Sonnet; each of the others needs its own. |
| **Think hard** | Say these words and that one answer goes to the deeper model. If you have picked Opus, it stays with Opus. |
| **Whisper** | The program that turns your speech into words. It runs on this laptop. |
| **A card** | One of your assistant's tools. On Home it is a name with a colored dot. Click it and its card opens. Older pages call it a node. |
| **A place** | A set of cards, such as Google or AI, shown on its own footage. Older pages call it a group. |
| **Your assistant's pill** | The rounded box in the upper right corner with your assistant's face, its name, its state and the AI in use. |
| **The event line** | The short list at the lower left of the newest things that happened, each with its time. |
| **The strip** | The bar across the top that shows the laptop's load. |
| **Narrate** | A switch. When it is on, your assistant says one short line when you open a part from the menu. |
| **The live face** | Your assistant's mouth following each word exactly. It is off for now, and a copy made by Setup does not include it. Without it, the full program shows a recorded face video, which moves only while it talks; a copy made by Setup shows your own photo, or the globe when you gave none. |
| **A port** | A number that tells the laptop which program a message is for. The page address ends in the port: `localhost:8340`. |
| **Localhost** | The name for "this laptop". |
| **The log** | The same file as the server log: a copy of everything the server printed. |
