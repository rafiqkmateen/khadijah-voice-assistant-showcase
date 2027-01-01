### 9 The live link

Purpose: how the page and the server stay in touch, what the page can send, and what she does with each message.
Owner: the owner. Version 0.5.5 (0.5.4 and 0.5.5: a page that leaves gives up its place also while she is busy with it, what happens to what a closed page had sent, and the first moment of a reply; need_you also tells of a WhatsApp leftover file, 2026-12-26; 0.5.3: which page is the newer one, 2026-12-26; 0.5.2: the unused "rotate satellites" message is gone, CL-290, 2026-12-08; 0.5.1: the "rotate satellites" reply is named, 2026-11-16; 0.5.0: which part of The City opens the link and sends each message, 2026-11-16; 0.4.1: earlier-app wording removed, 2026-11-12; 0.4.0: the need_you notice added, CL-080, 2026-11-09; 0.3.1: update notice added, send order corrected; 0.3.0 agreed by the owner 2026-11-03). Date: 2026-12-26. The code is `routes\ws.py`; its tests are `tests\test_ws.py` and `tests\test_ws_page_leaves.py`, which pass. The server was run for real on 2026-11-01 and a test client used the live link: the `hello`, one reply and `done` arrived; the rest is covered by the tests only.

**What it is.** One WebSocket at `/ws`. Every spoken or typed line goes up it, and every reply comes back down it. In The City the chat bridge (`frontend\city\bridge-chat.js`) opens it, last, once every other bridge is listening, and it is the only part of the page that may open it (page 11.1).

**Who may connect.** Only the page at `http://localhost:8340` (or `http://127.0.0.1:8340`). A page from anywhere else is closed with code 1008 before it is accepted and never hears a word (`ws_origin_allowed()`, guide 19.34).

**One page at a time.** The newest page wins. When a second page opens, the first is sent `{"type": "replaced"}`, its reply is cancelled and its link is closed with code 4000. The server prints (to `logs\assistant_server.log`) `Session replaced`. A replaced page never clears the newer page's place.

**Which page is the newer one.** The page says when it was opened: the chat bridge opens `/ws?opened=<milliseconds>`, the same number on every retry. After a restart every open tab reconnects, in any order. A page older than the one she is linked to is itself sent `replaced` and closed with code 4000, before any `hello`; the newer page and its reply are left alone, and the server prints `Older page refused: a newer one is open`. The same time wins, so a page can always take its own place back. When either page gives no time, or one she cannot read, or the linked page's time is ahead of the clock, the last to connect wins. A page that reloads itself after a restart keeps its time across that one reload (`keepOpened()`, in the tab's own storage, good for 30 seconds: `OPENED_KEPT_MS`); a reload by hand (F5) makes it a new page. A page that leaves gives up its place as soon as the server hears that it has gone, also while she is still busy with that page's last message (stopping a reply, or sending a WhatsApp message): `read_page()` reads the link all the time, beside that work. An older page that reconnects then gets her. Messages the page had already sent are still carried out, in order: a WhatsApp reply goes out, a note or a task is saved. But an answer still being made is dropped when its page leaves, also while she is busy with a WhatsApp message, because nobody is there to hear it. A question that was still waiting then is not sent to an AI at all (`_page_left()` in `services\chat.py`), and any other reply begun for a page that has left is stopped after its first moment (`FIRST_MOMENT_SECONDS`), before its next message is handled. A new page that opens while she is already stopping a reply of the older one (ending the portfolio script can take seconds) is greeted at once; that stop still runs to its end. The page's late list of nodes is left out when another page has her by then. A page that is already paused stays paused until it is reloaded (F5).

**What the server sends first.** A `hello` with her name, the Google News account number if one is set, how this laptop writes dates (`date_order`: `mdy`, `dmy` or `ymd`, from guide 19.60) and the model badge. Then the tasks and the agenda (guide 11.6), any WhatsApp messages held while no page was open (in order), and an update notice (`patch_notice`) if one ended while no page was open.

**What the page can send.**

| `type` | What she does |
|---|---|
| none, with `text` | Treats it as speech: any reply still being made is cancelled and the line goes to the chat flow. An empty line is ignored. |
| `cancel` | Cancels the reply with that `id`, or the current one if none is named. A reply that has only just begun first gets 0.05 seconds after its first step (`FIRST_MOMENT_SECONDS`), also when a new line or a leaving page ends it, so that a note or a task he typed is saved before he does the next thing. |
| `nodes` | Replaces her list of the nodes and sections on screen, so she can open one by voice. A link whose address cannot be opened is sent with `voice` false, so she does not say she is opening it. |
| `wa_reply` | A typed reply to a WhatsApp chat: `wa_send` sends it to that chat only, and the page is told `wa_sent` with `ok` and the chat. No model is used (page 14.4). |
| `announce` | Says "<node name> activated." and closes the reply. No model is used. |
| `narrate` | Says the page's short line about what is on screen (spaces collapsed, cut to 160 characters), then closes the reply. No model is used. |

In The City, the chat bridge sends the typed and spoken lines, `cancel`, `nodes` (The City's node list and sections, as the link opens), `announce` and `narrate`. The WhatsApp bridge sends `wa_reply` (`frontend\city\bridge-whatsapp.js`).

A frame that is not JSON is dropped and the page stays connected. A frame that is JSON but not an object is ignored.

**A site is waiting for him.** `need_you` {site, spoken, detail} is sent when a read met a robot check and a browser window has just been opened on the screen for it (guide 13.8, `services\robot_check.py`). The page logs the first line of `detail` and says `spoken` as soon as she is quiet, retrying for about a minute; it sends nothing back. The same frame, with the site "WhatsApp", tells him once that a leftover file keeps a WhatsApp list from being saved (`services\wa_leftovers.py`, page 14.4); no window is opened for that one. It also carries `whole: true`, and the page then wraps the line instead of cutting it off; with WhatsApp or Calendar open only while it is the newest line (page 11.2). In The City this is `frontend\city\bridge-frame.js` (page 11.2). A page loads its code when it opens, so a page that was open before an update needs a reload; The City reloads itself after a restart.

**Also handled.** `face_wanted` and `face_stop` belong to her live face (guide 11.19). `patch_notice_seen` is the page saying it showed the update notice, so it is not sent again; in The City the frame bridge sends it.

**`market_rendered`** (phase 8) is the page saying the portfolio report is on screen. It releases the spoken check that waits to say its closing line, and it never reaches the model (guide 13.1). In The City her card code (`showMarketReport` in `frontend\city\home\parts\cards-market.js`) sends it through the chat bridge (`frontend\city\home\her-seams.js`).

**When the page leaves.** Its unfinished reply is cancelled and its conversation is forgotten. Nothing is kept between page loads.

**Check it worked.** Run `cd $env:USERPROFILE\projects\khadijah; .venv\Scripts\python.exe -m pytest tests\test_ws.py`. All tests pass.

**If it didn't.** Search `troubleshooting.md` for "Refused WebSocket" or "Session replaced".

## Known gaps

- Only the hello, one question and its reply were watched in a running server.
- The sixteen-message limit on what the model is sent is part of the chat flow and is documented with it.
