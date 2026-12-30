// The Mission Planner card (the `missionplanner` node). Talks only to this server's /api/missions/* routes.
// Create a mission (name + date + a point picked on a map), remember the last import folder, scan it for a
// preview of which files match the mission (by GPS-and-date, or by date alone when a file has no GPS tag) BEFORE
// anything moves, and confirm to actually move the matched files (the move takes two clicks, button then
// Confirm, like companion-card.js). Each open mission also holds the Flight Planner (flight-planner.js, CL-037): plan
// flights ahead of time and export them as files for the drone. Sending footage to Resolve is the Resolve node's
// job (CL-038), not this card's.
//
// The map is real Leaflet (+ the leaflet.markercluster plugin), vendored like parts/vendor/spell/ rather than
// loaded from a CDN (this project's own CSP is script-src 'self', CLAUDE.md, settings.py PAGE_CSP):
// parts/vendor/leaflet/{leaflet.js, leaflet.markercluster.js, leaflet.css, MarkerCluster*.css, images/}, loaded
// by index.html before this file so the global `L` already exists when openMissionPlanner() runs. Free OSM
// raster tiles, no API key (the same tile hosts already allowed under settings.py PAGE_CSP's img-src). Geotagged
// media pins are added to an L.markerClusterGroup so nearby pins cluster at low zoom and split apart on zoom-in.
// Loaded after flight-planner.js and before cards.js (NODE_OPEN names openMissionPlanner).

const MISSION_CARD_MS = 5 * 60000; // typed into (names, folders), like the Resolve card
const MISSION_HOLD_BEAT_MS = 60000; // how often a held card's time is started again (holdMissionCard)
const MISSION_CALL_TIMEOUT_MS = 15000;
const MISSION_SCAN_TIMEOUT_MS = 0; // scanning a folder of drone footage can take a while
const MISSION_FOLDER_MAX = 400;
const MISSION_NAME_MAX = 120;
// Why the open mission stays as it is, see missionHold().
const MISSION_SAVING = 'The flights are still being saved. Try again in a moment.';
const MISSION_UNSAVED = 'Save the flights first, or close that mission without saving.';
const MISSION_CREATED = 'The mission is created.';
const MISSION_CREATED_HELD = `${MISSION_CREATED} Save the flights first, then open it.`;
const MISSION_NO_ANSWER = 'No answer came: the flights may not be saved.';
// The first view before any mission has a point: the saved one (config.json "map_center", cards.js pageMapCenter()),
// else the whole world.
const missionDefaultCenter = () => (typeof pageMapCenter === 'function' && pageMapCenter()) || { lat: 20, lon: 0, world: true };

let missionUi = null; // the open card's moving parts; null when another card is on screen
let missionState = { missions: [], importFolder: '', openId: null, loadError: '' };
// Answers of imports he has not seen yet, oldest first: {name, r, ui}, where ui is the open card that shows it. An answer
// leaves the list at his first touch of that card (missionAnswersSeen), so one that came in while the card was closed, or
// that another card covered, is shown at the next opening. A page reload empties the list; what a cut-off import left off
// a mission's list is put back by the server at the next look or import (services/missions.py).
let missionAnswers = [];
// Flights that are not saved yet: mission id -> { sent, live, was, why, answer, waits }. waits: a save has no answer yet. After it
// they stay only when that save or one before it was refused, when he changed them after it, or when the card closed before they
// were saved (why says which), until they are saved or he closes without saving. live: the planner's own flights, so later changes are in it, and a planner opened anew goes on with them.
// was: the saved flights at that time, as text. A page reload empties this.
const missionFlightSaves = new Map();
let missionSavesDone = 0; // the saves of flights that worked, see askMissionList()

// Every Mission call answers {ok:false, error} on failure instead of throwing, so the card can always say what happened.
async function missionCall(url, opts) {
    try {
        return await api(url, opts);
    } catch (e) {
        if (e instanceof ApiError && e.status === 404)
            return { ok: false, error: 'The server does not have Mission Planner yet. It needs the latest server update.' };
        if (e instanceof ApiError && e.body && typeof e.body === 'object' && (e.body.error || e.body.note)) return { ok: false, ...e.body };
        if (e instanceof ApiError && e.status) return { ok: false, error: 'The server returned HTTP ' + e.status + '.' };
        // noAnswer: what he asked for may have been done all the same
        if (e instanceof ApiError) return { ok: false, noAnswer: true, error: 'Khadijah did not answer in time.' };
        return { ok: false, noAnswer: true, error: 'Could not reach the server.' };
    }
}

// ===== The map: real Leaflet + leaflet.markercluster (parts/vendor/leaflet/, L global loaded by index.html) =====

function missionPinIcon(cls, title) {
    // A small divIcon, not an <img>: no marker-icon.png fetch for every pin, and the colors stay the project's
    // own (her-cards-planners.css .mission-leaflet-pin rules), not Leaflet's default blue teardrop.
    return L.divIcon({
        className: 'mission-leaflet-pin' + (cls ? ' ' + cls : ''),
        iconSize: [12, 12],
        iconAnchor: [6, 6],
        html: '',
        title: title || ''
    });
}

// container: an empty, positioned (non-static) box with a fixed height; opts: { lat, lon, zoom }. Returns
// { onPick(cb), setMarkers(list), setPicked(lat, lon), focus(lat, lon, zoom), getPicked(), destroy() }.
function createMissionMap(container, opts = {}) {
    const home = missionDefaultCenter();
    const startLat = opts.lat != null ? opts.lat : home.lat;
    const startLon = opts.lon != null ? opts.lon : home.lon;
    const startZoom = Math.max(2, Math.min(18, Math.round(opts.zoom || (opts.lat == null && home.world ? 2 : 8))));
    container.classList.add('mission-map-box');
    container.replaceChildren(); // Leaflet owns this box's contents from here on

    const map = L.map(container, { attributionControl: true, zoomControl: true, minZoom: 2, maxZoom: 19 }).setView(
        [startLat, startLon],
        startZoom
    );
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19,
        // The page sends no referrer anywhere (routes/security.py), and OSM's tile policy blocks requests that name
        // no app: only these tile requests send the page's own address (origin only, never a path).
        referrerPolicy: 'origin',
        // Same three tile hosts already allowed by settings.py PAGE_CSP's img-src; OSM's usage policy requires this attribution.
        attribution:
            '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors'
    }).addTo(map);

    const clusterGroup = L.markerClusterGroup({ maxClusterRadius: 60, spiderfyOnMaxZoom: true, showCoverageOnHover: false });
    map.addLayer(clusterGroup);
    const pinLayer = L.layerGroup().addTo(map); // the mission's own point + the picked point: never clustered

    // fillMissionDetail() builds this box's row off-DOM (returned to replaceChildren() only once built), so
    // Leaflet can measure a zero-size container at the moment L.map() runs above; invalidateSize() once the row
    // is actually attached and painted fixes the tile grid without changing the caller's own render order.
    let destroyed = false;
    requestAnimationFrame(() => {
        if (!destroyed) map.invalidateSize();
    });
    // the card panel itself can resize (onResize in core.js); keep the tile grid matching it
    const offResize = onResize(() => map.invalidateSize(), 60);

    const state = { picked: null };
    let pickCb = null;

    function redrawPinLayer(markerList) {
        pinLayer.clearLayers();
        (markerList || []).forEach(m => {
            L.marker([m.lat, m.lon], { icon: missionPinIcon(m.cls, m.title) }).addTo(pinLayer);
        });
    }
    map.on('click', e => {
        const ll = { lat: e.latlng.lat, lon: e.latlng.lng };
        state.picked = ll;
        if (pickCb) pickCb(ll);
    });

    return {
        onPick(cb) {
            pickCb = cb;
        },
        setMarkers(list) {
            // Media pins (photo/video) cluster; the mission's own point and the picked point do not — same
            // split the old pin classes already made (cls 'mission-map-pin-mission' / 'mission-map-pin-pick').
            const standalone = [];
            const clustered = [];
            (list || []).forEach(m => {
                if (m.cls === 'mission-map-pin-mission' || m.cls === 'mission-map-pin-pick') standalone.push(m);
                else clustered.push(m);
            });
            redrawPinLayer(standalone);
            clusterGroup.clearLayers();
            clusterGroup.addLayers(clustered.map(m => L.marker([m.lat, m.lon], { icon: missionPinIcon(m.cls, m.title) })));
        },
        setPicked(lat, lon) {
            state.picked = lat != null && lon != null ? { lat, lon } : null;
            if (state.picked) map.setView([lat, lon], map.getZoom());
        },
        focus(lat, lon, zoom) {
            map.setView([lat, lon], zoom != null ? zoom : map.getZoom());
        },
        getPicked() {
            return state.picked;
        },
        // Called before the map's box is thrown away, so its resize handler and Leaflet's own listeners go with it.
        destroy() {
            destroyed = true;
            offResize();
            map.remove();
        }
    };
}

// ===== The card =====

function fmtMissionCounts(m) {
    return `${m.photo_count} photo${m.photo_count === 1 ? '' : 's'}, ${m.video_count} video${m.video_count === 1 ? '' : 's'}`;
}

// Why the list may not be drawn again now, because that throws the open mission's planner away with his flights; '' when it may.
function missionHold(ui) {
    const save = missionFlightSaves.get(missionState.openId);
    if (save && save.waits) return MISSION_SAVING;
    return ui.planner && ui.planner.unsaved() ? MISSION_UNSAVED : '';
}

// Asks missionHold() for a press. If the list may not be drawn, the open mission says why, in sight, and this answers true.
// closing: he pressed that mission's own Close, so it also offers the way out. That button stands under Close and not beside it,
// where a double click would press both.
function missionHeld(ui, closing) {
    const why = missionHold(ui);
    if (!why) return false;
    const offer = closing && why === MISSION_UNSAVED;
    ui.openNote.replaceChildren(el('div', 'card-l', offer ? 'Save the flights first.' : why));
    if (offer)
        ui.openNote.append(
            cardButton('Close without saving', () => {
                if (missionHold(ui) === MISSION_SAVING) return; // he pressed Save meanwhile
                missionFlightSaves.delete(missionState.openId);
                missionState.openId = null;
                renderMissionList();
            })
        );
    showFromHeading(ui.openNote.parentElement, ui.openNote);
    return true;
}

// Takes a hold or a created line from under the name box when it is done with. Any other words there stay.
function dropMissionWords(ui) {
    const words = [MISSION_SAVING, MISSION_UNSAVED, MISSION_CREATED, MISSION_CREATED_HELD];
    if (words.includes(ui.createNote.textContent)) ui.createNote.textContent = '';
}

async function createMission() {
    const ui = missionUi;
    if (!ui) return;
    const name = ui.nameInput.value.trim();
    ui.createNote.textContent = '';
    if (!name) {
        ui.createNote.textContent = 'Give the mission a name.';
        return;
    }
    const held = missionHold(ui);
    if (held) {
        ui.createNote.textContent = held;
        return;
    }
    const picked = ui.map.getPicked();
    ui.createBtn.disabled = true;
    const r = await missionCall('/api/missions', {
        method: 'POST',
        timeoutMs: MISSION_CALL_TIMEOUT_MS,
        json: { name, date: ui.dateInput.value, lat: picked ? picked.lat : null, lon: picked ? picked.lon : null }
    });
    if (ui !== missionUi || ui.tk !== cardToken) {
        if (!r.ok && !r.noAnswer) shLogEvent(`Mission not created: ${name}`);
        return;
    }
    ui.createBtn.disabled = false;
    if (!r.ok) {
        ui.createNote.textContent = r.error || 'Could not create the mission.';
        return;
    }
    // Only what was sent is done with: he may have filled in the next one meanwhile.
    if (ui.nameInput.value.trim() === name) ui.nameInput.value = '';
    if (ui.map.getPicked() === picked) {
        ui.pickedLine.textContent = 'Click the map to set the mission location (optional).';
        ui.map.setPicked(null, null);
    }
    await refreshMissionList(r.mission);
}

// The list anew after Create, with the new mission open. If he planned flights meanwhile, only its closed row is added.
async function refreshMissionList(made) {
    const ui = missionUi;
    if (!ui) return;
    const r = await askMissionList();
    if (ui !== missionUi || ui.tk !== cardToken) return;
    applyMissionList(r);
    if (made && missionHold(ui)) {
        let m = missionState.missions.find(x => x.id === made.id);
        if (!m) missionState.missions.unshift((m = { ...made, photo_count: 0, video_count: 0 })); // that list never came
        if (!ui.counts.has(m.id)) ui.listBox.prepend(renderMissionRow(m));
        ui.createNote.textContent = MISSION_CREATED_HELD;
        return;
    }
    if (made) missionState.openId = made.id;
    renderMissionList();
}

// A failed load keeps the list already shown and says why, instead of reading as "No missions yet".
function applyMissionList(r) {
    if (r.ok && Array.isArray(r.missions)) {
        missionState.missions = r.missions;
        missionState.loadError = '';
    } else {
        missionState.loadError = r.error || 'Could not load the missions.';
    }
}

// The list of missions. One that was asked for before a save of flights worked may hold the old flights: it is asked for again.
async function askMissionList() {
    for (;;) {
        const done = missionSavesDone;
        const r = await missionCall('/api/missions', { timeoutMs: MISSION_CALL_TIMEOUT_MS });
        if (done === missionSavesDone) return r;
    }
}

// The card is opened anew: flights of the one before it that are not saved are kept (missionFlightSaves), and he is told. A save of
// them that still waits keeps them by itself; if no answer comes to it, they stay kept.
function keepUnsavedFlights(ui) {
    const id = missionState.openId;
    const m = missionState.missions.find(x => x.id === id);
    if (!m || !ui.planner || !ui.planner.unsaved()) return;
    const why = 'The card closed before these flights were saved.';
    const save = missionFlightSaves.get(id);
    if (save) {
        save.why = save.why || why;
        return;
    }
    missionFlightSaves.set(id, { live: ui.planner.flights(), was: JSON.stringify(m.flights || []), why, waits: false });
    shLogEvent(`Flights kept, not saved: ${m.name}`);
}

// The line on top of a mission opened with kept flights.
function keptFlightsLine(kept, saved) {
    const there = saved.length
        ? `Saved on this mission: ${fpSavedNote(saved, saved).replace(' (saved)', '')} Save replaces those.`
        : 'No flights are saved on this mission yet.';
    const changed = JSON.stringify(saved) === kept.was ? '' : ' The saved ones have changed since you pressed Save.';
    return `${kept.why} These are your flights. ${there}${changed}`;
}

// The planner's save(): sends a copy of the flights.
function saveMissionFlights(m, flights) {
    const now = missionState.missions.find(x => x.id === m.id) || m;
    const before = missionFlightSaves.get(m.id);
    const save = { sent: JSON.parse(JSON.stringify(flights)), live: flights, waits: true };
    Object.assign(save, { was: JSON.stringify(now.flights || []), why: before ? before.why : '' });
    missionFlightSaves.set(m.id, save);
    missionUi.openNote.replaceChildren(); // what it asked for is being done
    dropMissionWords(missionUi);
    save.answer = sendMissionFlights(m, save);
    return save;
}

// Sends them and returns the answer, with `saved`: the flights that are then saved, or null when nobody knows. No answer: the
// list is asked whether they were saved.
async function askToSaveFlights(m, sent) {
    const lost = { ok: false, noAnswer: true, saved: null, error: MISSION_NO_ANSWER };
    try {
        const url = `/api/missions/${encodeURIComponent(m.id)}/flights`;
        const r = await missionCall(url, { method: 'POST', timeoutMs: MISSION_CALL_TIMEOUT_MS, json: { flights: sent } });
        if (!r.noAnswer) return { ...r, saved: r.ok ? sent : null };
        const list = await askMissionList();
        const there = list.ok && Array.isArray(list.missions) && list.missions.find(x => x.id === m.id);
        if (!there) return lost;
        const saved = there.flights || [];
        return JSON.stringify(saved) === JSON.stringify(sent) ? { ok: true, saved } : { ...lost, saved };
    } catch (e) {
        return lost; // an answer that makes no sense
    }
}

// Sends them and returns the answer. What is then saved stands on that mission in the list the card uses now, whether its planner
// is still open or not. With no planner on screen to show it, the event line says at once what is not saved.
async function sendMissionFlights(m, save) {
    try {
        const r = await askToSaveFlights(m, save.sent);
        if (r.ok) {
            missionSavesDone++;
            save.was = JSON.stringify(save.sent);
            save.why = JSON.stringify(save.live) === save.was ? '' : 'The save worked, but what you planned after it is not saved.';
        } else if (!r.noAnswer) save.why = `Not saved: ${r.error || 'Could not save the flights.'}`;
        else if (save.why) save.why = MISSION_NO_ANSWER;
        const now = missionState.missions.find(x => x.id === m.id);
        if (r.saved && now) now.flights = r.saved;
        const seen = missionUi && missionUi.tk === cardToken && missionUi.planner && missionState.openId === m.id;
        if (seen) missionSaveSeen(missionUi, r.ok && !save.why);
        const line = r.noAnswer ? 'No answer on the flights' : r.ok ? 'Later changes kept, not saved' : 'Flights kept, not saved';
        if (!seen && (!r.ok || save.why)) shLogEvent(`${line}: ${m.name}`);
        return r;
    } finally {
        save.waits = false;
        if (!save.why) missionFlightSaves.delete(m.id);
    }
}

// The answer of a save is there: the words to wait for it go. That a mission was created is still news, only not what to do first.
function missionSaveSeen(ui, allSaved) {
    ui.openNote.replaceChildren();
    if (ui.createNote.textContent !== MISSION_CREATED_HELD) dropMissionWords(ui);
    else if (allSaved) ui.createNote.textContent = MISSION_CREATED;
}
function renderMissionList() {
    const ui = missionUi;
    if (!ui) return;
    dropMissionWords(ui);
    if (ui.detailMap) {
        ui.detailMap.destroy(); // the open row's map is rebuilt below; free the old one first
        ui.detailMap = null;
    }
    if (ui.planner) {
        ui.planner.destroy();
        ui.planner = null;
    }
    ui.counts.clear();
    const rows = [];
    if (missionState.loadError) rows.push(el('div', 'card-l', missionState.loadError));
    if (missionState.missions.length) rows.push(...missionState.missions.map(renderMissionRow));
    else if (!missionState.loadError) rows.push(el('div', 'card-dim', 'No missions yet. Create one above.'));
    ui.listBox.replaceChildren(...rows);
}

function renderMissionRow(m) {
    const ui = missionUi;
    const open = missionState.openId === m.id;
    const row = el('div', 'mission-row');
    const head = el('div', 'mission-row-head');
    const counts = el('span', 'card-dim', fmtMissionCounts(m));
    ui.counts.set(m.id, counts); // pullMission writes the new numbers here
    head.append(el('span', 'card-w', m.name), el('span', 'card-dim', ` · ${m.date} · `), counts);
    head.append(
        cardButton(open ? 'Close' : 'Open', () => {
            if (missionHeld(ui, open)) return;
            missionState.openId = open ? null : m.id;
            renderMissionList();
        })
    );
    row.append(head);
    if (open) {
        ui.openNote = el('div'); // missionHeld() writes here
        const kept = missionFlightSaves.get(m.id);
        const same = kept && !kept.waits && JSON.stringify(kept.live) === JSON.stringify(m.flights || []);
        if (same) missionFlightSaves.delete(m.id); // saved after all
        else if (kept && !kept.waits) ui.openNote.append(el('div', 'card-l', keptFlightsLine(kept, m.flights || [])));
        const detail = el('div', 'mission-row-detail');
        row.append(ui.openNote, detail);
        fillMissionDetail(m, detail);
    }
    return row;
}

function fillMissionDetail(m, detail) {
    const ui = missionUi;
    const folderInput = el('input', 'card-input card-field');
    folderInput.type = 'text';
    folderInput.maxLength = MISSION_FOLDER_MAX;
    folderInput.value = missionState.importFolder;
    folderInput.spellcheck = false;
    folderInput.setAttribute('aria-label', 'Import folder');
    const folderNote = el('div', 'card-l'); // why the folder was not remembered
    const saveFolderBtn = cardButton('Remember this folder', async () => {
        saveFolderBtn.disabled = true;
        const r = await missionCall('/api/missions/import-folder', {
            method: 'POST',
            timeoutMs: MISSION_CALL_TIMEOUT_MS,
            json: { folder: folderInput.value.trim() }
        });
        saveFolderBtn.disabled = false;
        if (r.ok) missionState.importFolder = r.folder;
        folderNote.textContent = r.ok ? '' : r.error || 'Could not remember the folder.';
    });
    const mediaMapBox = el('div');
    const importBtn = cardButton('Import', () => runMissionImportPreview(m, folderInput, refs));
    const previewBox = el('div', 'mission-preview');
    const plannerBox = el('div', 'fp-box');
    detail.append(
        el('div', 'card-div', 'Import folder'),
        folderInput,
        saveFolderBtn,
        folderNote,
        el(
            'div',
            'card-dim',
            'Import scans the folder, matches each file to this mission by GPS and date (or by date alone when a file has no GPS tag), and shows a preview before moving anything.'
        ),
        importBtn,
        previewBox,
        el('div', 'card-div', 'Media map'),
        mediaMapBox,
        plannerBox
    );
    const mediaMap = createMissionMap(mediaMapBox, {
        lat: m.lat != null ? m.lat : null, // no point: createMissionMap's first view
        lon: m.lon != null ? m.lon : null,
        zoom: m.lat != null ? 12 : null
    });
    if (ui) {
        ui.detailMap = mediaMap;
        ui.planner = createFlightPlanner(plannerBox, m, missionCall, flights => saveMissionFlights(m, flights), missionFlightSaves.get(m.id));
    }
    const refs = { folderInput, previewBox, mediaMap, importBtn };
    paintMissionMarkers(m, mediaMap);
}

function paintMissionMarkers(m, mediaMap) {
    const markers = (m.media || [])
        .filter(x => x.lat != null && x.lon != null)
        .map(x => ({ lat: x.lat, lon: x.lon, cls: x.kind === 'video' ? 'mission-map-pin-video' : '', title: x.name }));
    if (m.lat != null && m.lon != null)
        markers.push({ lat: m.lat, lon: m.lon, cls: 'mission-map-pin-mission', title: m.name + ' (mission point)' });
    mediaMap.setMarkers(markers);
}

async function runMissionImportPreview(m, folderInput, refs) {
    const ui = missionUi;
    const folder = folderInput.value.trim();
    refs.previewBox.replaceChildren(
        el('div', 'card-dim card-loading', 'Scanning the folder... this can take a moment for a lot of footage.')
    );
    refs.importBtn.disabled = true;
    const r = await missionCall('/api/missions/import', {
        method: 'POST',
        timeoutMs: MISSION_SCAN_TIMEOUT_MS,
        json: { mission_id: m.id, folder }
    });
    if (ui !== missionUi || ui.tk !== cardToken) return;
    refs.importBtn.disabled = false;
    if (r.ok) {
        if (folder) missionState.importFolder = folder;
        renderMissionPreview(m, refs, r);
    } else {
        refs.previewBox.replaceChildren(el('div', 'card-l', r.error || 'The scan failed.'));
        if (r.warning) refs.previewBox.append(el('div', 'card-l', r.warning));
    }
    if (r.warning) await pullMission(m, refs, ui); // the look may have put files back on the list
}

function renderMissionPreview(m, refs, r) {
    const matched = r.matched || [];
    const unmatched = r.unmatched || [];
    const rows = [];
    if (r.warning) rows.push(el('div', 'card-l', r.warning)); // what the look found wrong with the mission's list
    rows.push(el('div', 'card-w', `${matched.length} file${matched.length === 1 ? '' : 's'} matched this mission.`));
    const checks = [];
    matched.forEach(f => {
        const row = el('label', 'mission-file-row');
        const cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.checked = true;
        cb.value = f.rel; // the path under the folder: card subfolders often reuse a file name
        checks.push(cb);
        row.append(cb, document.createTextNode(` ${f.rel} (matched by ${f.matched_by === 'gps' ? 'location' : 'date'})`));
        rows.push(row);
    });
    if (unmatched.length) {
        rows.push(el('div', 'card-dim', `${unmatched.length} file${unmatched.length === 1 ? '' : 's'} did not match (left in place):`));
        unmatched.forEach(f => rows.push(el('div', 'clean-sub', `${f.rel} — ${f.reason}`)));
    }
    const confirmBtn = cardButton('Confirm: move matched files', () => confirmMissionImport(m, refs, r.folder, checks, confirmBtn));
    confirmBtn.disabled = !matched.length;
    rows.push(confirmBtn);
    refs.previewBox.replaceChildren(...rows);
}

// Keeps the open card on screen while files move (ui.moving) and until he touches an answer it shows. A touch starts
// the card's usual time again (card-system.js autoClose), so a made-up one is sent now and every minute. The time itself
// is never changed, so another card opened over this one closes at its own time.
function holdMissionCard(ui) {
    if (ui.hold) return;
    const beat = () => {
        if (ui === missionUi && ui.tk === cardToken && (ui.moving || missionAnswers.some(a => a.ui === ui))) {
            cardPanel.dispatchEvent(new CustomEvent('wheel'));
            return;
        }
        clearInterval(ui.hold);
        ui.hold = null;
    };
    ui.hold = setInterval(beat, MISSION_HOLD_BEAT_MS);
    beat();
}

// His own touch of this card: the answers on it have been seen. The made-up one above is a CustomEvent, and is not his.
function missionAnswersSeen(e) {
    if (e instanceof CustomEvent || !missionUi || missionUi.tk !== cardToken) return;
    missionAnswers = missionAnswers.filter(a => a.ui !== missionUi);
}
['pointerdown', 'keydown', 'wheel'].forEach(ev => cardPanel.addEventListener(ev, missionAnswersSeen, { passive: true }));
// Escape closes the card from anywhere on the page; caught on its way down, while the card is still open.
document.addEventListener('keydown', e => e.key === 'Escape' && missionAnswersSeen(e), { capture: true });

// An import's answer as rows: the warning, then what each file did and why.
function missionAnswerRows(r) {
    const rows = [];
    if (!r.ok) rows.push(el('div', 'card-l', r.error || 'The import did not finish.'));
    if (r.warning) rows.push(el('div', 'card-l', r.warning));
    (r.results || []).forEach(x => {
        const label = x.ok ? (x.renamed ? 'moved (renamed to avoid a clash)' : 'moved') : x.error || 'failed';
        rows.push(cardRow(x.name, label, x.ok ? '' : 'card-alert'));
    });
    return rows;
}

// Shows the answers at the top of the open Mission Planner card, in a box of their own that no redraw of the missions
// below touches. With no such card on screen they stay kept.
function showMissionAnswers() {
    const ui = missionUi;
    const fresh = missionAnswers.filter(a => a.ui !== ui);
    if (!fresh.length || !ui || ui.tk !== cardToken) return;
    let heading;
    fresh.forEach(a => {
        a.ui = ui;
        heading = el('div', 'card-div', `Import into ${a.name}`);
        ui.answersBox.append(heading, ...missionAnswerRows(a.r));
    });
    showFromHeading(heading, ui.answersBox);
    holdMissionCard(ui);
}

// Brings the newest answer's first line to the top of the card, with its warning under it, unless all of that answer is
// in sight already. Only the card's own body scrolls: scrollIntoView could also move the page behind it.
function showFromHeading(heading, answersBox) {
    const card = cardBody.getBoundingClientRect();
    const top = heading.getBoundingClientRect().top;
    if (top < card.top || answersBox.getBoundingClientRect().bottom > card.bottom) cardBody.scrollTop += top - card.top;
}

// Pull the mission fresh so its counts, folder and media pins reflect what just changed.
async function pullMission(m, refs, ui) {
    const listR = await askMissionList();
    if (ui !== missionUi || ui.tk !== cardToken) return;
    applyMissionList(listR);
    if (!listR.ok) refs.previewBox.append(el('div', 'card-l', missionState.loadError)); // the import or look above still happened
    missionState.missions.forEach(x => {
        const counts = ui.counts.get(x.id);
        if (counts) counts.textContent = fmtMissionCounts(x);
    });
    const fresh = missionState.missions.find(x => x.id === m.id);
    if (fresh && refs.previewBox.isConnected) paintMissionMarkers(fresh, refs.mediaMap);
}

async function confirmMissionImport(m, refs, folder, checks, confirmBtn) {
    if (confirmBtn.dataset.confirm !== '1') {
        confirmBtn.dataset.confirm = '1';
        confirmBtn.textContent = `Really move ${checks.filter(c => c.checked).length} file(s)? Click again to confirm.`;
        return;
    }
    const ui = missionUi;
    const names = checks.filter(c => c.checked).map(c => c.value);
    if (!names.length) return;
    confirmBtn.disabled = true;
    refs.importBtn.disabled = true; // a new scan would draw over the answer
    refs.previewBox.append(el('div', 'card-dim card-loading', 'Moving files...'));
    ui.moving++;
    holdMissionCard(ui);
    const r = await missionCall('/api/missions/import/confirm', {
        method: 'POST',
        timeoutMs: MISSION_SCAN_TIMEOUT_MS,
        json: { mission_id: m.id, folder, files: names }
    });
    ui.moving--;
    refs.importBtn.disabled = false;
    refs.previewBox.replaceChildren(); // the ticked files are done with; what became of them is at the top
    missionAnswers.push({ name: m.name, r, ui: null });
    showMissionAnswers();
    if (missionUi && missionUi.tk === cardToken) await pullMission(m, refs, missionUi); // this card, or one opened since
}

async function openMissionPlanner(n) {
    const tk = openPanel(n.label, 'Loading missions...', n.id, { closeMs: MISSION_CARD_MS, wide: true });
    if (missionUi) {
        // the card that was open before: keep its flights, free its maps (their boxes are gone with that card)
        keepUnsavedFlights(missionUi);
        if (missionUi.detailMap) missionUi.detailMap.destroy();
        if (missionUi.planner) missionUi.planner.destroy();
        if (missionUi.map) missionUi.map.destroy();
    }
    missionUi = null;
    // The list comes last: a save that ends while the folder is asked for is then in it.
    const folderR = await missionCall('/api/missions/import-folder', { timeoutMs: MISSION_CALL_TIMEOUT_MS });
    const listR = await askMissionList();
    if (tk !== cardToken) return;
    missionState.missions = [];
    applyMissionList(listR);
    missionState.importFolder = folderR.folder || '';
    missionState.openId = null;

    const box = el('section', 'card-team mission-card');
    const answersBox = el('div');
    const createBox = el('div', 'mission-create');
    const nameInput = el('input', 'card-input card-field');
    nameInput.type = 'text';
    nameInput.maxLength = MISSION_NAME_MAX;
    nameInput.placeholder = 'Mission name, e.g. Harbor Survey';
    nameInput.setAttribute('aria-label', 'Mission name');
    const dateInput = el('input', 'card-input card-field');
    dateInput.type = 'date';
    dateInput.value = calKey(new Date()); // today's date on this PC's clock (her-seams.js), not UTC's
    dateInput.setAttribute('aria-label', 'Mission date');
    const mapBox = el('div');
    const pickedLine = el('div', 'card-dim', 'Click the map to set the mission location (optional).');
    const createNote = el('div', 'card-l');
    const createBtn = cardButton('Create mission', createMission);
    createBox.append(el('div', 'card-div', 'New mission'), nameInput, dateInput, mapBox, pickedLine, createNote, createBtn);
    const listBox = el('div', 'mission-list');
    box.append(answersBox, createBox, el('div', 'card-div', 'Missions'), listBox);

    missionUi = { tk, answersBox, nameInput, dateInput, pickedLine, createNote, createBtn, listBox, map: null, detailMap: null, planner: null };
    // counts: mission id -> its photo and video numbers on screen; moving, hold: see holdMissionCard(); openNote: the line under
    // the open mission's name
    Object.assign(missionUi, { counts: new Map(), moving: 0, hold: null, openNote: null });
    showCard(tk, box);
    missionUi.map = createMissionMap(mapBox, {}); // the first view: missionDefaultCenter()
    missionUi.map.onPick(ll => {
        missionUi.pickedLine.textContent = `Picked ${ll.lat.toFixed(4)}, ${ll.lon.toFixed(4)}.`;
    });
    renderMissionList();
    showMissionAnswers();
}
