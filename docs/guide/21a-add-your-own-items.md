# Add your own items

Purpose: show you how to add your own item to your assistant's screen: a link of your own, or a card from your own tools folder.
Owner: the owner. Version 0.5.2 (0.5.2: adding a link when you have a personal folder, and city records when you put it back, 2027-01-01; 0.5.1: a link of your own also shows a section, 2027-01-01; 0.5.0: how to take your personal folder out before an update or an uninstall, 2027-01-01; 0.3.4: what a click says when a link cannot be opened, and how to put it right, 2026-12-27; 0.3.3: links Settings cannot show stay when you save, and where the settings file is, 2026-12-26; 0.3.2: joining marks in an address, an address your browser cannot read, and a name made only of signs, 2026-12-25; 0.3.1: how many letters of a badge fit its chip, 2026-12-26; 0.3.0: the screen draws your links and sections, and what shows a section is brought up to date, 2026-12-22; 0.2.0: the financial card example, 2026-12-21; 0.1.0: first written, not yet agreed, 2026-12-20). Date: 2027-01-01.

You can add two kinds of item of your own. A link is a name and a web address. A card comes from a small tool you keep in your own folder. A card can start a script of yours and show what it prints.

This page covers the link first, then the card. Then it says what shows or hides a card, and why a card may not be on the page.

## Add a link of your own

You type your own links at Setup, on the step **What it does**. Each ticked section there has two boxes and a button at its bottom.

1. In **Your own node: name**, type the name. A name can be up to 40 letters.
2. In **Web address it opens**, type the address, for example example.com. An address can be up to 300 letters.
3. Click **Add your own**.

**What you should see:** the name shows in the section with a **Remove** button. The count beside the section goes up by one.

A section holds 6 items at most, your own links included. When it is full, the boxes are greyed out.

How the address is cleaned:

- Hidden characters, and spaces at the ends, are taken out. A joining mark that some languages need stays part of the address.
- An address with no kind in front gets https:// added. So example.com becomes https://example.com.
- Only http and https addresses are taken.
- An address with a space in it, or with no dot in the site name, is refused.
- An address with a user name in it (an @ before the site name) is refused.
- An address your browser cannot read is refused. For example, one with a joining mark in the site name, in a place where no language uses it.

The screen leaves the signs `<`, `>`, `"` and the backtick out of a name. If nothing else is in the name, the screen shows the name of the site.

To make a section of your own:

1. Click **+ Add a section of your own**.
2. In **Name of your section**, type its name. A section name can be up to 19 letters.
3. Click **Add section**.
4. Add your links to it with the two boxes and the button, as above.

The name cannot be one a section already has. A section of your own with no link in it is not saved.

**In this version:** the same boxes are on Settings, where you can add and remove links and then save. If you made a personal folder (below), Settings has no boxes for adding a link: at most it lets you take one out. Add or correct a link in the settings file instead. Only a copy made by Setup shows links of your own on its screen. Your links are on the screen the next time the page loads: each in its section, after the program's own items, and your own sections after the others. Click a link and its page opens in a new browser tab. If the address of a link cannot be opened, a click says so. Remove the link on Settings, under **What it does**, and add it again with the right address. If Settings does not show it, or has no boxes for adding a link, correct it in the settings file.

**Links you wrote in the settings file yourself:** saving takes out only the links you removed on the page. Settings cannot show some links, for example http://localhost:8123, whose site name has no dot. Such a link stays in the file as you wrote it. The last page names it, says why, and says how to take it out.

**Where the settings file is:** it is `config.json`, in the `data` folder inside your assistant's folder. If you made a personal folder (below), it is in that folder instead. Open it in Notepad. **Settings you can change** says more about it. Your own links are under `own_nodes` and `own_sections`. Do not paste the file anywhere: it holds private details.

## Add a card of your own

A card of your own needs four things: your personal folder, a tools folder in it, a tool, and the tool's cards. The example below makes one card, **Garden Notes**. Its script prints a short garden report.

### Your personal folder

Your personal folder is a folder of your own, outside your assistant's folder. A small switch file in your assistant's folder points to it: personal.json, in the config folder. Without that file there is no personal folder, and no card of your own loads.

**Before you start:** while `personal.json` is there, Setup will not update your assistant and Windows will not uninstall it. Both say that the private folder is on, and nothing is changed. **Take your personal folder out**, below, says how to switch it off and on again.

To set it up, with your assistant stopped:

1. Make the folder, for example D:\My assistant files. Your assistant never makes it.
2. Copy config.json from your assistant's data folder into it. From now on your settings are read from there.
3. In your assistant's config folder, make the file personal.json. It holds one setting, `"personal_dir"`: the full path of your folder. In the file, write each backslash twice, as below.
4. Start your assistant.

```json
{"personal_dir": "D:\\My assistant files"}
```

**If it does not start:** open the server log (see **Why a card is not on the page**). A folder that is missing gives "the personal folder is missing". Settings not copied give "the settings are not in your folder yet", with where to copy them.

### Take your personal folder out

Do this before you update or uninstall your assistant. Nothing in your personal folder is deleted. If another tool made the folder for you, or the folder holds a file named `key-store.json`, do not follow these steps: use that tool's own way to take it out.

1. Stop your assistant.
2. In your assistant's `data` folder, rename `config.json` to `config-before.json`, if it is there. It is an old copy of your settings. If that name is taken, use another.
3. Copy `config.json` from your personal folder into the `data` folder. These are the settings you use now.
4. If your personal folder holds a folder named `city-records`, copy it into the `data` folder too.
5. Move `personal.json` out of your assistant's `config` folder and into your personal folder, so you still have it.

Now update or uninstall. Until you put the folder back, your assistant works without your own cards and tools.

To put it back after an update:

1. Stop your assistant.
2. In your personal folder, rename `config.json` to `config-before.json`. If that name is taken, use another.
3. Copy `config.json` from your assistant's `data` folder into your personal folder. It holds any change made since.
4. If the `data` folder holds a folder named `city-records`, copy it into your personal folder too, over the one there.
5. Move `personal.json` back into your assistant's `config` folder.
6. Start your assistant.

### The tools folder and tools.json

Inside your personal folder, make a folder called tools. The setting `custom_tools_dir` in your settings file can name another folder instead. It must be inside your personal folder. A folder outside it, or on a network drive, is refused. Left empty, the setting means tools.

The file `tools.json` in the tools folder lists your tools, in order, under "tools". Each tool is a folder of the same name inside the tools folder. A tool's name is letters, digits, dashes and underscores, and starts with a letter or a digit.

File: `tools\tools.json`

```json
{"tools": ["garden-notes"]}
```

### The tool's tool.py

Each tool needs a `tool.py` in its folder. Your assistant runs it once, when it starts.

- Near its top it says which tools interface it was built for: `TOOLS_INTERFACE = 1`. A tool built for another number is refused. With no number, 1 is taken.
- It may have a `setup(app)` part. Your assistant runs that part once, at start.
- In `setup(app)`, `card_runs.add` adds the script a report card starts. It takes an account name of your own, the script's full path, and how many seconds the script may run.
- The four account names the program has built in, `stock`, `crypto`, `ibkr` and `all`, cannot be added.

File: `tools\garden-notes\tool.py`

```python
"""Garden Notes: adds the script behind the Garden Notes card."""

import os

from market import card_runs

TOOLS_INTERFACE = 1


def setup(app):
    """Add the garden account: a click on its card starts garden_report.py."""
    here = os.path.dirname(os.path.abspath(__file__))
    card_runs.add("garden", os.path.join(here, "garden_report.py"), 30)
```

`card_runs.add` takes two more choices, both optional:

- `needs_file=` names a file of your own that the card needs. While that file is missing, the card is not on the page.
- `uses_chrome=True` starts the program's own hidden browser for reports, if it is not running, and keeps it open while your script runs. If it cannot be used, the card says why and your script is not started. Leave it out unless your script uses that browser.

### The cards in cards.json

A tool may hold a `cards.json` in its folder, with a "cards" list. Each card in it is a set of fields between { and }. Your assistant cleans each text: it takes out <, >, double quotes and backticks, turns & into "and", and joins spaces.

| Field | What it is | Limit |
|---|---|---|
| `id` | The card's own name inside the program. Each card needs a different one. | Needed. An id is up to 60 lower-case letters, digits and dashes, and starts with a letter or a digit. |
| `label` | The name shown on the card. | Needed. A label is up to 60 letters. |
| `section` | The section the card goes in: one of the section ids below. | Needed. |
| `type` | What a click does: `broker` or `claudereset` (below). | Needed. |
| `color` | The card's color: # and six digits or the letters a to f, such as #4da86a. | Anything else gives grey, #888888. |
| `val` | A whole number kept with the card, as the program's own cards have. The screen does not use it in this version. | A val is from 1 to 12. Anything else gives 6. |
| `excerpt` | A short description of the card. | An excerpt is up to 300 letters. |
| `wait` | The words on the card while its script runs. | A wait is up to 120 letters. Without it the card says "Checking your live portfolio... this can take up to a minute." |
| `logo` | The card's picture (see **The picture**). | A PNG file name. |
| `light` | true puts the picture on a light chip. Kept only with a good picture. | true or false. |
| `badge` | A short word shown in place of the picture when it cannot load. Kept only with a good picture. | A badge is up to 20 letters. Up to 5 letters read best. A word of up to 6 is shown whole, drawn smaller when it is wide; a longer one is cut to its first 3. |
| `account` | The account whose script a click starts: the name the tool gave `card_runs.add`. | An account is a lower-case word of up to 40 letters, digits, dashes and underscores, starting with a letter. |
| `after` | The id of a card on the page that this card comes after. | Without it, the card goes last in its section. |
| `links` | A list of card ids this card is linked with on the page. | Ids that are not on the page are left out. |

The section ids:

| Section id | The section on the page |
|---|---|
| `financial` | Financial Engines |
| `research` | Market Research |
| `system` | System Applications |
| `personal` | Personal Core |
| `claude` | AI |
| `google` | Google |
| (no id) | Your city's section: it takes no card of yours (see below) |
| `drone` | Drone Ops & Editing |

The two card types:

- A `broker` card asks for a report when you click it. Your assistant starts the script your tool added for the card's `account`, and shows what it prints in a wide card. A `broker` card needs an `account`. Without one, a click only says "The server does not know this node yet".
- A `claudereset` card opens the program's own panel that closes and reopens the Claude desktop app, after you click **Go**. It runs no script of yours and needs no `account`. Where the program cannot do that, the card shows a short note. Most owners never need this type.

File: `tools\garden-notes\cards.json`

```json
{
  "cards": [
    {
      "id": "garden-notes",
      "label": "Garden Notes",
      "section": "personal",
      "type": "broker",
      "account": "garden",
      "color": "#4da86a",
      "val": 6,
      "excerpt": "A short report on the garden beds, from my own script.",
      "wait": "Reading the garden notes...",
      "logo": "garden.png",
      "light": false,
      "badge": "GARDEN",
      "after": "",
      "links": []
    }
  ]
}
```

### The report script

A click on a `broker` card starts its script like this: the program's own Python, the script, the word today, then --account and the card's account. For Garden Notes that is garden_report.py today --account garden.

What the script must do, so the report is shown:

- End with exit code 0. Any other code shows "The portfolio check didn't work."
- Finish within the seconds the tool gave. If not, the card says "The portfolio check timed out."
- Print at least 40 characters, with at least one digit in them. The program counts after it has cleaned the text, and tags and spaces count.
- Not start its first line with an error word, such as "Error:", "Traceback", "Failed to" or "Timed out". Then the report counts as failed.

A report that counts as failed shows the first line your script printed, then "If this keeps happening, the site may need you to sign in again." That hint is the program's own. It does not mean your script reads a site.

What the script may print:

- Plain text. It is shown as it is.
- Simple HTML: headings, paragraphs, lists, tables and a style part. Scripts, forms and pictures are taken out, and a link shows as plain text.
- Lines that start with [Assistant] are left out of the report.
- A long word mixing letters and digits, such as an account number, is shown as the word account.

A good report is kept for 300 seconds. A click within that time shows it again without running the script. Only one report runs at a time, and a new one waits 20 seconds after the last.

File: `tools\garden-notes\garden_report.py`

```python
"""Garden Notes report: prints a short report the Garden Notes card shows."""

import sys


def main():
    """Print a one-section report and end with exit code 0."""
    timeframe = sys.argv[1] if len(sys.argv) > 1 else "today"
    print("<h3>Garden Notes</h3>")
    print(f"<p>Report for {timeframe}.</p>")
    print("<ul><li>Beds watered: 3 of 4</li><li>Rain this week: 2 days</li></ul>")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

### The picture

The picture must be a PNG, named by its plain file name in `logo`, and kept in the tool's own folder. A file name with a folder in it, or a file that is not a real PNG, gives no picture. For the example, put garden.png in the garden-notes folder. Without a picture the card still shows.

### The restart that loads it

Your assistant loads your tools when it starts. So after you add or change a tool, restart your assistant: click the **RESTART** button beside the message bar (its label ends with your assistant's name), then click **OK**. See **Start here**.

**What you should see:** after the restart, **Garden Notes** is in Personal Core. On an assistant made by Setup, Personal Core is there only when you ticked your sports teams or put a link of your own in it; without either, set `section` to a section that is in your menu. Click it. The card says "Reading the garden notes..." and then shows the report.

### A financial card of your own

This example makes a card in Financial Engines called **My Broker**. Brokers differ, so no one script can read them all. The card is made like Garden Notes. The script that reads your broker is yours, and you can ask your own AI tool to write it.

On an assistant made by Setup, Financial Engines is on only when one of the program's own items there is ticked, at Setup or Settings. If none of them suits you, set `section` in the card below to a section that is in your menu, for example `system`.

In your tools folder, make a folder called my-broker and add its name to `tools.json`. If you did not make Garden Notes, list only my-broker.

File: `tools\tools.json`

```json
{"tools": ["garden-notes", "my-broker"]}
```

File: `tools\my-broker\tool.py`

```python
"""My Broker: adds the script behind the My Broker card."""

import os

from market import card_runs

TOOLS_INTERFACE = 1


def setup(app):
    """Add the broker account: a click on its card starts broker_report.py."""
    here = os.path.dirname(os.path.abspath(__file__))
    card_runs.add("mybroker", os.path.join(here, "broker_report.py"), 60)
```

File: `tools\my-broker\cards.json`

```json
{
  "cards": [
    {
      "id": "my-broker",
      "label": "My Broker",
      "section": "financial",
      "type": "broker",
      "account": "mybroker",
      "color": "#4a90d9",
      "excerpt": "My balance and positions, read by my own script.",
      "wait": "Reading my broker..."
    }
  ]
}
```

This script is a stand-in. It prints made-up figures, so you can see the card work before your own script is ready.

File: `tools\my-broker\broker_report.py`

```python
"""My Broker report: a stand-in that prints made-up figures."""

import sys


def main():
    """Print a short table of made-up figures and end with exit code 0."""
    print("<h3>My Broker</h3>")
    print("<p>Made-up figures. Your own script goes here.</p>")
    print("<table><tr><th>Item</th><th>Value</th></tr>")
    print("<tr><td>Cash</td><td>1000</td></tr>")
    print("<tr><td>Positions</td><td>2</td></tr></table>")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

Restart your assistant. **What you should see:** **My Broker** is in Financial Engines (or in the section you moved it to). Click it, and it shows the made-up figures.

**Ask your own AI tool.** Give it the request below, with your broker's name in place of the words in brackets.

```text
Write broker_report.py, a Python script that reads my account at [my broker]
and prints a short report of my balance and positions.
It is started as: python broker_report.py today --account mybroker
It must end with exit code 0 when it worked, and finish within 60 seconds.
It must print at least 40 characters with at least one number in them,
as plain text or simple HTML (headings, paragraphs, lists and tables).
Its first line must not start with an error word, such as
Error:, Traceback, Failed to or Timed out.
It must only read. It must never place, change or cancel an order,
and never move money.
Use my broker's own official way to read an account. Read my sign-in key from
a file in the script's folder. Never put the key in the script, and never print it.
Never print my account number. If you need it, read it from the key file.
My assistant runs the script with its own Python, in the .venv folder inside my
assistant's folder. Use only what comes with Python where you can. If something
else must be installed, tell me first, and tell me how to install it there.
It runs with no window, so never ask for input, open a window or a sign-in page.
It is started from another folder, so find your files from the script's own path.
```

Do not paste your password, your key or your account number into the AI tool. If your broker offers a key that can only read, use that one. Then put the new script in place of the stand-in, restart your assistant, and click the card again.

## What shows or hides a card

- **Your picks at Setup.** On an assistant made by Setup, every section but your city's is on only when your picks switch it on: at least one of its items ticked at Setup or Settings, or a link of your own in it. Personal Core's one item is your sports teams. After the typed Setup, System Applications is always on. A card of yours never switches a section on. A card in a section that is off is not shown.
- **Your city's section takes no card of yours on an assistant made by Setup.** A card there is not shown, with no warning. Use another section.
- **A full section.** On an assistant made by Setup a section shows six items, the program's own and your cards first, then your links. What comes after the sixth is not shown.
- **Financial Engines switched off.** A money card is hidden while Financial Engines is off. A money card is one in `financial` with an `account`, or one naming a built-in account.
- **A needed file.** A card whose tool named a `needs_file=` is hidden while that file is missing.
- **An account no tool runs.** A card naming an `account` that no tool added is hidden.
- **The program's own presence checks.** These, in `services\node_ready.py`, look at the program's own items by their `id`. A card of yours is hidden with them only if it takes one of their ids. Give your cards ids of your own, and use `needs_file=` for a file your card needs.

## Why a card is not on the page

Your assistant writes its warnings about your tools and cards to the server log, `logs\assistant_server.log` in your assistant's folder. A tool's warning starts with "Tool" and its name. Find the words below in the log, then do what the line says. Fix the file, then restart your assistant.

- `it is not a {...} card`: an entry in the "cards" list is not a set of fields between { and }. Write it as one.
- `its id is not lower-case letters, digits and dashes`: give the card an id of up to 60 lower-case letters, digits and dashes.
- `its type is not one of broker, claudereset`: set `type` to one of those two words.
- `its section is not a plain section id`: set `section` to one of the section ids above.
- `it has no label`: give the card a `label`.
- `its account is not a lower-case word`: write the `account` in lower case, starting with a letter.
- `another card already has its id`: give each card a different `id`.
- `cards.json cannot be read`: the file is not good JSON. Check its commas, quotes and brackets.
- `cards.json has no "cards" list`: put the cards in a list under "cards", as in the example.
- `does not compile`: a Python file in the tool's folder has a mistake. That tool's cards and its copies of program files are not used until it is fixed.
- `has no tool.py`: the tool listed in `tools.json` has no `tool.py` in its folder. Check the folder's name.
- `built for tools-interface`: the tool was built for another tools interface. Set `TOOLS_INTERFACE = 1` if it fits this one.
- `did not load`: running the tool's `tool.py` failed. The line names the error.
- `its setup failed`: the tool's `setup(app)` part failed. The line names the error. A built-in account name is one cause.
- `no tool runs it`: no tool added the card's `account`. This one is not in the log: the card is just left out. Check the name in `card_runs.add` and in the card.
- `is missing`: the file the tool named with `needs_file=` is not there. This one is not in the log either. Put the file in place.
- `Financial Engines is switched off`: the card is a money card. This one is not in the log either. Switch Financial Engines on, or use another section with no built-in account.
- `has no section`: the page has no section with the card's `section` id. This warning is in Chrome, not in the log: press F12 and open **Console**. Use a section id from the table.
- `Your tools were not loaded`: `custom_tools_dir` points outside your personal folder or to a network drive, or `tools.json` has no "tools" list. Fix the setting or the file. The same line is given when `tools.json` is not good JSON.
- `is not a plain folder name`: a tool's name in `tools.json` has a space or another character a folder name may not have. Use letters, digits, dashes and underscores.
- A card whose `id` is already a card of the program's is left out, with no warning. Give it another id.
