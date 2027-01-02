# Google News

Purpose: show you how to read Google News stories on your assistant's Google screen and how to change what you follow.
Owner: the owner. Version 0.4.5 (0.4.5: how a new copy gets its list of what you follow, 2027-01-01; 0.4.4: what For you lists, 2026-12-30; 0.4.3: an out-of-date sentence taken out, 2026-11-26; 0.4.2: how you reach the card in The City, your assistant's new home screen; the old menu picture taken out, 2026-11-16; 0.4.1: Following tabs corrected, 2026-11-05; 0.4.0: agreed by the owner 2026-11-03; 0.3.0: more pictures added 2026-11-02). Date: 2027-01-01.

The Google News card shows today's stories from Google News. It only reads. It signs in to nothing. It needs no key.

## Read the news

1. Click **Google** in the menu. It is there when you ticked Google News at Setup or in Settings. The picture changes to that place's own loop, and its one card, **Google News**, is listed at the right.
2. Click **Google News**. You can also click **Google News** on Home, or say "open Google News".

**What you should see:** a card with three tabs at the top: **Home**, **For you** and **Following**. Under them are nine sections: U.S., World, Local, Business, Technology, Entertainment, Sports, Science and Health.

- **Home** shows "Top stories". Each story has a headline, its source, how long ago it came out, and a few related headlines from other papers. "See more headlines & perspectives" shows the rest.
- **For you** shows "From your topics": the stories of all the topics and places you follow in one list, newest first, up to 16, each with its topic's name above it.
- **Following** has three tabs. **Topics & sources** lists what you follow in three groups: Topics, Local and Sources. **Saved searches** lists your searches. **Saved stories** only says they stay in your Google account.

## What you follow

Your list is in one file, `data\google-news-follow.json`. Your assistant reads it each time you open the card, so a change shows at once. Git does not keep it.

A new copy of your assistant has no such file yet, and **Following** is empty. To get one, open your settings file (see **Settings you can change**). Under `google_news`, set `enabled` to `true` and fill in the lists you want: `topics`, `local`, `sources` (each with a name and a web site) and `searches`. Save it and restart your assistant: it makes the file from those lists.

To follow something else later, open the file in Notepad. Each topic has a name and, if you have one, an id from the end of a `news.google.com/topics/` address. A topic with a name and no id is searched by its name. Save the file.

At each start your assistant makes the file again from your settings file only when it is missing or when you changed the lists there. While `enabled` is `false`, it leaves the file alone.

## Good to know

- Google answers are kept five minutes. Opening a story again right away shows the same list.
- A story's headline links to the real article.
- If one topic has no stories, the others still show.

If the card is empty, see **Problems and fixes**.
