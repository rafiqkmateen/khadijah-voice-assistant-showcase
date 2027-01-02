# In Theaters and Coming Soon

Purpose: show you what the two cinema cards show for the cinema you chose, and what to do when one cannot be read.
Version 1.1.1 (1.1.1: films already out, and what the key is for, 2026-12-30; 1.1.0: choosing what the cards show, 2026-12-24).

Two cards read the website of the cinema you picked at Setup: **In Theaters** (what is playing there) and **Coming Soon** (films that open soon). Setup lists real cinemas in your city from free map data and lets you pick one, or up to five together. Coming Soon also needs the cinema's coming-soon page address, which Setup asks for and you may skip.

## In Theaters

1. Click your city's section in the menu. The cinema cards are listed at the right. In a copy made by Setup, only the cards you ticked are there.
2. Click **In Theaters**.

**What you should see:** a card headed "In Theaters" with the cinema's name, then today's showings with their times by the cinema's own clock. If nothing plays today, the card shows the next day within a week that has showings. Links go only to the cinema's own website.

## Coming Soon

1. Click your city's section, then **Coming Soon**.
2. Wait. The first read can take up to two and a half minutes.

**What you should see:** the films coming soon, in the cinema site's own order, each with its date and a link to the cinema's film page. A film that is already out stays on the card for as long as the cinema keeps it on its own list; a Setup copy leaves it out.

## Choose what the cards show

Settings has a part called **Films and local news**, on the step **Your city**. Setup has it too, once your assistant is installed. You can leave all of it as it is.

| Choice | What it does |
|---|---|
| **City record** | Tells your assistant how to read one cinema's website and part of the local news. With "Not chosen", the record for your cinema's website is used, if there is one. |
| **Translate the films** | On: titles and stories in English, on both cards. Off: the website's own words. When a city record is in use and your first language is the website's own, films are not translated. |
| **Which showings** | One of the kinds this cinema has, such as subtitled or dubbed, or every showing. In Theaters only. |
| **Only showings between** | A start time, an end time or both, by the cinema's own clock. In Theaters only. An empty box means no limit. |

Then save. The change counts after your assistant has started again.

- Without a city record for your cinema the last three are grey. The times you saved are kept, and count again when your cinema has a record. So is the kind of showing, unless the page tells you before you save that it goes.
- If you turned translation off, films stay untranslated, also without a city record. You can turn it on again once a city record is in use.
- An amber line at the top of a card means that a saved choice cannot be used, so the usual one is. The line says which. Set it again in Settings. If it is grey there, it cannot be set for now, and the usual one stays in use.
- A card that says the city record is for another site opens no page. In Settings, pick another city record, or "Not chosen".

## Good to know

- The pages are read without AI; the AI only translates the films. In a Setup copy without an Anthropic key, only pages that carry their showtimes as structured data can be read; with a key, the page text is read too. See **Add, change or remove a key**.
- When a page cannot be read or lists no films, the card says so in plain words. It never guesses.
- Sometimes the cinema's site asks for a robot check, to make sure a person is there. Your assistant then opens a browser window on your screen and asks you to click the check in it. It waits up to 5 minutes, goes on reading when you have passed the check, and closes the window by itself. If you do not pass it, the card says that the site is asking for a robot check. Your assistant never answers the check itself.
- The cards never ask for a key. In a Setup copy one may say it needs a key to read a page, as the free map data lists few cinema web addresses.
- If no cinema is set up, the cards say what is missing.

If a card is empty or shows an error, see **Problems and fixes**.
