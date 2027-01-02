# Spoken commands

Purpose: show you the short phrases your assistant answers at once, without thinking, and what to do when one does not work.
Owner: the owner. Version 0.7.8 (0.7.8: the answer is spoken with Voice ticked, 2027-01-01; 0.7.7: when answers are spoken, and the time limit on "restart Claude", 2027-01-01; 0.7.6: the time, "remind me to", "put ... on my list" and the portfolio check listed, 2026-12-30; 0.7.5: "right now" and "instead" after a request to change the AI, 2026-12-25; 0.7.4: Claude Opus can be picked by name, CL-387, 2026-12-24; 0.7.3: which installs take "switch to Claude", 2026-12-22; 0.7.2: the switch phrases for all the AI models, CL-383, 2026-12-14; 0.7.1: the battery answer says each connected device's percentage, CL-357, 2026-12-07; 0.7.0: "system status" and questions about one part, CL-356, 2026-12-07; 0.6.0: the place-opening phrases, 2026-11-25; 0.5.2: what your assistant says when it hears a switch request wrong, 2026-11-25; 0.5.1: "rotate the satellites" now gets "There is nothing to rotate on The City.", 2026-11-16; 0.5.0: written for The City, your assistant's new home screen: its answer is written, the event line, the satellites phrase is gone, 2026-11-16; 0.4.1: the count also names each group, 2026-11-12; 0.4.0: the feature-count phrase, 2026-11-12; 0.3.0: three new phrases, 2026-11-09; 0.2.0: agreed by the owner 2026-11-03, with a line added for the missing Anthropic key; 0.1.3: your assistant names five or six things, a different handful each time, CL-048, 2026-11-03). Date: 2027-01-01.

A few phrases are answered right away. Your assistant does not ask the AI for these, so they are fast and they cost nothing. You can say them with the microphone or type them in the message box. Typing works the same.

Your assistant's answers are written just above the message box, and spoken too when Voice is ticked. To see what your assistant did, watch the screen change, or watch the event line at the lower left.

## Before you start

- For the "open" commands, the setting `nodes` in your settings file must be `true`. When your ticks for single cards are saved, they decide which cards open by name; with none saved, the groups under `features` decide. See **Settings you can change**.
- You may start with "please", or with "can you", "could you" or "would you". You may end with "for me", "please" or "now". To change the AI you may also end with "right now" or "instead". "Remember that" must be the first words you say, with nothing before it.

## The phrases

| Say | What your assistant does |
|---|---|
| "switch to Sonnet", "switch to Opus", "switch to Haiku", "switch to Claude", "switch to Gemini", "switch to ChatGPT", "switch to Grok", "switch to DeepSeek" or "switch to Muse" | Changes the AI your assistant uses. Your assistant says "Switched to Sonnet." and so on. In an assistant installed by Setup, "switch to Claude" picks Haiku, and your assistant says "Switched to Haiku."; any other tells you which models it has. Opus is used only when you ask for it by name. Gemini, ChatGPT, Grok, DeepSeek and Muse each need their own key. If your assistant hears the request wrong, it may tell you what to say instead. |
| "which model" | Tells you which AI is in use, and whether automatic switching is on. |
| "model routing on" or "model routing off" | Turns the automatic move to Sonnet for hard questions on or off. |
| "which version" | Tells you your assistant's version number. |
| "what time is it" | Tells you the time, on the clock you chose. |
| "how many features do you have" | Tells you how many features your assistant has, then how many are in each group, counted from the list of everything it can do. |
| "system status" | Tells you how your assistant's server, WhatsApp bridge, voice, debug Chrome and Bluetooth batteries are doing, from its live health check. It reads the batteries again when you ask. It says the percentage of each connected device that reports one, and names the low ones. |
| "is your WhatsApp bridge up?" | Tells you about that one part. The same works for its server, voice, debug Chrome and batteries. For the batteries it says each percentage. |
| "remember that ..." | Saves a note. See **Your notes**. |
| "open Calendar", "go to Tasks", "show me WhatsApp" | Opens that card. Your assistant says "Opening Calendar." |
| "open Network Doctor" | Moves the screen to the place that holds it and opens its card. |
| "open AI" or "open the AI section" | Opens the AI place, which holds Claude Usage and Gemini Usage, the ones you chose. "open the Claude section" opens it too. Words that only contain the letters "ai", such as email or rain, never open it. |
| "open Drone Ops and Editing" | Opens the Drone Ops & Editing place. "open Drone" and "open the Drone section" open it too. Only if you chose one of its parts at Setup. |
| "open Gemini Usage" | Moves the screen to the AI place and opens the Gemini Usage card. It never opens Claude Usage. |
| "reverse engineer" and a website address, program or app name | Reads it with the Reverse Engineer. See **The machine and creative parts**. |
| "flush system resources", then "go" | Lists what your assistant would close, then closes it after you say go and press Yes when Windows asks. |
| "restart Claude", then "go" | Asks first. Say "go" within 60 seconds, and it closes every Claude window and opens the app again. |
| "open Claude" | Opens the Claude website in your browser, not the AI place. "open Anthropic console" opens the console. |
| "portfolio status this week" or "check my portfolio for three days" | Shows your portfolio report on the screen (a Setup copy checks Webull only). This one takes longer. Say a time longer than today, or your assistant asks for one. Only when the `money` group under `features` is on. |
| "add task buy milk", "remind me to call the bank" or "put milk on my list" | Adds a task. "Remind me to" only puts it on the list; no reminder sounds later. |
| "change task 2 to buy bread" | Changes task number 2. |
| "delete task 2" | Deletes it. Your assistant says "Say undo that to bring it back." |
| "undo that" | Brings back the last task you deleted by command, if it was in the last 10 minutes. |

You can name a task by its number, as the Tasks screen counts them from 1, or by some of its words. Calendar events in the list are not counted.

Say "can you add a task" and your assistant asks "What is the task?". The next thing you say is the answer. Say "cancel" or "never mind" to drop the question. Your assistant forgets an unanswered question after two minutes.

## Asking your calendar

Ask in your own words, for example "what is on my calendar this week". This one is not instant. Your assistant asks the AI to read your real calendar, then tells you what it found. It needs the calendar address. See **Add, change or remove a key**.

## Asking what your assistant can do

Say or type "what can you do". This one is not instant either. Your assistant asks the AI, which names five or six things it can do, a different handful each time, and says there is much more. Your assistant does not search the web for it.

## When your assistant is not sure what you meant

If you say a node's name a little wrong, your assistant opens it. If the name is too far off to open, but close to one node, your assistant asks "Did you mean Network Doctor?". You can answer:

- "yes", when your assistant named one node.
- The name, or part of it.
- "the second one" or "the last one", when your assistant named more than one.
- "no" or "never mind". Your assistant says "Understood" and drops it.

Your assistant waits two minutes for your answer. After that, your next words are a normal message.

## What you should see

- With Voice ticked, your assistant speaks the answer at once. There is no pause where your assistant is thinking.
- After a task command the event line at the lower left says "Tasks updated". It does not repeat what you said.

## If it did not work

- **Your assistant answered with the AI instead** (a reply that says it can only open a website). The words were not matched. Read the server log's line that starts with `Heard:` to see what your assistant heard. Check that `nodes` is `true` in your settings file (see **Settings you can change**) and restart your assistant.
- **"Only Haiku, Sonnet, Opus, Gemini, ChatGPT, Grok, DeepSeek and Muse are available."** You named another AI, or an older version such as "Opus 4". Say the name alone, as in "switch to Opus": you get the newest one. "Claude Opus" and "use Opus for this one" work too, and your assistant stays on that model until you change it or say nothing for about 5 minutes; then it goes back to the usual one.
- **"Claude is not set up yet. It needs an Anthropic key."** You asked for Sonnet, Opus or Haiku and no Anthropic key is saved. Save one. See **Add, change or remove a key**.
- **"Gemini is not set up yet."** Save a Gemini key. See **Add, change or remove a key**.
- **"ChatGPT is not set up yet. It needs an OpenAI key."** The same for Grok (an xAI key), DeepSeek (a DeepSeek key) and Muse (a Meta key). Save that key. See **Add, change or remove a key**.
- **"Looking at the screen needs a Claude key."** You asked your assistant to look at your screen and no Anthropic key is saved. Only Claude reads pictures. Save one.
- **"Tasks are switched off."** Tasks was left off at Setup, or the tasks folder is not set. See **Tasks and calendar**.

More help is in **Problems and fixes**.
