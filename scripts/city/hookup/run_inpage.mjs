// The City hookup (CL-182): runs The City's own in-page checks that the hookup added or rewrote (T9, T18, T19, T75 to T83) in a
// private headless Chrome against her private look server, with the stand-in for her server from tests\test_city_hookup_harness.mjs.
// Purpose: one part of scripts\city\hookup\run_hookup_tests.sh, written by the independent auditor. Owner: maintainer. Version 1.1.0, 2026-11-15 (1.1.0: his two screens only, 1707x987 and 3840x1000; 1.0.0: first version).
// Usage: node scripts\city\hookup\run_inpage.mjs [--port 8399] [--cdp 9570] [--quick]   (--quick: only the two hookup passes)
// Prints one PASS / FAIL / SKIP line per check, in the same shape as the other City tests, and "N passed, M failed" at the end.
import { results, chrome, newPage, sleep } from '../../../tests/test_city_hookup_harness.mjs';

const HOOK = 'T9,T75,T76,T77,T78,T79,T80,T81,T82,T83';
// The City is tested at his two screens only: 1707x987 and 3840x1000.
const PASSES = [
    { name: '1707x987, bridges on, hookup checks', w: 1707, h: 987, q: `test=1&bridges=1&nodrift=1&hookuponly=1&only=${HOOK}`, live: true, mins: 6 },
    { name: '3840x1000, bridges on, hookup checks', w: 3840, h: 1000, q: `test=1&bridges=1&nodrift=1&hookuponly=1&only=${HOOK}`, live: true, mins: 6 },
    { name: '1707x987, bridges off, hookup checks are skipped', w: 1707, h: 987, q: `test=1&nodrift=1&hookuponly=1&only=${HOOK}`, live: false, mins: 4, skipsExpected: true },
    { name: '1707x987, bridges on, T18 and T19', w: 1707, h: 987, q: 'test=1&bridges=1&nodrift=1&only=T9,T18,T19', live: true, mins: 30, slow: true },
    { name: '1707x987, bridges off, T18 and T19', w: 1707, h: 987, q: 'test=1&nodrift=1&only=T9,T18,T19', live: false, mins: 30, slow: true }
];
const quick = process.argv.includes('--quick');
const R = results('The City hookup: The City\'s own in-page checks T9, T18, T19, T75 to T83');
const br = await chrome();
const p = await newPage();
await p.init();
for (const pass of PASSES.filter(x => !(quick && x.slow))) {
    await R.guard(pass.name, async () => {
        const t0 = Date.now();
        await p.open(pass.q, { w: pass.w, h: pass.h, waitLive: pass.live });
        let T = null;
        while (Date.now() - t0 < pass.mins * 60000) {
            await sleep(3000);
            T = await p.try('JSON.stringify(window.__test || null)', 'null').then(JSON.parse);
            if (T && T.done) break;
        }
        const res = (T && T.results) || [];
        for (const r of res) R.ok(`[${pass.name}] ${r.t}`, r.pass, r.detail);
        for (const s of (T && T.skipped) || []) console.log(`SKIP [${pass.name}] ${s.t}  -> ${s.why}`);
        if (!T || !T.done) R.ok(`[${pass.name}] the checks finished`, false, `not done after ${pass.mins} minutes (${res.length} results so far)`);
        else if (!res.length) R.ok(`[${pass.name}] the checks ran`, false, '0 results: the page never ran them');
        if (pass.skipsExpected) R.ok(`[${pass.name}] with the bridges off every hookup check is listed as skipped, none fails`, ((T && T.skipped) || []).filter(s => /^T(7[5-9]|8[0-3]) /.test(s.t)).length === 9 && !res.some(r => /^T(7[5-9]|8[0-3]) /.test(r.t)), JSON.stringify((T && T.skipped) || []).slice(0, 300));
        console.log(`# ${pass.name}: ${Math.round((Date.now() - t0) / 1000)} s`);
    });
}
await p.close();
br.close();
R.done();
