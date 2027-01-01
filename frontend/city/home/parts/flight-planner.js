// The Flight Planner inside an open mission (CL-037): plan flights ahead of time for a DJI waypoint drone.
// A flight is waypoints on a map, each with a height, speed, heading, turn, camera tilt and camera action, plus the
// flight's own settings. Every figure is feet, miles or mph; only the server's file has metres. The rules (50
// waypoints, 33 mph, 2 to 6,560 feet apart) live in services/flight_plan.py: this file asks the server for the report
// (POST /api/missions/flight-report) and for a split (flight-split) and checks nothing itself. Nothing is kept until
// Save flights (POST /api/missions/{id}/flights); Export files writes one file per saved flight inside the mission's
// folder (POST /api/missions/{id}/export) and never touches the controller. Loaded before mission-planner-card.js,
// which calls createFlightPlanner(); the map is Leaflet, like the card's own map.

const FP_REPORT_DELAY_MS = 400;
const FP_MAP_COLOR = '#27d9ff';
const FP_END_ACTIONS = [
    ['go_home', 'Go home'],
    ['land', 'Land'],
    ['hover', 'Hover'],
    ['first_point', 'Go back to the first point']
];
const FP_SIGNAL_CHOICES = [
    ['go_back', 'Go back'],
    ['continue', 'Keep flying the path']
];
const FP_ACTIONS = [
    ['take_photo', 'Take photo'],
    ['start_recording', 'Start recording'],
    ['stop_recording', 'Stop recording']
];

function fpNewWaypoint(lat, lon) {
    return {
        lat,
        lon,
        height_ft: 100,
        speed_mph: 15,
        heading: { mode: 'follow' },
        turn: 'stop',
        tilt_deg: 0,
        action: null,
        stay_s: 0
    };
}

// The drone new flights are for: the server's word (services/drone_model.py), never typed here.
function fpDrone() {
    return String((window.CITY_SETUP || {}).drone || '');
}

function fpNewFlight() {
    return { drone: fpDrone(), waypoints: [], pois: [], end_action: 'go_home', signal_lost: 'go_back', speed_mph: 15 };
}

// The edit box's typed text as waypoint fields. A blank box leaves that field alone. Returns {fields, error}.
function fpFieldsFromForm(v) {
    const fields = {};
    const number = (text, what, unit) => {
        const n = Number(text);
        if (!Number.isFinite(n)) return { error: `${what} must be a number of ${unit}.` };
        return { n };
    };
    const numbers = [
        ['height', 'height_ft', 'The height', 'feet'],
        ['speed', 'speed_mph', 'The speed', 'mph'],
        ['tilt', 'tilt_deg', 'The camera tilt', 'degrees'],
        ['stay', 'stay_s', 'The stay', 'seconds']
    ];
    for (const [key, field, what, unit] of numbers) {
        if (String(v[key]).trim() === '') continue;
        const r = number(v[key], what, unit);
        if (r.error) return { fields: {}, error: r.error };
        fields[field] = r.n;
    }
    if (v.heading === 'follow') fields.heading = { mode: 'follow' };
    else if (v.heading === 'angle') {
        const r = String(v.angle).trim() === '' ? { error: 'A set angle needs the angle in degrees.' } : number(v.angle, 'The angle', 'degrees');
        if (r.error) return { fields: {}, error: r.error };
        if (r.n < -180 || r.n > 180) return { fields: {}, error: 'A set angle must be from -180 to 180 degrees.' };
        fields.heading = { mode: 'angle', angle: r.n };
    } else if (String(v.heading).startsWith('poi:')) fields.heading = { mode: 'poi', poi: Number(String(v.heading).slice(4)) };
    if (v.turn) fields.turn = v.turn;
    if (v.action === 'none') fields.action = null;
    else if (v.action) fields.action = v.action;
    return { fields, error: '' };
}

// "2 flights, 5 waypoints (saved)." or the same with "not yet saved": nothing is kept until Save flights. saved is null when
// nobody knows what is saved.
function fpSavedNote(current, saved) {
    if (!current.length && saved && !saved.length) return 'No flights yet.';
    const waypoints = current.reduce((n, f) => n + f.waypoints.length, 0);
    const text = `${current.length} flight${current.length === 1 ? '' : 's'}, ${waypoints} waypoint${waypoints === 1 ? '' : 's'}`;
    const same = JSON.stringify(current) === JSON.stringify(saved);
    return same ? `${text} (saved).` : `${text} (not yet saved: click Save flights).`;
}

function fpHeadingText(h) {
    if (h.mode === 'angle') return `faces ${h.angle} degrees`;
    if (h.mode === 'poi') return `faces point ${h.poi + 1}`;
    return 'follows the path';
}

function fpRowText(w) {
    const camera = { take_photo: 'takes a photo', start_recording: 'starts recording', stop_recording: 'stops recording' }[w.action] || 'no camera action';
    const stay = w.stay_s ? `, stays ${w.stay_s} s` : '';
    const tilt = w.tilt_deg ? `, tilt ${w.tilt_deg} degrees` : '';
    return `${w.height_ft} ft, ${w.speed_mph} mph, ${fpHeadingText(w.heading)}, ${w.turn === 'curve' ? 'curves through' : 'stops'}, ${camera}${tilt}${stay}`;
}

function fpPin(number, selected) {
    return L.divIcon({
        className: 'fp-pin' + (selected ? ' fp-pin-on' : ''),
        iconSize: [22, 22],
        iconAnchor: [11, 11],
        html: String(number)
    });
}

function fpPoiPin(number) {
    return L.divIcon({ className: 'fp-pin fp-pin-poi', iconSize: [22, 22], iconAnchor: [11, 11], html: 'P' + number });
}

function fpSelect(options, value, label) {
    const s = el('select', 'card-input card-field');
    s.setAttribute('aria-label', label);
    options.forEach(([val, text]) => {
        const o = document.createElement('option');
        o.value = val;
        o.textContent = text;
        s.append(o);
    });
    s.value = value;
    return s;
}

function fpInput(label, placeholder) {
    const i = el('input', 'card-input card-field');
    i.type = 'text';
    i.placeholder = placeholder;
    i.setAttribute('aria-label', label);
    i.spellcheck = false;
    return i;
}

// box: an empty element in the open mission's detail. mission: the mission record (m.flights is what is saved).
// call: the card's missionCall(url, opts). save(flights): sends a copy of them and returns { answer }, the promise of the server's
// answer with `saved`: the flights that are then saved, null when not known. kept: this mission's flights that are not saved yet, if the card holds any
// (missionFlightSaves): the planner goes on with them (kept.live) itself, so every later change is kept too. Returns
// { unsaved(), flights(), destroy() }: whether he would lose flights if this planner went away now, those flights, and the call
// that takes it away.
function createFlightPlanner(box, mission, call, save, kept) {
    const state = {
        flights: kept ? kept.live : JSON.parse(JSON.stringify(mission.flights || [])),
        saved: JSON.parse(JSON.stringify(mission.flights || [])),
        cur: 0,
        selected: new Set(),
        mode: '', // '' | 'waypoint' | 'poi': what a click on the map adds
        reportTimer: 0,
        reportSeq: 0,
        destroyed: false
    };
    const flight = () => state.flights[state.cur];
    const unsaved = () => JSON.stringify(state.flights) !== JSON.stringify(state.saved);

    const tabs = el('div', 'fp-tabs');
    const mapBox = el('div', 'fp-map');
    const modeRow = el('div', 'fp-row');
    const addWpBtn = cardButton('Add waypoints: OFF', () => setMode('waypoint'));
    const addPoiBtn = cardButton('Add point of interest: OFF', () => setMode('poi'));
    modeRow.append(addWpBtn, addPoiBtn);
    const hint = el('div', 'card-dim', 'Turn on "Add waypoints", then click the map for each waypoint in order. Drag a numbered dot to move it; click it to select it (hold Shift or Ctrl to select more).');
    const listBox = el('div', 'fp-list');
    const poiBox = el('div', 'fp-pois');

    // --- the edit box: changes every selected waypoint at once; a blank box leaves that field alone ---
    const edit = {
        height: fpInput('Height in feet', 'Height, feet'),
        speed: fpInput('Speed in mph', 'Speed, mph (up to 33)'),
        heading: fpSelect([['', 'Heading: leave as is'], ['follow', 'Follow the path'], ['angle', 'Set angle']], '', 'Heading'),
        angle: fpInput('Angle in degrees', 'Angle, -180 to 180'),
        turn: fpSelect([['', 'Turn: leave as is'], ['stop', 'Stop at the point'], ['curve', 'Curve through']], '', 'Turn'),
        tilt: fpInput('Camera tilt in degrees', 'Camera tilt, degrees'),
        action: fpSelect([['', 'Camera action: leave as is'], ['none', 'None'], ...FP_ACTIONS], '', 'Camera action'),
        stay: fpInput('Stay in seconds', 'Stay, seconds')
    };
    const editNote = el('div', 'card-dim');
    const selectNote = el('div', 'card-dim');
    const applyBtn = cardButton('Apply to selected', applyEdit);
    const selectAllBtn = cardButton('Select all', () => {
        state.selected = new Set(flight().waypoints.map((_, i) => i));
        render();
    });
    const clearBtn = cardButton('Clear selection', () => {
        state.selected = new Set();
        render();
    });
    const editBox = el('div', 'fp-edit');
    editBox.append(
        el('div', 'card-div', 'Edit the selected waypoints'),
        selectNote,
        el('div', 'fp-grid'),
        editNote
    );
    editBox.children[2].append(edit.height, edit.speed, edit.heading, edit.angle, edit.turn, edit.tilt, edit.action, edit.stay);
    const editButtons = el('div', 'fp-row');
    editButtons.append(applyBtn, selectAllBtn, clearBtn);
    editBox.append(editButtons);

    // --- the flight's own settings ---
    const endSel = fpSelect(FP_END_ACTIONS, 'go_home', 'At the end');
    const lostSel = fpSelect(FP_SIGNAL_CHOICES, 'go_back', 'If the signal is lost');
    const speedIn = fpInput('Speed between points in mph', 'mph');
    const settingsBox = el('div', 'fp-grid');
    settingsBox.append(
        el('label', 'card-dim', 'At the end'), endSel,
        el('label', 'card-dim', 'If the signal is lost'), lostSel,
        el('label', 'card-dim', 'Speed between points, mph'), speedIn
    );
    endSel.addEventListener('change', () => change(() => (flight().end_action = endSel.value)));
    lostSel.addEventListener('change', () => change(() => (flight().signal_lost = lostSel.value)));
    speedIn.addEventListener('change', () => change(() => (flight().speed_mph = Number(speedIn.value))));

    const reportBox = el('div', 'fp-report');
    const splitBox = el('div', 'fp-split');
    const savedNote = el('div', 'card-dim');
    const saveBtn = cardButton('Save flights', saveFlights);
    const exportBtn = cardButton('Export files', exportFiles);
    const exportBox = el('div', 'fp-export');
    const actions = el('div', 'fp-row');
    actions.append(saveBtn, exportBtn);

    box.append(
        el('div', 'card-div', `Flight planner (${fpDrone()})`),
        tabs,
        mapBox,
        modeRow,
        hint,
        el('div', 'card-div', 'Waypoints'),
        listBox,
        poiBox,
        editBox,
        el('div', 'card-div', 'This flight'),
        settingsBox,
        el('div', 'card-div', 'Report'),
        reportBox,
        splitBox,
        el('div', 'card-div', 'Save and export'),
        savedNote,
        actions,
        exportBox
    );

    // --- the map ---
    const map = L.map(mapBox, { attributionControl: true, zoomControl: true, minZoom: 2, maxZoom: 19 });
    // no point yet: the saved first view (config.json "map_center", cards.js pageMapCenter()), else the whole world
    const home = typeof pageMapCenter === 'function' ? pageMapCenter() : null;
    const start = mission.lat != null && mission.lon != null ? [mission.lat, mission.lon, 15] : home ? [home.lat, home.lon, 8] : [20, 0, 2];
    map.setView([start[0], start[1]], start[2]);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19,
        referrerPolicy: 'origin',
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors'
    }).addTo(map);
    const line = L.polyline([], { color: FP_MAP_COLOR, weight: 3, opacity: 0.9 }).addTo(map);
    const pins = L.layerGroup().addTo(map);
    requestAnimationFrame(() => !state.destroyed && map.invalidateSize());
    const offResize = typeof onResize === 'function' ? onResize(() => map.invalidateSize(), 60) : () => {};
    map.on('click', e => {
        if (!state.mode || !flight()) return;
        if (state.mode === 'waypoint') flight().waypoints.push(fpNewWaypoint(e.latlng.lat, e.latlng.lng));
        else flight().pois.push({ lat: e.latlng.lat, lon: e.latlng.lng, height_ft: 100 });
        render();
    });

    function setMode(mode) {
        state.mode = state.mode === mode ? '' : mode;
        addWpBtn.textContent = 'Add waypoints: ' + (state.mode === 'waypoint' ? 'ON' : 'OFF');
        addPoiBtn.textContent = 'Add point of interest: ' + (state.mode === 'poi' ? 'ON' : 'OFF');
        mapBox.classList.toggle('fp-map-add', !!state.mode);
    }

    // Every edit goes through here: change the data, then draw it again and ask for a fresh report.
    function change(fn) {
        fn();
        render();
    }

    function toggleSelect(i, more) {
        if (more) state.selected.has(i) ? state.selected.delete(i) : state.selected.add(i);
        else state.selected = new Set([i]);
        render();
    }

    function applyEdit() {
        const f = flight();
        if (!f || !state.selected.size) {
            editNote.textContent = 'Select at least one waypoint first.';
            return;
        }
        const typed = {};
        Object.entries(edit).forEach(([key, input]) => (typed[key] = input.value));
        const { fields, error } = fpFieldsFromForm(typed);
        if (error) {
            editNote.textContent = error;
            return;
        }
        const count = state.selected.size;
        state.selected.forEach(i => Object.assign(f.waypoints[i], JSON.parse(JSON.stringify(fields))));
        Object.values(edit).forEach(input => (input.value = input.tagName === 'SELECT' ? input.options[0].value : ''));
        editNote.textContent = `Changed ${count} waypoint${count === 1 ? '' : 's'}.`;
        render();
    }

    function drawTabs() {
        const row = state.flights.map((_, i) => {
            const b = cardButton(`Flight ${i + 1}`, () => {
                state.cur = i;
                state.selected = new Set();
                render();
            });
            if (i === state.cur) b.classList.add('fp-tab-on');
            return b;
        });
        row.push(
            cardButton('New flight', () => {
                state.flights.push(fpNewFlight());
                state.cur = state.flights.length - 1;
                state.selected = new Set();
                render();
            })
        );
        if (flight())
            row.push(
                cardButton('Delete this flight', () => {
                    state.flights.splice(state.cur, 1);
                    state.cur = Math.max(0, state.cur - 1);
                    state.selected = new Set();
                    render();
                })
            );
        tabs.replaceChildren(...row);
    }

    function drawMap() {
        pins.clearLayers();
        const f = flight();
        if (!f) {
            line.setLatLngs([]);
            return;
        }
        line.setLatLngs(f.waypoints.map(w => [w.lat, w.lon]));
        f.waypoints.forEach((w, i) => {
            const m = L.marker([w.lat, w.lon], { icon: fpPin(i + 1, state.selected.has(i)), draggable: true, title: `Waypoint ${i + 1}` });
            m.on('click', e => toggleSelect(i, e.originalEvent && (e.originalEvent.shiftKey || e.originalEvent.ctrlKey)));
            m.on('dragend', () => {
                const p = m.getLatLng();
                change(() => Object.assign(w, { lat: p.lat, lon: p.lng }));
            });
            m.addTo(pins);
        });
        f.pois.forEach((p, i) => {
            const m = L.marker([p.lat, p.lon], { icon: fpPoiPin(i + 1), draggable: true, title: `Point of interest ${i + 1}` });
            m.on('dragend', () => {
                const at = m.getLatLng();
                change(() => Object.assign(p, { lat: at.lat, lon: at.lng }));
            });
            m.addTo(pins);
        });
    }

    function drawList() {
        const f = flight();
        if (!f) {
            listBox.replaceChildren(el('div', 'card-dim', 'No flight yet. Click New flight.'));
            poiBox.replaceChildren();
            return;
        }
        const rows = f.waypoints.map((w, i) => {
            const row = el('div', 'fp-wp' + (state.selected.has(i) ? ' fp-wp-on' : ''));
            const cb = document.createElement('input');
            cb.type = 'checkbox';
            cb.checked = state.selected.has(i);
            cb.setAttribute('aria-label', `Select waypoint ${i + 1}`);
            cb.addEventListener('change', () => toggleSelect(i, true));
            row.append(cb, el('span', 'card-w', `${i + 1}`), el('span', 'fp-wp-text', fpRowText(w)));
            const insert = cardButton('Insert after', () => {
                const next = f.waypoints[i + 1];
                change(() => f.waypoints.splice(i + 1, 0, { ...JSON.parse(JSON.stringify(w)), lat: (w.lat + next.lat) / 2, lon: (w.lon + next.lon) / 2, action: null, stay_s: 0 }));
            });
            insert.disabled = i === f.waypoints.length - 1;
            const del = cardButton('Delete', () => {
                change(() => {
                    f.waypoints.splice(i, 1);
                    state.selected = new Set();
                });
            });
            row.append(insert, del);
            return row;
        });
        listBox.replaceChildren(...(rows.length ? rows : [el('div', 'card-dim', 'No waypoints yet. Turn on "Add waypoints" and click the map.')]));
        const poiRows = f.pois.map((p, i) => {
            const row = el('div', 'fp-wp');
            row.append(el('span', 'card-w', `P${i + 1}`), el('span', 'fp-wp-text', `Point of interest at ${p.height_ft} ft`));
            const heightIn = fpInput(`Height of point ${i + 1} in feet`, 'ft');
            heightIn.value = p.height_ft;
            heightIn.addEventListener('change', () => {
                // the edit box's own rule: a blank or unreadable height changes nothing
                const r = fpFieldsFromForm({ height: heightIn.value, speed: '', tilt: '', stay: '' });
                if ('height_ft' in r.fields) return change(() => (p.height_ft = r.fields.height_ft));
                heightIn.value = p.height_ft;
                if (r.error) editNote.textContent = r.error;
            });
            const del = cardButton('Delete', () => {
                if (f.waypoints.some(w => w.heading.mode === 'poi' && w.heading.poi === i)) {
                    editNote.textContent = `A waypoint still faces point ${i + 1}. Change its heading first.`;
                    return;
                }
                change(() => {
                    f.pois.splice(i, 1);
                    f.waypoints.forEach(w => {
                        if (w.heading.mode === 'poi' && w.heading.poi > i) w.heading.poi -= 1;
                    });
                });
            });
            row.append(heightIn, del);
            return row;
        });
        poiBox.replaceChildren(...poiRows);
    }

    // The heading list gains one "Face point N" choice for each point of interest on this flight.
    function drawEditChoices() {
        const f = flight();
        const keep = edit.heading.value;
        const options = [['', 'Heading: leave as is'], ['follow', 'Follow the path'], ['angle', 'Set angle']];
        (f ? f.pois : []).forEach((_, i) => options.push([`poi:${i}`, `Face point ${i + 1}`]));
        edit.heading.replaceChildren(
            ...options.map(([val, text]) => {
                const o = document.createElement('option');
                o.value = val;
                o.textContent = text;
                return o;
            })
        );
        edit.heading.value = options.some(([val]) => val === keep) ? keep : '';
        selectNote.textContent = state.selected.size
            ? `${state.selected.size} waypoint${state.selected.size === 1 ? '' : 's'} selected. A blank box leaves that setting as it is.`
            : 'Click a waypoint on the map or tick it in the list.';
    }

    function drawSettings() {
        const f = flight();
        [endSel, lostSel, speedIn].forEach(x => (x.disabled = !f));
        if (!f) return;
        endSel.value = f.end_action;
        lostSel.value = f.signal_lost;
        speedIn.value = f.speed_mph;
    }

    function scheduleReport() {
        clearTimeout(state.reportTimer);
        state.reportTimer = setTimeout(refreshReport, FP_REPORT_DELAY_MS);
    }

    async function refreshReport() {
        const f = flight();
        const seq = ++state.reportSeq;
        splitBox.replaceChildren();
        if (!f) {
            reportBox.replaceChildren(el('div', 'card-dim', 'Plan a flight to see its report.'));
            return;
        }
        const r = await call('/api/missions/flight-report', { method: 'POST', timeoutMs: 15000, json: { flight: f } });
        if (state.destroyed || seq !== state.reportSeq) return;
        if (!r.ok) {
            reportBox.replaceChildren(el('div', 'card-l', r.error || 'The report could not be made.'));
            return;
        }
        const rep = r.report;
        const rows = [el('div', 'card-w', `${rep.distance_miles} miles, about ${rep.minutes} minutes.`)];
        rep.problems.forEach(p => rows.push(el('div', 'card-l', p)));
        rep.warnings.forEach(w => rows.push(el('div', 'card-dim', 'Warning: ' + w)));
        if (!rep.problems.length) rows.push(el('div', 'card-dim', 'No problems found.'));
        reportBox.replaceChildren(...rows);
        if (f.waypoints.length > 50) {
            const splitBtn = cardButton('Split into flights of 50', () => {
                splitBtn.disabled = true;
                splitFlight();
            });
            splitBox.replaceChildren(el('div', 'card-dim', `This flight has ${f.waypoints.length} waypoints and a flight holds 50. Each new flight starts where the last one ended.`), splitBtn);
        }
    }

    // The answer goes to the flight that was sent, whichever is shown by then. If he removed or changed that one, nothing is split.
    async function splitFlight() {
        const f = flight();
        const sent = JSON.stringify(f);
        const r = await call('/api/missions/flight-split', { method: 'POST', timeoutMs: 15000, json: { flight: f } });
        if (state.destroyed) return;
        const at = state.flights.indexOf(f);
        let why = '';
        if (!r.ok) why = r.error || 'Could not split the flight.';
        else if (at < 0 || JSON.stringify(f) !== sent) why = 'Nothing was split: that flight was changed or removed before the answer came.';
        if (why) {
            clearTimeout(state.reportTimer); // the report first: it empties the box these words stand in
            await refreshReport();
            splitBox.prepend(el('div', 'card-l', why));
            return;
        }
        if (at === state.cur) state.selected = new Set();
        else if (at < state.cur) state.cur += r.flights.length - 1;
        state.flights.splice(at, 1, ...r.flights);
        render();
    }
    function saveFlights() {
        followSave(save(state.flights));
    }

    // Only what was sent counts as saved: he can go on planning while the save waits. No second save until it has its answer.
    // After a lost answer it is what the list holds, and with no list nothing counts as saved until the next save that works.
    async function followSave({ answer }) {
        saveBtn.disabled = true;
        const r = await answer;
        if (state.destroyed) return;
        saveBtn.disabled = false;
        if (r.ok || r.noAnswer) state.saved = r.saved && JSON.parse(JSON.stringify(r.saved));
        if (r.ok) drawSaved();
        else {
            savedNote.textContent = r.error || 'Could not save the flights.';
            savedNote.className = 'card-l';
        }
    }

    async function exportFiles() {
        if (unsaved()) {
            exportBox.replaceChildren(el('div', 'card-l', 'Save the flights first. Export writes the saved flights.'));
            return;
        }
        exportBtn.disabled = true;
        exportBox.replaceChildren(el('div', 'card-dim card-loading', 'Writing the files...'));
        const r = await call(`/api/missions/${encodeURIComponent(mission.id)}/export`, { method: 'POST', timeoutMs: 30000, json: {} });
        if (state.destroyed) return;
        exportBtn.disabled = false;
        if (!r.ok) {
            exportBox.replaceChildren(el('div', 'card-l', r.error || 'The export did not finish.'));
            return;
        }
        const rows = [el('div', 'card-w', `${r.files.length} file${r.files.length === 1 ? '' : 's'} written to ${r.folder}:`)];
        r.files.forEach(path => rows.push(el('div', 'clean-sub', path)));
        rows.push(el('div', 'card-div', 'To put a flight on the controller'));
        r.steps.forEach((step, i) => rows.push(el('div', 'card-dim', `${i + 1}. ${step}`)));
        exportBox.replaceChildren(...rows);
    }

    function drawSaved() {
        savedNote.className = 'card-dim';
        savedNote.textContent = fpSavedNote(state.flights, state.saved);
    }

    function render() {
        if (state.destroyed) return;
        if (state.cur >= state.flights.length) state.cur = Math.max(0, state.flights.length - 1);
        state.selected.forEach(i => flight() && i >= flight().waypoints.length && state.selected.delete(i));
        drawTabs();
        drawMap();
        drawList();
        drawEditChoices();
        drawSettings();
        drawSaved();
        scheduleReport();
    }

    render();
    if (kept && kept.waits) followSave(kept);
    if (flight() && flight().waypoints.length) map.fitBounds(L.latLngBounds(flight().waypoints.map(w => [w.lat, w.lon])), { maxZoom: 17, padding: [20, 20] });
    return {
        unsaved,
        flights: () => state.flights,
        destroy() {
            state.destroyed = true;
            clearTimeout(state.reportTimer);
            offResize();
            map.remove();
        }
    };
}
