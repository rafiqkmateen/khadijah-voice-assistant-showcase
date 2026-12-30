// Her face in The City's pill (CL-185, R-SCR-82, C69): runs The City's own in-page checks T9, T18 and T84 in a private headless Chrome
// against a private look server, with the stand-in for her server from tests\test_city_hookup_harness.mjs.
// Purpose: one part of scripts\city\hookup\run_face_tests.sh, written by the face fix's independent auditor before the build.
// Owner: maintainer. Version 1.1.0, 2026-11-15 (1.1.0: his two screens only, 1707x987 and 3840x1000; 1.0.0: first version). Builders never change it.
// Usage: node scripts\city\hookup\face_inpage.mjs [--port 8404] [--cdp 9591] [--quick]
//   --quick: the normal passes (bridges off, bridges on) use the fast path (&hookuponly=1, T9 and T84 only, no T18) instead of the full one (about 10 minutes each).
// Prints one PASS / FAIL / SKIP line per check, each with what it saw, and "N passed, M failed" at the end. Never port 8340.
import { chrome, newPage, sleep, PORT, CDP, ORIGIN } from '../../../tests/test_city_hookup_harness.mjs';

const quick = process.argv.includes('--quick');
const FULL = 'only=T9,T18,T84', FAST = 'notitle=1&hookuponly=1&only=T9,T84';
// The City is tested at his two screens only, never more: his laptop 1707x987 and his 49-inch screen 3840x1000.
const SIZES = [[1707, 987], [3840, 1000]];
const PASSES = [];
for (const [w, h] of SIZES) {
    PASSES.push({ name: `${w}x${h}, bridges off`, w, h, q: `test=1&nodrift=1&${quick ? FAST : FULL}`, live: false, reduced: false, mins: quick ? 4 : 30, t18: !quick });
    PASSES.push({ name: `${w}x${h}, bridges on`, w, h, q: `test=1&bridges=1&nodrift=1&${quick ? FAST : FULL}`, live: true, reduced: false, mins: quick ? 4 : 30, t18: !quick });
}
// The reduced-motion pass runs T84 alone, which reads only the face video's play state and time, never a size or a place on screen,
// so it runs once, at his laptop's 1707x987.
PASSES.push({ name: '1707x987, bridges off, reduced motion emulated', w: 1707, h: 987, q: 'test=1&nodrift=1&notitle=1&hookuponly=1&only=T84', live: false, reduced: true, mins: 4, t18: false });
// every T84 line each kind of pass must give (results), and the one it must list as skipped
const T84_ALL = ['T84 the face video asks for the whole clip', 'T84 idle:', 'T84 listening:', 'T84 thinking:', 'T84 mic-off:'];
const T84_MOVE = ['T84 speaking: her face plays from under 1 s', 'T84 speaking: it keeps playing', 'T84 back to idle:', 'T84 while her live face pictures are expected'];
const T84_RM = 'T84 reduced motion:';

let pass = 0, fail = 0;
const line = (name, ok, detail = '') => { ok ? pass++ : fail++; console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  -> ' + String(detail).replace(/\s+/g, ' ').slice(0, 600) : ''}`); };
console.log(`# Her face in the pill (CL-185): The City's in-page checks T9, T18, T84 (server ${ORIGIN}, Chrome debugging port ${CDP})${quick ? ', quick' : ''}`);
if (PORT === 8340) { line('runner', false, 'port 8340 is her live server: refused'); process.exit(1); }

const br = await chrome();
const p = await newPage();
await p.init();
for (const ps of PASSES) {
    const t0 = Date.now();
    try {
        await p.open(ps.q, { w: ps.w, h: ps.h, waitLive: ps.live, reduced: ps.reduced });
        const rm = await p.try("matchMedia('(prefers-reduced-motion: reduce)').matches", null);
        line(`[${ps.name}] the page sees reduced motion ${ps.reduced ? 'on' : 'off'}`, rm === ps.reduced, 'matchMedia says ' + rm);
        let T = null;
        while (Date.now() - t0 < ps.mins * 60000) {
            await sleep(3000);
            T = await p.try('JSON.stringify(window.__test || null)', 'null').then(JSON.parse);
            if (T && T.done) break;
        }
        const res = (T && T.results) || [], sk = (T && T.skipped) || [];
        for (const r of res) line(`[${ps.name}] ${r.t}`, r.pass, r.detail);
        for (const s of sk) console.log(`SKIP [${ps.name}] ${s.t}  -> ${s.why}`);
        if (!T || !T.done) line(`[${ps.name}] the checks finished`, false, `not done after ${ps.mins} minutes (${res.length} results so far)`);
        else if (!res.length) line(`[${ps.name}] the checks ran`, false, '0 results: the page never ran them');
        // nothing expected may be missing: a check that never ran is a failure, never a silent pass
        const want = ps.reduced ? [...T84_ALL, T84_RM] : [...T84_ALL, ...T84_MOVE];
        const missing = want.filter(w => !res.some(r => r.t.startsWith(w)));
        const skipWant = ps.reduced ? T84_MOVE : [T84_RM];
        const notSkipped = skipWant.filter(w => !sk.some(s => s.t.startsWith(w)));
        line(`[${ps.name}] every T84 clause for this pass ran (${want.length}) and the others are listed as skipped (${skipWant.length})`, !missing.length && !notSkipped.length,
            (missing.length ? 'missing: ' + missing.join(' | ') + '. ' : '') + (notSkipped.length ? 'not listed as skipped: ' + notSkipped.join(' | ') : ''));
        const rmTag = ps.reduced ? '[reduced motion on]' : '[reduced motion off]';
        const wrongRm = res.filter(r => /^T84 /.test(r.t) && !String(r.detail || '').includes(rmTag));
        line(`[${ps.name}] every T84 result says ${rmTag}`, !wrongRm.length, wrongRm.map(r => r.t).join(' | '));
        if (ps.t18) line(`[${ps.name}] the T18 face line ran`, res.some(r => /^T18 her face holds its still frame/.test(r.t)), res.some(r => /^T18 her face holds its still frame/.test(r.t)) ? '' : 'no T18 face line in the results');
    } catch (e) {
        line(`[${ps.name}] the pass ran`, false, 'threw: ' + (e && e.stack ? e.stack.split('\n').slice(0, 2).join(' | ') : e));
    }
    console.log(`# ${ps.name}: ${Math.round((Date.now() - t0) / 1000)} s`);
}
try { await p.close(); } catch { /* gone */ }
br.close();
console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
