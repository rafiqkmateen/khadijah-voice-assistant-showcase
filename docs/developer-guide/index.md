# Khadijah Developer Guide: contents

Purpose: the builder's notes on how Khadijah works inside, and the one list of those pages.
Owner: the owner. Version 0.7.1 (0.7.1: page 18.5 renamed The models, CL-387, 2026-12-24; 0.7.0: page 19.56, recording the demo video, 2026-11-26; 0.6.0: pages 19.10, 19.55 and 22 added and pages 14.4, 20 and 21 extended from the earlier guides, 2026-11-16; 0.5.0: the screen pages describe The City, pages 11.1 and 11.2 added, 2026-11-16; 0.4.5: page 19.65 renamed the health check (every second day) and it says how to take every scheduled task off the laptop, CL-190, 2026-11-15; 0.4.4: page 19.65 the weekly health check added, 2026-11-13; 0.4.3: page 19.64 the reply checker added, 2026-11-07; 0.4.2: page 13.17 the sorter added; 0.4.1: agreed by the owner 2026-11-03; 0.4.0: groups sorted by page number). Date: 2026-12-24.

The tests and planning papers named in these pages are not in this copy.

This guide is for whoever builds and repairs her. It uses file names, settings and tests. The plain pages for using her are in the [Guide](../guide/index.md).

**Page numbers.** These pages keep the numbers they had in the first guide, because other documents and code comments cite them (for example "guide 11.15"). The numbers have gaps because pages for parts that are not built yet are not written.

**Who owns which fact.** Every value in `settings.py` is owned by page 20. A page about a feature describes what the feature does and points to page 20 for the value. Values that live somewhere else (in the page's scripts, or in `llm\client.py`) are owned by the feature page.

## How it starts and stops
- [5 Starting and stopping](05-starting-and-stopping.md)
- [9 The live link](09-the-live-link.md)
- [9.1 Start-up and shut-down](09.1-start-up-and-shut-down.md)

## The screen: The City
- [11.0 The page and its files](11-the-screen-in-detail/11.0-the-page-and-its-files.md) (and where the old screen's files went)
- [11.1 How the bridges join The City to her](11-the-screen-in-detail/11.1-how-the-bridges-join-the-city-to-her.md)
- [11.2 Start, stop and the screen's signals](11-the-screen-in-detail/11.2-start-stop-and-the-screens-signals.md)
- [11.4 The machine readout](11-the-screen-in-detail/11.4-the-machine-readout-at-the-top-center.md)
- [11.6 The Tasks and Calendar cards](11-the-screen-in-detail/11.6-the-tasks-section.md)
- [11.15 The health check and the ready signal](11-the-screen-in-detail/11.15-the-health-check-and-the-ready-signal.md)
- [11.19 Her face and her live mouth](11-the-screen-in-detail/11.19-her-live-face.md)
- [11.20 Listening](11-the-screen-in-detail/11.20-listening.md)

## Reports and nodes
- [13.1 Reports and the hidden browser](13-reports/13.1-reports-and-the-hidden-browser.md)
- [13.5 Sports teams](13-reports/13.5-philly-sports.md)
- [13.7 The local digest](13-reports/13.7-the-cartagena-digest.md)
- [13.8 The cinema](13-reports/13.8-the-cinema.md)
- [13.10 The machine and creative parts](13-reports/13.10-the-machine-and-creative-parts.md)
- [13.16 Google News](13-reports/13.16-google-news.md)
- [13.17 The sorter](13-reports/13.17-the-sorter.md)

## WhatsApp
- [14.4 The WhatsApp bridge](14-whatsapp/14.4-the-bridge.md)

## Voice and models
- [18.1 How a reply is spoken](18-the-voice-and-the-models/18.1-how-a-reply-is-spoken.md)
- [18.4 The system prompt](18-the-voice-and-the-models/18.4-the-system-prompt.md)
- [18.5 The models](18-the-voice-and-the-models/18.5-the-three-models-model-routing-and-think-hard.md)
- [18.6 The fallbacks](18-the-voice-and-the-models/18.6-the-fallbacks.md)
- [18.7 Searching the web](18-the-voice-and-the-models/18.7-searching-the-web-and-the-actions-a-reply-may-ask-for.md)
- [18.8 One turn of conversation](18-the-voice-and-the-models/18.8-one-turn-of-conversation.md)

## How to do things
- [19.2 Add, change or remove a key](19-how-to-do-things-and-change-things/19.2-add-change-or-remove-a-key.md)
- [19.10 Make or remake her voice sample](19-how-to-do-things-and-change-things/19.10-make-or-remake-her-voice-sample.md)
- [19.34 Only this laptop can reach her](19-how-to-do-things-and-change-things/19.34-check-that-only-this-pc-can-reach-her.md)
- [19.40 Your notes](19-how-to-do-things-and-change-things/19.40-your-notes.md)
- [19.55 How her face video was made](19-how-to-do-things-and-change-things/19.55-how-her-face-video-was-made.md)
- [19.56 Record the demo video with OBS](19-how-to-do-things-and-change-things/19.56-record-the-demo-video-with-obs.md)
- [19.60 Times and dates](19-how-to-do-things-and-change-things/19.60-change-how-times-and-dates-are-written.md)
- [19.62 Make the public copy](19-how-to-do-things-and-change-things/19.62-make-the-public-copy.md)
- [19.64 The reply checker](19-how-to-do-things-and-change-things/19.64-the-reply-checker.md)
- [19.65 The health check](19-how-to-do-things-and-change-things/19.65-the-health-check.md)

## Reference
- [20 Settings](20-settings.md)
- [21 Data files and logs](21-data-files-and-logs.md)
- [22 Builder traps and safe changes](22-builder-traps-and-safe-changes.md)
