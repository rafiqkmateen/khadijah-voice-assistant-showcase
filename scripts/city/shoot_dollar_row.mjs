// Takes a picture of The City's Cartagena News card at his two screens (matrix row 1, 2026-11-19), for looking and for the guide.
// Purpose: a kept look tool for the dollar row; it uses the private look server only (default port 8399), never her live server.
// Owner: maintainer. Version 1.0.0, 2026-11-19.
// Run: node scripts\city\shoot_dollar_row.mjs <output folder> [--port 8399] [--cdp 9570]
import { writeFileSync, mkdirSync } from 'node:fs';
import path from 'node:path';
import { chrome, newPage, sleep } from '../../tests/test_city_hookup_harness.mjs';

const out = process.argv[2];
if (!out || out.startsWith('--')) {
    console.log('give an output folder');
    process.exit(2);
}
mkdirSync(out, { recursive: true });
const RATES = [3245, 3247, 3250, 3255, 3252, 3260, 3270, 3275, 3280, 3290, 3300, 3305, 3310, 3320];
const DIGEST = {
    ok: true,
    weather: { temp: '86F', condition: 'Sunny', humidity: '70%', precip: '0.00 in (0 mm)' },
    bullets: ['Dollar outlook: up, with 1 USD trading at 3,320 COP.', 'Carnival festival opens Friday'],
    rate_history: RATES.map(rate => ({ rate })),
    alerts: [],
    sources: {},
    activities: []
};
const br = await chrome();
const p = await newPage();
await p.init();
for (const [w, h] of [[1707, 987], [3840, 1000]]) {
    await p.open('notitle=1&nodrift=1', { cfg: { routes: { 'GET /digest/cartagena': { body: DIGEST } } }, w, h });
    await p.eval("cityOpenNode('cartagena-digest')");
    await p.until("document.querySelector('#card-panel .fx-spark-row')", 8000);
    await sleep(1500);
    const r = await p.eval("(() => { const b = document.getElementById('card-panel').getBoundingClientRect(); return { x: b.left, y: b.top, width: b.width, height: b.height }; })()");
    const shot = await p.send('Page.captureScreenshot', { format: 'png', clip: { ...r, scale: 2 } });
    const file = path.join(out, `cartagena-dollar-row-${w}x${h}.png`);
    writeFileSync(file, Buffer.from(shot.data, 'base64'));
    console.log('saved ' + file);
}
br.close();
process.exit(0);
