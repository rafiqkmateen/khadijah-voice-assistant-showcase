# Sports teams

Purpose: show you what the sports card shows for the teams you chose, and when a team appears.
Version 1.1.3 (1.1.3: when the card is left out after the typed Setup, 2027-01-01; 1.1.2: what a card with no teams says in a copy made by Setup, 2027-01-01; 1.1.1: the card's name, and a card with no teams, 2026-12-30; 1.1.0: the scores come from Highlightly with your own free key, one team in each league, setup 1.0.11).

The sports card follows the teams you picked at Setup: one team in each league, up to six leagues. The games, scores and tables come from Highlightly, a sports data service, with your own free key from highlightly.net. Its free plan allows 100 requests a day. Setup or Settings adds the key, on the Connect step under Sports Teams; it is kept in Windows' password safe like your other keys and goes only to Highlightly. You can change the teams in Settings.

NFL, MLB, NBA and NHL teams come from a list built into the app, so Setup lists them without the key. The WNBA and soccer teams are listed from the league's current table, which needs the key.

## Read it

1. Click the section that holds your sports card in the menu. You can also click it on Home.
2. Click **<your name for the card> Sports Teams**. The name is your answer to what the sports card should be called; if it already says "sport", nothing is added to it. With no answer the card is called **Sports Teams**.

**What you should see:** one block for each team that is in play. Each block has:

- **Last:** the last game, with the score and W, L or T, or the live score while a game is on.
- **Next:** the next game, with its date and local start time.
- **The standings:** the team's division for NFL, MLB, NBA and NHL, its conference for the WNBA and MLS, and the whole table for the European leagues, with your team's row highlighted.

**When a team shows.** A team shows only while a game is on, or while its next game is within 14 days. Past results alone never keep a team on the card. In the off season a team is hidden, and it comes back when its next game is close.

## Good to know

- Without the key, the card says the sports key is not added. Open Settings to add it.
- If Highlightly refuses the key, the card says so, and nothing more is sent until a new key is saved in Settings.
- Every answer is saved on this computer and every request is counted, also the ones Setup sends for its team lists. The card sends at most 90 a day, which leaves room under the free plan's 100. The count starts again at midnight UTC.
- When the day's requests are used up, or for an hour after Highlightly says its limit is near, the card shows what it saved, with one line saying that newer scores wait for the day's free requests to come back. A team with nothing saved says "Schedule unavailable."
- A request that fails is not sent again for 5 minutes. A request that never reached Highlightly, for example with no internet, is not counted.
- A live score saved a while ago says when it was saved, so an old score is never shown as live.
- If one team cannot be read, the others still show, and its block says so.
- A team picked at an earlier setup, before the scores came from Highlightly, is found again by its name the next time you open the sports question in Settings. One that cannot be found shows a line on the card saying to pick it again in Settings; until then it stays saved.
- If you picked no teams, the card says so and shows nothing else. In a copy made by Setup, a card you ticked on the setup page stays and tells you what it still needs; after the typed Setup it may be left out until you pick a team.

If the card is empty or shows an error, see **Problems and fixes**.
