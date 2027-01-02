# Add, change or remove a key

Purpose: show you how to save a key so your assistant can use an online service.
Owner: the owner. Version 0.5.1 (0.5.1: when the ElevenLabs key is used, and the key names a personal folder can choose, 2027-01-01; 0.5.0: Settings saves keys too, 2026-12-30; 0.4.0: how to make the calendar's key file in Google Cloud, carried forward from the earlier guide, not yet agreed, 2026-11-16; 0.3.0: agreed by the owner, 2026-11-04; no words changed; 0.1.0 was agreed by the owner, 2026-11-02; the calendar key part was added after, not yet agreed). Date: 2027-01-01.

A key is a long password that lets your assistant use an online service. Your assistant cannot answer questions until a key for one AI is saved: an Anthropic key (Claude), a Gemini key, an OpenAI key (ChatGPT), an xAI key (Grok), a DeepSeek key or a Meta key (Muse). The other keys are optional. Setup asks which AI answers first and saves it in `config.json` as `"ai_service"`: your assistant starts on that one when its key is saved; otherwise on the first AI with a key, in the order Claude, Gemini, ChatGPT, Grok, DeepSeek, Muse. Looking at your screen needs the Anthropic key: only Claude reads pictures. ChatGPT, Grok, DeepSeek and Muse are paid by use: each needs credit or a card on its maker's website before its key works.

Keys are saved in the Windows credential store. They are never saved in a file. A key written in your settings file is ignored on purpose.

## The keys you can save

| Name to type | What it is for |
|---|---|
| `anthropic_api_key` | Your assistant's main thinking (the Claude models). |
| `gemini_api_key` | The Gemini model, if you ever pick it. |
| `openai_api_key` | ChatGPT, if you pick it (platform.openai.com). |
| `xai_api_key` | Grok, if you pick it (console.x.ai). If the key is refused, check its permissions in the xAI console. |
| `deepseek_api_key` | DeepSeek, if you pick it (platform.deepseek.com). |
| `meta_api_key` | Muse, Meta's AI, if you pick it (dev.meta.ai). |
| `tavily_api_key` | Web search, with no window. Without it your assistant uses DuckDuckGo in a browser window, which needs its own browser, downloaded by Setup. That download can fail on a network whose IPv6 does not work, whatever the internet connection (Setup retries with IPv4 only); web search still works with a Tavily key (see "A search says Tavily was unavailable" in troubleshooting). |
| `google_calendar_urls` | Reading your calendar. Your calendar's private addresses go here, on one line. |
| `elevenlabs_api_key` | The online ElevenLabs voice. Once this key is saved, it speaks when you choose it, and also when your assistant's own voice gives no sound. The words it speaks go to ElevenLabs. |
| `highlightly_api_key` | The sports card's games, scores and tables, from Highlightly, with your own free key from highlightly.net (the free plan allows 100 requests a day). Setup or Settings adds it, on the Connect step under Sports Teams. Without it the card says the sports key is not added. |

Other names the command accepts are `broker_keys`, `webull_app_key`, `webull_app_secret`, `copilot_api_key`, `perplexity_api_key` and `other_ai_api_key`. The last three are saved but not used. The AI keys in the table above (ChatGPT, Grok, DeepSeek and Muse included) are the ones your assistant uses. The Webull ones are in **Webull reports**.

## Before you start

- Have the key ready, copied from the service's own website.
- Use your own terminal. Never paste a key into a chat or into any file.

## Save or change a key

The easy way is the Settings page: type the key in its box on the **Connect** step, then press **Save** on the last step. For a key with no box there, use the terminal:

1. Open a terminal.
2. Type this, using the name of the key from the table. This example saves the Anthropic key:

```powershell
cd <your assistant's folder>; .venv\Scripts\python.exe scripts\python\set_key.py anthropic_api_key
```

3. Paste the key at the hidden prompt and press Enter. Nothing shows as you paste. That is normal.
4. Restart your assistant so it reads the new key.

**What you should see:** the line "Saved anthropic_api_key in the Windows credential store."

## Save the calendar's Google key

Changing calendar events needs a different kind of key. Google gives it to you as one file. Do not open it or paste it anywhere. One command reads the file, asks Google if the key works, and saves it only if Google says yes.

### Make the key file in Google Cloud

Do this once, in your browser, signed in to your Google account.

1. Go to the Google Cloud console. Make a new project, or pick one you already have.
2. Open **APIs and Services**, then **Library**. Find the **Google Calendar API** and switch it on.
3. Open **IAM and Admin**, then **Service Accounts**. Create a service account. A service account is a helper account that belongs to your project, not a person.
4. Open the new service account and go to its **Keys** tab. Choose **Add key**, then **Create new key**, then **JSON**.

**What you should see:** Google downloads one file that ends in `.json`. That file is the key. Keep it somewhere safe outside your assistant's folder. You need it again if you ever move your assistant to another laptop.

### Save the key file

1. Open a terminal.
2. Type this. Put the real place of your key file where it says `<the key file>`:

```powershell
cd <your assistant's folder>; .venv\Scripts\python.exe scripts\python\set_key.py --calendar-file "<the key file>"
```

3. When it says Google accepted the key, open Google Calendar. Open the settings of your calendar, choose "Share with specific people", add the email address the command printed, and choose "Make changes to events".
4. Restart your assistant.

**What you should see:** "Google accepted the key. Saved it in the Windows credential store." The key file is not changed or deleted. It is safe to keep it where it is.

If the command says "Google did not accept the key", nothing was saved. Check that it is the right file.

## Remove a key

The command cannot remove a key yet. To remove one:

1. Open **Credential Manager** from the Windows Start menu.
2. Click **Windows Credentials**.
3. Find this assistant's entries. Their names are `PersonalAssistant-`, then your assistant's folder name and a code, for example `PersonalAssistant-nova-1a2b3c4d5e6f`. If you made a personal folder that names its own key store, they carry that name instead. One entry has just that name (its user name says which key it holds); the others end in `@` and that name, for example `anthropic_api_key@PersonalAssistant-nova-1a2b3c4d5e6f`. Remove the one for the key. Another assistant on this computer keeps its keys under its own name: leave those alone, and leave entries kept under an older shared name from an earlier setup unless you know no other assistant uses them. The calendar's Google key is saved in several entries that start with `google_service_account`. Remove all of them.

## If it did not work

- Your assistant stops at start with "No AI key yet". Save a key for one AI (Anthropic, Gemini, OpenAI, xAI, DeepSeek or Meta) as above.
- Your assistant starts, but a question gets no answer. Read **Problems and fixes**.
