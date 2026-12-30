// Her second look in The City's pill (R-SCR-85, SPEC C71, CL-196): her turning glass planet from her old screen, in the face circle.
// Purpose: bring the old screen's two looks into The City. Owner: the owner. Version 1.0.0, 2026-11-16.
//   The planet  - frontend/assistant-hologram-sphere.js, reused as it is: kgStyleSphere draws the planet from its one offscreen
//                 WebGL picture (three.js r128, the page's one copy) onto a small 2D canvas here, canvas.her-planet in #pill .pf.
//   The looks   - as frontend/assistant-globe.js did ('face' and 'sphere'): the G key switches them, never while typing in a text box;
//                 the pick is kept in localStorage 'khadijahLook' (the old screen's key); her face is worn only when its clip has loaded
//                 and did not fail (assistant-face.js kfOK), so the planet shows by itself until then and for good when the clip is
//                 missing, G then leaves the planet, and her face comes back by itself once the clip loads unless the planet was picked.
//   The face    - app.js faceStep asks herLook.wearing() and plays the face video only in the face look (R-SCR-82 there).
//   Showing     - a class on #pill (her-look-planet) fades one look out and the other in (city.css); bridge-mic.js keeps writing the
//                 video's own visibility for her live mouth, so this file never touches inline styles on the video.
//   Motion      - the old screen's (assistant-globe.js khadijahStep): one turn in 70 s, three times faster while thinking, a band sweeping
//                 while thinking, the lines swelling while she talks; the colour is the pill's state colour, eased. Reduced motion: it
//                 stands still (no turn, pulses, scan or flicker; the old file zeroes those when st.reduceMotion is set).
//   Cost        - drawn only in the planet look, at most every HL_FRAME_MS; nothing is drawn in the face look.
// Every global here starts with herLook / HL_ (the page shares one global scope with many scripts).

const HL_KEY = 'khadijahLook';
const HL_LOOKS = ['face', 'sphere'];
const HL_FRAME_MS = 33; // the planet is redrawn at most this often
const HL_BOX = 2.8; // the circle's side in planet radii: the orbit rings (1.36 radii) just fit inside it; the old globe's canvas was 3.1
const HL_TURN_S = { idle: 70, listening: 70, thinking: 70 / 3, speaking: 50, 'mic-off': 70, offline: 70 }; // seconds per turn
const HL_DIM = { idle: 1, listening: 1, thinking: 1.1, speaking: 1, 'mic-off': 0.55, offline: 0.5 };
const HL_WORD_STATE = { LISTENING: 'listening', THINKING: 'thinking', TALKING: 'speaking', STANDBY: 'mic-off' };
const HL_GREY = [150, 158, 166];
const HL_RM = matchMedia('(prefers-reduced-motion: reduce)');

const herLook = (() => {
    let pick = 'face';
    try {
        const kept = localStorage.getItem(HL_KEY);
        if (HL_LOOKS.includes(kept)) pick = kept;
    } catch (e) {
        /* no storage: her face */
    }
    let loaded = false; // her face clip has a frame (loadeddata), latched so a seek never flashes the planet
    let failed = false; // her face clip will not load (its error event)
    let cv = null;
    let g = null;
    let side = 0; // the canvas's side in device pixels
    let drawnAt = 0;
    let lastNow = 0;
    let spin = 0;
    let omega = 0;
    let band = 0;
    let bandLon = 0;
    let dim = 1;
    let rgb = null;
    let shown = '';

    // The assistant's photo on a copy made by Setup (template.js puts it in the circle as img.tpl-face) is worn as the face look
    // once it has loaded, so G swaps the photo and the planet. One that will not load is taken away there, which leaves the planet.
    const photoReady = () => {
        const im = document.querySelector('#pill .pf img.tpl-face');
        return !!(im && im.complete && im.naturalWidth > 0);
    };
    const canWear = look => look !== 'face' || (loaded && !failed) || photoReady();
    const wearing = () => (canWear(pick) ? pick : 'sphere');

    function watchFace() {
        const v = document.getElementById('pillFace');
        if (!v) {
            failed = true;
            return;
        }
        v.addEventListener('loadeddata', () => {
            loaded = true;
        });
        v.addEventListener('error', () => {
            failed = true;
        });
        if (v.readyState >= 2) loaded = true; // it loaded before this file ran
        if (v.error) failed = true;
    }

    function makeCanvas() {
        const pf = document.querySelector('#pill .pf');
        if (!pf) return;
        cv = document.createElement('canvas');
        cv.className = 'her-planet';
        cv.setAttribute('aria-hidden', 'true');
        pf.appendChild(cv);
        g = cv.getContext('2d');
        const fit = () => {
            const n = Math.max(1, Math.round(pf.clientWidth * (window.devicePixelRatio || 1)));
            if (n !== side) {
                side = n;
                cv.width = cv.height = n;
                drawnAt = 0;
            }
        };
        fit();
        if (window.ResizeObserver) new ResizeObserver(fit).observe(pf);
        addEventListener('resize', fit);
    }

    function isTyping(t) {
        if (!t || t.nodeType !== 1) return false;
        return /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) || t.isContentEditable;
    }

    document.addEventListener('keydown', e => {
        if ((e.key !== 'g' && e.key !== 'G') || e.ctrlKey || e.metaKey || e.altKey) return;
        if (isTyping(e.target) || isTyping(document.activeElement)) return;
        const looks = HL_LOOKS.filter(canWear); // a look is on the list only when it can be worn
        if (looks.length < 2) return; // her face clip has not loaded: the planet stays, and the kept pick is left as it was
        pick = looks[(looks.indexOf(wearing()) + 1) % looks.length];
        try {
            localStorage.setItem(HL_KEY, pick);
        } catch (err) {
            /* not kept */
        }
        drawnAt = 0;
    });

    // her state as the old planet knows it, from the pill's word (her real word once her mic is hooked up)
    function state() {
        if (document.body.classList.contains('cb-wait')) return 'offline';
        const w = typeof pill !== 'undefined' && pill ? pill.word : 'LISTENING';
        return HL_WORD_STATE[w] || 'idle';
    }

    function colourWant(st) {
        const el = document.getElementById('pill');
        const sc = el ? getComputedStyle(el).getPropertyValue('--sc').trim() : '';
        const hex = sc.match(/^#([\da-f]{2})([\da-f]{2})([\da-f]{2})/i);
        const m = hex ? hex.slice(1, 4).map(h => parseInt(h, 16)) : sc.match(/[\d.]+/g);
        let c = m && m.length >= 3 ? m.slice(0, 3).map(Number) : [139, 147, 255];
        if (st === 'mic-off') c = [205, 215, 230];
        if (st === 'offline') c = c.map((v, i) => v + (HL_GREY[i] - v) * 0.8);
        return c;
    }

    function step(now) {
        requestAnimationFrame(step);
        const look = wearing();
        if (look !== shown) {
            shown = look;
            const el = document.getElementById('pill');
            if (el) el.classList.toggle('her-look-planet', look === 'sphere');
            drawnAt = 0;
        }
        const dt = lastNow ? Math.max(0, Math.min(0.25, (now - lastNow) / 1000)) : 0;
        lastNow = now;
        if (look !== 'sphere' || !g || !side || typeof kgStyleSphere !== 'function') return;
        // the old planet bakes its circuit once with core.js seededRandom, which loads after this file: a frame drawn while the page is
        // still loading its scripts would fail for good (the old file never tries twice), so the first drawing waits for every script
        if (document.readyState === 'loading' || typeof seededRandom !== 'function' || typeof THREE === 'undefined') return;
        const rm = HL_RM.matches;
        const st = state();
        const turn = HL_TURN_S[st];
        const omegaWant = rm || !turn ? 0 : (2 * Math.PI) / turn;
        omega = rm ? 0 : omega + (omegaWant - omega) * Math.min(1, dt / 0.8);
        spin = (spin + omega * dt) % (2 * Math.PI);
        const bandWant = st === 'thinking' && !rm ? 1 : 0;
        band = rm ? 0 : band + (bandWant - band) * Math.min(1, dt / 0.5);
        if (band < 0.005 && !bandWant) band = 0;
        if (band > 0) bandLon = (bandLon + (dt * 2 * Math.PI) / 3.2) % (2 * Math.PI);
        const want = colourWant(st);
        const k = rm || !rgb ? 1 : Math.min(1, dt / 0.4);
        rgb = rgb ? rgb.map((v, i) => v + (want[i] - v) * k) : want.slice();
        const dimWant = HL_DIM[st] || 1;
        dim = rm ? dimWant : dim + (dimWant - dim) * Math.min(1, dt / 0.4);
        const voice = rm || st !== 'speaking' ? 0 : 0.35 + 0.25 * Math.sin(now / 260);
        if (now - drawnAt < HL_FRAME_MS) return;
        drawnAt = now;
        g.clearRect(0, 0, side, side);
        const R = side / HL_BOX;
        // zoneAx 0: no dimmed zone, since there are no words over the planet in the pill
        kgStyleSphere(g, side / 2, R, rgb.map(Math.round), dim * (1 + 0.55 * voice), now, 1, {
            state: st, spin, band, bandLon, voice, zoneAx: 0, zoneAy: 0, reduceMotion: rm
        });
    }

    watchFace();
    makeCanvas();
    requestAnimationFrame(step);
    return { wearing, canWear };
})();
