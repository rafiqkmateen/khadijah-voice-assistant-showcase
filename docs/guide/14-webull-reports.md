# Webull reports

Purpose: show you how to read your Webull accounts in the Financial Engines place, and what the IBKR Tracker, Claude Usage and Gemini Usage cards do.
Owner: the owner. Version 0.13.0 (0.13.0: a report with a part missing is read afresh, 2026-12-30. 0.12.3: the Restart Claude button needs Claude's desktop app and its restart script, not a saved key, 2026-12-24. 0.12.2: Claude Usage and Gemini Usage read the usage pages of Claude and Google and show your plan limits, and Gemini Usage may ask you to sign in, 2026-12-23. 0.12.1: the Restart Claude line says it also needs a saved Anthropic key, 2026-12-20. 0.12.0: no card reads an account page any more: IBKR Tracker is a plain link to Interactive Brokers' Client Portal, Stock Portfolio Status adds up your Webull accounts only, Claude Usage shows your assistant's own use and cost with a button to Claude's page, and the hidden-window sign-in is gone from this page, 2026-11-25; 0.11.0: Gemini Usage, and the Claude place is now called AI, 2026-11-25). Date: 2026-12-30.

Two reports read your Webull accounts: **Webull Main** and **Webull Crypto**. A third, **Stock Portfolio Status**, adds both up in one card, with your Interactive Brokers (IBKR) account (not in a copy made by Setup). They only read. Nothing on these screens can buy, sell, change or cancel anything.

**IBKR Tracker** shows a report of your Interactive Brokers (IBKR) account; a copy made by Setup does not read IBKR and shows no figures. **Claude Usage** and **Gemini Usage**, in the AI place, show what your assistant's own calls cost and how much of your plan is used. For the plan they read Claude's and Google's usage pages in a hidden browser, and Gemini Usage may ask you to sign in to Google.

## Before you start

Your Webull keys must be saved. They are saved once with the key steps in **Add, change or remove a key**. The two names are `webull_app_key` and `webull_app_secret`.

### Where the App Key and App Secret come from

You will not find them in the Webull phone app. They come from Webull's developer pages.

1. On Webull's developer pages, apply for OpenAPI access. OpenAPI is Webull's way for your own programs to read your accounts.
2. Wait for Webull to approve it.
3. Once it is approved, create an application there.
4. Copy the application's App Key and App Secret. Save each one with the key steps.

Only a US Webull account works. Your assistant's code talks to Webull's US address, `api.webull.com`, and to no other country's.

## Read a report

1. Click **Financial Engines** in the menu. The picture changes to that place's own loop, and a list of its cards opens at the right: the ones you chose of IBKR Tracker, Webull Main, Webull Crypto and Stock Portfolio Status.
2. Click **Webull Main** or **Webull Crypto**. You can also click its name on Home.
3. Wait. The card says "Checking your live portfolio... this can take up to a minute."

**What you should see:** a card titled "Portfolio Check (Webull Main)" or "(Webull Crypto)". It shows the balance of each account, then the positions in groups by how well they are doing: Strong, Holding, Weak and Critical. A position whose gain or loss cannot be worked out is in a fifth group, No data. An option that expires within seven days is marked EXPIRING.

## Stock Portfolio Status

Click **Stock Portfolio Status** for today, or say "portfolio status" with a longer time, such as "portfolio status this week". Without a time longer than today, your assistant asks you for one. It reads every Webull account, stocks and crypto, through the same Webull keys, and your Interactive Brokers (IBKR) account as IBKR Tracker does, and puts them in one card titled "Portfolio Check" with the time it covers. In a copy made by Setup the card is titled "Portfolio Check (every Webull account)", and a line at the top says that IBKR is not included.

## IBKR Tracker

Click **IBKR Tracker**. Your assistant asks Claude's website, in a hidden browser, for a summary of your IBKR account and shows the answer in the card. That browser must be signed in to Claude, and Claude must have its Interactive Brokers tools. A report less than 10 minutes old is shown again instead of asking anew. In a copy made by Setup nothing is read from IBKR, and the card shows no figures.

## Good to know

- The report is a live snapshot. It keeps no history.
- Click the same card again within five minutes and your assistant shows the saved report at once, unless a part of it said "data unavailable": then it reads again. After five minutes your assistant reads again.
- Only one report runs at a time. After one finishes, wait about twenty seconds before the next.
- A report that takes about three minutes is stopped and says it timed out.
- Account numbers are hidden. You see a label such as "Individual Cash", not the number.
- Webull Crypto shows only your crypto accounts. Webull Main shows the others.
- If one account cannot be read, the rest still show, with a note that says "Partial data".
- No browser is used for the Webull figures. The IBKR figures, in IBKR Tracker and Stock Portfolio Status, come through a hidden browser (not in a copy made by Setup).

## Claude Usage

1. Click **AI** in the menu, then **Claude Usage** in the list at the right. You can also click **Claude Usage** on Home.

**What you should see:**

- **Your assistant's own use:** what its own Claude calls cost and how many there were, counted on this computer from the day this was added (the card shows the date, such as "Claude since Nov 25, 2026"). An older total, from before that day, shows on its own line when there is one.
- **Plan limits:** how much of your Claude plan is used in the current session and this week, and when each starts again. Below them are your credits, what you spent this month, and the week's use by product.
- In a copy made by Setup, a **Restart Claude** button, when Claude's desktop app and its restart script are installed on this computer and you chose Claude Usage at setup. See **Restart Claude** in the machine parts page.

When you open the card and its numbers are 5 minutes old or more, your assistant reads Claude's own usage page in a hidden browser. This takes about a minute, and works only when that browser is signed in to Claude. The card does not ask you to sign in: it keeps showing the last numbers it saved, or says there is no usage data yet.

## Gemini Usage

Gemini Usage shows what your assistant's own Gemini calls cost, and how much of your Gemini plan is used, your phone and the Gemini website included. When you open the card and its plan numbers are 5 minutes old or more, it reads Google's usage page in a hidden browser. If Google asks you to sign in, a browser window opens on your screen and you sign in there yourself. The card also has a button to Google's own page.

1. Click **AI** in the menu, then **Gemini Usage** in the list at the right. You can also click **Gemini Usage** on Home, or say "open Gemini Usage".

**What you should see:**

- **Plan limits:** how much of your Gemini plan is used in the current session (5 hours) and this week, and when each starts again. A number that Google's page did not give reads "not set".
- **Your assistant's own use:** how many Gemini calls it made, the tokens in and out, and what they cost from its price list, counted from the same day as Claude's (the card shows the date).
- Two buttons. **Plan limits** opens Google's usage page (in Gemini, **Settings**, then **Usage Limits**) and **API usage** opens the usage page of Google AI Studio, where your API keys are counted. Each opens in a new tab, and only when you press it.

## What is not tried yet

- **Saying "portfolio status for this week".** The spoken check is built and tested, and it has not been tried by voice.
- **Stock Portfolio Status with both Webull accounts.** The combined card is built from the two Webull reports and, in the full program, the IBKR report (not in a copy made by Setup). It has not been tried on a real pair of accounts.

If a report says "data unavailable", see **Problems and fixes**.
