// Takes pictures of the Network Doctor item's device alert (R-NET-04, CL-283) at 1707 by 987, day, for the owner to look at.
// Purpose: a kept look tool for the red-device alert, from a made-up saved device list: Home with the alert on, the System page with its tile, and the menu
// while System is open. It uses the private look server only (default port 8399), never her live server.
// Owner: maintainer. Version 1.1.0, 2026-12-13 (the alert moved to Network Doctor; 1.0.0, 2026-11-19).
// Run: node scripts\city\shoot_net_alert.mjs <output folder> [--port 8399] [--cdp 9570]
import { writeFileSync, mkdirSync } from 'node:fs';
import path from 'node:path';
import { chrome, newPage, sleep } from '../../tests/test_city_hookup_harness.mjs';

const out = process.argv[2];
if (!out || out.startsWith('--')) {
    console.log('give an output folder');
    process.exit(2);
}
mkdirSync(out, { recursive: true });
const LIST = { body: { ok: true, fresh: true, alert: true, red_count: 1, checked: new Date().toISOString(),
    devices: [{ name: 'Device', ip: '10.99.0.37', mac: '00:00:5E:00:53:37', red: true }] } };
const br = await chrome();
const p = await newPage();
await p.init();
await p.open('notitle=1&nodrift=1', { cfg: { routes: { 'GET /api/network-doctor/devices': LIST } }, w: 1707, h: 987 });
await p.eval('grade.live = false; grade.hour = 12; grade.u = uNow(); grade.snap = true; grade.snapNat = true; true');
await p.eval('goHome()');
await sleep(1500);
await p.eval("(typeof refreshDevicesAlert === 'function' ? refreshDevicesAlert() : Promise.resolve()).then(() => true)");
await p.until("!!document.querySelector('#hpins .hpin[data-node=\"network-doctor\"].hk-alert')", 6000);
await sleep(2500);
const shoot = async (name, clipJs) => {
    const clip = clipJs ? await p.eval(clipJs) : null;
    const shot = await p.send('Page.captureScreenshot', clip ? { format: 'png', clip: { ...clip, scale: 2 } } : { format: 'png' });
    const file = path.join(out, name);
    writeFileSync(file, Buffer.from(shot.data, 'base64'));
    console.log('saved ' + file);
};
await shoot('alert-home.png');
await p.click('#menu button[data-v="system"]');
await p.until("!!document.querySelector('#panel .tile[data-node=\"network-doctor\"]')", 6000);
await sleep(2500);
await shoot('alert-system-page.png');
await shoot('alert-menu-on-system.png', "(() => { const b = document.getElementById('menu').getBoundingClientRect(); return { x: b.left, y: b.top, width: b.width, height: b.height }; })()");
br.close();
process.exit(0);
