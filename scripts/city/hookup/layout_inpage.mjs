// The event line at the lower left and the cards to the right margin (CL-188, CL-189; R-SCR-63, R-SCR-83, R-SCR-84; C70): runs The
// City's own in-page checks T9, T81, T85, T86 and T30, T31, T32, T40, T51, T52 with the bridges on, at his two screens (1707x987 and 3840x1000), by day and
// by night, in a private headless Chrome against a private look server, with the stand-in for her server (tests\test_city_hookup_harness.mjs).
// Purpose: one part of scripts\city\hookup\run_layout_tests.sh, written by the layout fix's independent auditor before the build.
// Owner: maintainer. Version 1.1.0, 2026-11-15 (1.1.0: his two screens only, 1707x987 and 3840x1000; 1.0.0: first version). Builders never change it.
// Usage: node scripts\city\hookup\layout_inpage.mjs [--port 8404] [--cdp 9592] [--quick]
//   Fast passes (&hookuponly=1: T9, T81, T85, T86) at every size, at 1200 and at 2200 (&hour=12, &hour=22).
//   Full passes (T9, T30, T31, T32, T40, T51, T52, after The City's T1 to T13: a few minutes each) at every size, at 1200 and 2200.
//   --quick leaves the full passes out.
// Prints one PASS / FAIL / SKIP line per check, each with what it saw, and "N passed, M failed" at the end. Never port 8340.
import { chrome, newPage, sleep, PORT, CDP, ORIGIN } from '../../../tests/test_city_hookup_harness.mjs';

const quick = process.argv.includes('--quick');
// The City is tested at his two screens only, never more: his laptop 1707x987 and his 49-inch screen 3840x1000.
const SIZES = [[1707, 987], [3840, 1000]];
const PASSES = [];
for (const [w, h] of SIZES) for (const hr of [12, 22])
    PASSES.push({ name: `${w}x${h} at ${hr}00, T81 T85 T86`, w, h, q: `test=1&bridges=1&nodrift=1&hookuponly=1&hour=${hr}&only=T9,T81,T85,T86`, mins: 8, want: ['T81 ', 'T85 ', 'T86 '] });
if (!quick) for (const [w, h] of SIZES) for (const hr of [12, 22])
    PASSES.push({ name: `${w}x${h} at ${hr}00, T30 T31 T32 T40 T51 T52`, w, h, q: `test=1&bridges=1&nodrift=1&hour=${hr}&only=T9,T30,T31,T32,T40,T51,T52`, mins: 30, want: ['T30 ', 'T31 ', 'T40 ', 'T51 ', 'T52 '] });

let pass = 0, fail = 0;
const line = (name, ok, detail = '') => { ok ? pass++ : fail++; console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  -> ' + String(detail).replace(/\s+/g, ' ').slice(0, 700) : ''}`); };
console.log(`# The event line and the cards (CL-188, CL-189): The City's in-page checks (server ${ORIGIN}, Chrome debugging port ${CDP})${quick ? ', quick' : ''}`);
if (PORT === 8340) { line('runner', false, 'port 8340 is her live server: refused'); process.exit(1); }

const br = await chrome();
const p = await newPage();
await p.init();
for (const ps of PASSES) {
    const t0 = Date.now();
    try {
        await p.open(ps.q, { w: ps.w, h: ps.h, waitLive: true, reduced: false });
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
        // a check that never ran is a failure, never a silent pass
        const missing = ps.want.filter(w => !res.some(r => r.t.startsWith(w)));
        line(`[${ps.name}] every check asked for gave results (${ps.want.map(w => w.trim()).join(', ')})`, !missing.length, 'no results from ' + missing.join(', '));
    } catch (e) {
        line(`[${ps.name}] the pass ran`, false, 'threw: ' + (e && e.stack ? e.stack.split('\n').slice(0, 2).join(' | ') : e));
    }
    console.log(`# ${ps.name}: ${Math.round((Date.now() - t0) / 1000)} s`);
}
try { await p.close(); } catch { /* gone */ }
br.close();
console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
